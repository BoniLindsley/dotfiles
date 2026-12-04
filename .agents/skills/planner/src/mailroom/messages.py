# responsibility: Parse, check and write messages.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import email
import email.errors
import email.header
import email.utils
import hashlib
import json
import re

from typing import Dict

# Internal modules.
from . import common

MAX_HEADER = 2000
AGENT_TYPES = ("request", "question", "answer", "report", "cancel")


class Message:
    """A message of the one form that is sent: plain text, one recipient."""

    def __init__(self, **fields: str) -> None:
        self.sender = fields["sender"]
        self.recipient = fields["recipient"]
        self.subject = fields["subject"]
        self.message_id = fields["message_id"]
        self.body = fields["body"]
        self.date = fields.get("date") or email.utils.formatdate()
        self.in_reply_to = fields.get("in_reply_to", "")
        self.references = fields.get("references", "")
        self.agent_type = fields.get("agent_type", "")
        self.agent_ref = fields.get("agent_ref", "")

    def digest(self) -> str:
        """Identify the content, leaving out when it was sent."""
        content = [
            self.recipient,
            self.subject,
            self.in_reply_to,
            self.references,
            self.agent_type,
            self.agent_ref,
            self.body,
        ]
        text = json.dumps(content)
        return hashlib.sha256(text.encode("ascii")).hexdigest()

    def to_bytes(self) -> bytes:
        headers = [
            ("From", common.address_of(self.sender)),
            ("To", common.address_of(self.recipient)),
            ("Date", self.date),
            ("Subject", self.subject),
            ("Message-ID", self.message_id),
            ("In-Reply-To", self.in_reply_to),
            ("References", self.references),
            ("Agent-Type", self.agent_type),
            ("Agent-Ref", self.agent_ref),
            ("MIME-Version", "1.0"),
            ("Content-Type", "text/plain; charset=utf-8"),
            # Not base64, so that files can be read by hand.
            ("Content-Transfer-Encoding", "8bit"),
        ]
        lines = []
        for name, value in headers:
            if not value:
                continue
            if any(ord(character) > 126 for character in value):
                value = email.header.Header(value, "utf-8").encode(
                    maxlinelen=0
                )
            lines.append("{}: {}\n".format(name, value))
        return ("".join(lines) + "\n" + self.body).encode("utf-8")


def normalise_body(data: bytes) -> str:
    if len(data) > common.MAX_BODY:
        raise common.MailError(
            "the body is over {} bytes".format(common.MAX_BODY)
        )
    try:
        body = data.decode("utf-8")
    except UnicodeDecodeError:
        raise common.MailError("the body is not UTF-8 text")
    body = body.replace("\r\n", "\n").replace("\r", "\n")
    if "\0" in body:
        raise common.MailError("the body holds a NUL character")
    if not body.strip():
        raise common.MailError("the body is empty: write it on standard input")
    return body if body.endswith("\n") else body + "\n"


def check_header(name: str, value: str) -> str:
    if len(value) > MAX_HEADER:
        raise common.MailError(
            "{} is over {} characters".format(name, MAX_HEADER)
        )
    if common.clean(value) != value:
        raise common.MailError("{} holds control characters".format(name))
    return value


def decode_header(raw: str) -> str:
    # Bytes outside ASCII come from the parser as surrogates.
    value = raw.encode("utf-8", "surrogateescape").decode("utf-8")
    value = re.sub(r"\r?\n(?=[ \t])", "", value)
    if "=?" in value:
        parts = email.header.decode_header(value)
        value = str(email.header.make_header(parts))
    return value.replace("\t", " ").strip()


def parse_message(data: bytes, sender: str) -> Message:
    """Check a message strictly, and return it as from `sender`."""
    try:
        return _parse_message(data, sender)
    except common.MailError as error:
        raise common.Refusal(str(error))
    except (ValueError, LookupError, email.errors.MessageError):
        raise common.Refusal("the message is malformed")


def _parse_message(data: bytes, sender: str) -> Message:
    parsed = email.message_from_bytes(data)
    headers = {}  # type: Dict[str, str]
    wanted = (
        "to",
        "cc",
        "bcc",
        "date",
        "subject",
        "message-id",
        "in-reply-to",
        "references",
        "agent-type",
        "agent-ref",
        "content-type",
        "content-transfer-encoding",
    )
    for name, raw in parsed.raw_items():
        name = name.lower()
        if name not in wanted:
            continue
        if name in headers:
            raise common.MailError("{} is given twice".format(name))
        headers[name] = check_header(name, decode_header(str(raw)))

    if parsed.is_multipart() or parsed.get_content_type() != "text/plain":
        raise common.MailError("only plain text is delivered")
    charset = (parsed.get_content_charset() or "us-ascii").lower()
    if charset not in ("utf-8", "us-ascii"):
        raise common.MailError("only UTF-8 text is delivered")
    if headers.get("cc") or headers.get("bcc"):
        raise common.MailError("several recipients are not supported")
    recipients = [
        address
        for _, address in email.utils.getaddresses([headers.get("to", "")])
        if address
    ]
    if len(recipients) != 1:
        raise common.MailError("there must be exactly one recipient")
    recipient = common.name_of(recipients[0])

    message_id = headers.get("message-id", "")
    if not common.MESSAGE_ID_PATTERN.match(message_id):
        raise common.MailError("the Message-ID is missing or malformed")
    in_reply_to = headers.get("in-reply-to", "")
    references = headers.get("references", "").split()
    for reference in references + ([in_reply_to] if in_reply_to else []):
        if not common.MESSAGE_ID_PATTERN.match(reference):
            raise common.MailError("In-Reply-To or References is malformed")
    agent_type = headers.get("agent-type", "")
    if agent_type and agent_type not in AGENT_TYPES:
        raise common.MailError("Agent-Type is not a known one")

    body = parsed.get_payload(decode=True)
    # Parsing finds body defects, such as bad base64, so this comes last.
    if parsed.defects or not isinstance(body, bytes):
        raise common.MailError("the message is malformed")
    date = headers.get("date", "")
    if date and email.utils.parsedate_tz(date) is None:
        date = ""
    if any(ord(character) > 126 for character in date):
        date = ""
    return Message(
        sender=sender,
        recipient=recipient,
        subject=headers.get("subject", ""),
        message_id=message_id,
        date=date,
        in_reply_to=in_reply_to,
        references=" ".join(references),
        agent_type=agent_type,
        agent_ref=headers.get("agent-ref", ""),
        body=normalise_body(body),
    )
