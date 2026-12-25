# responsibility: Find a record, and read its entries, logs and IDs.
# |- Entries start with fixed lines, read by position:
# |- `---`, `id:`, `status:`, `summary:`, and for tasks `objective:`.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import glob
import os
import re
import subprocess

from typing import List, Pattern, Tuple

# This file is versions/<version>/src/objectives_record/layout.py.
VERSION = os.path.basename(
    os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
)

# The statuses of each type of entry, by the first letter of its ID.
STATUSES = {
    "O": (
        "proposed",
        "active",
        "paused",
        "long-term",
        "completed",
        "cancelled",
    ),
    "T": ("todo", "in_progress", "blocked", "done", "cancelled"),
    "D": (
        "proposed",
        "awaiting_user",
        "accepted",
        "rejected",
        "deferred",
        "superseded",
    ),
    "C": ("active", "retired"),
    "A": ("unverified", "holds", "failed", "retired"),
}
# Accepted decisions and active constraints still apply,
# so they stay listed.
OPEN = frozenset(
    (
        "proposed",
        "active",
        "paused",
        "long-term",
        "todo",
        "in_progress",
        "blocked",
        "awaiting_user",
        "accepted",
        "deferred",
        "holds",
        "unverified",
    )
)
FINISHED = frozenset(
    (
        "completed",
        "cancelled",
        "done",
        "rejected",
        "superseded",
        "retired",
        "failed",
    )
)

COMMIT_ID = re.compile(r"\bcommit_[k-z]{16}\b")

# Every record ID is in this namespace, then its type's letters,
# so that it is never mistaken for a project's or a skill's own IDs.
NAMESPACE = "OR-"
# The prefixes `next` takes: entry types, and acceptance criteria.
PREFIXES = tuple(NAMESPACE + kind for kind in STATUSES) + (NAMESPACE + "AC",)
# An entry's ID: the namespace, its type's letter, three digits or more.
ENTRY_ID = re.compile(r"^%s([OTDCA])[0-9]{3,}$" % re.escape(NAMESPACE))


def entry_type(entry_id: str) -> str:
    """The type letter of an entry ID, such as T; empty if not one."""
    match = ENTRY_ID.match(entry_id)
    return match.group(1) if match is not None else ""


class RecordError(Exception):
    """A problem to report to the user, without a traceback."""

    exit_status = 1


def shown(text: str, breaks: bool = False) -> str:
    """The text with characters that are not printable escaped,
    line breaks too unless `breaks`, so that a name cannot pass
    for another line or a terminal's control sequence.
    """
    if breaks:
        return "\n".join(shown(line) for line in text.split("\n"))
    return "".join(
        character if character.isprintable() else ascii(character)[1:-1]
        for character in text
    )


def read_lines(path: str) -> List[str]:
    with open(path, encoding="utf-8") as file:
        lines = file.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def write_lines(path: str, lines: List[str]) -> None:
    with open(path, "w", encoding="utf-8") as file:
        file.write("".join(line + "\n" for line in lines))


class Entry:
    """An entry file, read by the positions of its fixed lines."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.name = os.path.basename(path)[: -len(".md")]
        self.lines = read_lines(path)

    def line(self, number: int) -> str:
        if number > len(self.lines):
            return ""
        return self.lines[number - 1]

    @property
    def id(self) -> str:  # pylint: disable=invalid-name
        return self.line(2)[len("id: ") :]

    @property
    def type(self) -> str:
        """The type letter of the ID in the file's name, if it is one."""
        return entry_type(self.name)

    @property
    def status(self) -> str:
        return self.line(3)[len("status: ") :]

    @property
    def summary(self) -> str:
        return self.line(4)[len("summary: ") :]

    @property
    def objective(self) -> str:
        line = self.line(5)
        if not line.startswith("objective: "):
            return ""
        return line[len("objective: ") :]


def read_entries(record: str) -> List[Entry]:
    return [
        Entry(path)
        for path in sorted(glob.glob(os.path.join(record, "entries", "*.md")))
    ]


