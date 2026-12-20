# responsibility: A file's change as read shows it:
# each change under the nearest line above it, every line marked.
# |- Lines compare without white space at their ends, such as "\r",
#    and changes of blank lines alone are left out.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import difflib

from typing import List, Sequence, Union

# Internal modules.
from . import common

HEADING = "=== "
HUNK = "@@"
# The marks of the line above a change, a line removed and a line added:
# the text of any line, marked, cannot read as a heading or as a mark.
ABOVE = "  "
REMOVED = "-"
ADDED = "+"


def heading(name: str, notes: Sequence[str] = ()) -> str:
    """Return the line naming a file, with notes such as "new"."""
    line = HEADING + common.clean(name)
    if notes:
        line += " ({})".format(", ".join(notes))
    return line


def file_change(
    name: str, old: Union[None, str], new: Union[None, str]
) -> List[str]:
    """Return the lines showing the change of the text file name
    from old to new, each None where the file is missing."""
    if new is None:
        return [heading(name, ["removed"])]
    notes = [] if old is not None else ["new"]
    lines = hunks(old or "", new)
    if not lines:
        notes.append("blank lines only")
    return [heading(name, notes)] + lines


def hunks(old: str, new: str) -> List[str]:
    """Return the lines showing each change from old to new:
    a line HUNK, the nearest line above it that is not blank,
    then the lines removed and the lines added, each marked."""
    before, after = _lines(old), _lines(new)
    shown = []  # type: List[str]
    for start, end, first, last in _changes(before, after):
        removed = [line for line in before[start:end] if line]
        added = _trimmed(after[first:last])
        if not removed and not added:
            continue
        shown.append(HUNK)
        above = _above(before, start)
        if above:
            shown.append(ABOVE + _clean(above))
        shown.extend(_marked(REMOVED, line) for line in removed)
        shown.extend(_marked(ADDED, line) for line in added)
    return shown


def _lines(text: str) -> List[str]:
    """Return the lines of text without white space at their ends,
    so that a line holding only white space is empty."""
    lines = [line.rstrip() for line in text.split("\n")]
    # After the last newline.
    if not lines[-1]:
        lines.pop()
    return lines


def _changes(before: List[str], after: List[str]) -> List[List[int]]:
    """Return the ranges changed, as [start, end, first, last]
    for before[start:end] becoming after[first:last],
    joining changes with only blank lines between them,
    so that the line above each is one that did not change."""
    matcher = difflib.SequenceMatcher(None, before, after, autojunk=False)
    changes = []  # type: List[List[int]]
    joined = False
    for tag, start, end, first, last in matcher.get_opcodes():
        if tag == "equal":
            joined = not any(before[start:end])
        elif changes and joined:
            changes[-1][1] = end
            changes[-1][3] = last
        else:
            changes.append([start, end, first, last])
            joined = True
    return changes


def _above(lines: List[str], end: int) -> str:
    """Return the nearest line above lines[end] that is not blank,
    or "" if there is none."""
    for index in range(end - 1, -1, -1):
        if lines[index]:
            return lines[index]
    return ""


def _trimmed(lines: List[str]) -> List[str]:
    """Return lines without the blank lines at their edges."""
    kept = [index for index, line in enumerate(lines) if line]
    return lines[kept[0] : kept[-1] + 1] if kept else []


def _marked(mark: str, line: str) -> str:
    return "{} {}".format(mark, _clean(line)) if line else mark


def _clean(line: str) -> str:
    return common.clean(line, keep="\t")
