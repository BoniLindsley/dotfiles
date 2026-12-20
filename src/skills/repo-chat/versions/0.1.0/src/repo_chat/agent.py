# responsibility: The agent's side of a project's chat:
# sessions on branches of a repository of its own, sent by bundle.
# |- The repository, .meta/repo-chat/agent, is bare:
#    sessions share no working tree or index, and contend for nothing.
# |- It keeps the user's branches, as last fetched from the user's repository,
#    under refs/remotes/user/: what bundles leave out.
# |- A session holds chat.md and documents beside it, a question each:
#    the agent appends to them, never changing the user's text,
#    and removes those settled.
# |- read takes the user's reply from the user's repository,
#    after what deliver last took in there, which marks the agent's text.
# |- copy writes files as the agent last read them,
#    from the user's repository, overwriting nothing.
# |- wait looks at both repositories, without the lock, every few seconds,
#    until the user has replied or the agent's branch moves.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import collections
import contextlib
import fcntl
import os
import re
import stat
import time
import uuid

from typing import (
    Callable,
    Dict,
    Iterable,
    Iterator,
    List,
    Sequence,
    Tuple,
    Union,
)

# Internal modules.
from . import changes, common, deliver, files, git, user_repository

USER_REMOTE = "user"
USER_REFS = "refs/remotes/{}/".format(USER_REMOTE)
CHAT_FILE = "chat.md"
# The form of a document's name: a file at the top of the session.
DOCUMENT_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]{0,62}\.md\Z")
HEADING = "## Agent"
# Ends each message in the chat, for the user to write under.
USER_HEADING = "## User"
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
    "GIT_AUTHOR_EMAIL": common.AGENT_EMAIL,
    "GIT_COMMITTER_NAME": "Agent",
    "GIT_COMMITTER_EMAIL": common.AGENT_EMAIL,
}
# The modes of a regular file in a tree, as git ls-tree shows them.
_FILE_MODES = ("100644", "100755")
_ELLIPSIS = "..."
# A change to a file: given its text, or None where it is missing,
# it returns the new text, or None to leave the file out.
_Change = Callable[[Union[None, bytes]], Union[None, bytes]]
# What read prints first, by case, given the session's name.
_NEW = "New from the user in {}:"
_AGAIN = (
    "Nothing new from the user in {} since the agent read it;"
    " the last reply again:"
)
_NO_REPLY = (
    "No reply from the user in {}"
    " since the agent's last message was delivered."
)
_NOT_DELIVERED_YET = (
    "No reply from the user in {}: the agent's message is not delivered yet."
)
# Then, after a reply, before the agent's messages that read drops.
_NOT_DELIVERED = (
    "Not delivered, as it does not build on this reply;"
    " send again what still applies:"
)
_NO_CHANGE = "No change to the session's files."
# How long wait sleeps between looks, in seconds.
WAIT_INTERVAL = 5
# What wait prints as it ends, by case, given the session's name.
_REPLIED = "The user has replied in {0}: read it with `repo-chat read {0}`."
_MOVED = (
    "The agent's branch of {} moved while waiting, by a send or a read:"
    " this wait ends, and a send starts another."
)


def _check_session(session: str) -> None:
    """Refuse a name that cannot name a session."""
    if not common.SESSION_PATTERN.match(session):
        raise common.ChatError(
            "{!r} is not a session's name,"
            " such as `repo-chat new` prints".format(common.clean(session))
        )


def _branch(session: str) -> str:
    """Return the ref of the session's branch."""
    return "refs/heads/" + common.BRANCH_PREFIX + session


