# responsibility: The user's `sync`, in their clone or the project's root.
# |- In a clone of the user's repository, on a session's branch,
#    each run goes one way, after committing what is staged:
#    it takes in what is new, rebasing the user's commits on it,
#    or else pushes them.
# |- Given part of a session's name, or on main, it first switches
#    to that session, or to the agent's newest, with nothing uncommitted.
# |- With --wait, where a round took nothing in, it waits, locking nothing,
#    for the agent's next message in any session, then takes it in.
# |- In the project's root, it does what deliver does.
# |- Git runs in the clone as the user's own git would, hooks and all,
#    so sync refuses a clone in a chat's project, which agents can write.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import time

from typing import Dict, Iterable, Iterator, List

# Internal modules.
from . import common, deliver, files, git, user_repository

# The clone's name for the user's repository, as git clone gives it.
REMOTE = "origin"
# The subject of the commit of what the user staged.
SUBJECT = "user: reply"
_REMOTE_REFS = "refs/remotes/{}/".format(REMOTE)
_HEADS = "refs/heads/"
# What git keeps in a clone's .git while an operation is half done,
# and what the operation is called.
_UNFINISHED = (
    ("rebase-merge", "a rebase"),
    ("rebase-apply", "a rebase"),
    ("MERGE_HEAD", "a merge"),
    ("CHERRY_PICK_HEAD", "a cherry-pick"),
    ("REVERT_HEAD", "a revert"),
)
# The most paths named in a line.
_PATHS_SHOWN = 10
# What a push prints, given the branch and the commit.
_SENT = (
    "Sent {}, at commit {}: an agent waiting reads it;"
    " else ask the agent to read it."
)
# How long sync --wait sleeps between looks, in seconds.
WAIT_INTERVAL = 5
WAITING = "Waiting for the agent's next message, in any session; Ctrl-C stops."


def sync(
    directory: str, part: str = "", wait: bool = False
) -> Iterator[str]:
    """Run sync in directory, yielding what to tell the user:
    in the project's root, a delivery; elsewhere, a round in a clone,
    on the session that part of its name picks, if given;
    then, if wait is set and the round took nothing in,
    another once the agent has sent something, until one takes it in."""
    if common.in_container():
        raise common.ChatError(
            "sync runs on the host only,"
            " where it can write the user's repository: run it there"
        )
    with files.directory(directory, common.CHAT) as chat:
        in_project = chat is not None
    if in_project:
        if part or wait:
            raise common.ChatError(
                "in a project's root, sync delivers, {}:"
                " run `repo-chat sync{}` in your clone instead".format(
                    "taking no session's name" if part else "never waiting",
                    (" " + common.clean(part) if part else "")
                    + (" --wait" if wait else ""),
                )
            )
        yield from deliver.deliver_bundles(directory)
        return
    repositories = user_repository.repositories_directory()
    clone = _find_clone(os.path.realpath(directory), repositories)
    with user_repository.lock(repositories):
        yield from clone.sync(part)
    if not wait:
        return
    while not clone.took_in:
        yield WAITING
        # Locking nothing, so that deliver and the agent go on;
        # sleeping first, so that news a round leaves never makes it spin.
        time.sleep(WAIT_INTERVAL)
        while not clone.news():
            time.sleep(WAIT_INTERVAL)
        with user_repository.lock(repositories):
            yield from clone.sync("")


def _within(path: str, directory: str) -> bool:
    """Return whether path is directory or below it, both absolute."""
    return path == directory or path.startswith(directory.rstrip("/") + "/")


def _matching(part: str, sessions: Iterable[str]) -> str:
    """Return the session that part of its name picks:
    the one named so, else the one alone whose name holds it;
    refusing none or several."""
    shown = common.clean(part)
    if part.startswith(common.BRANCH_PREFIX):
        part = part[len(common.BRANCH_PREFIX) :]
    if not part:
        raise common.ChatError(
            "{!r} names no session: give part of a session's name,"
            " such as its slug".format(shown)
        )
    if part in sessions:
        return part
    found = sorted(name for name in sessions if part in name)
    if len(found) == 1:
        return found[0]
    if found:
        raise common.ChatError(
            "{!r} is in the names of several sessions, {}:"
            " give more of the name".format(shown, _listed(found))
        )
    raise common.ChatError(
        "{!r} is in no session's name; the sessions are {}".format(
            shown, _listed(sorted(sessions)) or "none yet"
        )
    )


def _listed(paths: List[str]) -> str:
    """Return paths for a line, as many as it shows, then how many more."""
    text = ", ".join(common.clean(path) for path in paths[:_PATHS_SHOWN])
    if len(paths) > _PATHS_SHOWN:
        text += " and {} more".format(len(paths) - _PATHS_SHOWN)
    return text


