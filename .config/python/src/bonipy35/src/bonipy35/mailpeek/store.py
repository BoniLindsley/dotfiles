#!/usr/bin/env python3
"""Read message summaries of a maildir, without changing it.

Messages are the files in ``new/`` and ``cur/``.
Only their headers are parsed,
and summaries are cached by message key and file identity,
so a rescan parses only new or changed messages.
"""

# Standard libraries.
import email.errors
import email.header
import email.parser
import email.policy
import email.utils
import os
import threading
import typing
import unicodedata

from typing import Dict, List, Tuple, Union

Summary = typing.NamedTuple(
    "Summary",
    [
        # Path of the message file, which changes when its flags do.
        ("path", str),
        # The unique part of the file name, kept when flags change.
        ("key", str),
        # Either "new" or "cur".
        ("subdir", str),
        # Flag letters, such as "S" for seen and "F" for flagged.
        ("flags", str),
        # Seconds since the epoch, or None without a valid Date header.
        ("date", Union[None, float]),
        ("sender", str),
        ("subject", str),
    ],
)

SUBDIRS = ("new", "cur")

# Separates the key from the flags in a file name, as in "key:2,FS".
_INFO = ":2,"

# A file changes identity when replaced or rewritten.
_Identity = Tuple[int, int, int]


class Cancelled(Exception):
    """A scan was stopped before it finished."""


def is_maildir(path: str) -> bool:
    return all(os.path.isdir(os.path.join(path, name)) for name in SUBDIRS)


def split_name(name: str) -> Tuple[str, str]:
    """The key and flags of a message file name."""
    key, separator, flags = name.partition(_INFO)
    return key, flags if separator else ""


def is_message_name(name: str) -> bool:
    """Whether a file name in ``new/`` or ``cur/`` names a message.

    Readers skip dotfiles,
    which include files of programs such as Vim swap files.
    Editor backup files end with ``~`` instead.
    """
    return not name.startswith(".") and not name.endswith("~")


def read_summary(path: str, *, key: str, subdir: str, flags: str) -> Summary:
    """Parse the headers of a message file."""
    # Malformed headers are kept as they are by the compat32 policy,
    # where the default policy of Python 3.5 can raise on access.
    parser = email.parser.BytesHeaderParser(policy=email.policy.compat32)
    with open(path, "rb") as file:
        message = parser.parse(file)
    date = None  # type: Union[None, float]
    parsed = email.utils.parsedate_tz(str(message.get("Date", "")))
    if parsed is not None:
        date = float(email.utils.mktime_tz(parsed))
    name, address = email.utils.parseaddr(str(message.get("From", "")))
    return Summary(
        path=path,
        key=key,
        subdir=subdir,
        flags=flags,
        date=date,
        sender=_decode(name) or _clean(address),
        subject=_decode(message.get("Subject", "")),
    )


def _decode(value: typing.Any) -> str:
    """A header value as text, decoding encoded words where possible."""
    try:
        text = str(
            email.header.make_header(email.header.decode_header(value))
        )
    except (email.errors.HeaderParseError, LookupError, UnicodeError):
        text = str(value)
    return _clean(text)


def _clean(text: str) -> str:
    """Text safe to draw on one line.

    Folded headers keep line breaks, and malformed bytes may decode
    to surrogates, which curses cannot encode.
    """
    return "".join(
        _REPLACEMENTS.get(unicodedata.category(char), char) for char in text
    )


# Replacements of characters by Unicode category: controls and surrogates.
_REPLACEMENTS = {"Cc": " ", "Cs": "\N{REPLACEMENT CHARACTER}"}


class Store:
    """Summaries of the messages of the maildir at ``path``.

    Scans may run in another thread, but only one at a time.
    """

    def __init__(self, path: str) -> None:
        self.path = path
        self._cache = {}  # type: Dict[str, Tuple[_Identity, Summary]]

    def scan(
        self, stopping: Union[None, threading.Event] = None
    ) -> List[Summary]:
        """Summarise the messages, in no particular order.

        Raise `Cancelled` if ``stopping`` is set before the end,
        and `OSError` if ``new/`` or ``cur/`` cannot be listed.
        Files removed while scanning are left out.
        """
        summaries = []  # type: List[Summary]
        cache = {}  # type: Dict[str, Tuple[_Identity, Summary]]
        for subdir in SUBDIRS:
            directory = os.path.join(self.path, subdir)
            for entry in os.scandir(directory):
                if stopping is not None and stopping.is_set():
                    raise Cancelled()
                summary = self._summarise(entry, subdir=subdir, cache=cache)
                if summary is not None:
                    summaries.append(summary)
        # Messages removed since the last scan leave the cache.
        self._cache = cache
        return summaries

    def _summarise(
        self,
        entry: "os.DirEntry[str]",
        *,
        subdir: str,
        cache: Dict[str, Tuple[_Identity, Summary]]
    ) -> Union[None, Summary]:
        if not is_message_name(entry.name):
            return None
        key, flags = split_name(entry.name)
        try:
            if not entry.is_file():
                return None
            stat = entry.stat()
            identity = (stat.st_ino, stat.st_size, stat.st_mtime_ns)
            cached = self._cache.get(key)
            if cached is not None and cached[0] == identity:
                # Renaming keeps the inode, such as when flags change.
                summary = cached[1]._replace(
                    path=entry.path, subdir=subdir, flags=flags
                )
            else:
                summary = read_summary(
                    entry.path, key=key, subdir=subdir, flags=flags
                )
        except FileNotFoundError:
            # Renamed or removed since listing; a later scan finds it.
            return None
        cache[key] = (identity, summary)
        return summary
