#!/usr/bin/env python3

# Standard libraries.
import datetime
import pathlib
import re
import time
import typing

from typing import List, Tuple, Union

# Internal modules.
from . import errors
from . import model
from . import recur


class BodyLineToken:
    """A single non-heading line."""

    def __init__(
        self,
        *args: typing.Any,
        line_number: int,
        text: str,
        **kwargs: typing.Any
    ) -> None:
        super().__init__(*args, **kwargs)
        self.line_number = line_number
        self.text = text


Frame = typing.NamedTuple(
    "Frame",
    [("depth", int), ("node", Union[model.Task, model.Event])],
)


class HeadingToken:
    """A single Markdown heading line."""

    def __init__(
        self,
        *args: typing.Any,
        depth: int,
        line_number: int,
        text: str,
        **kwargs: typing.Any
    ) -> None:
        super().__init__(*args, **kwargs)
        self.depth = depth
        self.line_number = line_number
        self.text = text


Token = Union[BodyLineToken, HeadingToken]


def get_local_timezone() -> datetime.timezone:
    """Return the system's local UTC offset as a `datetime.timezone`.

    Written by hand instead of `datetime.now().astimezone().tzinfo`
    because naive `astimezone()` (with no argument) was only added in
    Python 3.6; this needs to work on Python 3.5. `time.timezone` /
    `time.altzone` and `datetime.timezone` are both available back to
    Python 3.2, so this works everywhere `taskmd` claims to support.

    This is today's offset, used for every date,
    so that no timezone dependency is needed
    (`zoneinfo` is only in Python 3.9 and later).
    Datetimes without an offset should otherwise use
    the offset of their own date, which differs across
    a daylight saving change.
    """
    if time.daylight and time.localtime().tm_isdst:
        offset_seconds = -time.altzone
    else:
        offset_seconds = -time.timezone
    return datetime.timezone(datetime.timedelta(seconds=offset_seconds))


class ParseConfig:
    def __init__(  # pylint: disable=too-many-arguments
        self,
        *args: typing.Any,
        datetime_formats: Union[None, List[str]] = None,
        local_timezone: Union[None, datetime.tzinfo] = None,
        require_timezone: Union[None, bool] = None,
        strict: Union[None, bool] = None,
        warn_open_clocks: Union[None, bool] = None,
        warnings: Union[None, List[errors.ParseWarning]] = None,
        **kwargs: typing.Any
    ) -> None:
        super().__init__(*args, **kwargs)
        if datetime_formats is None:
            # No `%z` here: the timezone offset (if any) is split off
            # and parsed separately by `split_timezone_suffix`, since
            # `%z` only understands a colon or a literal `Z` suffix
            # from Python 3.7 onward. These formats only need to match
            # the naive (timezone-stripped) remainder.
            datetime_formats = [
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%dT%H:%M",
            ]
        if local_timezone is None:
            local_timezone = get_local_timezone()
        if strict is None:
            strict = True
        if warnings is None:
            warnings = []
        if require_timezone is None:
            require_timezone = strict
        if warn_open_clocks is None:
            warn_open_clocks = strict

        self.datetime_formats = datetime_formats
        self.local_timezone = local_timezone
        self.require_timezone = require_timezone
        self.strict = strict
        self.warn_open_clocks = warn_open_clocks
        self.warnings = warnings

    def collected_warnings(self) -> List[errors.ParseWarning]:
        return list(self.warnings)

    def record_warning(self, warning: errors.ParseWarning) -> None:
        self.warnings.append(warning)