class _Repository(git.Repository):
    """The agent's repository, held by one command at a time."""

    def session_tip(self, session: str) -> str:
        """Return the commit at the tip of the session's branch,
        refusing a session that the agent has not started."""
        tip = self.commit(_branch(session))
        if tip is None:
            raise common.ChatError(
                "the agent has no session {}:"
                " start one with `repo-chat new SLUG`".format(session)
            )
        return tip

    def fetch(self, user: str) -> None:
        """Bring the user's branches up to date
        from the user's repository."""
        self.run(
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
        self, parent: str, edits: Dict[str, _Change], subject: str
    ) -> str:
        """Make a commit on parent with the files at the top of its tree
        that edits names changed, and return it, moving no branch."""
        entries = []  # type: List[str]
        olds = {}  # type: Dict[str, Tuple[str, bytes]]
        for entry in self.run(["ls-tree", "-z", parent]).split("\0")[:-1]:
            details, _, name = entry.partition("\t")
            if name not in edits:
                entries.append(entry)
                continue
            mode, kind, blob = details.split(" ")
            if kind != "blob" or mode not in _FILE_MODES:
                raise common.ChatError(
                    "{} in the session is not a regular file:"
                    " ask the user to make it one".format(common.clean(name))
                )
            olds[name] = (mode, self.output(["cat-file", "blob", blob]))
        for name, change in sorted(edits.items()):
            mode, old = olds.get(name, (_FILE_MODES[0], None))
            new = change(old)
            if new is None:
                continue
            blob = self.run(["hash-object", "-w", "--stdin"], data=new).strip()
            entries.append("{} blob {}\t{}".format(mode, blob, name))
        tree = self.run(
            ["mktree", "-z"],
            data=b"".join(os.fsencode(entry) + b"\0" for entry in entries),
        ).strip()
        return self.run(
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
        # Starting with a dot, unlike a session's name: deliver leaves it.
        temporary = ".{}.{}".format(name, uuid.uuid4().hex)
        with files.directory(project, _BUNDLES, create=True) as bundles:
            try:
                self.run(
                    [
                        "bundle",
                        "create",
                        os.path.join(project, *(_BUNDLES + (temporary,))),
                        _branch(session),
                        "--not",
                        "--remotes=" + USER_REMOTE,
                    ]
                )
                size = os.stat(temporary, dir_fd=bundles).st_size
                if size > common.BUNDLE_LIMIT:
                    raise common.ChatError(
                        "the bundle of the messages not yet delivered"
                        " would be {} bytes, over the {} bytes that"
                        " `repo-chat deliver` takes:"
                        " ask the user to deliver them,"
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
        repository = _Repository(path)
        try:
            bare = repository.run(["rev-parse", "--is-bare-repository"])
        except common.ChatError:
            bare = ""
        if bare.strip() != "true":
            raise common.ChatError(
                "{} is not the agent's repository, which is bare:"
                " move it away, and `repo-chat new` makes one".format(
                    files.shown(_REPOSITORY)
                )
            )
        yield repository


def _bundle_waiting(project: str, session: str) -> bool:
    with files.directory(project, _BUNDLES) as bundles:
        return (
            bundles is not None
            and files.file_type(bundles, session + common.BUNDLE_SUFFIX)
            is not None
        )


def new(project: str, slug: str) -> str:
    """Start a session on a branch from the user's main,
    and return its name: the slug, then the date in UTC."""
    # Through time.time, which tests set.
    date = time.strftime("%Y-%m-%d", time.gmtime(time.time()))
    session = "{}-{}".format(slug, date)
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
        repository.run(["update-ref", "refs/heads/" + branch, start, ""])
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
    _check_session(session)
    names = _document_names(path, documents, removed)
    message = _read_text(path, "message")
    edits = {}  # type: Dict[str, _Change]
    edits[CHAT_FILE] = lambda old: _appended(
        old or b"", "{}\n{}\n".format(message, USER_HEADING)
    )
    for name, document in zip(names, documents):
        edits[name] = _document_change(_read_text(document, "document"))
    for name in removed:
        edits[name] = _removal(name)
    project = os.path.realpath(project)
    user = user_repository.linked(project)
    branch = _branch(session)
    with _repository(project, create=False) as repository:
        tip = repository.session_tip(session)
        repository.fetch(user)
        reply = repository.commit(USER_REFS + common.BRANCH_PREFIX + session)
        if reply is not None and not repository.contains(tip, reply):
            raise common.ChatError(
                "the user has written in the session {0}"
                " since the agent last read it:"
                " read it with `repo-chat read {0}`,"
                " then send again".format(session)
            )
        commit = repository.make_commit(tip, edits, _subject(message))
        repository.run(["update-ref", branch, commit, tip])
        try:
            repository.bundle(project, session)
        except BaseException:
            # Sent with its bundle or not at all, so that it can be sent again.
            repository.run(["update-ref", branch, tip, commit])
            raise
    _remove_sent(session, [path] + list(documents))
    return "Sent to {}, as commit {}.".format(session, commit[:12])


def read(project: str, session: str) -> str:
    """Return what read prints of the session:
    the user's reply since the agent last read it, else the last again,
    then the agent's messages that do not build on it, as they are dropped;
    and mark the reply read, moving the agent's branch to it."""
    _check_session(session)
    project = os.path.realpath(project)
    user = git.Repository(user_repository.linked(project))
    branch = _branch(session)
    with _repository(project, create=False) as repository:
        tip = repository.session_tip(session)
        # Taken before fetching, so that a push landing after waits
        # for the next read, as send refuses until then.
        delivered = user.commit(deliver.DELIVERED_REFS + session)
        reply = user.commit(branch)
        if delivered is None and reply is None:
            return _NOT_DELIVERED_YET.format(session)
        if (
            delivered is None
            or reply is None
            or not user.contains(reply, delivered)
        ):
            raise _unreadable(user.path, session, delivered, reply)
        repository.fetch(user.path)
        if repository.commit(reply) is None:
            raise common.ChatError(
                "the user's branch {}{} changed while being read:"
                " read it again".format(common.BRANCH_PREFIX, session)
            )
        # What the agent last read, as the agent's branch holds it.
        last = repository.merge_base(tip, reply)
        start = _start(user, last, delivered, reply)
        if start != reply:
            lines = [_NEW.format(session)] + _shown(user, start, reply)
        elif delivered != reply:
            lines = [_AGAIN.format(session)] + _shown(user, delivered, reply)
        else:
            lines = [_NO_REPLY.format(session)]
        if not repository.contains(tip, reply):
            # The agent's commits that the reply lacks can never be delivered.
            dropped = not repository.contains(reply, tip)
            if dropped:
                lines += ["", _NOT_DELIVERED]
                lines += _shown(repository, last or reply, tip)
            repository.run(["update-ref", branch, reply, tip])
            if dropped:
                _remove_bundle(project, session)
    return "\n".join(lines)


def wait(project: str, session: str) -> str:
    """Wait, with no time limit, until the user's branch of the session
    holds what the agent's lacks, or the agent's branch moves,
    and return what wait prints."""
    _check_session(session)
    project = os.path.realpath(project)
    user = git.Repository(user_repository.linked(project))
    branch = _branch(session)
    with _repository(project, create=False) as repository:
        tip = repository.session_tip(session)
    # Unlocked from here, so that send and read go on meanwhile:
    # each looks at one ref, which git updates whole.
    while True:
        # First, so that a read meanwhile is not taken for a new reply.
        if repository.commit(branch) != tip:
            return _MOVED.format(session)
        reply = user.commit(branch)
        # A reply missing from the agent's repository is new to it.
        if reply is not None and (
            repository.commit(reply) is None
            or not repository.contains(tip, reply)
        ):
            return _REPLIED.format(session)
        time.sleep(WAIT_INTERVAL)


def _unreadable(
    user: str,
    session: str,
    delivered: Union[None, str],
    reply: Union[None, str],
) -> common.ChatError:
    """Return the error refusing a reply that cannot be told
    from the agent's messages, by what the user's repository lacks."""
    branch = common.BRANCH_PREFIX + session
    ref = deliver.DELIVERED_REFS + session
    if delivered is None:
        problem = (
            "has the branch {}, but not {},"
            " which `repo-chat deliver` keeps at the agent's last message"
            " delivered".format(branch, ref)
        )
        fix = "restore that ref"
    elif reply is None:
        problem = (
            "has no branch {}, though `repo-chat deliver`"
            " took the agent's messages into it".format(branch)
        )
        fix = "restore the branch"
    else:
        problem = (
            "has the branch {}, which does not build on {},"
            " the agent's last message delivered".format(branch, ref)
        )
        fix = "make the branch build on that ref again"
    return common.ChatError(
        "the user's repository {} {},"
        " so the user's text cannot be told from the agent's:"
        " ask the user to {}, or start another session"
        " with `repo-chat new SLUG`".format(common.clean(user), problem, fix)
    )


def _start(
    user: git.Repository, last: Union[None, str], delivered: str, reply: str
) -> str:
    """Return where the reply still to read starts in the user's repository:
    at last, what the agent last read, where it lies from delivered to reply,
    else at delivered."""
    if (
        last is not None
        and user.commit(last) == last
        and user.contains(last, delivered)
        and user.contains(reply, last)
    ):
        return last
    return delivered


def _shown(repository: git.Repository, base: str, tip: str) -> List[str]:
    """Return the lines showing what changed from base to tip,
    file by file, chat.md first, each after a blank line."""
    found = changes.between(repository, base, tip)
    if not found:
        return ["", _NO_CHANGE]
    lines = []  # type: List[str]
    # A stable sort: the other files keep git's order.
    for _, shown in sorted(found, key=lambda pair: pair[0] != CHAT_FILE):
        lines += [""] + shown
    return lines


def copy(
    project: str, session: str, paths: Sequence[str], target: str
) -> str:
    """Write the files at paths in the session, and those below
    directories there, as the agent last read them,
    from the user's repository, under target with their paths kept;
    overwrite nothing, and return what copy prints."""
    _check_session(session)
    wanted = [_session_path(path) for path in paths]
    project = os.path.realpath(project)
    user = git.Repository(user_repository.linked(project))
    with _repository(project, create=False) as repository:
        tip = repository.session_tip(session)
        repository.fetch(user.path)
        reply = repository.commit(USER_REFS + common.BRANCH_PREFIX + session)
        last = None if reply is None else repository.merge_base(tip, reply)
        if last is None or user.commit(last) != last:
            raise common.ChatError(
                "the user's repository lacks the session {}"
                " as the agent last read it:"
                " the agent's messages are not delivered yet".format(session)
            )
        found = _files_at(user, last, wanted)
    _check_target(target, found)
    os.makedirs(target, exist_ok=True)
    for path, blob in found.items():
        parts = tuple(path.split("/"))
        with files.directory(target, parts[:-1], create=True) as directory:
            files.write_new_file(
                directory, parts[-1], user.output(["cat-file", "blob", blob])
            )
    return "\n".join(
        [
            "Copied from {} as the agent last read it, at commit {},"
            " into {}:".format(session, last[:12], common.clean(target))
        ]
        + [common.clean(path) for path in found]
    )


def _session_path(path: str) -> str:
    """Return a path in the session, as git names it,
    refusing one that could reach outside it."""
    parts = [part for part in path.split("/") if part]
    if path.startswith("/") or not parts or {".", ".."} & set(parts):
        raise common.ChatError(
            "{!r} is not a path in the session: name a file or directory"
            " from the session's top, such as notes/a.md".format(
                common.clean(path)
            )
        )
    return "/".join(parts)


def _files_at(
    user: git.Repository, commit: str, wanted: Sequence[str]
) -> Dict[str, str]:
    """Return the blob of each file at commit that wanted names,
    itself or a directory above it, by its path, in git's order."""
    # In the order given, for Python 3.5.
    found = collections.OrderedDict()  # type: Dict[str, str]
    entries = user.run(["ls-tree", "-r", "-z", "--full-tree", commit])
    listed = []  # type: List[Tuple[str, str, str]]
    for entry in entries.split("\0")[:-1]:
        details, _, path = entry.partition("\t")
        mode, _, blob = details.split(" ")
        listed.append((mode, blob, path))
    for name in wanted:
        matched = False
        for mode, blob, path in listed:
            if path != name and not path.startswith(name + "/"):
                continue
            matched = True
            if mode not in _FILE_MODES:
                raise common.ChatError(
                    "{} in the session is not a regular file:"
                    " copy what is below it, or ask the user"
                    " to make it one".format(common.clean(path))
                )
            found[path] = blob
        if not matched:
            raise common.ChatError(
                "{} is not in the session as the agent last read it:"
                " name a file or directory that read showed".format(
                    common.clean(name)
                )
            )
    return found


def _check_target(target: str, found: Iterable[str]) -> None:
    """Refuse to write where a file is, or through a symlink."""
    if not os.path.isdir(target):
        return
    for path in found:
        parts = tuple(path.split("/"))
        with files.directory(target, parts[:-1]) as directory:
            if (
                directory is not None
                and files.file_type(directory, parts[-1]) is not None
            ):
                raise common.ChatError(
                    "{} is already in {}: copy overwrites nothing;"
                    " move it away or copy elsewhere".format(
                        common.clean(path), common.clean(target)
                    )
                )


def _remove_bundle(project: str, session: str) -> None:
    """Remove the session's bundle, if one is waiting."""
    with files.directory(project, _BUNDLES) as bundles:
        if bundles is not None:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(session + common.BUNDLE_SUFFIX, dir_fd=bundles)