def _find_clone(directory: str, repositories: str) -> "_Clone":
    """Return the clone that directory is in,
    refusing one in a chat's project
    or whose origin is not a repository of the user's in the one form.
    Found without running git in it, until it is known to be no project's."""
    top = common.worktree_top(directory)
    if top is None:
        raise common.ChatError(
            "{} is neither a project's root, with .meta/repo-chat/,"
            " nor in a clone of a chat's repository: run sync"
            " in your clone, or in the project's root".format(
                common.clean(directory)
            )
        )
    shown = common.clean(top)
    for project in user_repository.projects(repositories):
        if not _within(top, project):
            continue
        if top == project:
            where = "{} is a chat's project".format(shown)
        else:
            where = "{} is in the chat's project {}".format(
                shown, common.clean(project)
            )
        raise common.ChatError(
            "{}, which agents can write, so sync runs no git there:"
            " run it in your clone of the chat's repository,"
            " made outside the project,"
            " or in the project's root, where it delivers;"
            " `repo-chat init` there restores .meta/repo-chat/"
            " where it is missing".format(where)
        )
    dot_git = os.path.join(top, ".git")
    if os.path.islink(dot_git) or not os.path.isdir(dot_git):
        raise common.ChatError(
            "{} is not a clone of a chat's repository, whose .git is a"
            " directory: run sync in a clone made with the `git clone`"
            " command that `repo-chat init` printed".format(shown)
        )
    # Read as a file alone, as the launcher reads it.
    url = git.config_value(
        os.path.join(dot_git, "config"), "remote.{}.url".format(REMOTE)
    )
    name = user_repository.name_in(url or "", repositories)
    if not name:
        raise common.ChatError(
            "{} is not a clone of a chat's repository: its {} is {!r},"
            " not of the form {}/NAME{}, as the `git clone` command"
            " that `repo-chat init` printed makes it;"
            " where it names one otherwise, set it so with"
            " `git remote set-url {}`".format(
                shown,
                REMOTE,
                common.clean(url or ""),
                common.clean(repositories),
                user_repository.SUFFIX,
                REMOTE,
            )
        )
    repository = user_repository.path(repositories, name)
    project = user_repository.read_keys(repository).get("project", "")
    if not project:
        raise common.ChatError(
            "{}, the {} of {}, is not a chat's repository"
            " that `repo-chat init` made, naming its project".format(
                common.clean(repository), REMOTE, shown
            )
        )
    return _Clone(top, repository, project)