def build_tree(  # pylint: disable=too-many-branches,too-many-locals,too-many-statements
    tokens: List[Token],
    *,
    config: ParseConfig,
    path: Union[None, pathlib.Path] = None
) -> model.TaskFile:
    task_file = model.TaskFile(path=path)

    stack = []  # type: List[Frame]

    accumulator_target = (
        None
    )  # type: Union[None, model.ClockEntry, model.Event, model.Task, model.Update]
    accumulator_lines = []  # type: List[str]
    line_number = 0

    for token in tokens:
        if isinstance(token, BodyLineToken):
            accumulator_lines.append(token.text)
            continue

        set_text(accumulator_target, accumulator_lines)
        accumulator_lines.clear()
        accumulator_target = None

        depth = token.depth
        text = token.text
        line_number = token.line_number

        while stack and stack[-1].depth >= depth:
            stack.pop()

        if matches_status(text):
            status, title, tags = parse_status_heading(
                text, line_number=line_number
            )
            task = model.Task(
                level=depth,
                status=status,
                title=title,
                tags=tags,
                source_line=line_number,
            )
            if not stack:
                task_file.tasks.append(task)
            else:
                parent_node = stack[-1].node
                if isinstance(parent_node, model.Event):
                    message = (
                        "task heading {0!r} at line {1} cannot nest "
                        "inside an EVENT".format(text, line_number)
                    )
                    if config.strict:
                        raise errors.UnknownHeadingError(message, line_number)
                    config.record_warning(
                        errors.ParseWarning(message, line_number)
                    )
                    continue
                parent_node.tasks.append(task)
            stack.append(Frame(depth, task))
            accumulator_target = task
            continue

        if matches_event(text):
            (
                start,
                end,
                title,
                tags,
                recur_,
                malformed_recur,
                local_time,
            ) = parse_event_heading(
                text, config=config, line_number=line_number
            )
            event = model.Event(
                level=depth,
                local_time=local_time,
                malformed_recur=malformed_recur,
                scheduled_start=start,
                scheduled_end=end,
                title=title,
                tags=tags,
                recur=recur_,
                source_line=line_number,
            )
            if not stack:
                task_file.events.append(event)
            else:
                parent_node = stack[-1].node
                if isinstance(parent_node, model.Task):
                    parent_node.events.append(event)
                else:
                    parent_node.sub_events.append(event)
            stack.append(Frame(depth, event))
            accumulator_target = event
            continue

        if not stack:
            # A CLOCK:/update-shaped heading with no enclosing task
            # or event.
            message = (
                "heading {0!r} at line {1} has no enclosing task".format(
                    text,
                    line_number,
                )
            )
            if config.strict:
                raise errors.UnknownHeadingError(message, line_number)
            config.record_warning(errors.ParseWarning(message, line_number))
            continue

        parent_node = stack[-1].node

        if text.startswith("CLOCK:"):
            start_, end_, description = parse_clock_heading(
                text,
                config=config,
                line_number=line_number,
            )
            if start_ is None:
                continue
            clock = model.ClockEntry(
                start=start_,
                end=end_,
                description=description,
                work_notes="",
                source_line=line_number,
            )
            parent_node.clocks.append(clock)
            accumulator_target = clock
            continue

        timestamp, title = parse_update_heading(
            text, config=config, line_number=line_number
        )
        update = model.Update(
            timestamp=timestamp,
            title=title,
            body="",
            source_line=line_number,
        )
        parent_node.updates.append(update)
        accumulator_target = update

    set_text(accumulator_target, accumulator_lines)

    task_file.heading_levels = {
        token.line_number: token.depth
        for token in tokens
        if isinstance(token, HeadingToken)
    }
    task_file.total_lines = tokens[-1].line_number if tokens else 0
    task_file.warnings = config.collected_warnings()

    check_open_clocks(task_file, config=config)

    return task_file


def check_open_clocks(
    task_file: model.TaskFile, *, config: ParseConfig
) -> None:
    if not config.warn_open_clocks:
        return

    owners = list(task_file.walk()) + list(
        task_file.walk_events()
    )  # type: List[Union[model.Task, model.Event]]
    for owner in owners:
        label = "task" if isinstance(owner, model.Task) else "event"
        for clock in owner.clocks:
            if not clock.is_open():
                continue
            config.record_warning(
                errors.ParseWarning(
                    "{0} {1!r} has an unclosed CLOCK: entry starting "
                    "at line {2}".format(
                        label, owner.title, clock.source_line
                    ),
                    clock.source_line,
                ),
            )

    task_file.warnings = config.collected_warnings()


def extract_tags(text: str) -> Tuple[str, List[str]]:
    tag_block_re = re.compile(r"(?:\s*)(:[a-z0-9_-]+(?::[a-z0-9_-]+)*:)\s*$")

    match = tag_block_re.search(text)
    if not match:
        return text, []
    tag_block = match.group(1)
    tags = [tag for tag in tag_block.split(":") if tag]
    remaining = text[: match.start()].rstrip()
    return remaining, tags


STATUS_KEYWORDS = ("TODO", "DONE", "DROP", "WAIT")
STATUS_HEADING_RE = re.compile(
    r"^({0})(?:\s+(.*))?$".format("|".join(STATUS_KEYWORDS)),
)


def matches_status(text: str) -> bool:
    # Case-sensitive in both modes (D-025), so that an update such as
    # `## done for today` is not read as a DONE task in lenient mode.
    return bool(STATUS_HEADING_RE.match(text))


