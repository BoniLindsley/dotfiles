# responsibility: Copy the files a record's status reads into a directory,
# following no symlinks and reading no file past a limit.
# |- A host reading a project's record reads only the record's own files:
#    any symlink, or file that is not a regular one, refuses the record
#    before it is opened, as does a file, a total, a count of names
#    or a depth past its limit.
# |- Each name is opened relative to its directory's descriptor,
#    so that nothing swapped in after a check is followed.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import errno
import os
import stat

from typing import List

# Internal modules.
from . import layout

FILE_LIMIT = 1024 * 1024
BYTES_LIMIT = 16 * 1024 * 1024
# Files and directories.
NAMES_LIMIT = 10000
# Directories below entries/ or log/.
DEPTH_LIMIT = 8

_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
# O_NONBLOCK, so that opening a FIFO swapped in does not wait,
# and O_NOCTTY, so that a terminal swapped in is not taken as one's own.
_FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY


class Unreadable(layout.RecordError):
    """The record's files cannot be read safely, or are not a record's."""

    exit_status = 5


class _Copy:
    def __init__(self, target: str) -> None:
        self.target = target
        self.names = 0
        self.size = 0

    def count(self, names: int) -> None:
        self.names += names
        if self.names > NAMES_LIMIT:
            raise Unreadable("over %d files and directories" % NAMES_LIMIT)

    def mode(self, parent: int, name: str, path: str) -> int:
        try:
            return os.stat(name, dir_fd=parent, follow_symlinks=False).st_mode
        except OSError as error:
            raise _refusal(path, error) from None

    def child(self, parent: int, name: str, path: str, depth: int) -> None:
        mode = self.mode(parent, name, path)
        if stat.S_ISDIR(mode):
            self.tree(parent, name, path, depth + 1)
        elif stat.S_ISREG(mode):
            self.file(parent, name, path)
        else:
            raise _not_regular(path, mode)

    def directory(self, parent: int, name: str, path: str) -> int:
        try:
            return os.open(name, _DIRECTORY_FLAGS, dir_fd=parent)
        except OSError as error:
            raise _refusal(path, error) from None

    def file(self, parent: int, name: str, path: str) -> None:
        try:
            descriptor = os.open(name, _FILE_FLAGS, dir_fd=parent)
        except OSError as error:
            raise _refusal(path, error) from None
        try:
            # Checked again, as the name may have been swapped since.
            mode = os.fstat(descriptor).st_mode
            if not stat.S_ISREG(mode):
                raise _not_regular(path, mode)
            chunks = []  # type: List[bytes]
            size = 0
            while True:
                try:
                    chunk = os.read(descriptor, FILE_LIMIT + 1 - size)
                except OSError as error:
                    raise _refusal(path, error) from None
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
                if size > FILE_LIMIT:
                    raise Unreadable(
                        "%s: over %d bytes" % (layout.shown(path), FILE_LIMIT)
                    )
            self.size += size
            if self.size > BYTES_LIMIT:
                raise Unreadable("over %d bytes in all" % BYTES_LIMIT)
        finally:
            os.close(descriptor)
        with open(os.path.join(self.target, path), "wb") as file:
            file.write(b"".join(chunks))

    def tree(self, parent: int, name: str, path: str, depth: int) -> None:
        if depth > DEPTH_LIMIT:
            raise Unreadable(
                "%s: over %d levels deep" % (layout.shown(path), DEPTH_LIMIT)
            )
        descriptor = self.directory(parent, name, path)
        try:
            os.mkdir(os.path.join(self.target, path))
            names = os.listdir(descriptor)
            self.count(len(names))
            for child in sorted(names):
                self.child(
                    descriptor, child, os.path.join(path, child), depth
                )
        finally:
            os.close(descriptor)


def _not_regular(path: str, mode: int) -> Unreadable:
    if stat.S_ISLNK(mode):
        return Unreadable(
            "%s: a symlink, or not what a record has" % layout.shown(path)
        )
    return Unreadable("%s: not a regular file" % layout.shown(path))


def _refusal(path: str, error: OSError) -> Unreadable:
    if error.errno in (errno.ELOOP, errno.ENOTDIR):
        return Unreadable(
            "%s: a symlink, or not what a record has" % layout.shown(path)
        )
    return Unreadable(
        "%s: %s" % (layout.shown(path), error.strerror or error)
    )


def take(record: str, target: str) -> None:
    """Copy the record's index, entries/ and log/ into `target`.

    `record` is the record's objectives/ directory, itself no symlink;
    `target` an empty directory.
    """
    # A trailing slash would have a symlink followed.
    record = record.rstrip("/") or "/"
    try:
        descriptor = os.open(record, _DIRECTORY_FLAGS)
    except OSError as error:
        raise _refusal(record, error) from None
    try:
        names = os.listdir(descriptor)
        if "OBJECTIVES.md" not in names or "entries" not in names:
            raise Unreadable(
                "%s: not a record's objectives/ directory"
                % layout.shown(record)
            )
        copy = _Copy(target)
        mode = copy.mode(descriptor, "OBJECTIVES.md", "OBJECTIVES.md")
        if not stat.S_ISREG(mode):
            raise _not_regular("OBJECTIVES.md", mode)
        copy.file(descriptor, "OBJECTIVES.md", "OBJECTIVES.md")
        copy.tree(descriptor, "entries", "entries", 0)
        if "log" in names:
            copy.tree(descriptor, "log", "log", 0)
    finally:
        os.close(descriptor)
