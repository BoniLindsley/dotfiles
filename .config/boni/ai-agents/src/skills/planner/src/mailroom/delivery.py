# responsibility: The courier, run on the host: `deliver`.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import hashlib
import os
import time
import uuid

from typing import Any, Dict, List, Set, Tuple, Union

# Internal modules.
from . import common, files, host, messages

PLANNER = "planner"


def allowed(sender: str, recipient: str) -> bool:
    """The user with anyone, and the planner with projects."""
    if (sender == common.USER) != (recipient == common.USER):
        return True
    return common.USER not in (sender, recipient) and (
        (sender == PLANNER) != (recipient == PLANNER)
    )


class Log:
    """What was delivered, as the host saw it, out of agents' reach."""

    def __init__(self, home: str) -> None:
        self.started = {}  # type: Dict[str, str]
        self.done = {}  # type: Dict[str, str]
        self._descriptor = os.open(
            os.path.join(home, "log", "deliveries.tsv"),
            os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_CLOEXEC,
            0o600,
        )
        with os.fdopen(os.dup(self._descriptor), "rb") as file:
            data = file.read()
        # A crash may have cut off the last line.
        complete = data.rfind(b"\n") + 1
        if complete != len(data):
            os.ftruncate(self._descriptor, complete)
        for line in data[:complete].decode("utf-8", "replace").split("\n"):
            fields = line.split("\t")
            if len(fields) != 7:
                continue
            if fields[1] == "start":
                self.started[fields[4]] = fields[5]
            elif fields[1] == "done":
                self.done[fields[4]] = fields[5]

    def write(
        self,
        event: str,
        sender: str,
        recipient: str = "",
        base: str = "",
        digest: str = "",
        detail: str = "",
    ) -> None:
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        fields = [
            now, event, sender, recipient, base, digest, common.clean(detail)
        ]
        files.write_all(
            self._descriptor, ("\t".join(fields) + "\n").encode("utf-8")
        )
        os.fsync(self._descriptor)
        if event == "start":
            self.started[base] = digest
        elif event == "done":
            self.done[base] = digest

    def close(self) -> None:
        os.close(self._descriptor)