EVENT_HEADING_RE = re.compile(
    r"^EVENT\s+\[(?P<span>[^\]]*)\]\s*(?P<rest>.*)$",
)
EVENT_RULE_RE = re.compile(
    r"^(?P<span>.*?)\s+RECUR(?:\s+(?P<rule>.*?))?\s*$",
)


def matches_event(text: str) -> bool:
    # Case-sensitive in both modes, like status keywords (D-025).
    return bool(EVENT_HEADING_RE.match(text))


def split_event_rule(brackets: str) -> Tuple[str, Union[None, str]]:
    """Split an EVENT heading's bracket text into its span and rule text.

    The rule follows the span inside the brackets after `RECUR`
    (`SPEC.md` 7.1), so titles may contain the word.
    A `RECUR` with nothing after it gives an empty rule,
    which `parse_recur_rule` reports as malformed."""
    match = EVENT_RULE_RE.match(brackets)
    if not match:
        return brackets, None
    return match.group("span"), (match.group("rule") or "")


def split_event_span(
    span: str, *, config: ParseConfig, line_number: int
) -> Tuple[str, str]:
    parts = span.split("--")
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    message = (
        "malformed EVENT span (expected DATETIME--DATETIME): "
        "{0!r}".format(span)
    )
    if config.strict:
        raise errors.ClockFormatError(message, line_number)
    config.record_warning(
        errors.ParseWarning(
            "{0}; best-effort parsed as a zero-length event".format(message),
            line_number,
        ),
    )
    return span.strip(), span.strip()


def parse_recur_rule(
    raw: str, *, config: ParseConfig, line_number: int
) -> Union[None, recur.RecurRule]:
    """Parse a RECUR rule, or in lenient mode warn and return None
    for a malformed one, so its event does not recur (`SPEC.md` 7.3)."""
    try:
        return recur.parse_rule(raw, line_number=line_number)
    except errors.RecurParseError as error:
        if config.strict:
            raise
        config.record_warning(errors.ParseWarning(error.message, line_number))
        return None


def parse_event_heading(
    text: str, *, config: ParseConfig, line_number: int
) -> Tuple[
    datetime.datetime,
    datetime.datetime,
    str,
    List[str],
    Union[None, recur.RecurRule],
    Union[None, str],
    bool,
]:
    """Parse an EVENT heading.

    The rule text follows the rule, set only when lenient mode
    could not parse it (`Event.malformed_recur`).
    The last item is whether its times have no offset
    and are in local time (`SPEC.md` 4.5);
    see `event_times_are_local`."""
    match = EVENT_HEADING_RE.match(text)
    assert match  # `matches_event` already confirmed this matches.

    span, rule_raw = split_event_rule(match.group("span"))
    start_raw, end_raw = split_event_span(
        span, config=config, line_number=line_number
    )
    start = parse_datetime(
        start_raw, config=config, line_number=line_number, allow_local=True
    )
    end = parse_datetime(
        end_raw, config=config, line_number=line_number, allow_local=True
    )
    local_time = event_times_are_local(
        text, start_raw, end_raw, config=config, line_number=line_number
    )

    body, tags = extract_tags(match.group("rest"))

    recur_ = None
    malformed_recur = None
    if rule_raw is not None:
        recur_ = parse_recur_rule(
            rule_raw, config=config, line_number=line_number
        )
        if recur_ is None:
            malformed_recur = rule_raw

    return start, end, body.strip(), tags, recur_, malformed_recur, local_time


def event_times_are_local(
    text: str,
    start_raw: str,
    end_raw: str,
    *,
    config: ParseConfig,
    line_number: int
) -> bool:
    """Whether both of an EVENT heading's times have no offset.

    A strict parse rejects one with an offset and one without,
    and a lenient one warns."""
    start_local, end_local = (
        split_timezone_suffix(raw.strip())[1] is None
        for raw in (start_raw, end_raw)
    )
    if start_local != end_local:
        message = "event {0!r} has an offset on only one of its times".format(
            text
        )
        if config.strict:
            raise errors.TimezoneError(message, line_number)
        config.record_warning(errors.ParseWarning(message, line_number))
    return start_local and end_local


