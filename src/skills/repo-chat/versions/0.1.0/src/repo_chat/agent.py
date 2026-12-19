# responsibility: The agent's side of a project's chat:
# sessions on branches of a repository of its own.
# |- The repository, .meta/repo-chat/agent, is bare:
#    sessions share no working tree or index, and contend for nothing.
# |- It keeps the user's branches, as last fetched from the user's clone,
#    under refs/remotes/user/.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import contextlib
import fcntl
import os
import time

from typing import Iterator, List, Union

# Internal modules.
from . import clone, common, files, git

# A session's branch, in both repositories, is this prefix and its name.
BRANCH_PREFIX = "chat/"
USER_REFS = "refs/remotes/user/"

_REPOSITORY = common.CHAT + (common.AGENT,)


class _Repository:
    """The agent's repository, held by one command at a time."""

    def __init__(self, path: str) -> None:
        self.path = path

    def _arguments(self, arguments: List[str]) -> List[str]:
        # Never searched for: from .meta/repo-chat/agent,
        # a search would find the project's own repository.
        return ["--git-dir=" + self.path] + arguments

    def git(self, arguments: List[str]) -> str:
        return git.run(self._arguments(arguments))

    def commit(self, ref: str) -> Union[None, str]:
        """Return the commit that ref names, or None if there is none."""
        found = git.run_or_none(
            self._arguments(["rev-parse", "--verify", "-q", ref + "^{commit}"])
        )
        return None if found is None else found.strip()

    def fetch(self, user: str) -> None:
        """Bring the user's branches up to date from the user's clone."""
        self.git(
            [
                "fetch",
                "-q",
                "--no-tags",
                "--prune",
                user,
                "+refs/heads/*:{}*".format(USER_REFS),
            ]
        )


@contextlib.contextmanager
def _repository(project: str, create: bool) -> Iterator[_Repository]:
    """Yield the agent's repository, held until done,
    making it if create is set, else refusing if it is missing."""
    path = os.path.join(project, *_REPOSITORY)
    with files.directory(project, _REPOSITORY, create=create) as directory:
        if directory is not None:
            # Commands in other sessions wait for this one.
            fcntl.flock(directory, fcntl.LOCK_EX)
        if directory is None or not os.listdir(directory):
            if not create:
                raise common.ChatError(
                    "the agent has started no session in this project:"
                    " start one with `repo-chat new SLUG`"
                )
            git.run(["init", "-q", "--bare", path])
        try:
            bare = git.run(
                ["--git-dir=" + path, "rev-parse", "--is-bare-repository"]
            )
        except common.ChatError:
            bare = ""
        if bare.strip() != "true":
            raise common.ChatError(
                "{} is not the agent's repository, which is bare:"
                " move it away, and `repo-chat new` makes one".format(
                    files.shown(_REPOSITORY)
                )
            )
        yield _Repository(path)


def _bundle_waiting(project: str, session: str) -> bool:
    with files.directory(project, common.CHAT + (common.BUNDLES,)) as bundles:
        return (
            bundles is not None
            and files.file_type(bundles, session + common.BUNDLE_SUFFIX)
            is not None
        )


def new(project: str, slug: str) -> str:
    """Start a session on a branch from the user's main,
    and return its name: the date in UTC, and the slug."""
    # Through time.time, which tests set.
    date = time.strftime("%Y-%m-%d", time.gmtime(time.time()))
    session = "{}-{}".format(date, slug)
    if not common.SESSION_PATTERN.match(session):
        raise common.ChatError(
            "{!r} cannot name a session: give new a SLUG of up to 63"
            " lower case letters, digits and hyphens,"
            " starting with a letter or digit".format(common.clean(slug))
        )
    project = os.path.realpath(project)
    user = clone.linked(project)
    branch = BRANCH_PREFIX + session
    with _repository(project, create=True) as repository:
        repository.fetch(user)
        if (
            repository.commit("refs/heads/" + branch) is not None
            or repository.commit(USER_REFS + branch) is not None
            or _bundle_waiting(project, session)
        ):
            raise common.ChatError(
                "the session {} is in use:"
                " start one with another SLUG".format(session)
            )
        start = repository.commit(USER_REFS + clone.BRANCH)
        if start is None:
            raise common.ChatError(
                "the user's clone {} has no branch {} to start sessions from:"
                " ask the user to make one".format(
                    common.clean(user), clone.BRANCH
                )
            )
        # An empty old value: only if the branch is not there.
        repository.git(["update-ref", "refs/heads/" + branch, start, ""])
    return session