def text_files(record: str) -> List[str]:
    """Paths, relative to the record, of the files that may name IDs."""
    paths = []
    for directory in ("entries", "log"):
        for root, directories, files in os.walk(
            os.path.join(record, directory)
        ):
            directories.sort()
            for name in sorted(files):
                paths.append(
                    os.path.relpath(os.path.join(root, name), record)
                )
    paths.append("OBJECTIVES.md")
    return paths


def search(
    record: str, pattern: Pattern[str]
) -> List[Tuple[str, int, str]]:
    """Each match in the record's text files: path, line number, match."""
    found = []
    for path in text_files(record):
        full_path = os.path.join(record, path)
        if not os.path.isfile(full_path):
            continue
        for number, line in enumerate(read_lines(full_path), 1):
            for match in pattern.finditer(line):
                found.append((path, number, match.group(0)))
    return found


# A log line keeping a renamed ID taken.
RENAMED = re.compile(r"^- (OR-(?:[OTDCA]|AC)[0-9]+) renamed: now ")


def renamed_ids(record: str) -> List[str]:
    """IDs the log says were renamed, which stay taken."""
    found = []
    for full_path in sorted(glob.glob(os.path.join(record, "log", "*.md"))):
        for line in read_lines(full_path):
            match = RENAMED.match(line)
            if match is not None:
                found.append(match.group(1))
    return found


def _defined_criteria(record: str) -> List[str]:
    """IDs defined as `- OR-ACnnn:` in objectives' acceptance criteria."""
    found = []
    pattern = re.compile(r"^- (OR-AC[0-9]+):")
    for full_path in sorted(
        glob.glob(os.path.join(record, "entries", "OR-O*.md"))
    ):
        section = ""
        for line in read_lines(full_path):
            if line.startswith("## "):
                section = line
            match = pattern.match(line)
            if match is not None and section == "## Acceptance criteria":
                found.append(match.group(1))
    return found


def next_id(record: str, prefix: str) -> str:
    """The highest ID of the prefix where IDs are defined, plus one.

    Only entry file names, acceptance criteria and renames count,
    so that text naming something else cannot move the numbering.
    """
    if prefix not in PREFIXES:
        raise RecordError("a prefix is one of: %s" % ", ".join(PREFIXES))
    if prefix == NAMESPACE + "AC":
        taken = _defined_criteria(record)
    else:
        taken = [entry.name for entry in read_entries(record)]
    pattern = re.compile(r"^%s([0-9]+)$" % re.escape(prefix))
    highest = 0
    for name in taken + renamed_ids(record):
        match = pattern.match(name)
        if match is not None:
            highest = max(highest, int(match.group(1)))
    return "%s%03d" % (prefix, highest + 1)


def _is_record(directory: str) -> bool:
    return os.path.isfile(
        os.path.join(directory, "OBJECTIVES.md")
    ) and os.path.isdir(os.path.join(directory, "entries"))


def find(cwd: str) -> str:
    """The record's objectives/ directory, seen from `cwd`.

    The directory holding `cwd`, or else the worktree
    of the meta/*/objectives branch, or else .boni/objectives/ without git.
    """
    directory = cwd
    while True:
        if _is_record(directory):
            return directory
        parent = os.path.dirname(directory)
        if parent == directory:
            break
        directory = parent
    try:
        completed = subprocess.run(
            ["git", "worktree", "list", "--porcelain"],
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            universal_newlines=True,
            check=False,
        )
        listing = completed.stdout if completed.returncode == 0 else ""
    except FileNotFoundError:
        listing = ""
    worktrees = []
    worktree = ""
    for line in listing.split("\n"):
        if line.startswith("worktree "):
            worktree = line[len("worktree ") :]
        elif re.match(r"^branch refs/heads/meta/.+/objectives$", line):
            worktrees.append(worktree)
    if len(worktrees) > 1:
        raise RecordError(
            "several objectives worktrees; run inside one:\n"
            + "\n".join(worktrees)
        )
    if worktrees:
        return os.path.join(worktrees[0], "objectives")
    standalone = os.path.join(cwd, ".boni", "objectives")
    if os.path.isfile(os.path.join(standalone, "OBJECTIVES.md")):
        return standalone
    raise RecordError("no objectives record found from %s" % cwd)


def split_applies(value: str) -> List[str]:
    """The paths and topics an `applies:` value names."""
    return [word for word in re.split(r"[ ,;()]+", value) if word]
