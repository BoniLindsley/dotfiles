# responsibility: Copy the files a record's status reads into a directory,
# following no symlinks and reading no file past a limit.
# |- A host reading a project's record reads only the record's own files:
#    any symlink, or file that is not a regular one, refuses the record,
#    as does a file, a count of files or a depth past its limit.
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
FILES_LIMIT = 10000
# Directories below entries/ or log/.
DEPTH_LIMIT = 8

_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
# O_NONBLOCK, so that opening a FIFO swapped in does not wait.
_FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


class Unreadable(layout.RecordError):
    """The record's files cannot be read safely, or are not a record's."""

    exit_status = 5


class _Copy:
    def __init__(self, target: str) -> None:
        self.target = target
        self.files = 0

    def directory(self, parent: int, name: str, path: str) -> int:
        try:
            return os.open(name, _DIRECTORY_FLAGS, dir_fd=parent)
        except OSError as error:
            raise _refusal(path, error) from None

    def file(self, parent: int, name: str, path: str) -> None:
        self.files += 1
        if self.files > FILES_LIMIT:
            raise Unreadable("over %d files to read" % FILES_LIMIT)
        try:
            descriptor = os.open(name, _FILE_FLAGS, dir_fd=parent)
        except OSError as error:
            raise _refusal(path, error) from None
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise Unreadable("%s: not a regular file" % path)
            chunks = []  # type: List[bytes]
            size = 0
            while True:
                chunk = os.read(descriptor, FILE_LIMIT + 1 - size)
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
                if size > FILE_LIMIT:
                    raise Unreadable(
                        "%s: over %d bytes" % (path, FILE_LIMIT)
                    )
        finally:
            os.close(descriptor)
        with open(os.path.join(self.target, path), "wb") as file:
            file.write(b"".join(chunks))

    def tree(self, parent: int, name: str, path: str, depth: int) -> None:
        if depth > DEPTH_LIMIT:
            raise Unreadable("%s: over %d levels deep" % (path, DEPTH_LIMIT))
        descriptor = self.directory(parent, name, path)
        try:
            os.mkdir(os.path.join(self.target, path))
            for child in sorted(os.listdir(descriptor)):
                child_path = os.path.join(path, child)
                try:
                    mode = os.stat(
                        child, dir_fd=descriptor, follow_symlinks=False
                    ).st_mode
                except OSError as error:
                    raise _refusal(child_path, error) from None
                if stat.S_ISDIR(mode):
                    self.tree(descriptor, child, child_path, depth + 1)
                else:
                    self.file(descriptor, child, child_path)
        finally:
            os.close(descriptor)


def _refusal(path: str, error: OSError) -> Unreadable:
    if error.errno in (errno.ELOOP, errno.ENOTDIR):
        return Unreadable("%s: a symlink, or not what a record has" % path)
    return Unreadable("%s: %s" % (path, error.strerror or error))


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
                "%s: not a record's objectives/ directory" % record
            )
        copy = _Copy(target)
        copy.file(descriptor, "OBJECTIVES.md", "OBJECTIVES.md")
        copy.tree(descriptor, "entries", "entries", 0)
        if "log" in names:
            copy.tree(descriptor, "log", "log", 0)
    finally:
        os.close(descriptor)
