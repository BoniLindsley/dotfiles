# responsibility: The host's `pull`: the agent's bundles taken into the user's
# repository, checked, and fast-forwarded onto the sessions' branches.
# |- A bundle is moved out of the agent's reach, then copied:
#    git reads only the copy, which an agent holding the bundle open
#    cannot change.
# |- refs/remotes/ai-agents/repo-chat/SESSION marks the agent's latest
#    commit pulled, from which the agent's side reads the user's reply.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import errno
import os
import stat
import time

from typing import Dict, Iterator, List, Tuple, Union

# Internal modules.
from . import common, files, git, user_repository

# Below the user's repository: where pull takes bundles,
# and where it keeps those it refuses.
INCOMING = (".git", "repo-chat", "incoming")
REFUSED = (".git", "repo-chat", "refused")
# pull's ref of each session is this prefix and the session's name,
# under the namespace of the user's tools.
PULLED_REFS = "refs/remotes/ai-agents/repo-chat/"
# A bundle taken keeps its name until copied; its copy takes this suffix.
_COPY_SUFFIX = ".copy"
# The most entries of other names reported one by one.
_OTHERS_SHOWN = 10
_BUNDLES = common.CHAT + (common.BUNDLES,)
_HEADS = "refs/heads/"
_REMOTES = "refs/remotes/"


def pull_bundles(project: str) -> Iterator[str]:
    """Take the agent's bundles into the user's repository,
    yielding a line for each bundle and each thing left to the user."""
    if common.in_container():
        raise common.ChatError(
            "pull runs on the host only, where it can write the user's clone:"
            " run it there"
        )
    project = os.path.realpath(project)
    with user_repository.lock(user_repository.repositories_directory()):
        user = user_repository.linked(
            project, fix="run `repo-chat init` in the project"
        )
        with files.directory(
            project, _BUNDLES, create=True
        ) as bundles, files.directory(user, INCOMING, create=True) as incoming:
            # Made where missing, so never None.
            assert bundles is not None and incoming is not None
            yield from _Pull(user, bundles, incoming).run()


class _Refusal(Exception):
    """A bundle refused, for a reason and with what git said, if anything."""

    def __init__(self, reason: str, details: str = "") -> None:
        super().__init__(reason)
        self.reason = reason
        self.details = details


def _session_of(name: str, suffix: str) -> str:
    """Return the session that name is of with suffix, or "" if none."""
    session = name[: -len(suffix)]
    if name.endswith(suffix) and common.SESSION_PATTERN.match(session):
        return session
    return ""


def _with_details(line: str, details: str) -> str:
    """Return line, then details, such as what git said, indented."""
    if not details.strip():
        return line
    text = common.clean(details.strip("\n"), keep="\n\t")
    return line + "".join("\n  " + part for part in text.split("\n"))


def _text(data: bytes) -> str:
    return data.decode("utf-8", "replace")


def _read_line(path: str) -> Union[None, str]:
    """Return the first line of the file at path, or None if it is missing."""
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            return file.readline().strip()
    except FileNotFoundError:
        return None


