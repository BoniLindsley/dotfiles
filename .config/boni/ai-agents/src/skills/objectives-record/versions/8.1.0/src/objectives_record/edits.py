# responsibility: The mechanical edits of routine events:
# a status changed, an entry added, a line logged.
# |- They never edit OBJECTIVES.md, whose fields need the agent's judgement,
# |- and write the entry before the log line,
# |- so that a failure leaves at worst an event not yet logged.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import datetime
import os

from typing import List, Union

# Internal modules.
from . import layout

# Statuses that finish an objective or a task, and the date key they set.
_CLOSING = {"completed": "completed", "done": "completed"}
_CLOSING_DATE_KEYS = ("completed", "cancelled")

# Headings of a new entry's body, when none is given.
_HEADINGS = {
    "O": ("Outcome", "Acceptance criteria", "Tasks"),
    "T": ("Scope", "Done when"),
    "D": ("Decision", "Consequences"),
    "C": (),
    "A": ("Belief", "Why it matters", "Check"),
}
_QUESTION_HEADINGS = ("Question", "Context", "Options")

_SIZES = ("XS", "S", "M", "L")

# Types whose entries must say what they apply to (invariant 11).
_NEED_APPLIES = "ODCA"


def today() -> str:
    return datetime.date.today().isoformat()


def _one_line(text: str, what: str) -> str:
    text = text.strip()
    if not text or "\n" in text:
        raise layout.RecordError("%s must be one line, not empty" % what)
    return text


def log_path() -> str:
    return os.path.join("log", today() + ".md")


def log(record: str, text: str) -> str:
    """Append an event to today's log, and return the log's path."""
    # A line may name no ID: an event can concern the whole record,
    # such as a conversion.
    text = _one_line(text, "a log line")
    path = log_path()
    full_path = os.path.join(record, path)
    if os.path.exists(full_path):
        lines = layout.read_lines(full_path)
    else:
        lines = ["# Log: " + today(), ""]
    lines.append("- " + text)
    layout.write_lines(full_path, lines)
    return path


def _entry_path(record: str, entry_id: str) -> str:
    return os.path.join(record, "entries", entry_id + ".md")


def _check_status(entry_id: str, status: str) -> None:
    statuses = layout.STATUSES.get(layout.entry_type(entry_id))
    if statuses is None:
        raise layout.RecordError("not an entry ID: %s" % entry_id)
    if status not in statuses:
        raise layout.RecordError(
            "%s takes a status of: %s" % (entry_id, ", ".join(statuses))
        )


def _date_keys(entry_id: str, status: str, keys: List[str]) -> List[str]:
    """The header lines a status adds, given the keys already there."""
    if layout.entry_type(entry_id) in ("O", "T"):
        key = _CLOSING.get(status, status)
        if key in _CLOSING_DATE_KEYS:
            return ["%s: %s" % (key, today())]
    if status == "awaiting_user" and "asked" not in keys:
        return ["asked: " + today()]
    return []


def _header_end(lines: List[str], path: str) -> int:
    """The index of the line closing the header."""
    for number in range(1, len(lines)):
        if lines[number] == "---":
            return number
    raise layout.RecordError("%s: the header is not closed by ---" % path)


def set_status(
    record: str,
    entry_id: str,
    status: str,
    text: str,
    summary: Union[None, str] = None,
    decision: Union[None, str] = None,
) -> str:
    """Set an entry's status, and log it with `text`.

    A decided decision's summary states the answer, not the question:
    `summary` rewrites it, and the log says so.
    `decision`, Markdown from `## Decision` on,
    goes first in a decision's body, above `## Question`.
    """
    _check_status(entry_id, status)
    text = _one_line(text, "the log text")
    if summary is not None:
        summary = _one_line(summary, "the summary")
    block = _decision_lines(entry_id, status, decision)
    path = _entry_path(record, entry_id)
    if not os.path.isfile(path):
        raise layout.RecordError("no entry %s" % entry_id)
    entry = layout.Entry(path)
    if entry.status == status:
        raise layout.RecordError("%s is already %s" % (entry_id, status))
    lines = entry.lines
    end = _header_end(lines, path)
    fixed = 5 if layout.entry_type(entry_id) == "T" else 4
    lines[2] = "status: " + status
    if summary is not None:
        lines[3] = "summary: " + summary
        text = "summary rewritten; " + text
    header = [
        line
        for line in lines[fixed:end]
        if line.split(":", 1)[0] not in _CLOSING_DATE_KEYS
    ]
    keys = [line.split(":", 1)[0] for line in header]
    if block:
        if "## Decision" in lines[end + 1 :]:
            raise layout.RecordError(
                "%s already has ## Decision; edit it instead" % entry_id
            )
        body = lines[end + 1 :]
        while body and body[0] == "":
            body.pop(0)
        lines[end + 1 :] = [""] + block + ([""] + body if body else [])
    lines[fixed:end] = _date_keys(entry_id, status, keys) + header
    layout.write_lines(path, lines)
    log(record, "%s %s: %s" % (entry_id, status, text))
    return os.path.join("entries", entry_id + ".md")


