# responsibility: Open everything below a project relative to a directory
# descriptor without following symlinks,
# since agents can write all of it.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import errno
import os
import re
import stat
import typing  # pylint: disable=unused-import

from typing import Any, Dict, List, Tuple, Union

# Internal modules.
from . import common

_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
PROJECT_MAILROOM = (".boni", "mailroom")
PROJECT_EXCLUDE = "/" + os.path.join(*PROJECT_MAILROOM) + "/"
PROJECT_PARTS = PROJECT_MAILROOM + ("maildir",)
PROJECT_MAILDIR = os.path.join(*PROJECT_PARTS)


def read_file(directory: int, name: str, limit: int) -> bytes:
    """Read a regular file, refusing anything else without blocking."""
    try:
        descriptor = os.open(
            name,
            os.O_RDONLY
            | os.O_NOFOLLOW
            | os.O_NONBLOCK
            | os.O_NOCTTY
            | os.O_CLOEXEC,
            dir_fd=directory,
        )
    except OSError as error:
        # ELOOP for a symlink, ENXIO for a socket.
        if error.errno in (errno.ELOOP, errno.ENXIO):
            raise common.Refusal("it is not a regular file")
        raise
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise common.Refusal("it is not a regular file")
        chunks = []  # type: List[bytes]
        size = 0
        while size <= limit:
            chunk = os.read(descriptor, 65536)
            if not chunk:
                return b"".join(chunks)
            chunks.append(chunk)
            size += len(chunk)
        raise common.Refusal("it is over {} bytes".format(limit))
    finally:
        os.close(descriptor)


def write_all(descriptor: int, data: bytes) -> None:
    while data:
        data = data[os.write(descriptor, data) :]


def create_file(directory: int, name: str, data: bytes) -> None:
    descriptor = os.open(
        name,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
        0o600,
        dir_fd=directory,
    )
    try:
        write_all(descriptor, data)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def unlink_if_present(directory: int, name: str) -> None:
    try:
        os.unlink(name, dir_fd=directory)
    except FileNotFoundError:
        pass


def exists(directory: int, name: str) -> bool:
    try:
        os.stat(name, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


def has_mailroom(project: str) -> bool:
    """Stop at Mailroom's directory even if its Maildir is damaged.

    Other skills can create .boni in a subdirectory of the project.
    """
    try:
        root = os.open(os.path.join(project, PROJECT_MAILROOM[0]), _DIR_FLAGS)
    except FileNotFoundError:
        return False
    try:
        return exists(root, PROJECT_MAILROOM[1])
    finally:
        os.close(root)


def make_directory(parent: int, name: str) -> int:
    try:
        os.mkdir(name, 0o700, dir_fd=parent)
        os.fsync(parent)
    except FileExistsError:
        pass
    return os.open(name, _DIR_FLAGS, dir_fd=parent)


def archive_name() -> str:
    name = os.environ.get("MAILROOM_ARCHIVE", ".Archive")
    if not re.match(r"\.[A-Za-z0-9][A-Za-z0-9._-]*\Z", name) or name in (
        common.OUTBOX,
        common.SENT,
        common.REFUSED,
    ):
        raise common.MailError(
            "MAILROOM_ARCHIVE must name a folder of its own, such as .Archive"
        )
    return name


class Mailbox:
    """The open directories of a project's Maildir,
    or of one at `parts` below another trusted directory."""

    def __init__(
        self,
        project: str,
        create: bool = False,
        parts: Tuple[str, ...] = PROJECT_PARTS,
    ) -> None:
        self._descriptors = {}  # type: Dict[Tuple[str, str], int]
        self._open = []  # type: List[int]
        self.archive = archive_name()
        try:
            # The project directory itself is trusted, and may be a symlink.
            current = os.open(
                project, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC
            )
            self._open.append(current)
            for part in parts:
                current = self._step(current, part, create)
            self.root = current
            for folder in (
                "", common.OUTBOX, common.SENT, common.REFUSED, self.archive
            ):
                parent = self.root
                if folder:
                    parent = self._step(parent, folder, create)
                for part in ("tmp", "new", "cur"):
                    self._descriptors[folder, part] = self._step(
                        parent, part, create
                    )
        except BaseException:
            self.close()
            raise

    def _step(self, parent: int, name: str, create: bool) -> int:
        if create:
            descriptor = make_directory(parent, name)
        else:
            descriptor = os.open(name, _DIR_FLAGS, dir_fd=parent)
        self._open.append(descriptor)
        return descriptor

    def close(self) -> None:
        while self._open:
            os.close(self._open.pop())

    def __enter__(self) -> "typing.Self":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def directory(self, folder: str, part: str) -> int:
        return self._descriptors[folder, part]

    def names(self, folder: str, part: str) -> List[str]:
        names = os.listdir(self.directory(folder, part))
        return sorted(name for name in names if not name.startswith("."))

    def find_base(
        self, base: str, places: List[Tuple[str, str]]
    ) -> Union[None, Tuple[str, str, str]]:
        for folder, part in places:
            for name in self.names(folder, part):
                if common.base_of(name) == base:
                    return folder, part, name
        return None

    def received(self, base: str) -> bool:
        places = [(f, p) for f in ("", self.archive) for p in ("new", "cur")]
        # A reader may move a file from a place not yet searched
        # to one already searched, so look twice.
        return any(self.find_base(base, places) for _ in range(2))

    def put(self, folder: str, base: str, data: bytes, temporary: str) -> None:
        """Place a file in `new` at once, failing if the name is taken."""
        tmp = self.directory(folder, "tmp")
        new = self.directory(folder, "new")
        # Left from a crash. Callers use a name nobody else is using.
        unlink_if_present(tmp, temporary)
        create_file(tmp, temporary, data)
        # Link, as rename would overwrite. Without following symlinks:
        # an agent replacing the temporary file with a symlink
        # would otherwise get a hard link to any file of the host's.
        os.link(
            temporary,
            base,
            src_dir_fd=tmp,
            dst_dir_fd=new,
            follow_symlinks=False,
        )
        os.fsync(new)
        unlink_if_present(tmp, temporary)

    def move(
        self,
        source: Tuple[str, str],
        name: str,
        target: Tuple[str, str],
        new_name: str,
    ) -> None:
        os.rename(
            name,
            new_name,
            src_dir_fd=self.directory(*source),
            dst_dir_fd=self.directory(*target),
        )
        os.fsync(self.directory(*target))
        os.fsync(self.directory(*source))

    def hint(self) -> str:
        try:
            name = (
                read_file(self.root, common.HINT, 100).decode("utf-8").strip()
            )
        except (OSError, common.Refusal, ValueError):
            name = ""
        if not common.NAME_PATTERN.match(name):
            raise common.MailError(
                "the mailbox has no name: the user runs mailroom init"
                " on the host, in the project directory"
            )
        return name
