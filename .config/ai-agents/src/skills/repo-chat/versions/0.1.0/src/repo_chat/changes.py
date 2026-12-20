# responsibility: Changes between commits as read shows them, file by file:
# each change under the nearest line above it, every line marked.
# |- Lines compare without white space at their ends, such as "\r",
#    and changes of blank lines alone are left out.
# |- A file that is not text shows by its heading alone.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import difflib

from typing import List, Sequence, Tuple, Union

# Internal modules.
from . import common, git

HEADING = "=== "
HUNK = "@@"
# The marks of the line above a change, a line removed and a line added:
# the text of any line, marked, cannot read as a heading or as a mark.
ABOVE = "  "
REMOVED = "-"
ADDED = "+"
# The most bytes of a file that read shows.
TEXT_LIMIT = 1024 * 1024

# The mode of a file missing on one side, as git diff-tree shows it,
# and those of a regular file.
_MISSING = "000000"
_REGULAR = ("100644", "100755")


def between(
    repository: git.Repository, base: str, tip: str
) -> List[Tuple[str, List[str]]]:
    """Return each file changed in the repository from commit base to tip,
    in git's order, with the lines showing its change."""
    fields = repository.run(
        ["diff-tree", "-r", "-z", "--no-renames", base, tip]
    ).split("\0")
    found = []  # type: List[Tuple[str, List[str]]]
    for status, name in zip(fields[0::2], fields[1::2]):
        # As ":OLD_MODE NEW_MODE OLD_BLOB NEW_BLOB STATUS".
        old_mode, new_mode, old_blob, new_blob = status[1:].split(" ")[:4]
        if old_blob == new_blob:
            # Its mode alone changed, which the chat does not need.
            continue
        lines = _change(
            repository, name, (old_mode, old_blob), (new_mode, new_blob)
        )
        found.append((name, lines))
    return found


def _change(
    repository: git.Repository,
    name: str,
    old: Tuple[str, str],
    new: Tuple[str, str],
) -> List[str]:
    """Return the lines showing the change of the file name,
    from old to new, each as its mode and blob."""
    if new[0] == _MISSING:
        return file_change(name, "", None)
    added = old[0] == _MISSING
    new_text, why = _text(repository, *new)
    if new_text is None:
        return [heading(name, (["new"] if added else []) + [why])]
    if added:
        return file_change(name, None, new_text)
    old_text, why = _text(repository, *old)
    if old_text is None:
        return file_change(name, "", new_text, ["was " + why])
    return file_change(name, old_text, new_text)


def _text(
    repository: git.Repository, mode: str, blob: str
) -> Tuple[Union[None, str], str]:
    """Return the text of a file of that mode and blob,
    or None and why it is not shown."""
    if mode not in _REGULAR:
        return None, "not a regular file"
    size = int(repository.run(["cat-file", "-s", blob]))
    if size > TEXT_LIMIT:
        return None, "too long to show: {} bytes".format(size)
    try:
        text = repository.output(["cat-file", "blob", blob]).decode("utf-8")
    except UnicodeDecodeError:
        text = "\0"
    if "\0" in text:
        return None, "not text: {} bytes".format(size)
    return text, ""


def heading(name: str, notes: Sequence[str] = ()) -> str:
    """Return the line naming a file, with notes such as "new"."""
    line = HEADING + common.clean(name)
    if notes:
        line += " ({})".format(", ".join(notes))
    return line


def file_change(
    name: str,
    old: Union[None, str],
    new: Union[None, str],
    notes: Sequence[str] = (),
) -> List[str]:
    """Return the lines showing the change of the text file name
    from old to new, each None where the file is missing,
    with notes for its heading."""
    if new is None:
        return [heading(name, ["removed"])]
    shown = ([] if old is not None else ["new"]) + list(notes)
    lines = hunks(old or "", new)
    if not lines:
        shown.append("blank lines only")
    return [heading(name, shown)] + lines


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
