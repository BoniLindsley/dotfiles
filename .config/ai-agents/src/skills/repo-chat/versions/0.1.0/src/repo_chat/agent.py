# responsibility: The agent's side of a project's chat:
# sessions on branches of a repository of its own, sent by bundle.
# |- The repository, .meta/repo-chat/agent, is bare:
#    sessions share no working tree or index, and contend for nothing.
# |- It keeps the user's branches, as last fetched from the user's repository,
#    under refs/remotes/user/: what bundles leave out.
# |- A session holds chat.md and documents beside it, a question each:
#    the agent appends to them, never changing the user's text,
#    and removes those settled.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import contextlib
import fcntl
import os
import re
import stat
import time
import uuid

from typing import Callable, Dict, Iterator, List, Sequence, Tuple, Union

# Internal modules.
from . import common, files, git, user_repository

USER_REMOTE = "user"
USER_REFS = "refs/remotes/{}/".format(USER_REMOTE)
CHAT_FILE = "chat.md"
# The form of a document's name: a file at the top of the session.
DOCUMENT_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]{0,62}\.md\Z")
HEADING = "## Agent"
# The most that a message or a document may hold.
MESSAGE_LIMIT = 1024 * 1024
SUBJECT_PREFIX = "agent: "
SUBJECT_LIMIT = 72

_REPOSITORY = common.CHAT + (common.AGENT,)
_BUNDLES = common.CHAT + (common.BUNDLES,)
# Who commits the agent's messages,
# over any identity that the environment or git's configuration gives.
_IDENTITY = {
    "GIT_AUTHOR_NAME": "Agent",
    "GIT_AUTHOR_EMAIL": "agent@repo-chat.invalid",
    "GIT_COMMITTER_NAME": "Agent",
    "GIT_COMMITTER_EMAIL": "agent@repo-chat.invalid",
}
# The modes of a regular file in a tree, as git ls-tree shows them.
_FILE_MODES = ("100644", "100755")
_ELLIPSIS = "..."
# A change to a file: given its text, or None where it is missing,
# it returns the new text, or None to leave the file out.
_Change = Callable[[Union[None, bytes]], Union[None, bytes]]


class _Repository:
    """The agent's repository, held by one command at a time."""

    def __init__(self, path: str) -> None:
        self.path = path

    def _arguments(self, arguments: List[str]) -> List[str]:
        # Never searched for: from .meta/repo-chat/agent,
        # a search would find the project's own repository.
        return ["--git-dir=" + self.path] + arguments

    def git(
        self,
        arguments: List[str],
        data: Union[None, bytes] = None,
        environment: Union[None, Dict[str, str]] = None,
    ) -> str:
        return git.run(self._arguments(arguments), data, environment)

    def commit(self, ref: str) -> Union[None, str]:
        """Return the commit that ref names, or None if there is none."""
        found = git.run_or_none(
            self._arguments(["rev-parse", "--verify", "-q", ref + "^{commit}"])
        )
        return None if found is None else found.strip()

    def contains(self, commit: str, other: str) -> bool:
        """Return whether commit is other or builds on it."""
        found = git.run_or_none(
            self._arguments(["merge-base", "--is-ancestor", other, commit])
        )
        return found is not None

    def fetch(self, user: str) -> None:
        """Bring the user's branches up to date
        from the user's repository."""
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

    def make_commit(
        self, parent: str, changes: Dict[str, _Change], subject: str
    ) -> str:
        """Make a commit on parent with the files at the top of its tree
        that changes names changed, and return it, moving no branch."""
        entries = []  # type: List[str]
        olds = {}  # type: Dict[str, Tuple[str, bytes]]
        for entry in self.git(["ls-tree", "-z", parent]).split("\0")[:-1]:
            details, _, name = entry.partition("\t")
            if name not in changes:
                entries.append(entry)
                continue
            mode, kind, blob = details.split(" ")
            if kind != "blob" or mode not in _FILE_MODES:
                raise common.ChatError(
                    "{} in the session is not a regular file:"
                    " ask the user to make it one".format(common.clean(name))
                )
            olds[name] = (
                mode,
                git.output(self._arguments(["cat-file", "blob", blob])),
            )
        for name, change in sorted(changes.items()):
            mode, old = olds.get(name, (_FILE_MODES[0], None))
            new = change(old)
            if new is None:
                continue
            blob = self.git(["hash-object", "-w", "--stdin"], data=new).strip()
            entries.append("{} blob {}\t{}".format(mode, blob, name))
        tree = self.git(
            ["mktree", "-z"],
            data=b"".join(os.fsencode(entry) + b"\0" for entry in entries),
        ).strip()
        return self.git(
            [
                "commit-tree",
                "--no-gpg-sign",
                "-p",
                parent,
                "-m",
                subject,
                tree,
            ],
            environment=_IDENTITY,
        ).strip()

    def bundle(self, project: str, session: str) -> None:
        """Write the session's bundle for the user, replacing any waiting:
        its branch, less what the user's branches hold."""
        name = session + common.BUNDLE_SUFFIX
        # Starting with a dot, unlike a session's name: pull leaves it.
        temporary = ".{}.{}".format(name, uuid.uuid4().hex)
        with files.directory(project, _BUNDLES, create=True) as bundles:
            try:
                self.git(
                    [
                        "bundle",
                        "create",
                        os.path.join(project, *(_BUNDLES + (temporary,))),
                        "refs/heads/" + common.BRANCH_PREFIX + session,
                        "--not",
                        "--remotes=" + USER_REMOTE,
                    ]
                )
                size = os.stat(temporary, dir_fd=bundles).st_size
                if size > common.BUNDLE_LIMIT:
                    raise common.ChatError(
                        "the bundle of the messages the user has not pulled"
                        " would be {} bytes, over the {} bytes that"
                        " `repo-chat pull` takes: ask the user to pull,"
                        " then send again".format(size, common.BUNDLE_LIMIT)
                    )
                os.rename(
                    temporary, name, src_dir_fd=bundles, dst_dir_fd=bundles
                )
            finally:
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(temporary, dir_fd=bundles)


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
    with files.directory(project, _BUNDLES) as bundles:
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
    user = user_repository.linked(project)
    branch = common.BRANCH_PREFIX + session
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
        start = repository.commit(USER_REFS + user_repository.BRANCH)
        if start is None:
            raise common.ChatError(
                "the user's repository {} has no branch {}"
                " to start sessions from: ask the user to make one".format(
                    common.clean(user), user_repository.BRANCH
                )
            )
        # An empty old value: only if the branch is not there.
        repository.git(["update-ref", "refs/heads/" + branch, start, ""])
    return session