class _Clone(git.Worktree):
    """The user's clone of their repository of a chat,
    where sync runs as the user's own git would."""

    def __init__(self, top: str, repository: str, project: str) -> None:
        super().__init__(top)
        self.repository = repository
        self.project = project
        # Whether the last round took in anything new.
        self.took_in = False

    def sync(self, part: str) -> Iterator[str]:
        """Take in the agent's bundles and fetch;
        switch to the session that part of its name picks,
        or from main to the agent's newest, where there is one;
        commit what is staged on a session's branch,
        then take in what is new on the branch, or else push it;
        with the host's lock held."""
        user = user_repository.linked(
            self.project,
            fix="run `repo-chat init` in {}".format(
                common.clean(self.project)
            ),
        )
        if user != self.repository:
            raise common.ChatError(
                "{}, the {} of {}, is no longer the repository"
                " of the chat of {}, which is {}: clone that one".format(
                    common.clean(self.repository),
                    REMOTE,
                    common.clean(self.path),
                    common.clean(self.project),
                    common.clean(user),
                )
            )
        self._check_finished()
        branch = self.branch()
        session = ""
        if branch is not None and branch.startswith(
            _HEADS + common.BRANCH_PREFIX
        ):
            session = branch[len(_HEADS + common.BRANCH_PREFIX) :]
        yield from deliver.take_bundles(self.project, user)
        before = self._sessions()
        # Every branch, whatever the clone's configuration fetches,
        # as a clone of one branch would fetch only that.
        self.run(
            [
                "fetch",
                "-q",
                "--no-tags",
                REMOTE,
                "+{}*:{}*".format(_HEADS, _REMOTE_REFS),
            ]
        )
        after = self._sessions()
        self.took_in = after != before
        target = session
        if part:
            target = _matching(part, after)
        elif branch == _HEADS + user_repository.BRANCH:
            target = self._newest(after)
        for name, commit in sorted(after.items()):
            if name != target and before.get(name) != commit:
                yield "New on {}: `repo-chat sync {}`.".format(
                    common.clean(common.BRANCH_PREFIX + name),
                    common.clean(name),
                )
        switched = target != session
        if switched:
            yield from self._switch(session, target, part)
        elif session and self.staged():
            # Before taking in what is new, which would put it back unstaged.
            self.run(["commit", "-q", "-m", SUBJECT])
            # Without its commit, which a rebase on what is new replaces.
            yield "Committed what was staged on {}.".format(
                common.clean(common.BRANCH_PREFIX + session)
            )
        if target:
            yield from self._sync_session(
                common.BRANCH_PREFIX + target, switched
            )
            return
        where = (
            "a detached HEAD"
            if branch is None
            else common.clean(branch[len(_HEADS) :])
        )
        yield (
            "On {}, not a session's branch:"
            " nothing committed or sent.".format(where)
        )

    def _unfinished(self) -> str:
        """Return the operation half done in the clone, or "" if none."""
        for name, operation in _UNFINISHED:
            if os.path.lexists(os.path.join(self.path, ".git", name)):
                return operation
        return ""

    def _conflicted(self) -> List[str]:
        return self.paths(["diff", "--name-only", "--diff-filter=U", "-z"])

    def _check_finished(self) -> None:
        """Refuse a clone where an operation is half done,
        or where conflicts are left."""
        operation = self._unfinished()
        if operation:
            raise common.ChatError(
                "{} is in the middle of {}: finish it or abort it,"
                " as `git status` says, then sync again".format(
                    common.clean(self.path), operation
                )
            )
        conflicted = self._conflicted()
        if conflicted:
            raise common.ChatError(
                "conflicts are left in {} in {}: resolve them,"
                " `git add` the files, then sync again".format(
                    _listed(conflicted), common.clean(self.path)
                )
            )

    def _sessions(self) -> Dict[str, str]:
        """Return the commit of each session's branch, by its name,
        as the clone last fetched them."""
        prefix = _REMOTE_REFS + common.BRANCH_PREFIX
        found = {}  # type: Dict[str, str]
        listed = self.run(
            [
                "for-each-ref",
                "--format=%(objectname) %(refname)",
                prefix.rstrip("/"),
            ]
        )
        for line in listed.splitlines():
            commit, _, ref = line.partition(" ")
            if ref.startswith(prefix):
                found[ref[len(prefix) :]] = commit
        return found

    def news(self) -> bool:
        """Return whether the agent has sent anything that the clone
        has not fetched: a bundle waiting, or a session's branch
        in the user's repository that the clone last fetched otherwise;
        locking nothing."""
        if deliver.bundles_waiting(self.project):
            return True
        prefix = _HEADS + common.BRANCH_PREFIX
        listed = git.Repository(self.repository).run(
            [
                "for-each-ref",
                "--format=%(objectname) %(refname)",
                prefix.rstrip("/"),
            ]
        )
        fetched = self._sessions()
        for line in listed.splitlines():
            commit, _, ref = line.partition(" ")
            if (
                ref.startswith(prefix)
                and fetched.get(ref[len(prefix) :]) != commit
            ):
                return True
        return False

    def _newest(self, sessions: Dict[str, str]) -> str:
        """Return the session with the agent's newest message,
        or "" where there is none."""
        newest = ""
        latest = (-1, "")
        for name in sessions:
            when = self.run(
                [
                    "log",
                    "-1",
                    "--format=%ct",
                    "--fixed-strings",
                    "--author=<{}>".format(common.AGENT_EMAIL),
                    _REMOTE_REFS + common.BRANCH_PREFIX + name,
                    "--",
                ]
            ).strip()
            if when and (int(when), name) > latest:
                latest = (int(when), name)
                newest = name
        return newest

    def _switch(self, session: str, target: str, part: str) -> Iterator[str]:
        """Switch from the session's branch, if on one, to the target's,
        made from its remote branch where missing,
        refusing with anything uncommitted."""
        branch = common.BRANCH_PREFIX + target
        shown = common.clean(branch)
        changed = self.paths(
            ["diff", "--cached", "--name-only", "-z"]
        ) + self.paths(["diff", "--name-only", "-z"])
        if changed:
            again = "repo-chat sync"
            if part:
                again += " " + common.clean(part)
            raise common.ChatError(
                "not switching to {} with changes not committed in {},"
                " to {}: on a session's branch, `git add` them"
                " and run `repo-chat sync` to send them, or set them"
                " aside; then run `{}` again".format(
                    shown,
                    common.clean(self.path),
                    _listed(sorted(set(changed))),
                    again,
                )
            )
        if self.commit(_HEADS + branch) is None:
            # Not tracking it, which git refuses where the clone's
            # configuration fetches only some branches; sync pushes by name.
            command = [
                "switch",
                "-q",
                "--no-track",
                "-c",
                branch,
                _REMOTE_REFS + branch,
            ]
        else:
            command = ["switch", "-q", branch]
        result = self.attempt(command)
        if result.returncode != 0:
            raise common.ChatError(
                "git refused to switch to {}, leaving the clone as it was:"
                " {}".format(
                    shown,
                    common.clean(
                        result.stderr.decode("utf-8", "replace").strip(),
                        keep="\n\t",
                    ),
                )
            )
        yield "Switched to {}.".format(shown)
        if not session:
            return
        left = common.BRANCH_PREFIX + session
        if self.commit(_REMOTE_REFS + left) is None:
            return
        ahead = int(
            self.run(
                [
                    "rev-list",
                    "--count",
                    _REMOTE_REFS + left + ".." + _HEADS + left,
                ]
            )
        )
        if ahead:
            yield "Not sent from {}: {}; `repo-chat sync {}` sends {}.".format(
                common.clean(left),
                "a commit" if ahead == 1 else "{} commits".format(ahead),
                common.clean(session),
                "it" if ahead == 1 else "them",
            )

    def _sync_session(self, branch: str, switched: bool) -> Iterator[str]:
        """Take in what is new on the session's branch, if anything,
        or else push it; quiet where there is neither just after
        switching to it."""
        shown = common.clean(branch)
        remote = _REMOTE_REFS + branch
        tip = self.commit(remote)
        if tip is None:
            raise common.ChatError(
                "the user's repository has no branch {0},"
                " so {0} cannot be sent there:"
                " sessions start with the agent's first message;"
                " switch to a branch that one started".format(shown)
            )
        head = self.run(["rev-parse", "HEAD"]).strip()
        if not self.contains(head, tip):
            self.took_in = True
            yield from self._take_in(branch, remote)
            return
        left = _listed(self._not_staged())
        if head == tip:
            if switched:
                if left:
                    yield "Not staged on {}: {}.".format(shown, left)
                return
            if left:
                yield (
                    "Nothing to send on {}. Not staged: {};"
                    " `git add` what is to go, then sync again.".format(
                        shown, left
                    )
                )
            else:
                yield "Nothing to send on {}, and nothing new on it.".format(
                    shown
                )
            return
        self.run(["push", "-q", REMOTE, "HEAD:" + _HEADS + branch])
        yield _SENT.format(shown, head[:12])
        if left:
            yield "Not staged, so not sent: {}.".format(left)

    def _take_in(self, branch: str, remote: str) -> Iterator[str]:
        """Rebase the branch on what is new on its remote branch,
        setting aside edits not committed and restoring them after;
        refusing with what to do where git leaves conflicts."""
        shown = common.clean(branch)
        result = self.attempt(["rebase", "--autostash", remote])
        if result.returncode != 0:
            if not self._unfinished():
                raise common.ChatError(
                    "git refused to rebase {} on what is new there,"
                    " leaving it as it was: {}".format(
                        shown,
                        common.clean(
                            result.stderr.decode("utf-8", "replace").strip(),
                            keep="\n\t",
                        ),
                    )
                )
            conflicted = self._conflicted()
            if not conflicted:
                raise common.ChatError(
                    "git stopped rebasing your commits on {}"
                    " on what is new there: finish the rebase,"
                    " as `git status` says,"
                    " then sync again to send them".format(shown)
                )
            raise common.ChatError(
                "your commits on {} conflict with what is new there,"
                " in {}: git stopped rebasing them on it;"
                " resolve the conflicts, `git add` the files,"
                " run `git rebase --continue`,"
                " then sync again to send them".format(
                    shown, _listed(conflicted)
                )
            )
        conflicted = self._conflicted()
        if conflicted:
            raise common.ChatError(
                "took in what is new on {}, but your edits not yet staged"
                " conflict with it, in {}: resolve the conflicts,"
                " `git add` the files, then sync again;"
                " git also keeps the edits as they were in its stash,"
                " which `git stash drop` clears".format(
                    shown, _listed(conflicted)
                )
            )
        ahead = int(self.run(["rev-list", "--count", remote + "..HEAD"]))
        if not ahead:
            yield "Took in what is new on {}.".format(shown)
            return
        yield (
            "Took in what is new on {}, rebasing on it your {} not yet sent:"
            " look, then sync again to send {}.".format(
                shown,
                "commit" if ahead == 1 else "{} commits".format(ahead),
                "it" if ahead == 1 else "them",
            )
        )

    def _not_staged(self) -> List[str]:
        """Return the paths with changes not staged, then those untracked,
        a directory untracked as a whole by its own path."""
        return self.paths(["diff", "--name-only", "-z"]) + self.paths(
            [
                "ls-files",
                "--others",
                "--exclude-standard",
                "--directory",
                "--no-empty-directory",
                "-z",
            ]
        )