def parse_clock_heading(
    text: str, *, config: ParseConfig, line_number: int
) -> Union[
    Tuple[None, None, str],
    Tuple[datetime.datetime, Union[None, datetime.datetime], str],
]:

    clock_fallback_re = re.compile(r"\[(?P<start>[^\]]+)\]\s*(?P<rest>.*)$")
    clock_heading_re = re.compile(
        r"^CLOCK:\s*\[(?P<start>[^\]]*)\]"
        r"--(?:\[(?P<end>[^\]]*)\])?"
        r"\s*(?P<description>.*)$",
    )

    match = clock_heading_re.match(text)
    if not match:
        if config.strict:
            raise errors.ClockFormatError(
                "malformed CLOCK heading: {0!r}".format(text),
                line_number,
            )

        fallback = clock_fallback_re.search(text)
        if not fallback:
            config.record_warning(
                errors.ParseWarning(
                    "malformed CLOCK heading, no recoverable datetime: "
                    "{0!r}".format(text),
                    line_number,
                ),
            )
            return None, None, text
        config.record_warning(
            errors.ParseWarning(
                "malformed CLOCK heading (missing '--'), best-effort "
                "parsed as an open session: {0!r}".format(text),
                line_number,
            ),
        )
        start = parse_datetime(
            fallback.group("start"), config=config, line_number=line_number
        )
        description = fallback.group("rest").strip()
        return start, None, description
    start = parse_datetime(
        match.group("start"), config=config, line_number=line_number
    )
    end_raw = match.group("end")
    end = (
        parse_datetime(end_raw, config=config, line_number=line_number)
        if end_raw not in (None, "")
        else None
    )
    description = match.group("description").strip()
    return start, end, description


_TZ_SUFFIX_RE = re.compile(r"(Z|[+-]\d{2}(?::?\d{2})?)$")
# The only offset forms SPEC.md 4.5 allows; others are lenient-only.
_SPEC_TZ_SUFFIX_RE = re.compile(r"(?:Z|[+-]\d{2}:\d{2})$")
# SPEC.md 4.5's fixed widths; `strptime` also takes unpadded fields.
_SPEC_NAIVE_DATETIME_RE = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?$"
)


def split_timezone_suffix(
    raw: str, *, line_number: Union[None, int] = None
) -> Tuple[str, Union[None, datetime.timezone]]:
    """Split a trailing timezone offset off `raw`.

    Returns `(naive_part, tzinfo_or_None)`. Recognizes a trailing `Z`
    (UTC) or a numeric offset (`+02:00`, `+0200`, or `+02`), with or
    without a colon. Raises `errors.TimezoneError`, at `line_number`,
    if the offset's hours exceed 23 or its minutes exceed 59.
    Written by hand rather than relying on
    `datetime.strptime`'s `%z` directive, since `%z` only gained
    support for colons and a literal `Z` suffix in Python 3.7; this
    needs to work on Python 3.5. The pattern is anchored to the end of
    the string, so it can't be confused with the dashes inside the
    date portion (e.g. the `-06` in `2025-06-09`).
    """
    match = _TZ_SUFFIX_RE.search(raw)
    if not match:
        return raw, None
    suffix = match.group(1)
    naive_part = raw[: match.start()]
    if suffix == "Z":
        return naive_part, datetime.timezone.utc
    sign = 1 if suffix[0] == "+" else -1
    digits = suffix[1:].replace(":", "")
    hours = int(digits[:2])
    minutes = int(digits[2:]) if len(digits) > 2 else 0
    if hours > 23 or minutes > 59:
        raise errors.TimezoneError(
            "datetime {0!r} has an out-of-range timezone offset".format(raw),
            line_number,
        )
    offset = sign * datetime.timedelta(hours=hours, minutes=minutes)
    return naive_part, datetime.timezone(offset)