def _decision_lines(
    entry_id: str, status: str, decision: Union[None, str]
) -> List[str]:
    """The lines of `decision`, checked; none without one."""
    if decision is None:
        return []
    if layout.entry_type(entry_id) != "D":
        raise layout.RecordError("only a decision takes --decision")
    if status in ("proposed", "awaiting_user"):
        raise layout.RecordError(
            "a decision %s has no ## Decision yet" % status
        )
    block = decision.strip("\n").split("\n")
    if block[0] != "## Decision":
        raise layout.RecordError("--decision text starts with ## Decision")
    return block


def _add_task(record: str, objective: str, line: str) -> None:
    """Add a task's line to the end of its objective's `## Tasks`."""
    path = _entry_path(record, objective)
    lines = layout.read_lines(path)
    if "## Tasks" not in lines:
        lines += ["", "## Tasks", line]
    else:
        end = lines.index("## Tasks") + 1
        while end < len(lines) and not lines[end].startswith("## "):
            end += 1
        while lines[end - 1] == "":
            end -= 1
        lines.insert(end, line)
    layout.write_lines(path, lines)


def new_entry(
    record: str,
    prefix: str,
    summary: str,
    status: Union[None, str] = None,
    objective: Union[None, str] = None,
    applies: Union[None, str] = None,
    body: Union[None, str] = None,
    text: Union[None, str] = None,
    depends: Union[None, str] = None,
    size: Union[None, str] = None,
    source: Union[None, str] = None,
) -> str:
    """Add an entry with the next free ID, log it, and return its ID."""
    kind = prefix[len(layout.NAMESPACE) :]
    if not prefix.startswith(layout.NAMESPACE) or kind not in layout.STATUSES:
        prefixes = [layout.NAMESPACE + letter for letter in layout.STATUSES]
        raise layout.RecordError(
            "an entry's prefix is one of: %s" % ", ".join(prefixes)
        )
    summary = _one_line(summary, "the summary")
    status = status or layout.STATUSES[kind][0]
    if status not in layout.STATUSES[kind]:
        raise layout.RecordError(
            "%s takes a status of: %s"
            % (prefix, ", ".join(layout.STATUSES[kind]))
        )
    if kind == "T":
        if not objective or not os.path.isfile(
            _entry_path(record, objective)
        ):
            raise layout.RecordError(
                "a task needs --objective, an existing objective"
            )
    elif objective:
        raise layout.RecordError("only a task has an objective")
    if kind in _NEED_APPLIES and not applies:
        raise layout.RecordError(
            "a new %s entry needs --applies, the paths or topics it covers"
            % prefix
        )
    if (depends or size) and kind != "T":
        raise layout.RecordError("only a task has --depends and --size")
    if size and size not in _SIZES:
        raise layout.RecordError("a size is one of: " + ", ".join(_SIZES))
    if source and kind != "C":
        raise layout.RecordError("only a constraint has --source")
    entry_id = layout.next_id(record, prefix)
    header = ["---", "id: " + entry_id, "status: " + status]
    header.append("summary: " + summary)
    if objective:
        header.append("objective: " + objective)
    header += _date_keys(entry_id, status, [])
    for key, value in (
        ("depends", depends),
        ("size", size),
        ("applies", applies),
        ("source", source),
    ):
        if value:
            header.append("%s: %s" % (key, _one_line(value, "--" + key)))
    header.append("---")
    if body is None:
        headings = _HEADINGS[kind]
        if status == "awaiting_user":
            headings = _QUESTION_HEADINGS
        body_lines = []  # type: List[str]
        for heading in headings:
            body_lines += ["", "## " + heading]
    else:
        body_lines = [""] + body.rstrip("\n").split("\n")
    # Exclusive creation: another writer's entry is never overwritten.
    try:
        with open(
            _entry_path(record, entry_id), "x", encoding="utf-8"
        ) as file:
            file.write("".join(line + "\n" for line in header + body_lines))
    except FileExistsError as error:
        raise layout.RecordError(
            "%s was taken meanwhile; run again" % entry_id
        ) from error
    if objective:
        _add_task(record, objective, "- %s: %s" % (entry_id, summary))
    log(record, "%s %s: %s" % (entry_id, status, text or summary))
    return entry_id
