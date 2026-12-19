# responsibility: The user's repositories of chats on the host:
# where they are, which link names one, what keys they hold.
# |- Agents cannot write there: a container mounts a repository read-only.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import contextlib
import fcntl
import os
import shutil
import stat
import tempfile

from typing import Dict, Iterator

# Internal modules.
from . import VERSION, common, files, git

KEY_PREFIX = "ai-agents.repo-chat."
BRANCH = "main"
LOCK = ".lock"
# What an agent is to do about a missing or wrong link or repository.
ASK_FOR_INIT = (
    "ask the user to run `repo-chat init` in the project, on the host"
)


def repositories_directory() -> str:
    """Return the directory of the user's repositories, from HOME."""
    home = os.environ.get("HOME", "")
    if (
        not os.path.isabs(home)
        or os.path.normpath(home) != home
        or common.clean(home) != home
    ):
        raise common.ChatError(
            "HOME must be an absolute path in its simplest form,"
            " such as /home/user: it is {!r}".format(common.clean(home))
        )
    # Joined as bin/repo-chat joins it, which compares link targets as text.
    return home + "/.local/share/ai-agents/repo-chat"


def name_in(target: str, repositories: str) -> str:
    """Return the name in a link's target of the one form,
    repositories/NAME, or "" for any other."""
    parent, _, name = target.rpartition("/")
    if parent == repositories and common.NAME_PATTERN.match(name):
        return name
    return ""


def read_keys(repository: str) -> Dict[str, str]:
    """Return the repository's keys that are there, without the prefix."""
    keys = {}
    for key in ("version", "project"):
        value = git.config_value(
            os.path.join(repository, ".git", "config"), KEY_PREFIX + key
        )
        if value is not None:
            keys[key] = value
    return keys


def linked(project: str, fix: str = ASK_FOR_INIT) -> str:
    """Return the user's repository that the project's user link names,
    refusing a link of another form,
    and a repository of another project or of another version than this one;
    fix says what to do about a link or repository so refused.
    The link is read, never followed, as agents can write it."""
    repositories = repositories_directory()
    target = ""
    with files.directory(project, common.CHAT) as chat:
        if (
            chat is not None
            and files.file_type(chat, common.USER) == stat.S_IFLNK
        ):
            target = os.readlink(common.USER, dir_fd=chat)
    name = name_in(target, repositories)
    if not name:
        raise common.ChatError(
            "{} is not a link to the user's clone, of the form {}/NAME:"
            " {}".format(
                files.shown(common.CHAT + (common.USER,)),
                common.clean(repositories),
                fix,
            )
        )
    repository = os.path.join(repositories, name)
    keys = read_keys(repository)
    if keys.get("project") != project:
        raise common.ChatError(
            "{} is not the clone of {}: {}".format(
                common.clean(repository), common.clean(project), fix
            )
        )
    if keys.get("version") != VERSION:
        raise common.ChatError(
            "{} is of repo-chat {}, and this is {}:"
            " run the skill's bin/repo-chat,"
            " which runs the clone's version".format(
                common.clean(repository),
                common.clean(keys.get("version", "unknown")),
                VERSION,
            )
        )
    return repository


@contextlib.contextmanager
def lock(repositories: str) -> Iterator[None]:
    """Hold the host's lock on the user's repositories,
    or fail if another holds it."""
    descriptor = os.open(
        os.path.join(repositories, LOCK),
        os.O_RDWR | os.O_CREAT | os.O_CLOEXEC,
        0o600,
    )
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise common.ChatError(
                "another repo-chat is at work on the host: try again"
            ) from None
        yield
    finally:
        os.close(descriptor)


def make(repository: str, project: str) -> None:
    """Make the user's repository of the project's chat,
    whose branch holds one empty commit:
    the root that commits on both sides are to share."""
    parent, name = os.path.split(repository)
    # Made beside the repository and renamed into place,
    # so that a failure leaves no repository without its keys.
    temporary = tempfile.mkdtemp(prefix=".{}.".format(name), dir=parent)
    try:
        git.run(["init", "-q", temporary])
        # Whatever init.defaultBranch the user has.
        git.run(
            ["-C", temporary, "symbolic-ref", "HEAD", "refs/heads/" + BRANCH]
        )
        config = os.path.join(temporary, ".git", "config")
        git.run(["config", "--file", config, KEY_PREFIX + "version", VERSION])
        git.run(["config", "--file", config, KEY_PREFIX + "project", project])
        # The user's hooks, such as on the form of messages,
        # are for their own commits.
        git.run(
            [
                "-C",
                temporary,
                "commit",
                "-q",
                "--allow-empty",
                "--no-verify",
                "-m",
                "Start the chat of {}".format(name),
            ]
        )
        os.rename(temporary, repository)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
