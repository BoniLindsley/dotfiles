# responsibility: The host's `init`,
# which sets up a project's chat or repairs it.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import shlex
import stat

from typing import Iterator, List, Tuple, Union

# Internal modules.
from . import VERSION, common, files, user_repository

# For the agent's repository and its bundles for the user.
# Only the directories are made on the host:
# git run there would obey configuration that agents can write.
_AGENT_DIRECTORIES = (common.AGENT, common.BUNDLES)
_CONFIG = (".meta", "dockered-claude", "config")
# Far more than options need.
_CONFIG_LIMIT = 64 * 1024


def initialise(project: str, name: str) -> Iterator[str]:
    """Set up the project's chat, or repair it,
    yielding a line for each change and each thing left to the user."""
    if common.in_container():
        raise common.ChatError(
            "init runs on the host only,"
            " where it can write the user's repository: run it there"
        )
    if name:
        _check_name(name)
    repositories = user_repository.repositories_directory()
    project = os.path.realpath(project)
    _check_top(project)
    os.makedirs(repositories, 0o700, exist_ok=True)
    with user_repository.lock(repositories):
        chat = _Chat(project, repositories, name)
        # First, so that a run in the wrong directory shows at once,
        # such as in a home directory that is itself a checkout.
        yield "Setting up repo-chat for {} in {}.".format(
            chat.name, common.clean(project)
        )
        changed = False
        for line in chat.repair():
            changed = True
            yield line
        if not changed:
            yield "Nothing to repair: the chat's repository is {}.".format(
                common.clean(chat.repository)
            )
        yield from chat.notes()


def _check_top(project: str) -> None:
    """Refuse a directory that is not the top of a git worktree,
    naming the top where it is inside one.
    Found by .git alone: git run in the project on the host
    would obey configuration that agents can write."""
    shown = common.clean(project)
    if os.path.lexists(os.path.join(project, ".git")):
        return
    directory = project
    while directory != os.path.dirname(directory):
        directory = os.path.dirname(directory)
        if os.path.lexists(os.path.join(directory, ".git")):
            raise common.ChatError(
                "{} is inside the git worktree {}, not at its top:"
                " run init in the project's root,"
                " the top of its checkout".format(
                    shown, common.clean(directory)
                )
            )
    raise common.ChatError(
        "{} is not in a git worktree: run init in the project's root,"
        " the top of its checkout".format(shown)
    )


def _check_name(name: str) -> None:
    if not common.NAME_PATTERN.match(name):
        raise common.ChatError(
            "{!r} cannot name a repository: give init a NAME"
            " of lower case letters, digits and hyphens,"
            " starting with a letter or digit".format(common.clean(name))
        )


def _left(parts: Tuple[str, ...], problem: str) -> common.ChatError:
    return common.ChatError(
        "{} {}: init leaves it; move it away and run init again".format(
            files.shown(parts), problem
        )
    )


