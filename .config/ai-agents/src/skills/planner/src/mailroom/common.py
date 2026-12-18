# responsibility: Names, limits and errors shared by mailroom,
# and text made safe for a terminal.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import email.utils
import hashlib
import re
import sys
import unicodedata

from typing import Any

DOMAIN = "agents.invalid"
COURIER = "courier"
# The user's mailbox, in the mailroom home rather than a project.
USER = "user"
USER_LINK = "../" + USER
HINT = "mailroom-name"
MAX_BODY = 256 * 1024
# Headers and a transfer encoding made by hand need room beside the body.
MAX_MESSAGE = 2 * MAX_BODY
OUTBOX, SENT, REFUSED = ".Outbox", ".Sent", ".Refused"
NAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]{0,62}\Z")
MESSAGE_ID_PATTERN = re.compile(r"<[!-;=?A-~]{1,200}@[A-Za-z0-9.-]{1,100}>\Z")

# Unicode general categories, as unicodedata.category names them.
_UNSAFE_CATEGORIES = frozenset(
    (
        "Cc",  # Control, such as escape and newline.
        "Cs",  # Surrogate, as from bytes that are not UTF-8.
        "Zl",  # Line separator.
        "Zp",  # Paragraph separator.
    )
)
# Bidirectional controls can make text display as something else.
_BIDI = frozenset(
    "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e"
    "\u2066\u2067\u2068\u2069"
)


class MailError(Exception):
    """Something the caller can fix, as its text says."""


class Refusal(Exception):
    """A message the courier does not deliver, with the reason."""


def clean(text: str, keep: str = "") -> str:
    """Replace characters that could control a terminal."""
    return "".join(
        character
        if character in keep
        or (
            unicodedata.category(character) not in _UNSAFE_CATEGORIES
            and character not in _BIDI
        )
        else "\ufffd"  # Replacement character.
        for character in text
    )


def write_text(text: str, stream: Any = None) -> None:
    stream = sys.stdout if stream is None else stream
    # The locale may be ASCII, where Python 3.5 would fail on other text.
    if hasattr(stream, "buffer"):
        stream.flush()
        stream.buffer.write(text.encode("utf-8", "replace"))
        stream.buffer.flush()
    else:
        stream.write(text)


def address_of(name: str) -> str:
    return "{}@{}".format(name, DOMAIN)


def name_of(address: str) -> str:
    """Return the name in an address, given with or without the domain."""
    address = email.utils.parseaddr(address)[1] or address
    if address.endswith("@" + DOMAIN):
        address = address[: -len(DOMAIN) - 1]
    if not NAME_PATTERN.match(address):
        raise MailError(
            "bad address {!r}: use a name such as flipbot".format(
                clean(address)
            )
        )
    return address


def file_id(sender: str, message_id: str) -> str:
    # With the sender, so that one cannot suppress another's mail.
    text = "{}\0{}".format(sender, message_id)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def base_of(filename: str) -> str:
    return filename.split(":", 1)[0]
