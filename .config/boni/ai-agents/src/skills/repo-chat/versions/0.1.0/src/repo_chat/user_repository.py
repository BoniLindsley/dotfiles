# responsibility: The user's repositories of chats on the host:
# where they are, which link names one, what keys they hold.
# |- Agents cannot write there: a container mounts a repository read-only,
#    which agent commands there check.
# |- Each is bare: the user replies in a clone of it and pushes,
#    so that the clone's drafts never show to agents.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import contextlib
import fcntl
import os
import shutil
import stat
import tempfile

from typing import Dict, Iterator, List

# Internal modules.
from . import VERSION, common, files, git

KEY_PREFIX = "ai-agents.repo-chat."
BRANCH = "main"
LOCK = ".lock"
# A repository's directory is its name and this: .git, as bare ones
# usually end, after .repo-chat, so that a plain clone of it
# beside the project, NAME.repo-chat, does not clash with the project.
SUFFIX = ".repo-chat.git"
# What an agent is to do about a missing or wrong link or repository.
ASK_FOR_INIT = (
    "ask the user to run `repo-chat init` in the project, on the host"
)


def repositories_directory() -> str:
    """Return the user's repository directory under the XDG data home."""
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
    # In a directory of their own, leaving repo-chat/ room for other data.
    data = os.environ.get("XDG_DATA_HOME", "")
    if not os.path.isabs(data):
        data = home + "/.local/share"
    data = data.rstrip("/")
    if os.path.normpath(data or "/") != (data or "/") or (
        common.clean(data) != data
    ):
        raise common.ChatError("use a simple absolute XDG_DATA_HOME")
    return data + "/boni/repo-chat/repositories"


def path(repositories: str, name: str) -> str:
    """Return the path of the repository of that name."""
    return os.path.join(repositories, name + SUFFIX)


def name_in(target: str, repositories: str) -> str:
    """Return the name in a link's target of the one form,
    repositories/NAME.repo-chat.git, or "" for any other."""
    parent, _, base = target.rpartition("/")
    name = base[: -len(SUFFIX)]
    if (
        parent == repositories
        and base.endswith(SUFFIX)
        and common.NAME_PATTERN.match(name)
    ):
        return name
    return ""


def read_keys(repository: str) -> Dict[str, str]:
    """Return the repository's keys that are there, without the prefix."""
    keys = {}
    for key in ("version", "project"):
        value = git.config_value(
            os.path.join(repository, "config"), KEY_PREFIX + key
        )
        if value is not None:
            keys[key] = value
    return keys


def projects(repositories: str) -> List[str]:
    """Return the projects that the user's repositories name,
    each in the project key of a repository of the one form."""
    try:
        entries = sorted(os.listdir(repositories))
    except FileNotFoundError:
        return []
    found = []  # type: List[str]
    for entry in entries:
        repository = os.path.join(repositories, entry)
        if not name_in(repository, repositories):
            continue
        project = git.config_value(
            os.path.join(repository, "config"), KEY_PREFIX + "project"
        )
        if project:
            found.append(project)
    return found


def _check_mount(repository: str) -> None:
    """In a container, refuse a repository that is missing,
    or that agents there could write, as it is not mounted read-only."""
    shown = common.clean(repository)
    try:
        flags = os.statvfs(repository).f_flag
    except FileNotFoundError:
        raise common.ChatError(
            "{} is not in this container: ask the user to run"
            " `repo-chat init` in the project, on the host,"
            " which adds its mount where missing,"
            " then to start the container again".format(shown)
        ) from None
    if not flags & os.ST_RDONLY:
        raise common.ChatError(
            "{} is writable in this container,"
            " so agents could have written what is read there"
            " as the user's: ask the user to mount it read-only,"
            " as the mount line that `repo-chat init` adds does,"
            " then to start the container again".format(shown)
        )


def linked(project: str, fix: str = ASK_FOR_INIT) -> str:
    """Return the user's repository that the project's user link names,
    refusing a link of another form,
    in a container a repository not mounted there read-only,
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
            "{} is not a link to the user's repository,"
            " of the form {}/NAME{}: {}".format(
                files.shown(common.CHAT + (common.USER,)),
                common.clean(repositories),
                SUFFIX,
                fix,
            )
        )
    repository = path(repositories, name)
    if common.in_container():
        _check_mount(repository)
    keys = read_keys(repository)
    if keys.get("project") != project:
        raise common.ChatError(
            "{} is not the repository of {}: {}".format(
                common.clean(repository), common.clean(project), fix
            )
        )
    if keys.get("version") != VERSION:
        raise common.ChatError(
            "{} is of repo-chat {}, and this is {}:"
            " run the skill's bin/repo-chat,"
            " which runs the repository's version".format(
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
    """Make the user's repository of the project's chat, bare,
    whose branch holds one empty commit:
    the root that commits on both sides are to share."""
    parent, base = os.path.split(repository)
    # Made beside the repository and renamed into place,
    # so that a failure leaves no repository without its keys.
    temporary = tempfile.mkdtemp(prefix=".{}.".format(base), dir=parent)
    try:
        git.run(["init", "-q", "--bare", temporary])
        made = git.Repository(temporary)
        # Whatever init.defaultBranch the user has.
        made.run(["symbolic-ref", "HEAD", "refs/heads/" + BRANCH])
        config = os.path.join(temporary, "config")
        for key, value in (
            (KEY_PREFIX + "version", VERSION),
            (KEY_PREFIX + "project", project),
            # Pushes only add to what is there,
            # so that replies build on what deliver brought in;
            # the user may change these after.
            ("receive.denyNonFastForwards", "true"),
            ("receive.denyDeletes", "true"),
        ):
            git.run(["config", "--file", config, key, value])
        # Without a working tree, and without the user's hooks,
        # which are for their own commits: commit-tree runs none.
        tree = made.run(["mktree"], data=b"").strip()
        message = "Start the chat of {}".format(base[: -len(SUFFIX)])
        commit = made.run(["commit-tree", "-m", message, tree]).strip()
        made.run(["update-ref", "refs/heads/" + BRANCH, commit, ""])
        os.rename(temporary, repository)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