class _Chat:
    """A project's chat as init finds it, then repairs it.
    All is checked before anything changes,
    so that a refusal changes nothing."""

    def __init__(self, project: str, repositories: str, name: str) -> None:
        self.project = project
        self.repositories = repositories
        self.chat_found, self.link = self._inspect_chat()
        if not name:
            name = self._name_in_use() or os.path.basename(project)
            _check_name(name)
        self.name = name
        self.repository = user_repository.path(repositories, name)
        self.repository_found = self._check_repository()
        self.config = self._read_config()

    def _inspect_chat(self) -> Tuple[bool, Union[None, str]]:
        """Return whether the chat's directory is there,
        and the target of the user link, if there is one."""
        with files.directory(self.project, common.CHAT) as chat:
            if chat is None:
                return False, None
            for name in _AGENT_DIRECTORIES:
                if files.file_type(chat, name) not in (None, stat.S_IFDIR):
                    raise _left(common.CHAT + (name,), "is not a directory")
            kind = files.file_type(chat, common.USER)
            if kind is None:
                return True, None
            if kind != stat.S_IFLNK:
                raise _left(common.CHAT + (common.USER,), "is not a symlink")
            # Read, never followed.
            return True, os.readlink(common.USER, dir_fd=chat)

    def _name_in_use(self) -> str:
        """Return the name in the user link, in the one form,
        where that repository's keys confirm it is the project's."""
        name = user_repository.name_in(self.link or "", self.repositories)
        if name:
            keys = user_repository.read_keys(
                user_repository.path(self.repositories, name)
            )
            if keys.get("project") == self.project:
                return name
        return ""

    def _check_repository(self) -> bool:
        """Return whether the repository is there,
        refusing one other than the project's at this version."""
        if not os.path.lexists(self.repository):
            return False
        keys = user_repository.read_keys(self.repository)
        shown = common.clean(self.repository)
        if "project" not in keys or "version" not in keys:
            raise common.ChatError(
                "{} is not a repository made by init: it lacks the keys"
                " {}project and .version; give init another NAME".format(
                    shown, user_repository.KEY_PREFIX
                )
            )
        if keys["project"] != self.project:
            raise common.ChatError(
                "{} is the repository of {}: give init another NAME".format(
                    shown, common.clean(keys["project"])
                )
            )
        if keys["version"] != VERSION:
            raise common.ChatError(
                "{} is of repo-chat {}, which init of {} does not"
                " convert".format(
                    shown, common.clean(keys["version"]), VERSION
                )
            )
        return True

    def _read_config(self) -> Union[None, bytes]:
        with files.directory(self.project, _CONFIG[:-1]) as directory:
            if directory is None:
                return None
            return files.read_file(directory, _CONFIG, _CONFIG_LIMIT)

    def _mounts(self) -> Tuple[bool, List[Tuple[int, str]]]:
        """Return whether the config mounts the repository,
        and the lines mounting other repositories, with their numbers."""
        mounted = False
        others = []  # type: List[Tuple[int, str]]
        text = os.fsdecode(self.config or b"")
        for number, line in enumerate(text.split("\n"), 1):
            key, equals, value = line.partition("=")
            if not equals or key.strip() != "mount":
                continue
            value = value.strip()
            if value == self.repository:
                mounted = True
            elif value.startswith(self.repositories + "/"):
                others.append((number, line.strip()))
        return mounted, others

    def repair(self) -> Iterator[str]:
        if not self.repository_found:
            user_repository.make(self.repository, self.project)
            yield "Made the user's repository {}, on branch {}.".format(
                common.clean(self.repository), user_repository.BRANCH
            )
        with files.directory(self.project, common.CHAT, create=True) as chat:
            for name in _AGENT_DIRECTORIES:
                if files.make_directory(chat, common.CHAT + (name,)):
                    yield "Made {}.".format(files.shown(common.CHAT + (name,)))
            yield from self._link(chat)
        if not self._mounts()[0]:
            yield self._mount()

    def _link(self, chat: int) -> Iterator[str]:
        shown = files.shown(common.CHAT + (common.USER,))
        if self.link is None:
            os.symlink(self.repository, common.USER, dir_fd=chat)
            yield "Linked {} to {}.".format(
                shown, common.clean(self.repository)
            )
        elif self.link != self.repository:
            files.replace_link(chat, common.USER, self.repository)
            yield "Replaced {}, a link to {!r}, with a link to {}.".format(
                shown, common.clean(self.link), common.clean(self.repository)
            )

    def _mount(self) -> str:
        line = "mount = {}".format(self.repository)
        data = os.fsencode(line) + b"\n"
        if self.config and not self.config.endswith(b"\n"):
            data = b"\n" + data
        with files.directory(
            self.project, _CONFIG[:-1], create=True
        ) as directory:
            files.append_file(directory, _CONFIG, data)
        return (
            "Added {!r} to {}: containers started from now on"
            " mount the repository, read-only.".format(
                common.clean(line), files.shown(_CONFIG)
            )
        )

    def notes(self) -> Iterator[str]:
        """Yield what is left to the user."""
        for number, line in self._mounts()[1]:
            yield (
                "Left line {} of {}, {!r},"
                " which mounts another chat's repository: remove it"
                " unless this project's agents need that repository."
            ).format(number, files.shown(_CONFIG), common.clean(line))
        if not self.chat_found:
            yield "Exclude /.meta/ in the repository's .git/info/exclude."
        if not self.repository_found:
            # The user's clone is theirs: no tool needs to know where.
            yield "Reply in a clone of the repository, wherever you like:"
            # On a line of its own, indented, to copy.
            yield "    git clone {}".format(
                shlex.quote(common.clean(self.repository))
            )
