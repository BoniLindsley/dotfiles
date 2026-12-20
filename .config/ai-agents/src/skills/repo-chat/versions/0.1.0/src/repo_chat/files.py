# responsibility: Reach what lies below a project through directory descriptors
# without following symlinks, since agents can write all of it.
# |- Paths are given as tuples of names below the project,
#    which messages show relative to it.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import contextlib
import errno
import os
import stat
import uuid

from typing import Iterator, List, Tuple, Union

# Internal modules.
from . import common

_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
# Not blocking on a FIFO, nor taking a terminal, planted as the file.
_FILE_FLAGS = os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY | os.O_CLOEXEC
# Opening a symlink with O_NOFOLLOW fails with ELOOP, a socket with ENXIO,
# and a directory for writing with EISDIR.
_NOT_A_FILE = (errno.ELOOP, errno.ENXIO, errno.EISDIR)


def shown(parts: Tuple[str, ...]) -> str:
    """Return the path below the project, made safe for a terminal."""
    return common.clean(os.path.join(*parts))


def _not_a(kind: str, parts: Tuple[str, ...]) -> common.ChatError:
    return common.ChatError(
        "{} is not a {}, and symlinks are not followed there:"
        " move it away and try again".format(shown(parts), kind)
    )


def file_type(parent: int, name: str) -> Union[None, int]:
    """Return the file type of name in parent, as stat.S_IFMT gives it,
    without following a symlink; None if nothing is there."""
    try:
        status = os.stat(name, dir_fd=parent, follow_symlinks=False)
    except FileNotFoundError:
        return None
    return stat.S_IFMT(status.st_mode)


def _open_directory(parent: int, parts: Tuple[str, ...]) -> Union[None, int]:
    """Open the directory parts[-1] in parent; None if nothing is there."""
    try:
        return os.open(parts[-1], _DIRECTORY_FLAGS, dir_fd=parent)
    except FileNotFoundError:
        return None
    except OSError as error:
        # ENOTDIR for a symlink, as O_DIRECTORY is checked first, or a file.
        if error.errno in (errno.ENOTDIR, errno.ELOOP):
            raise _not_a("directory", parts) from None
        raise


def make_directory(parent: int, parts: Tuple[str, ...]) -> bool:
    """Make the directory parts[-1] in parent, private to the user,
    unless one is there; return whether it was made."""
    try:
        os.mkdir(parts[-1], 0o700, dir_fd=parent)
        return True
    except FileExistsError:
        pass
    if file_type(parent, parts[-1]) != stat.S_IFDIR:
        raise _not_a("directory", parts)
    return False


@contextlib.contextmanager
def directory(
    project: str, parts: Tuple[str, ...], create: bool = False
) -> Iterator[Union[None, int]]:
    """Yield a descriptor of the directory at parts below the project,
    making what is missing if create is set, else None if it is missing."""
    opened = []  # type: List[int]
    try:
        # The project itself is trusted, and may be reached through symlinks.
        opened.append(
            os.open(project, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        )
        for end in range(1, len(parts) + 1):
            if create:
                make_directory(opened[-1], parts[:end])
            descriptor = _open_directory(opened[-1], parts[:end])
            if descriptor is None:
                if create:
                    raise common.ChatError(
                        "{} went away while being made: try again".format(
                            shown(parts[:end])
                        )
                    )
                break
            opened.append(descriptor)
        yield opened[-1] if len(opened) > len(parts) else None
    finally:
        while opened:
            os.close(opened.pop())


def read_file(
    parent: int, parts: Tuple[str, ...], limit: int
) -> Union[None, bytes]:
    """Read the regular file parts[-1] in parent; None if nothing is there."""
    try:
        descriptor = os.open(
            parts[-1], os.O_RDONLY | _FILE_FLAGS, dir_fd=parent
        )
    except FileNotFoundError:
        return None
    except OSError as error:
        if error.errno in _NOT_A_FILE:
            raise _not_a("regular file", parts) from None
        raise
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise _not_a("regular file", parts)
        chunks = []  # type: List[bytes]
        size = 0
        while size <= limit:
            chunk = os.read(descriptor, 65536)
            if not chunk:
                return b"".join(chunks)
            chunks.append(chunk)
            size += len(chunk)
        raise common.ChatError(
            "{} is over {} bytes".format(shown(parts), limit)
        )
    finally:
        os.close(descriptor)


def write_new_file(parent: int, name: str, data: bytes) -> None:
    """Write data to a new regular file name in parent,
    private to the user, and sync it to disk."""
    descriptor = os.open(
        name,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | _FILE_FLAGS,
        0o600,
        dir_fd=parent,
    )
    try:
        while data:
            data = data[os.write(descriptor, data) :]
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def append_file(parent: int, parts: Tuple[str, ...], data: bytes) -> None:
    """Append to the regular file parts[-1] in parent,
    made private to the user if missing."""
    try:
        descriptor = os.open(
            parts[-1],
            os.O_WRONLY | os.O_APPEND | os.O_CREAT | _FILE_FLAGS,
            0o600,
            dir_fd=parent,
        )
    except OSError as error:
        if error.errno in _NOT_A_FILE:
            raise _not_a("regular file", parts) from None
        raise
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise _not_a("regular file", parts)
        while data:
            data = data[os.write(descriptor, data) :]
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def replace_link(parent: int, name: str, target: str) -> None:
    """Replace what is at name in parent with a symlink to target, at once."""
    temporary = ".{}.{}".format(name, uuid.uuid4().hex)
    os.symlink(target, temporary, dir_fd=parent)
    try:
        os.rename(temporary, name, src_dir_fd=parent, dst_dir_fd=parent)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary, dir_fd=parent)
        raise