def _read_text(path: str, what: str) -> str:
    """Return the text in the file at path, without blank lines around it,
    refusing one that is empty, too long or not plain UTF-8 text;
    what names the text in messages, such as "message"."""
    shown = common.clean(path)
    not_a_file = common.ChatError(
        "{} is not a regular file: write the {} in one".format(shown, what)
    )
    try:
        file = open(path, "rb")
    except FileNotFoundError:
        raise common.ChatError(
            "{} is not there: write the {} in it".format(shown, what)
        ) from None
    except IsADirectoryError:
        raise not_a_file from None
    with file:
        if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
            raise not_a_file
        data = file.read(MESSAGE_LIMIT + 1)
    if len(data) > MESSAGE_LIMIT:
        raise common.ChatError(
            "{} is over {} bytes: send a shorter {}".format(
                shown, MESSAGE_LIMIT, what
            )
        )
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise common.ChatError(
            "{} is not UTF-8 text: write the {} in UTF-8".format(shown, what)
        ) from None
    # The user reads it as it is, not made safe for a terminal.
    unsafe = [
        character
        for character in text
        if character not in "\t\n" and common.clean(character) != character
    ]
    if unsafe:
        raise common.ChatError(
            "{} holds U+{:04X}, which can control a terminal or hide text:"
            " write the {} without it".format(shown, ord(unsafe[0]), what)
        )
    lines = text.rstrip().split("\n")
    while lines and not lines[0].strip():
        del lines[0]
    if not lines:
        raise common.ChatError("{} holds no {}".format(shown, what))
    return "\n".join(lines) + "\n"


def _subject(message: str) -> str:
    """Return the subject of the message's commit: its first line,
    shortened to fit, at the end of a word where one ends."""
    subject = SUBJECT_PREFIX + " ".join(message.split("\n", 1)[0].split())
    if len(subject) <= SUBJECT_LIMIT:
        return subject
    end = SUBJECT_LIMIT - len(_ELLIPSIS)
    space = subject.rfind(" ", len(SUBJECT_PREFIX), end + 1)
    return subject[: space if space > 0 else end] + _ELLIPSIS


def _appended(old: bytes, text: str) -> bytes:
    """Return a file's old text with text added under the agent's heading,
    a blank line after the text before it."""
    if old and not old.endswith(b"\n"):
        old += b"\n"
    if old and not old.endswith(b"\n\n"):
        old += b"\n"
    return old + "{}\n\n{}".format(HEADING, text).encode("utf-8")


