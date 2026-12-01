#!/usr/bin/env python3
"""Monitor file system changes from asyncio with Linux inotify.

The API follows watchdog:
`Observer.schedule` watches a directory, optionally recursively,
and iterating an `Observer` with `async for` yields `FileSystemEvent`.
The inotify descriptor is read only while a consumer awaits an event,
so a slow consumer leaves events queued in the kernel,
which reports an "overflow" event if its queue fills up.
"""

# Standard libraries.
import argparse
import asyncio
import collections
import ctypes
import errno
import logging
import os
import struct
import sys
import time
import typing

from typing import Dict, List, Set, Tuple, Union

# Internal modules.
from . import asyncio_ext, logging_ext

if typing.TYPE_CHECKING:
    # Python 3.5.3 in Debian 9 lacks it.
    from typing import Deque

_logger = logging.getLogger(__name__)

FileSystemEvent = typing.NamedTuple(
    "FileSystemEvent",
    [
        # One of "created", "deleted", "modified", "moved" or "overflow".
        ("event_type", str),
        ("src_path", str),
        ("is_directory", bool),
        # Empty unless the event is "moved".
        ("dest_path", str),
    ],
)

# From <sys/inotify.h>.
_IN_MODIFY = 0x00000002
_IN_ATTRIB = 0x00000004
_IN_MOVED_FROM = 0x00000040
_IN_MOVED_TO = 0x00000080
_IN_CREATE = 0x00000100
_IN_DELETE = 0x00000200
_IN_DELETE_SELF = 0x00000400
_IN_MOVE_SELF = 0x00000800
_IN_Q_OVERFLOW = 0x00004000
_IN_IGNORED = 0x00008000
_IN_ONLYDIR = 0x01000000
_IN_DONT_FOLLOW = 0x02000000
_IN_ISDIR = 0x40000000

_WATCH_MASK = (
    _IN_MODIFY
    | _IN_ATTRIB
    | _IN_MOVED_FROM
    | _IN_MOVED_TO
    | _IN_CREATE
    | _IN_DELETE
    | _IN_DELETE_SELF
    | _IN_MOVE_SELF
    | _IN_ONLYDIR
)
_EVENT_HEADER = struct.Struct("iIII")
# Holds at least one event with the longest name of 255 bytes.
_READ_SIZE = 65536


class _Inotify:
    """Call inotify functions of the C library."""

    def __init__(self) -> None:
        if not sys.platform.startswith("linux"):  # pragma: no cover
            raise NotImplementedError("inotify needs Linux")
        # Symbols of the running process include the C library.
        libc = ctypes.CDLL(None, use_errno=True)
        self._init1 = libc.inotify_init1
        self._init1.argtypes = [ctypes.c_int]
        self._init1.restype = ctypes.c_int
        self._add_watch = libc.inotify_add_watch
        self._add_watch.argtypes = [
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_uint32,
        ]
        self._add_watch.restype = ctypes.c_int
        self._rm_watch = libc.inotify_rm_watch
        self._rm_watch.argtypes = [ctypes.c_int, ctypes.c_int]
        self._rm_watch.restype = ctypes.c_int

    def init(self) -> int:
        # The inotify flags share values with the open flags.
        return self._check(
            self._init1(os.O_NONBLOCK | os.O_CLOEXEC), filename=None
        )

    def add_watch(self, fd: int, path: str, mask: int) -> int:
        return self._check(
            self._add_watch(fd, os.fsencode(path), mask), filename=path
        )

    def rm_watch(self, fd: int, wd: int) -> None:
        self._check(self._rm_watch(fd, wd), filename=None)

    @staticmethod
    def _check(result: int, *, filename: Union[None, str]) -> int:
        if result < 0:
            number = ctypes.get_errno()
            raise OSError(number, os.strerror(number), filename)
        return result


class Watch:
    """A directory scheduled with `Observer.schedule`."""

    def __init__(self, path: str, recursive: bool) -> None:
        self.path = path
        self.recursive = recursive

    def __repr__(self) -> str:
        return "Watch(path={!r}, recursive={!r})".format(
            self.path, self.recursive
        )


