# responsibility: Report a record's open work as JSON, for a host's scripts,
# from a snapshot of its files, running no git.
# |- Refuses only what it cannot read: broken fixed lines of an entry,
#    a missing or doubled version line, another version, unsafe files.
# |- Text from the index is the agent's, to display, never to parse.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import json
import os
import re
import shutil
import tempfile

from typing import Dict, List, Tuple, Union

# Internal modules.
from . import checks
from . import layout
from . import snapshot

FORMAT = 1
# Characters of a text field, and problems listed.
TEXT_LIMIT = 1000
PROBLEMS_LIMIT = 100

# Statuses reported, of the types reported.
REPORTED = {
    "O": ("proposed", "active", "paused", "long-term"),
    "T": ("todo", "in_progress", "blocked"),
    "D": ("proposed", "awaiting_user", "deferred"),
}
TYPES = {"O": "objective", "T": "task", "D": "decision"}
# Statuses that meet a task's dependency on an entry, besides finished.
MEETS = {"D": ("accepted",), "C": ("active",), "A": ("holds",)}

# Bullets of the index's ## Status read, by the field they fill.
BULLETS = (
    ("current_task", "Current task"),
    ("blockers", "Blockers"),
    ("waiting_on_the_user", "Waiting on the user"),
)

_ENTRY_ID = re.compile(r"(?<![\w:-])OR-[OTDCA][0-9]{3,}\b")
_VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")

Json = Union[None, str, List[str], Dict[str, object]]


class Broken(layout.RecordError):
    """What the report is built from is not in the record's format."""

    exit_status = 3


class OtherVersion(layout.RecordError):
    """The record follows another version than this helper's."""

    exit_status = 4


def _limited(text: str) -> str:
    if len(text) <= TEXT_LIMIT:
        return text
    return text[: TEXT_LIMIT - 3] + "..."


def _header(entry: layout.Entry, key: str) -> Union[None, str]:
    """The value of a key in the entry's header, if it has one."""
    for line in entry.lines[1:]:
        if line == "---" or not line:
            break
        if line.startswith(key + ": "):
            return line[len(key) + 2 :]
    return None


def _meets(entry: Union[None, layout.Entry]) -> bool:
    if entry is None:
        return False
    return entry.status in layout.FINISHED or entry.status in MEETS.get(
        entry.type, ()
    )


def _entries(entries: List[layout.Entry]) -> List[Dict[str, Json]]:
    by_id = {entry.id: entry for entry in entries}
    rows = []  # type: List[Tuple[int, int, Dict[str, Json]]]
    for entry in entries:
        if entry.status not in REPORTED.get(entry.type, ()):
            continue
        row = {
            "id": entry.id,
            "type": TYPES[entry.type],
            "status": entry.status,
            "summary": _limited(entry.summary),
        }  # type: Dict[str, Json]
        if entry.type == "T":
            row["objective"] = entry.objective
            text = _header(entry, "depends")
            if text is not None:
                # As written, to display: items outside the record,
                # such as a review, are words, not entries to look up.
                row["depends"] = _limited(text)
            depends = _ENTRY_ID.findall(text or "")
            blocked_by = []  # type: List[str]
            for entry_id in depends:
                if entry_id not in blocked_by and not _meets(
                    by_id.get(entry_id)
                ):
                    blocked_by.append(entry_id)
            row["blocked_by"] = blocked_by
        if entry.status == "deferred":
            revisit = _header(entry, "revisit")
            row["revisit"] = None if revisit is None else _limited(revisit)
        # By number, as OR-T999 comes before OR-T1000.
        rows.append(("OTD".index(entry.type), int(entry.id[4:]), row))
    return [row for _, _, row in sorted(rows, key=lambda row: row[:2])]


def _index_text(index: List[str]) -> Dict[str, Json]:
    """The index's fields to display, each None where it has none."""
    found = {}  # type: Dict[str, List[str]]
    section = ""
    bullet = ""
    for line in index:
        if line.startswith("#"):
            section = line
            bullet = ""
            if section == "### Next action":
                found["next_action"] = []
        elif section == "## Status":
            if line.startswith("  ") and bullet:
                found[bullet].append(line.strip())
                continue
            bullet = ""
            for key, label in BULLETS:
                prefix = "- %s:" % label
                if line.startswith(prefix):
                    bullet = key
                    found[key] = [line[len(prefix) :].strip()]
        elif section == "### Next action":
            found["next_action"].append(line)
    text = {}  # type: Dict[str, Json]
    for key in [key for key, _ in BULLETS] + ["next_action"]:
        lines = found.get(key)
        text[key] = None if lines is None else _limited(
            "\n".join(lines).strip()
        )
    return text


def _version(index: List[str]) -> str:
    named = checks.named_versions(index)
    if len(named) != 1 or not _VERSION.match(named[0]):
        raise Broken(
            "OBJECTIVES.md: no single version line, such as "
            '"Follows the objectives-record skill, version %s."'
            % layout.VERSION
        )
    if named[0] != layout.VERSION:
        raise OtherVersion(
            "OBJECTIVES.md: version %s; this helper is %s"
            % (named[0], layout.VERSION)
        )
    return named[0]


def report(record: str) -> Dict[str, Json]:
    """The status of the record in the directory, a snapshot's or other."""
    try:
        index = layout.read_lines(os.path.join(record, "OBJECTIVES.md"))
        version = _version(index)
        entries = layout.read_entries(record)
        broken = checks.fixed_lines(entries)
        if broken:
            raise Broken(
                "fixed lines not in their form:\n"
                + "\n".join(layout.shown(line) for line in broken)
            )
        problems = checks.problems_without_git(record)
    except UnicodeDecodeError as error:
        raise snapshot.Unreadable("not UTF-8: %s" % error) from None
    except OSError as error:
        raise snapshot.Unreadable(
            "%s: %s"
            % (
                layout.shown(
                    os.path.relpath(error.filename or record, record)
                ),
                error.strerror or error,
            )
        ) from None
    return {
        "format": FORMAT,
        "version": version,
        "entries": _entries(entries),
        "index": _index_text(index),
        "problems": [
            _limited(problem) for problem in problems[:PROBLEMS_LIMIT]
        ],
        "problems_total": len(problems),
    }


def run(record: str) -> str:
    """The status report of the record's objectives/ directory, as JSON."""
    try:
        target = tempfile.mkdtemp(prefix="record-status-")
        try:
            snapshot.take(record, target)
            found = report(target)
        finally:
            shutil.rmtree(target)
    except OSError as error:
        # The host's own side, such as a full temporary directory.
        raise layout.RecordError("cannot copy the record: %s" % error)
    return json.dumps(found, indent=2, sort_keys=True) + "\n"