def _check_document_name(name: str) -> None:
    """Refuse a name that cannot name a document."""
    if name == CHAT_FILE:
        raise common.ChatError(
            "{} is the session's chat, not a document:"
            " the message goes there, and it stays".format(CHAT_FILE)
        )
    if not DOCUMENT_PATTERN.match(name):
        raise common.ChatError(
            "{!r} cannot name a document: name its file with up to 63"
            " lower case letters, digits and hyphens,"
            " starting with a letter or digit, then .md".format(
                common.clean(name)
            )
        )


def _document_names(
    path: str, documents: Sequence[str], removed: Sequence[str]
) -> List[str]:
    """Return the names of the documents in the files at the paths given,
    each its file's name, refusing names not of a document's form
    and any document given twice, or both sent and removed."""
    names = []  # type: List[str]
    message = os.path.realpath(path)
    for document in documents:
        name = os.path.basename(document)
        _check_document_name(name)
        if name in names:
            raise common.ChatError(
                "two documents are named {}: send each once".format(name)
            )
        if os.path.realpath(document) == message:
            raise common.ChatError(
                "{} is both the message and a document:"
                " give each in a file of its own".format(
                    common.clean(document)
                )
            )
        names.append(name)
    for count, name in enumerate(removed):
        _check_document_name(name)
        if name in removed[:count]:
            raise common.ChatError(
                "{} is to be removed twice: name it once".format(name)
            )
        if name in names:
            raise common.ChatError(
                "{} is both sent and removed: do one or the other".format(name)
            )
    return names


def _document_change(text: str) -> _Change:
    """Return the change that makes a document of text,
    or adds it to the document there."""

    def change(old: Union[None, bytes]) -> bytes:
        return text.encode("utf-8") if old is None else _appended(old, text)

    return change


def _removal(name: str) -> _Change:
    """Return the change that removes a document, refusing if it is missing."""

    def change(old: Union[None, bytes]) -> None:
        if old is None:
            raise common.ChatError(
                "the session has no document {} to remove:"
                " name one that it has".format(name)
            )
        return None

    return change


def _remove_sent(session: str, paths: Sequence[str]) -> None:
    """Remove the files sent, refusing if any is left."""
    left = []  # type: List[str]
    for path in paths:
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
        except OSError as error:
            left.append("{} ({})".format(common.clean(path), error.strerror))
    if left:
        raise common.ChatError(
            "sent to {}, but these files are still there: remove them,"
            " not to send them again: {}".format(session, "; ".join(left))
        )


def send(
    project: str,
    session: str,
    path: str,
    documents: Sequence[str] = (),
    removed: Sequence[str] = (),
) -> str:
    """Send the message in the file at path to the session,
    with the documents in the files at the paths in documents,
    removing the documents named in removed;
    then remove the files, returning what to tell the agent."""
    if not common.SESSION_PATTERN.match(session):
        raise common.ChatError(
            "{!r} is not a session's name,"
            " such as `repo-chat new` prints".format(common.clean(session))
        )
    names = _document_names(path, documents, removed)
    message = _read_text(path, "message")
    changes = {}  # type: Dict[str, _Change]
    changes[CHAT_FILE] = lambda old: _appended(old or b"", message)
    for name, document in zip(names, documents):
        changes[name] = _document_change(_read_text(document, "document"))
    for name in removed:
        changes[name] = _removal(name)
    project = os.path.realpath(project)
    user = user_repository.linked(project)
    branch = "refs/heads/" + common.BRANCH_PREFIX + session
    with _repository(project, create=False) as repository:
        tip = repository.commit(branch)
        if tip is None:
            raise common.ChatError(
                "the agent has no session {}:"
                " start one with `repo-chat new SLUG`".format(session)
            )
        repository.fetch(user)
        reply = repository.commit(USER_REFS + common.BRANCH_PREFIX + session)
        if reply is not None and not repository.contains(tip, reply):
            raise common.ChatError(
                "the user has written in the session {0}"
                " since the agent last read it:"
                " read it with `repo-chat wait {0}`,"
                " then send again".format(session)
            )
        commit = repository.make_commit(tip, changes, _subject(message))
        repository.git(["update-ref", branch, commit, tip])
        try:
            repository.bundle(project, session)
        except BaseException:
            # Sent with its bundle or not at all, so that it can be sent again.
            repository.git(["update-ref", branch, tip, commit])
            raise
    _remove_sent(session, [path] + list(documents))
    return "Sent to {}, as commit {}.".format(session, commit[:12])
