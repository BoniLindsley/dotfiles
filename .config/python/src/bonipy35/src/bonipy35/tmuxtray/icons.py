#!/usr/bin/env python3
"""Read icons from the names of entries in a tray directory.

An entry named `<order>_<icon>.bonipy.tray` shows `<icon>`,
the text between the first underscore and the suffix.
"""

# Standard libraries.
import os
import pathlib

from typing import Iterable, Union

SUFFIX = ".bonipy.tray"

# tmux 2.3 splits commands at `;` even in quotes,
# and interprets the others in double quotes.
_IGNORED_CHARACTERS = frozenset(';"\\$')


def parse_icon(name: str) -> Union[None, str]:
    """Return the icon text of an entry's name, or `None` if it has none.

    `#` is kept, so that names can style the tray with `#[style]`.
    """
    if name.startswith(".") or not name.endswith(SUFFIX):
        return None
    # Also rejects undecodable bytes, which are surrogates.
    if not name.isprintable() or not _IGNORED_CHARACTERS.isdisjoint(name):
        return None
    _, _, icon = name[: -len(SUFFIX)].partition("_")
    return icon or None


def render(names: Iterable[str]) -> str:
    """Join the icon texts of names in the order of the names."""
    icons = (parse_icon(name) for name in sorted(names))
    return " ".join(icon for icon in icons if icon is not None)


def render_directory(directory: pathlib.Path) -> str:
    """Render the names in a directory, raising `OSError` if unreadable."""
    return render(os.listdir(str(directory)))
