#!/usr/bin/env python3
"""Folders of a Maildir++ maildir and their message counts.

The root maildir is the inbox.
Its subfolders are maildirs in directories such as ``.Archive.2025``,
with ``.`` between levels and names in IMAP's modified UTF-7.
Counts come from file names alone, without reading messages.
"""

# Standard libraries.
import base64
import binascii
import os
import threading
import typing

from typing import List, Tuple, Union

# Internal modules.
from . import store

Folder = typing.NamedTuple(
    "Folder",
    [
        # Shown name, with "/" between levels, such as "Archive/2025".
        ("name", str),
        # The maildir of the folder.
        ("path", str),
        # Messages in new/, or in cur/ without the seen flag.
        ("unread", int),
        ("total", int),
    ],
)

INBOX = "Inbox"


def decode_name(encoded: str) -> str:
    """A name in modified UTF-7, as in RFC 3501 5.1.3, decoded.

    Names that are not valid modified UTF-7 are kept as they are.
    """
    decoded = []  # type: List[str]
    position = 0
    while True:
        start = encoded.find("&", position)
        if start < 0:
            decoded.append(encoded[position:])
            return "".join(decoded)
        end = encoded.find("-", start)
        if end < 0:
            return encoded
        decoded.append(encoded[position:start])
        chunk = encoded[start + 1 : end]
        if chunk:
            # Modified base64 has "," for "/" and no padding.
            padded = chunk.replace(",", "/") + "=" * (-len(chunk) % 4)
            try:
                data = base64.b64decode(padded, validate=True)
                decoded.append(data.decode("utf-16-be"))
            except (binascii.Error, UnicodeDecodeError):
                return encoded
        else:
            decoded.append("&")
        position = end + 1


def is_folder_name(name: str) -> bool:
    """Whether a directory name in the root can name a subfolder."""
    return name.startswith(".") and name not in (".", "..")


def folder_name(directory: str) -> str:
    """The shown name of a subfolder directory, such as ``.A.B``."""
    return "/".join(decode_name(part) for part in directory[1:].split("."))


def list_folders(root: str) -> List[Tuple[str, str]]:
    """Shown names and paths of the inbox and its subfolders.

    The inbox comes first, then subfolders by name.
    Dot-directories that are not maildirs are left out.
    """
    subfolders = []  # type: List[Tuple[str, str]]
    for entry in os.scandir(root):
        if is_folder_name(entry.name) and store.is_maildir(entry.path):
            subfolders.append((folder_name(entry.name), entry.path))
    subfolders.sort(key=lambda folder: (folder[0].casefold(), folder[0]))
    return [(INBOX, root)] + subfolders


def has_subfolders(root: str) -> bool:
    return len(list_folders(root)) > 1


def count(path: str) -> Tuple[int, int]:
    """Unread and total messages of a maildir."""
    unread = total = 0
    for subdir in store.SUBDIRS:
        for entry in os.scandir(os.path.join(path, subdir)):
            if not store.is_message_name(entry.name) or not entry.is_file():
                continue
            total += 1
            _, flags = store.split_name(entry.name)
            if subdir == "new" or "S" not in flags:
                unread += 1
    return unread, total


class Folders:
    """The folders of the Maildir++ maildir at ``root``."""

    def __init__(self, root: str) -> None:
        self.root = root

    def scan(
        self, stopping: Union[None, threading.Event] = None
    ) -> List[Folder]:
        """Count the messages of each folder.

        Raise `store.Cancelled` if ``stopping`` is set before the end,
        and `OSError` if a folder cannot be listed.
        Folders removed while scanning are left out.
        """
        folders = []  # type: List[Folder]
        for name, path in list_folders(self.root):
            if stopping is not None and stopping.is_set():
                raise store.Cancelled()
            try:
                unread, total = count(path)
            except FileNotFoundError:
                continue
            folders.append(
                Folder(name=name, path=path, unread=unread, total=total)
            )
        return folders
