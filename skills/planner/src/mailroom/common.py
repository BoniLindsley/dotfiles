# responsibility: Names, limits and errors shared by mailroom,
# and text made safe for a terminal.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import re
import sys
import unicodedata

from typing import Any

COURIER = "courier"
HINT = "mailroom-name"
OUTBOX, SENT, REFUSED = ".Outbox", ".Sent", ".Refused"
NAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]{0,62}\Z")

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


def base_of(filename: str) -> str:
    return filename.split(":", 1)[0]
