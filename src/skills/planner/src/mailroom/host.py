# responsibility: The host's home, its lock and links to projects: `init`.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import contextlib
import fcntl
import os
import sys
import uuid

from typing import Iterator, Union

# Internal modules.
from . import common, files

MAIL_SUFFIX = "/" + files.PROJECT_MAILDIR


def mailroom_home() -> str:
    override = os.environ.get("MAILROOM_HOME")
    if override:
        return os.path.abspath(override)

    data = os.environ.get("XDG_DATA_HOME")
    if data and not os.path.isabs(data):
        common.write_text(
            "warning: ignoring relative XDG_DATA_HOME, using ~/.local/share\n",
            sys.stderr,
        )
        data = None
    if not data:
        data = os.path.expanduser("~/.local/share")
    return os.path.abspath(os.path.join(data, "boni", "mailroom"))


@contextlib.contextmanager
def host_lock(home: str) -> Iterator[None]:
    os.makedirs(os.path.join(home, "maildirs"), 0o700, exist_ok=True)
    os.makedirs(os.path.join(home, "log"), 0o700, exist_ok=True)
    descriptor = os.open(
        os.path.join(home, "lock"),
        os.O_RDWR | os.O_CREAT | os.O_CLOEXEC,
        0o600,
    )
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise common.MailError(
                "another mailroom is at work on the host: try again"
            )
        yield
    finally:
        os.close(descriptor)


def check_user_link(link: str) -> None:
    """Refuse a user's link other than the relative one init makes,
    which dangles in a container that mounts only the links."""
    try:
        target = os.readlink(link)
    except OSError:
        target = ""
    if target != common.USER_LINK:
        raise common.MailError(
            "{} must be a symlink to {}: run mailroom init --user".format(
                common.clean(link), common.USER_LINK
            )
        )


def project_of(link: str) -> str:
    """Return the project directory that a mailbox symlink names."""
    try:
        target = os.readlink(link)
    except OSError:
        raise common.MailError(
            "{} is not a symlink".format(common.clean(link))
        )
    if not os.path.isabs(target) or not target.endswith(MAIL_SUFFIX):
        raise common.MailError(
            "{} must point to <project>{}".format(
                common.clean(link), MAIL_SUFFIX
            )
        )
    # Resolve only the trusted project path.
    # Mailbox opens each component below it without following links.
    return os.path.realpath(target[: -len(MAIL_SUFFIX)] or "/")


def initialise(name: Union[None, str]) -> str:
    project = os.path.realpath(os.getcwd())
    if not name:
        name = os.path.basename(project)
    if not common.NAME_PATTERN.match(name) or name in (
        common.COURIER,
        common.USER,
    ):
        raise common.MailError(
            "{!r} cannot be a mailbox name: give one to init, of lower"
            " case letters, digits and hyphens, other than {} and {}".format(
                common.clean(name), common.COURIER, common.USER
            )
        )
    home = mailroom_home()
    with host_lock(home):
        links = os.path.join(home, "maildirs")
        registered = False
        for other in sorted(os.listdir(links)):
            if other.startswith("."):
                continue
            link = os.path.join(links, other)
            # Other broken entries are reported when delivering.
            try:
                linked = project_of(link)
            except common.MailError:
                if other == name:
                    raise
                continue
            if other == name and linked != project:
                raise common.MailError(
                    "{} is the mailbox of {}: give init another name,"
                    " or remove {}".format(
                        name, common.clean(linked), common.clean(link)
                    )
                )
            if other != name and linked == project:
                raise common.MailError(
                    "this project's mailbox is already named {}: remove"
                    " {} to rename it".format(
                        common.clean(other), common.clean(link)
                    )
                )
            registered = registered or other == name
        try:
            with files.Mailbox(project, create=True) as mailbox:
                temporary = ".mailroom-{}".format(uuid.uuid4().hex)
                files.create_file(
                    mailbox.root, temporary, (name + "\n").encode("ascii")
                )
                os.rename(
                    temporary,
                    common.HINT,
                    src_dir_fd=mailbox.root,
                    dst_dir_fd=mailbox.root,
                )
                os.fsync(mailbox.root)
        except OSError as error:
            raise common.MailError(
                "cannot make {}: {}; symlinks are not followed there".format(
                    common.clean(project) + MAIL_SUFFIX, error.strerror
                )
            )
        if not registered:
            os.symlink(project + MAIL_SUFFIX, os.path.join(links, name))
    return (
        "The mailbox of {} is {}.\n"
        "In a git repository, exclude {} in .git/info/exclude.\n"
    ).format(name, common.clean(project) + MAIL_SUFFIX, files.PROJECT_EXCLUDE)


def initialise_user() -> str:
    """Make the user's Maildir in the mailroom home, out of agents' reach,
    and its relative link."""
    home = mailroom_home()
    with host_lock(home):
        mailbox = os.path.join(home, common.USER)
        try:
            files.Mailbox(home, create=True, parts=(common.USER,)).close()
        except OSError as error:
            raise common.MailError(
                "cannot make {}: {}; symlinks are not followed there".format(
                    common.clean(mailbox), error.strerror
                )
            )
        link = os.path.join(home, "maildirs", common.USER)
        if not os.path.lexists(link):
            os.symlink(common.USER_LINK, link)
        elif not os.path.islink(link) or os.readlink(link) != common.USER_LINK:
            raise common.MailError(
                "{} must be a symlink to {}: remove it and run init"
                " --user again".format(common.clean(link), common.USER_LINK)
            )
    return (
        "The user's mailbox is {}.\n"
        "Point a mail client at it; its sent folder must not be {}.\n"
    ).format(common.clean(mailbox), common.SENT)
