# responsibility: Names, errors and checks shared by repo-chat,
# and text made safe for a terminal.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import re
import sys
import unicodedata

from typing import Any, Union

# The form of the name of a user's repository, as of mailroom's mailboxes.
# bin/repo-chat, the launcher, checks the same.
NAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]{0,62}\Z")

# The form of a session's name: a slug, then the date it started in UTC,
# so that git completes a branch's name from the slug.
# It names the session's branch, chat/NAME, and its bundle, NAME.bundle.
SESSION_PATTERN = re.compile(
    r"[a-z0-9][a-z0-9-]{0,62}-[0-9]{4}-[0-9]{2}-[0-9]{2}\Z"
)
# A session's branch, in both repositories, is this prefix and its name.
BRANCH_PREFIX = "chat/"
BUNDLE_SUFFIX = ".bundle"
# The email of the agent's commits, which find the agent's messages.
AGENT_EMAIL = "agent@repo-chat.invalid"
# The most a bundle may hold: chat text is small,
# but files beside chat.md may not be.
BUNDLE_LIMIT = 16 * 1024 * 1024

# The chat's directory below a project, and what init makes in it:
# the link to the user's repository,
# and the directories of the agent's repository and of its bundles.
CHAT = (".meta", "repo-chat")
USER = "user"
AGENT = "agent"
BUNDLES = "bundles"

# Files that container engines make in their containers:
# Docker's, then Podman's.
_CONTAINER_MARKERS = ("/.dockerenv", "/run/.containerenv")

# Unicode general categories, as unicodedata.category names them.
_UNSAFE_CATEGORIES = frozenset(
    (
        "Cc",  # Control, such as escape and newline.
        "Cs",  # Surrogate, as from bytes that are not UTF-8.
        "Zl",  # Line separator.
        "Zp",  # Paragraph separator.
    )
)
# Bidirectional controls can make text display as something else:
# the Arabic letter mark, the left-to-right and right-to-left marks,
# embeddings and overrides, then isolates.
# Written as escapes, as they are invisible.
_BIDI = frozenset(
    "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e"
    "\u2066\u2067\u2068\u2069"
)


class ChatError(Exception):
    """Something the caller can fix, as its text says."""


def in_container() -> bool:
    return any(os.path.exists(marker) for marker in _CONTAINER_MARKERS)


def worktree_top(directory: str) -> Union[None, str]:
    """Return the top of the git worktree that directory is in,
    itself or the nearest directory above it with a .git;
    None if there is none.
    Found by .git alone: git run in a project on the host
    would obey configuration that agents can write."""
    while not os.path.lexists(os.path.join(directory, ".git")):
        parent = os.path.dirname(directory)
        if parent == directory:
            return None
        directory = parent
    return directory


def clean(text: str, keep: str = "") -> str:
    """Replace characters that could control a terminal."""
    return "".join(
        character
        if character in keep
        or (
            unicodedata.category(character) not in _UNSAFE_CATEGORIES
            and character not in _BIDI
        )
        else "�"  # Replacement character.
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