def parse_datetime(
    raw: str,
    *,
    allow_local: bool = False,
    config: "ParseConfig",
    line_number: int
) -> datetime.datetime:
    """Parse a single datetime string per the active `ParseConfig`.

    Raises `errors.ClockFormatError` in strict mode
    if a field lacks its fixed width (`2025-1-1T9:05Z`),
    and `errors.TimezoneError` if `raw` has no
    timezone offset, or one without a colon (`+0200`, `+02`). In
    lenient mode, all three are recorded as warnings on `config` (via
    `config.record_warning`, if set); a colonless offset is applied,
    and for a missing one `config.local_timezone` (or the system local
    zone) is.
    With `allow_local`, a missing offset is neither an error
    nor a warning, and `config.local_timezone` is applied.
    """
    raw = raw.strip()
    naive_part, tzinfo_value = split_timezone_suffix(
        raw, line_number=line_number
    )

    parsed = None
    for fmt in config.datetime_formats:
        try:
            parsed = datetime.datetime.strptime(naive_part, fmt)
            break
        except ValueError:
            continue
    if parsed is None:
        raise errors.ClockFormatError(
            "could not parse datetime {0!r}".format(raw),
            line_number,
        )
    if not _SPEC_NAIVE_DATETIME_RE.match(naive_part):
        message = (
            "datetime {0!r} has fields without their fixed widths".format(raw)
        )
        if config.strict:
            raise errors.ClockFormatError(message, line_number)
        config.record_warning(errors.ParseWarning(message, line_number))
    if tzinfo_value is not None:
        parsed = parsed.replace(tzinfo=tzinfo_value)
        if not _SPEC_TZ_SUFFIX_RE.search(raw):
            message = (
                "datetime {0!r} has a timezone offset without a colon".format(
                    raw
                )
            )
            if config.strict:
                raise errors.TimezoneError(message, line_number)
            config.record_warning(errors.ParseWarning(message, line_number))

    if parsed.tzinfo is None:
        if allow_local:
            return parsed.replace(tzinfo=config.local_timezone)
        if config.strict:
            raise errors.TimezoneError(
                "datetime {0!r} is missing a required timezone offset".format(
                    raw
                ),
                line_number,
            )

        config.record_warning(
            errors.ParseWarning(
                "datetime {0!r} has no timezone offset; assuming local "
                "timezone".format(raw),
                line_number,
            ),
        )
        local_tz = config.local_timezone
        parsed = parsed.replace(tzinfo=local_tz)
    return parsed


def parse_file(
    path: pathlib.Path, *, config: Union[None, ParseConfig] = None
) -> model.TaskFile:
    path = pathlib.Path(path)
    text = path.read_text(encoding="utf-8")
    return parse_string(text, config=config, path=path)


def parse_status_heading(
    text: str, *, line_number: int
) -> Tuple[model.Status, str, List[str]]:
    body, tags = extract_tags(text)
    match = STATUS_HEADING_RE.match(body)
    if not match:
        raise errors.StatusError(
            "heading {0!r} does not start with a status keyword".format(text),
            line_number,
        )
    status = model.Status[match.group(1)]
    title = body[match.end(1) :].strip()
    return status, title, tags


def parse_string(
    text: str,
    *,
    config: Union[None, ParseConfig] = None,
    path: Union[None, pathlib.Path] = None
) -> model.TaskFile:
    if config is None:
        config = ParseConfig()

    tokens = scan_lines(text)
    return build_tree(tokens, config=config, path=path)


def parse_update_heading(
    text: str, *, config: ParseConfig, line_number: int
) -> Union[
    Tuple[None, str],
    Tuple[datetime.datetime, str],
]:
    update_timestamp_re = re.compile(
        r"^(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?"
        r"(?:Z|[+-]\d{2}(?::?\d{2})?)?)"
        r"(?:\s+(?P<rest>.*))?$",
    )

    match = update_timestamp_re.match(text)
    if not match:
        return None, text
    timestamp = parse_datetime(
        match.group("timestamp"), config=config, line_number=line_number
    )
    title = match.group("rest") or ""
    return timestamp, title


_LINE_RE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+\Z")


def split_lines(text: str, *, keepends: bool = False) -> List[str]:
    """Split `text` into lines ending at LF, CRLF or a lone CR (SPEC.md 2.1).

    Unlike `str.splitlines`, form feeds, U+2028 and other separators
    stay inside a line, as editors such as Vim keep them.
    """
    lines = _LINE_RE.findall(text)  # type: List[str]
    if keepends:
        return lines
    return [line.rstrip("\r\n") for line in lines]


def scan_lines(text: str) -> List[Token]:
    heading_regex = re.compile(r"^(#+)\s+(.*?)\s*$")

    tokens = []  # type: List[Token]
    for line_number, raw_line in enumerate(split_lines(text), start=1):
        match = heading_regex.match(raw_line)
        if match:
            depth = len(match.group(1))
            heading_text = match.group(2)
            tokens.append(
                HeadingToken(
                    depth=depth, text=heading_text, line_number=line_number
                )
            )
        else:
            tokens.append(
                BodyLineToken(text=raw_line, line_number=line_number)
            )
    return tokens


def set_text(
    accumulator_target: Union[
        None, model.ClockEntry, model.Event, model.Task, model.Update
    ],
    accumulator_lines: List[str],
) -> None:
    if accumulator_target is None or not accumulator_lines:
        return
    text = "\n".join(accumulator_lines).strip("\n")
    if isinstance(accumulator_target, (model.Task, model.Event)):
        accumulator_target.description = text
    elif isinstance(accumulator_target, model.Update):
        accumulator_target.body = text
    elif isinstance(
        accumulator_target, model.ClockEntry
    ):  # pragma: no branch
        accumulator_target.work_notes = text