class Observer:
    """Yield file system events of scheduled directories.

    Only one task may await events at a time.
    Scheduled directories may not share subdirectories,
    which inotify would watch only once.
    """

    # Seconds to wait for the second half of a move
    # before reporting the first half as a deletion.
    move_delay = 0.1

    def __init__(self) -> None:
        self._inotify = _Inotify()
        self._fd = self._inotify.init()  # type: Union[None, int]
        self._paths = {}  # type: Dict[int, str]
        self._owners = {}  # type: Dict[int, Watch]
        self._roots = set()  # type: Set[int]
        self._ready = collections.deque()  # type: Deque[FileSystemEvent]
        # Cookie, watch, path and whether it is a directory.
        self._pending_move = (
            None
        )  # type: Union[None, Tuple[int, Watch, str, bool]]
        self._move_deadline = 0.0
        # Loop and event to wake the task awaiting events.
        self._waiting = (
            None
        )  # type: Union[None, Tuple[asyncio.AbstractEventLoop, asyncio.Event]]

    def __enter__(self) -> "typing.Self":
        return self

    def __exit__(self, *args: typing.Any) -> None:
        self.close()

    def __aiter__(self) -> "typing.Self":
        return self

    async def __anext__(self) -> FileSystemEvent:
        while not self._ready:
            if self._fd is None:
                raise StopAsyncIteration
            await self._wait(self._fd)
            self._read()
        return self._ready.popleft()

    def close(self) -> None:
        """Stop watching and end iteration once queued events are read."""
        fd = self._fd
        if fd is None:
            return
        waiting = self._waiting
        if waiting is not None:
            loop, wakeup = waiting
            loop.remove_reader(fd)
            wakeup.set()
        self._fd = None
        os.close(fd)
        self._paths.clear()
        self._owners.clear()
        self._roots.clear()
        self._pending_move = None

    def schedule(self, path: str, *, recursive: bool = False) -> Watch:
        """Watch a directory, and its subdirectories if recursive.

        Raise `OSError` if a directory cannot be watched,
        such as when the user limit on inotify watches is reached,
        and `ValueError` if a directory is already watched.
        """
        watch = Watch(os.path.abspath(path), recursive)
        try:
            wd = self._add_directory(watch, watch.path, exclusive=True)
            assert wd is not None
            self._roots.add(wd)
            if recursive:
                self._add_subdirectories(
                    watch, watch.path, report=False, exclusive=True
                )
        except BaseException:
            self.unschedule(watch)
            raise
        return watch

    def unschedule(self, watch: Watch) -> None:
        for wd in [
            wd for wd, owner in self._owners.items() if owner is watch
        ]:
            self._remove_wd(wd)

    async def _wait(self, fd: int) -> None:
        if self._waiting is not None:
            raise RuntimeError("Another task is awaiting events.")
        loop = asyncio.get_event_loop()
        wakeup = asyncio.Event()
        self._waiting = loop, wakeup
        loop.add_reader(fd, wakeup.set)
        timer = None
        if self._pending_move is not None:
            timer = loop.call_later(
                max(0.0, self._move_deadline - time.monotonic()), wakeup.set
            )
        try:
            await wakeup.wait()
        finally:
            self._waiting = None
            if timer is not None:
                timer.cancel()
            if self._fd is not None:
                loop.remove_reader(fd)

    def _read(self) -> None:
        """Read one buffer of events and translate them.

        Raise the first error from watching a new directory
        after translating every event read.
        """
        if self._fd is None:
            return
        try:
            data = os.read(self._fd, _READ_SIZE)
        except BlockingIOError:
            # Only the move timer wakes without events to read.
            # A slow consumer may have left the second half unread,
            # so the read above comes first.
            self._flush_pending_move()
            return
        errors = []  # type: List[OSError]
        offset = 0
        while offset < len(data):
            wd, mask, cookie, length = _EVENT_HEADER.unpack_from(data, offset)
            offset += _EVENT_HEADER.size
            name = data[offset : offset + length].split(b"\0", 1)[0]
            offset += length
            try:
                self._handle(wd, mask, cookie, os.fsdecode(name))
            except OSError as error:
                errors.append(error)
        if self._pending_move is not None:
            self._move_deadline = time.monotonic() + self.move_delay
        if errors:
            raise errors[0]

    def _handle(self, wd: int, mask: int, cookie: int, name: str) -> None:
        pending = self._pending_move
        if pending is not None and not (
            mask & _IN_MOVED_TO and cookie == pending[0]
        ):
            self._flush_pending_move()
        if mask & _IN_Q_OVERFLOW:
            self._emit("overflow", "", False)
            return
        if mask & _IN_IGNORED:
            self._forget_wd(wd)
            return
        directory = self._paths.get(wd)
        if directory is None:
            # Queued before the watch was removed.
            return
        watch = self._owners[wd]
        is_directory = bool(mask & _IN_ISDIR)
        if not name:
            self._handle_self(wd, mask, watch, directory)
            return
        path = os.path.join(directory, name)
        if mask & _IN_CREATE:
            self._emit("created", path, is_directory)
            if is_directory and watch.recursive:
                self._add_tree(watch, path, report=True)
        elif mask & _IN_DELETE:
            self._emit("deleted", path, is_directory)
        elif mask & (_IN_MODIFY | _IN_ATTRIB):
            self._emit("modified", path, is_directory)
        elif mask & _IN_MOVED_FROM:
            self._pending_move = (cookie, watch, path, is_directory)
        else:
            # Moved to.
            self._handle_moved_to(watch, path, is_directory)

    def _handle_self(
        self, wd: int, mask: int, watch: Watch, directory: str
    ) -> None:
        # Parents report changes of watched subdirectories.
        if wd not in self._roots:
            return
        if mask & (_IN_MODIFY | _IN_ATTRIB):
            self._emit("modified", directory, True)
        elif mask & _IN_DELETE_SELF:
            self._emit("deleted", directory, True)
        else:
            # Moved or unmounted.
            # The new path is unknown, so the watch cannot follow.
            self._emit("deleted", directory, True)
            self.unschedule(watch)

    def _handle_moved_to(
        self, watch: Watch, path: str, is_directory: bool
    ) -> None:
        pending = self._pending_move
        if pending is None:
            self._emit("created", path, is_directory)
            if is_directory and watch.recursive:
                self._add_tree(watch, path, report=True)
            return
        self._pending_move = None
        _, source_watch, source_path, _ = pending
        self._emit("moved", source_path, is_directory, path)
        if not is_directory:
            return
        wds = self._wds_in_tree(source_watch, source_path)
        if not watch.recursive:
            for wd in wds:
                self._remove_wd(wd)
        elif wds:
            # Keep the watches, which may have events queued.
            for wd in wds:
                self._paths[wd] = path + self._paths[wd][len(source_path) :]
                self._owners[wd] = watch
        else:
            self._add_tree(watch, path, report=False)

    def _flush_pending_move(self) -> None:
        pending = self._pending_move
        assert pending is not None
        self._pending_move = None
        _, watch, path, is_directory = pending
        self._emit("deleted", path, is_directory)
        if is_directory:
            self._remove_tree(watch, path)

    def _emit(
        self,
        event_type: str,
        src_path: str,
        is_directory: bool,
        dest_path: str = "",
    ) -> None:
        self._ready.append(
            FileSystemEvent(
                event_type=event_type,
                src_path=src_path,
                is_directory=is_directory,
                dest_path=dest_path,
            )
        )

    def _add_tree(self, watch: Watch, path: str, *, report: bool) -> None:
        """Watch a new directory and its subdirectories.

        Its entries may have been created before the watch was added,
        so report them as created if `report` is set,
        possibly duplicating events reported by the new watches.
        """
        if self._add_directory(watch, path, exclusive=False) is not None:
            self._add_subdirectories(
                watch, path, report=report, exclusive=False
            )

    def _add_subdirectories(
        self, watch: Watch, path: str, *, report: bool, exclusive: bool
    ) -> None:
        """Watch subdirectories of a watched directory."""
        stack = [path]
        while stack:
            directory = stack.pop()
            try:
                entries = list(os.scandir(directory))
            except (
                FileNotFoundError,
                NotADirectoryError,
            ):  # pragma: no cover
                # Removed after its watch was added.
                continue
            for entry in entries:
                is_directory = entry.is_dir(follow_symlinks=False)
                if report:
                    self._emit("created", entry.path, is_directory)
                if not is_directory:
                    continue
                wd = self._add_directory(
                    watch,
                    entry.path,
                    exclusive=exclusive,
                    mask=_WATCH_MASK | _IN_DONT_FOLLOW,
                )
                if wd is not None:
                    stack.append(entry.path)

    def _add_directory(
        self,
        watch: Watch,
        path: str,
        *,
        exclusive: bool,
        mask: int = _WATCH_MASK
    ) -> Union[None, int]:
        """Watch one directory and return its new descriptor.

        Return `None` if, below the scheduled directory,
        it no longer exists,
        or if it is already watched and not `exclusive`.
        Raise `ValueError` if it is already watched and `exclusive`.
        """
        assert self._fd is not None
        try:
            wd = self._inotify.add_watch(self._fd, path, mask)
        except OSError as error:
            if path != watch.path and error.errno in (
                errno.ENOENT,
                errno.ENOTDIR,
            ):
                return None
            raise
        if wd in self._paths:
            if exclusive:
                raise ValueError("Already watched: {}".format(path))
            return None
        self._paths[wd] = path
        self._owners[wd] = watch
        return wd

    def _remove_tree(self, watch: Watch, path: str) -> None:
        for wd in self._wds_in_tree(watch, path):
            self._remove_wd(wd)

    def _wds_in_tree(self, watch: Watch, path: str) -> List[int]:
        prefix = path + os.sep
        return [
            wd
            for wd, directory in self._paths.items()
            if self._owners[wd] is watch
            and (directory == path or directory.startswith(prefix))
        ]

    def _remove_wd(self, wd: int) -> None:
        self._forget_wd(wd)
        assert self._fd is not None
        try:
            self._inotify.rm_watch(self._fd, wd)
        except OSError as error:
            # The kernel removed it already.
            if error.errno != errno.EINVAL:  # pragma: no cover
                raise

    def _forget_wd(self, wd: int) -> None:
        self._paths.pop(wd, None)
        self._owners.pop(wd, None)
        self._roots.discard(wd)


