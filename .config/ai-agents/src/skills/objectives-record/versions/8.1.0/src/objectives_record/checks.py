# responsibility: Report entries, logs and index not in the record's format.
# |- Only what a script can check; the rest is read by the agent.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import glob
import os
import re

from typing import Dict, List, Tuple

# Internal modules.
from . import commits
from . import layout

INDEX_LIMIT = 4000

_ID_RANGE = re.compile(r"\bOR-[A-Z]{1,2}[0-9]+ to OR-[A-Z]{1,2}[0-9]+\b")
_LOG_LINE = re.compile(r"^(- |# Log: |$)")
_VERSION_LINE = re.compile(
    r"^Follows the objectives-record skill, version ([0-9.]*)\.$"
)
_HANDOFF_ID = re.compile(r"(^|[^\w:-])(OR-[OTDCA][0-9]+)")
# Words that look like stable IDs, to report those of the wrong length,
# which layout.COMMIT_ID, bounded, does not match.
_COMMIT_WORD = re.compile(r"\bcommit_[a-z]+\b")
# An entry ID in the log, not another record's such as `flipbot:OR-D040`.
_LOG_ENTRY_ID = re.compile(r"(?<![\w:-])OR-[OTDCA][0-9]+\b")
# A record ID of the form before 8.0.0: type letters, "-" and digits,
# not another record's such as `flipbot:D-040`, clear by its project's name,
# and of three digits or more, not a skill's decision such as "D-27".
_OLD_FORM_ID = re.compile(r"(?<![\w:-])(?:[OTDCA]|AC)-[0-9]{3,}\b")
# A word in the namespace with a digit, to report the ill-formed,
# such as OR-T53, flipbot:OR-T53 or OR-X012;
# OR-T alone is a prefix, not an ID.
_NAMESPACE_WORD = re.compile(r"(?<![\w-])OR-[A-Za-z]*[0-9][A-Za-z0-9]*")
_RECORD_ID = re.compile(r"^OR-(?:[OTDCA]|AC)[0-9]{3,}$")
# A log line marking a cited commit as dropped from the code branches.
_DROPPED = re.compile(r"^- (commit_[k-z]{16}) dropped: ")


def fixed_lines(entries: List[layout.Entry]) -> List[str]:
    """Entries' fixed lines missing or not in their form,
    as path:line: text, with a status of the entry's type.
    """
    found = []
    for entry in entries:
        statuses = layout.STATUSES.get(
            entry.type, tuple(layout.OPEN | layout.FINISHED)
        )
        for number in range(1, 6 if entry.type == "T" else 5):
            line = entry.line(number)
            if number == 1:
                good = line == "---"
            elif number == 2:
                good = line == "id: " + entry.name
            elif number == 3:
                good = (
                    line.startswith("status: ")
                    and line[len("status: ") :] in statuses
                )
            elif number == 4:
                good = re.match(r"^summary: .", line) is not None
            else:
                good = (
                    re.match(r"^objective: OR-O[0-9]{3,}$", line) is not None
                )
            if not good:
                found.append(
                    "entries/%s.md:%d: %s"
                    % (
                        entry.name,
                        number,
                        line if number <= len(entry.lines) else "(missing)",
                    )
                )
    return found


def _objectives_without_files(
    record: str, entries: List[layout.Entry]
) -> List[str]:
    objectives = set()
    for entry in entries:
        if entry.type == "T":
            for line in entry.lines:
                if line.startswith("objective: "):
                    objectives.add(line[len("objective: ") :].strip())
    return [
        "entries: objective %s has no file" % objective
        for objective in sorted(objectives)
        if not os.path.isfile(
            os.path.join(record, "entries", objective + ".md")
        )
    ]


def _id_ranges(record: str) -> List[str]:
    found = []
    for path in layout.text_files(record):
        full_path = os.path.join(record, path)
        if not os.path.isfile(full_path):
            continue
        for number, line in enumerate(layout.read_lines(full_path), 1):
            if _ID_RANGE.search(line):
                found.append("%s:%d:%s  (ID range)" % (path, number, line))
    return found


def _other_forms(record: str, entries: List[layout.Entry]) -> List[str]:
    """Entry files and IDs not in the form OR-, type letters, number."""
    found = [
        "entries/%s.md  (not an entry ID such as OR-T053)" % entry.name
        for entry in entries
        if not entry.type
    ]
    for path, number, word in layout.search(record, _OLD_FORM_ID):
        found.append(
            "%s:%d:%s  (old form: now OR-%s)"
            % (path, number, word, word.replace("-", ""))
        )
    for path, number, word in layout.search(record, _NAMESPACE_WORD):
        if not _RECORD_ID.match(word):
            found.append(
                "%s:%d:%s  (not an ID such as OR-T053 or OR-AC020)"
                % (path, number, word)
            )
    return found


def _log_lines(record: str) -> List[str]:
    found = []
    for full_path in sorted(glob.glob(os.path.join(record, "log", "*.md"))):
        path = os.path.relpath(full_path, record)
        for number, line in enumerate(layout.read_lines(full_path), 1):
            if not _LOG_LINE.match(line):
                found.append(
                    "%s:%d:%s  (log line format)" % (path, number, line)
                )
    return found