class Courier:
    """One delivery pass over all mailboxes."""

    def __init__(self, home: str, log: Log) -> None:
        self.home = home
        self.log = log
        self.mailboxes = {}  # type: Dict[str, files.Mailbox]
        self.unusable = set()  # type: Set[str]
        self.reports = []  # type: List[str]
        self.failures = []  # type: List[str]

    def run(self) -> None:
        try:
            self._open_all()
            for sender in sorted(self.mailboxes):
                try:
                    waiting = self._outbox(self.mailboxes[sender])
                except OSError as error:
                    self._fail(sender, str(error))
                    continue
                for name in waiting:
                    # One bad message or mailbox must not stop the others.
                    try:
                        self._process(sender, name)
                    except (OSError, common.MailError) as error:
                        text = "{}: {}".format(name, error)
                        self._fail(sender, text)
        finally:
            for mailbox in self.mailboxes.values():
                mailbox.close()

    def _fail(self, name: str, text: str) -> None:
        self.failures.append(common.clean("{}: {}".format(name, text)))

    def _open_all(self) -> None:
        links = os.path.join(self.home, "maildirs")
        owners = {}  # type: Dict[Tuple[int, int], str]
        for name in sorted(os.listdir(links)):
            if name.startswith("."):
                continue
            if not common.NAME_PATTERN.match(name) or name == common.COURIER:
                self._fail(name, "not a usable mailbox name")
                continue
            fix = ""
            try:
                if name == common.USER:
                    fix = "run mailroom init --user"
                    host.check_user_link(os.path.join(links, name))
                    mailbox = files.Mailbox(self.home, parts=(common.USER,))
                else:
                    project = host.project_of(os.path.join(links, name))
                    fix = "run mailroom init {} in {}".format(name, project)
                    mailbox = files.Mailbox(project)
            except common.MailError as error:
                self.unusable.add(name)
                self._fail(name, str(error))
                continue
            except OSError as error:
                self.unusable.add(name)
                self._fail(
                    name,
                    "no usable mailbox ({}): {}".format(error.strerror, fix),
                )
                continue
            # With two names, one project could send as either.
            found = os.fstat(mailbox.root)
            owner = owners.setdefault((found.st_dev, found.st_ino), name)
            if owner != name:
                mailbox.close()
                self.unusable.add(name)
                self._fail(name, "same mailbox as {}".format(owner))
                continue
            self.mailboxes[name] = mailbox

    def _outbox(self, mailbox: files.Mailbox) -> List[str]:
        directory = mailbox.directory(common.OUTBOX, "new")
        waiting = []
        for name in mailbox.names(common.OUTBOX, "new"):
            try:
                found = os.stat(name, dir_fd=directory, follow_symlinks=False)
            except FileNotFoundError:
                continue
            waiting.append((found.st_mtime_ns, name))
        return [name for _, name in sorted(waiting)]

    def _process(self, sender: str, name: str) -> None:
        mailbox = self.mailboxes[sender]
        directory = mailbox.directory(common.OUTBOX, "new")
        message = None  # type: Union[None, messages.Message]
        try:
            message = messages.parse_message(
                files.read_file(directory, name, common.MAX_MESSAGE), sender
            )
            self._deliver(message)
        except common.Refusal as error:
            self._refuse(sender, name, str(error), message)
            return
        base = common.file_id(sender, message.message_id)
        mailbox.move(
            (common.OUTBOX, "new"), name, (common.SENT, "cur"), base + ":2,S"
        )

    def _deliver(self, message: messages.Message) -> None:
        sender, recipient = message.sender, message.recipient
        if not allowed(sender, recipient):
            raise common.Refusal(
                "mail goes only between the user and agents,"
                " or the planner and projects"
            )
        base = common.file_id(sender, message.message_id)
        digest = message.digest()
        if base in self.log.done:
            if self.log.done[base] != digest:
                raise common.Refusal("its Message-ID was used for other text")
            self.log.write("repeat", sender, recipient, base, digest)
            self.reports.append(
                "{} to {}: {} was delivered before".format(
                    sender, recipient, base
                )
            )
            return
        if recipient in self.unusable:
            raise common.MailError("{} cannot receive now".format(recipient))
        if recipient not in self.mailboxes:
            raise common.Refusal("there is no mailbox {}".format(recipient))
        mailbox = self.mailboxes[recipient]
        started = self.log.started.get(base)
        # A crash may have come after the delivery, before its logging.
        if started is not None and mailbox.received(base):
            if started != digest:
                raise common.Refusal("its Message-ID was used for other text")
        else:
            self.log.write("start", sender, recipient, base, digest)
            mailbox.put("", base, message.to_bytes(), "courier-" + base)
        self.log.write("done", sender, recipient, base, digest)
        self.reports.append("{} to {}: {}".format(sender, recipient, base))

    def _refuse(
        self, sender: str, name: str, reason: str, message: Any
    ) -> None:
        mailbox = self.mailboxes[sender]
        directory = mailbox.directory(common.OUTBOX, "new")
        found = os.stat(name, dir_fd=directory, follow_symlinks=False)
        # The same after a crash, but another when the name is used again,
        # so that each refusal is reported once.
        identity = hashlib.sha256(
            "{}\0{}\0{}".format(name, found.st_ino, found.st_mtime_ns).encode(
                "utf-8", "surrogateescape"
            )
        ).hexdigest()[:32]
        message_id = "<refused-{}@{}>".format(identity, common.DOMAIN)
        base = common.file_id(common.COURIER, message_id)
        shown = common.clean(name)
        if not mailbox.received(base):
            notice = messages.Message(
                sender=common.COURIER,
                recipient=sender,
                subject="Refused: {}".format(shown),
                message_id=message_id,
                in_reply_to=message.message_id if message else "",
                body="{} was not delivered: {}.\n"
                "It is in {}.\n".format(shown, reason, common.REFUSED),
            )
            mailbox.put("", base, notice.to_bytes(), "courier-" + base)
        self.log.write("refused", sender, "", base, "", shown + ": " + reason)
        # Short, so that a name of the greatest length can be moved.
        target = common.base_of(name)[:40] or base
        if mailbox.find_base(target, [(common.REFUSED, "cur")]):
            target = "{}-{}".format(target, uuid.uuid4().hex[:8])
        mailbox.move(
            (common.OUTBOX, "new"),
            name,
            (common.REFUSED, "cur"),
            target + ":2,S",
        )
        self.reports.append(
            "{}: refused {}: {}".format(sender, shown, common.clean(reason))
        )


def deliver() -> Courier:
    home = host.mailroom_home()
    with host.host_lock(home):
        log = Log(home)
        try:
            courier = Courier(home, log)
            courier.run()
        finally:
            log.close()
    return courier