class _Pull:
    """One run of pull,
    between the agent's bundles and the user's repository."""

    def __init__(self, user: str, bundles: int, incoming: int) -> None:
        self.user = user
        self.bundles = bundles
        self.incoming = incoming

    def run(self) -> Iterator[str]:
        """Take up what an interrupted pull left, then each bundle."""
        # Listed first, so that what a leftover puts back waits.
        listed = sorted(os.listdir(self.bundles))
        said = False
        for line in self._take_up_leftovers():
            said = True
            yield line
        others = []  # type: List[str]
        for name in listed:
            if name.startswith("."):
                # Names that send writes before renaming them into place.
                continue
            session = _session_of(name, common.BUNDLE_SUFFIX)
            if not session:
                others.append(name)
            elif self._take(name):
                said = True
                yield from self._copy(session)
        for name in others[:_OTHERS_SHOWN]:
            yield (
                "Left {}: not a session's bundle, SESSION.bundle;"
                " remove it.".format(files.shown(_BUNDLES + (name,)))
            )
        if len(others) > _OTHERS_SHOWN:
            yield (
                "Left {} more entries in {}"
                " that are not sessions' bundles.".format(
                    len(others) - _OTHERS_SHOWN, files.shown(_BUNDLES)
                )
            )
        if not said and not others:
            yield "No bundles to pull."

    def _take_up_leftovers(self) -> Iterator[str]:
        """Finish what an interrupted pull left in incoming/:
        a bundle taken but not copied, or a copy of one."""
        names = os.listdir(self.incoming)
        found = {}  # type: Dict[str, bool]
        for name in names:
            session = _session_of(name, common.BUNDLE_SUFFIX)
            if session:
                found[session] = True
            session = _session_of(name, _COPY_SUFFIX)
            if session:
                found.setdefault(session, False)
        for session, taken in sorted(found.items()):
            copy = session + _COPY_SUFFIX
            if not taken:
                data = files.read_file(
                    self.incoming, INCOMING + (copy,), common.BUNDLE_LIMIT
                )
                assert data is not None
                yield from self._apply(session, data)
                continue
            if copy in names:
                # Maybe partial: the bundle taken goes once its copy is whole.
                os.unlink(copy, dir_fd=self.incoming)
            yield from self._copy(session)

    def _take(self, name: str) -> bool:
        """Move a bundle into incoming/, out of the agent's reach,
        where it cannot be swapped for something else once checked;
        return False if it has gone since being listed."""
        try:
            os.rename(
                name, name, src_dir_fd=self.bundles, dst_dir_fd=self.incoming
            )
        except FileNotFoundError:
            return False
        except OSError as error:
            if error.errno != errno.EXDEV:
                raise
            raise common.ChatError(
                "pull cannot move bundles from {} into the user's clone {},"
                " on another filesystem: keep the project and the clone"
                " on one filesystem".format(
                    files.shown(_BUNDLES), common.clean(self.user)
                )
            ) from None
        return True

    def _copy(self, session: str) -> Iterator[str]:
        """Check the bundle taken for the session as a file,
        copy it and apply the copy, or keep it aside as it is."""
        name = session + common.BUNDLE_SUFFIX
        limit = common.BUNDLE_LIMIT
        # Its type is checked before opening it, which can no longer race.
        status = os.stat(name, dir_fd=self.incoming, follow_symlinks=False)
        data = None  # type: Union[None, bytes]
        if not stat.S_ISREG(status.st_mode):
            reason = "it is not a regular file"
        elif status.st_nlink != 1:
            reason = "it has {} links".format(status.st_nlink)
        elif status.st_size > limit:
            reason = "it is over {} bytes".format(limit)
        else:
            reason = ""
            try:
                data = files.read_file(
                    self.incoming, INCOMING + (name,), limit
                )
            except common.ChatError:
                # Grown since, through a descriptor that the agent kept open.
                reason = "it is over {} bytes".format(limit)
        if data is None:
            yield self._keep(session, name, _Refusal(reason))
            return
        files.write_new_file(self.incoming, session + _COPY_SUFFIX, data)
        # The copy is whole on disk before the bundle goes.
        os.fsync(self.incoming)
        os.unlink(name, dir_fd=self.incoming)
        yield from self._apply(session, data)

    def _apply(self, session: str, data: bytes) -> Iterator[str]:
        """Check the copy of the session's bundle, whose content is data,
        then fast-forward the session to it, or drop, keep or leave it."""
        copy = session + _COPY_SUFFIX
        branch = _HEADS + common.BRANCH_PREFIX + session
        ref = PULLED_REFS + session
        try:
            tip = self._check(
                os.path.join(self.user, *(INCOMING + (copy,))), data, branch
            )
        except _Refusal as refusal:
            yield self._keep(session, copy, refusal)
            return
        old_branch, old_ref = self._commit(branch), self._commit(ref)
        if old_ref is not None and self._contains(old_ref, tip):
            os.unlink(copy, dir_fd=self.incoming)
            yield "Removed the bundle of {}: it holds nothing new.".format(
                session
            )
            return
        # Only fast-forwards, but a branch that holds the agent's message,
        # such as after a pull stopped between the two refs, is not moved.
        moved = ""
        if old_ref is not None and not self._contains(tip, old_ref):
            moved = ref[len(_REMOTES) :]
        elif (
            old_branch is not None
            and not self._contains(tip, old_branch)
            and not self._contains(old_branch, tip)
        ):
            moved = branch[len(_HEADS) :]
        if moved:
            os.unlink(copy, dir_fd=self.incoming)
            yield (
                "Removed the bundle of {}: it does not build on {},"
                " which has moved since the agent sent it,"
                " so the agent's messages in it are not delivered.".format(
                    session, moved
                )
            )
            return
        if old_branch is not None and self._contains(old_branch, tip):
            self._update([(ref, tip, old_ref)])
        else:
            left = self._move_branch(branch, tip, old_branch, ref, old_ref)
            if left is not None:
                yield self._leave(session, *left)
                return
        os.unlink(copy, dir_fd=self.incoming)
        yield "Pulled {}, at commit {}.".format(session, tip[:12])

    def _check(self, path: str, data: bytes, branch: str) -> str:
        """Return the commit that the bundle at path, holding data,
        has for branch, adding its objects to the user's repository;
        raising _Refusal unless it is a bundle of that branch alone
        whose objects pass git's checks."""
        # Whatever git's version, as git fetch checks a bundle's objects
        # only in recent ones, even with fetch.fsckObjects set.
        result = git.attempt(["-C", self.user, "bundle", "verify", path])
        if result.returncode != 0:
            raise _Refusal(
                "git bundle verify refused it", _text(result.stderr)
            )
        heads = git.run(["-C", self.user, "bundle", "list-heads", path])
        lines = heads.splitlines()
        refs = [line.partition(" ")[2] for line in lines]
        if refs != [branch]:
            raise _Refusal(
                "it holds {}, not {} alone".format(
                    common.clean(", ".join(refs)) or "no ref", branch
                )
            )
        tip = lines[0].partition(" ")[0]
        # The pack follows the header, which ends at its first empty line.
        end = data.find(b"\n\n")
        pack = data[end + 2 :] if end >= 0 else b""
        result = git.attempt(
            ["-C", self.user, "index-pack"]
            + ["--stdin", "--fix-thin", "--strict"],
            data=pack,
        )
        if result.returncode != 0:
            raise _Refusal(
                "git index-pack --strict refused its objects",
                _text(result.stderr),
            )
        kind = git.run(["-C", self.user, "cat-file", "-t", tip]).strip()
        if kind != "commit":
            raise _Refusal(
                "its branch is at a {}, not a commit".format(
                    common.clean(kind)
                )
            )
        return tip

    def _move_branch(
        self,
        branch: str,
        tip: str,
        old_branch: Union[None, str],
        ref: str,
        old_ref: Union[None, str],
    ) -> Union[None, Tuple[str, str]]:
        """Fast-forward the session's branch and ref to tip;
        return why the session is left, and what git said, if it is."""
        in_use = self._in_use(branch)
        short = branch[len(_HEADS) :]
        if in_use is None:
            self._update([(branch, tip, old_branch), (ref, tip, old_ref)])
            return None
        state, worktree = in_use
        if state != "checked out":
            return (
                "{} is being {} in {}.".format(
                    short, state, common.clean(worktree)
                ),
                "",
            )
        # Its working tree moves with it, and changes the message leaves
        # alone are carried over; git refuses to write into others.
        result = git.attempt(
            [
                "-C",
                worktree,
                "-c",
                "merge.autoStash=false",
                "merge",
                "--ff-only",
                "-q",
                tip,
            ]
        )
        if result.returncode != 0:
            return (
                "git merge --ff-only refused to move {} in {},"
                " where it is checked out.".format(
                    short, common.clean(worktree)
                ),
                _text(result.stderr),
            )
        self._update([(ref, tip, old_ref)])
        return None

    def _in_use(self, branch: str) -> Union[None, Tuple[str, str]]:
        """Return how a worktree of the user's repository uses the branch,
        "checked out", "rebased" or "bisected", and its path;
        None if none does.
        A rebase or a bisect detaches HEAD, so that git worktree list
        does not name its branch: its state is read as git reads it
        before moving a branch, since git update-ref does not."""
        listed = git.run(["-C", self.user, "worktree", "list", "--porcelain"])
        detached = []  # type: List[str]
        for block in listed.split("\n\n"):
            # Lines of a key, a space and a value, such as a path.
            fields = {
                key: value
                for key, _, value in (
                    line.partition(" ") for line in block.split("\n")
                )
            }
            if "worktree" not in fields:
                continue
            if fields.get("branch") == branch:
                return "checked out", fields["worktree"]
            if "detached" in fields:
                detached.append(fields["worktree"])
        for worktree in detached:
            # A worktree whose directory has gone holds no state to read.
            if not os.path.isdir(worktree):
                continue
            # Relative for the main worktree.
            directory = os.path.join(
                worktree,
                git.run(["-C", worktree, "rev-parse", "--git-dir"]).strip(),
            )
            for state, value, kind in (
                ("rebase-merge/head-name", branch, "rebased"),
                ("rebase-apply/head-name", branch, "rebased"),
                # Where it started, without refs/heads/.
                ("BISECT_START", branch[len(_HEADS) :], "bisected"),
            ):
                if _read_line(os.path.join(directory, state)) == value:
                    return kind, worktree
        return None

    def _update(
        self, updates: List[Tuple[str, str, Union[None, str]]]
    ) -> None:
        """Move each ref to its new value, all or none,
        each only from the old value it was read at, or if missing."""
        lines = "".join(
            "update {} {} {}\n".format(ref, new, old or "0" * len(new))
            for ref, new, old in updates
        )
        git.output(
            ["-C", self.user, "update-ref", "-m", "repo-chat pull", "--stdin"],
            data=lines.encode("utf-8"),
        )

    def _commit(self, ref: str) -> Union[None, str]:
        """Return the commit that ref names in the user's repository,
        or None."""
        found = git.run_or_none(
            ["-C", self.user, "rev-parse", "--verify", "-q", ref + "^{commit}"]
        )
        return None if found is None else found.strip()

    def _contains(self, commit: str, other: str) -> bool:
        """Return whether commit is other or builds on it."""
        found = git.run_or_none(
            ["-C", self.user, "merge-base", "--is-ancestor", other, commit]
        )
        return found is not None

    def _keep(self, session: str, name: str, refusal: _Refusal) -> str:
        """Move name from incoming/ into refused/, as it is,
        and return the line reporting it."""
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(time.time()))
        with files.directory(self.user, REFUSED, create=True) as refused:
            assert refused is not None
            kept = "{}.{}{}".format(session, stamp, common.BUNDLE_SUFFIX)
            number = 1
            while files.file_type(refused, kept) is not None:
                number += 1
                kept = "{}.{}-{}{}".format(
                    session, stamp, number, common.BUNDLE_SUFFIX
                )
            os.rename(name, kept, src_dir_fd=self.incoming, dst_dir_fd=refused)
        return _with_details(
            "Refused the bundle of {}, kept as {}: {}.".format(
                session,
                common.clean(os.path.join(self.user, *(REFUSED + (kept,)))),
                refusal.reason,
            ),
            refusal.details,
        )

    def _leave(self, session: str, reason: str, details: str) -> str:
        """Put the copy of the session's bundle back for the next pull,
        unless send has put a newer one, and return the line reporting it."""
        copy = session + _COPY_SUFFIX
        try:
            os.link(
                copy,
                session + common.BUNDLE_SUFFIX,
                src_dir_fd=self.incoming,
                dst_dir_fd=self.bundles,
            )
        except FileExistsError:
            # The newer one holds the same messages and more.
            pass
        os.unlink(copy, dir_fd=self.incoming)
        return _with_details(
            "Left {} for the next pull: {}".format(session, reason), details
        )