def format_event(event: FileSystemEvent) -> str:
    """Describe an event like watchdog's `LoggingEventHandler`."""
    if event.event_type == "overflow":
        return "Events lost: rescan watched directories"
    kind = "directory" if event.is_directory else "file"
    if event.event_type == "moved":
        return "Moved {}: from {} to {}".format(
            kind, event.src_path, event.dest_path
        )
    return "{} {}: {}".format(
        event.event_type.capitalize(), kind, event.src_path
    )


async def log_events(observer: Observer) -> None:
    async for event in observer:
        _logger.info("%s", format_event(event))


async def async_run(paths: List[str], *, recursive: bool) -> None:
    """Log events of directories until cancelled."""
    with Observer() as observer:
        for path in paths:
            observer.schedule(path, recursive=recursive)
        await log_events(observer)


def main(argv: Union[None, List[str]] = None) -> int:
    """Parse command line arguments and call `run`."""
    if argv is None:
        argv = sys.argv

    logging_ext.set_up_logging(logger=_logger)

    argument_parser = argparse.ArgumentParser(
        description="Log file system events of directories."
    )
    logging_ext.add_verbose_flag(argument_parser)
    argument_parser.add_argument(
        "--recursive", "-r", action="store_true", help="Watch subdirectories."
    )
    argument_parser.add_argument("paths", metavar="path", nargs="+")
    arguments = argument_parser.parse_args(argv[1:])

    # Events are logged as information.
    logging_ext.set_logger_verbosity(
        logger=_logger, verbosity=arguments.verbosity + 1
    )

    try:
        asyncio_ext.run(
            async_run(arguments.paths, recursive=arguments.recursive)
        )
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