def _log_ids_without_entries(
    record: str, entries: List[layout.Entry]
) -> List[str]:
    """Log lines naming an entry ID that has no file and was not renamed."""
    known = {entry.name for entry in entries}
    known.update(layout.renamed_ids(record))
    found = []
    for full_path in sorted(glob.glob(os.path.join(record, "log", "*.md"))):
        path = os.path.relpath(full_path, record)
        for number, line in enumerate(layout.read_lines(full_path), 1):
            for match in _LOG_ENTRY_ID.finditer(line):
                if match.group(0) not in known:
                    found.append(
                        "%s:%d:%s  (no entry has this ID)"
                        % (path, number, match.group(0))
                    )
    return found


def named_versions(index: List[str]) -> List[str]:
    """The versions the index's version lines name, in order."""
    return [
        match.group(1)
        for match in map(_VERSION_LINE.match, index)
        if match is not None
    ]


def _version(index: List[str], version: str) -> List[str]:
    named = "\n".join(named_versions(index))
    if named and named == version:
        return []
    return [
        "OBJECTIVES.md: version %s, record %s  (versions differ)"
        % (named or "line missing", version)
    ]


def _index_size(index: List[str]) -> List[str]:
    counting = False
    size = 0
    for line in index:
        if line.startswith("## Status"):
            counting = True
        if line.startswith("## Artifacts"):
            counting = False
        if counting:
            size += len(line) + 1
    if size <= INDEX_LIMIT:
        return []
    return [
        "OBJECTIVES.md: Status to Handoff has %d characters, over %d"
        % (size, INDEX_LIMIT)
    ]


def _finished_handoff_items(
    index: List[str], entries: List[layout.Entry]
) -> List[str]:
    statuses = {
        entry.id: entry.status for entry in entries
    }  # type: Dict[str, str]
    found = []

    def flush(item: str, start: int) -> None:
        named = live = 0
        rest = item
        while True:
            match = _HANDOFF_ID.search(rest)
            if match is None:
                break
            named += 1
            if statuses.get(match.group(2)) in layout.OPEN:
                live += 1
            rest = rest[match.end() :]
        if named and not live:
            found.append(
                "OBJECTIVES.md:%d: %s...  "
                "(Handoff item names only finished entries)"
                % (start, item[:60])
            )

    in_handoff = False
    item = ""
    start = 0
    for number, line in enumerate(index, 1):
        if line.startswith("#"):
            if item:
                flush(item, start)
                item = ""
            in_handoff = line.startswith("### Handoff")
        elif in_handoff and line.startswith("- "):
            if item:
                flush(item, start)
            item = line
            start = number
        elif in_handoff and line.startswith("  "):
            item += " " + line
    if item:
        flush(item, start)
    return found


def _dropped(record: str) -> Dict[str, Tuple[str, int]]:
    """Stable IDs the log marks dropped, with their first such line."""
    found = {}  # type: Dict[str, Tuple[str, int]]
    for full_path in sorted(glob.glob(os.path.join(record, "log", "*.md"))):
        path = os.path.relpath(full_path, record)
        for number, line in enumerate(layout.read_lines(full_path), 1):
            match = _DROPPED.match(line)
            if match is not None:
                found.setdefault(match.group(1), (path, number))
    return found


def _commit_words(record: str) -> List[str]:
    return [
        "%s:%d:%s  (not a stable ID: commit_ and 16 letters k to z)"
        % (path, number, word)
        for path, number, word in layout.search(record, _COMMIT_WORD)
        if not layout.COMMIT_ID.fullmatch(word)
    ]


def _cited_commits(record: str) -> List[str]:
    """Problems with cited commits, from the git repository."""
    found = []  # type: List[str]
    cited = layout.search(record, layout.COMMIT_ID)
    if not cited and not commits.has_notes(record):
        return found
    if not commits.has_rewrite_ref(record):
        found.append(
            "git: notes.rewriteRef lacks %s (record cite sets it)"
            % commits.NOTES_REF
        )
    known = commits.known_ids(record)
    dropped = _dropped(record)
    for stable_id, (path, number) in sorted(dropped.items()):
        if stable_id in known:
            found.append(
                "%s:%d:%s  (marked dropped, but a code branch has it)"
                % (path, number, stable_id)
            )
    for path, number, stable_id in cited:
        if stable_id not in known and stable_id not in dropped:
            found.append(
                "%s:%d:%s  (no commit on a code branch has this ID)"
                % (path, number, stable_id)
            )
    return found


def problems(record: str, version: str = layout.VERSION) -> List[str]:
    return problems_without_git(record, version) + _cited_commits(record)


def problems_without_git(
    record: str, version: str = layout.VERSION
) -> List[str]:
    """What `problems` reports from the record's files alone."""
    entries = layout.read_entries(record)
    index = layout.read_lines(os.path.join(record, "OBJECTIVES.md"))
    return (
        fixed_lines(entries)
        + _objectives_without_files(record, entries)
        + _other_forms(record, entries)
        + _id_ranges(record)
        + _log_lines(record)
        + _log_ids_without_entries(record, entries)
        + _version(index, version)
        + _index_size(index)
        + _finished_handoff_items(index, entries)
        + _commit_words(record)
    )
