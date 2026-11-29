# `taskmd` File Format Specification

**Version:** 0.2.0
**Status:** Draft

**Incompatible change in 0.2.0:**
an event's recurrence rule moves inside its brackets,
from `[DATETIME--DATETIME] {TITLE} RECUR {RULE}`
to `[DATETIME--DATETIME RECUR {RULE}] {TITLE}` (section 7.1).
The old form is read as title text,
so an event written in it no longer recurs.

This document is the canonical, versioned reference
for the `taskmd` file format.
It defines the on-disk Markdown syntax only.
Parser behavior, library APIs, and CLI commands
are described in separate documents and modules
and are not normative here
except where they affect what a conforming file must look like
(e.g. strict vs. lenient parsing rules).

---

## 1. File identification

A file is recognised as a `taskmd` file if either of the following holds:

1. Its filename ends in `.task.md`, or
2. It is a `.md` file whose **first line** is exactly:

   ```
   <!-- taskmd -->
   ```

The HTML comment form is valid Markdown
and renders invisibly in any Markdown viewer,
so a `taskmd` file identified this way still degrades cleanly
when opened in a tool that doesn't understand `taskmd`.

Using the `.task.md` extension is the preferred approach for new files,
since editors that don't know about `taskmd`
still recognise the `.md` suffix
and fall back to standard Markdown syntax highlighting and rendering.

---

## 2. Top-level structure

A `taskmd` file contains zero or more tasks and events.
Their headings use levels 1–6 (`#` through `######`).
Only task and event headings establish containers:
an entry belongs to the nearest preceding task or event
at a strictly shallower level
that has not been closed by an equal-or-shallower heading.
Levels may be skipped.
For example, a level-3 task can be a direct child of a level-1 task.

Tasks may contain tasks or events.
Events may contain events, but not tasks.
Updates and clocks belong to the enclosing task or event.
They never become parents of other entries.
A heading at an equal-or-shallower level
closes that container before the heading is interpreted.

### 2.1 Heading recognition

A heading starts in column 1 with 1–6 `#` characters
followed by whitespace and heading text.
Leading indentation and Setext-style underlines do not create headings.
Trailing whitespace is ignored.
Closing `#` characters are part of the text,
rather than optional Markdown heading decoration.
Titles occupy one physical line.
Lines end at LF, CRLF or a lone CR, which may be mixed in one file.
Form feeds, U+2028 and other characters
that some tools treat as line separators
are ordinary characters within a line.

Recognition is line based, including inside fenced code blocks.
Escape or indent heading-like lines in code examples
when they must remain ordinary body text.
Ordinary text before the first heading is a preamble
and does not belong to an entry.
A heading outside every task and event
must itself be a task or an event.
Any other heading there is an error in strict mode (section 5),
including a document title such as `# My tasks`;
write a title as preamble text instead.

### 2.2 Example hierarchy

```markdown
# TODO Write the parser :python:core:
# DONE Add logging :core:
## TODO Handle edge cases
```

In the example above, "Handle edge cases" is a subtask of "Add logging"
because it is one level deeper and immediately follows it.

---

## 3. Task heading syntax

```
{HASHES} {STATUS} {TITLE} [:{TAG}:{TAG}:...]
```

| Component | Rule |
|---|---|
| `{HASHES}` | One to six `#` characters. Depth determines nesting. |
| `{STATUS}` | One of `TODO`, `DONE`, `DROP`, `WAIT`. Case-sensitive in both modes. |
| `{TITLE}` | Free text. Must not itself end in something that parses as a tag block unless a tag block is intended. |
| Tag block | Optional. Must be the last token on the line: `:tag1:tag2:...`. |

### 3.1 Tags

- Tags appear only in heading lines, after the title.
- The tag block is a colon-delimited list
  surrounded by colons on both sides.
  For example, `:a:b:c:`.
- A heading with no tags has no trailing colon block at all.
- Tag characters are restricted
  to lowercase alphanumerics plus `-` and `_`.
- Tags are **inherited downward** for reporting and filtering purposes:
  a subtask inherits every tag carried by its ancestors.
  Inherited tags are computed at read time
  and are never physically duplicated in the file.

---

## 4. Task body sections

A task's description precedes its first body heading.
Subsequent updates, clocks, tasks, and events may appear in any order.
Their heading levels establish ownership as described in section 2.
Each description, update body, or clock body ends at the next heading,
regardless of that heading's level.

### 4.1 Description block

Any paragraphs and ordinary Markdown content
appearing directly after the task heading,
before the first sub-heading,
is the task's description such as its initial requirements or notes.

### 4.2 Update sections

A heading inside a task or event
that does not match a task, `EVENT`, or `CLOCK:` entry
is a freeform update in both parsing modes.
An optional datetime (section 4.5)
may appear as the first token of the heading text:

```markdown
# TODO Write the parser
### 2025-06-10T14:30+02:00 Progress update
Work continued on the tokeniser.
```

If no timestamp is present, the update simply has no recorded time.
Heading text starting with a datetime in any other form,
such as with a space in place of `T`,
is the update's title, with no recorded time.
Status and `EVENT` keywords are case-sensitive in both modes,
so a heading such as `## done for today` inside a task
is an update, not a task.

### 4.3 Clock entries

A sub-heading of the form:

```
### CLOCK: [DATETIME]--[DATETIME] [DESCRIPTION]
```

records a closed time-tracking session.
An **open** (currently running) session
omits the second datetime but keeps the `--`:

```
### CLOCK: [DATETIME]-- [DESCRIPTION]
```

| Component | Rule |
|---|---|
| `DATETIME` | Datetime as defined in §4.5, e.g. `2025-06-10T14:30:00+02:00` or `2025-06-10T12:30:00Z`. Seconds are optional. |
| `DESCRIPTION` | Optional free text after the second timestamp (or after the lone timestamp for an open session). |

The second datetime must not be before the first.
A file with such a clock does not conform,
and how it is treated is implementation-defined.

Body paragraphs beneath a `CLOCK:` heading are work notes
describing what was done during that session.

Open clocks are valid file entries, including multiple open clocks.

### 4.4 Subtask headings

Any deeper-level heading matching the task heading syntax (section 3)
is a subtask.
Subtasks recursively contain
the same body structure described in this section
including description, updates, clocks, further subtasks.

### 4.5 Datetimes and dates

The datetime grammar shared by clocks, updates, and events is:

```
DATETIME := YYYY-MM-DD "T" HH:MM [":" SS] OFFSET
OFFSET   := "Z" | ("+" | "-") HH:MM
```

Numeric fields have the displayed fixed widths.
Dates and times must be valid calendar values.
Hours use the 24-hour clock.
Fractional seconds, week dates, ordinal dates,
and a space in place of `T`
are not part of this format.
`Z` means UTC.
A signed offset expresses the difference from UTC.
Lenient mode also accepts the same datetime
without an offset (section 5).

An `EVENT` heading's datetimes may omit the offset in both modes,
for both ends of its span together (section 7.1).
They are then in the reader's local time,
taken as the local UTC offset on the day the file is read,
for every date.

A date alone, such as a recurrence's UNTIL date, uses `YYYY-MM-DD`
and has no timezone suffix.

---

## 5. Strict vs. lenient mode

Strict mode accepts the syntax defined here.
Lenient mode provides the following recovery rules for hand-edited files;
it does not accept arbitrary ISO 8601 forms.
Warnings are collected for the caller, rather than raised as errors.

| Rule | Strict | Lenient |
|---|---|---|
| Task status, `EVENT` and `RECUR` keywords | Case-sensitive | Case-sensitive |
| `CLOCK:` keyword | Case-sensitive | Case-sensitive |
| Timezone in datetime | Required; error if absent | Warning; assume local system timezone |
| Timezone in both `EVENT` datetimes | Optional; local time if absent | Optional; local time if absent |
| Timezone in only one `EVENT` datetime | Error | Warning; local time for the one without |
| Offset without a colon (`+0200`, `+02`) | Error | Warning; offset applied |
| Datetime fields without their fixed widths (`2025-1-1T9:05Z`) | Error | Warning; datetime applied |
| Open `CLOCK:` | Valid, with a warning by default | Valid, without a warning by default |
| Freeform heading inside a task or event | Update section | Update section |
| Heading without an enclosing task or event, other than a task or event itself | Error | Warning; skip heading and its body |
| Missing `--` in `CLOCK:` | Error | Best-effort recovery as an open clock; warn and skip if unrecoverable |
| Invalid recurrence rule | Error | Warning; preserve raw rule text |

Other invalid datetimes remain errors in both modes.
Recovery does not make the original file conform to the strict syntax.

---

## 6. Worked example

```markdown
# TODO Write the parser :python:core:
Parse task headings and associate their body sections.

### 2025-06-09T09:00+02:00 Kickoff
Read through the design doc and sketched the token types.

### CLOCK: [2025-06-09T09:15+02:00]--[2025-06-09T11:00+02:00] Initial scaffolding
Implemented heading recognition.

### CLOCK: [2025-06-10T09:00+02:00]-- Building the hierarchy
Associating entries with their parents.

## TODO Handle edge cases
Check skipped heading levels and tags containing digits.

# DONE Add logging :core:
Structured logging via the stdlib `logging` module.

### CLOCK: [2025-06-05T13:00+02:00]--[2025-06-05T14:30+02:00]
```

In this example, "Handle edge cases" is a subtask of "Write the parser"
and inherits the `python` and `core` tags for reporting purposes
even though it declares no tags of its own.

---

## 7. Scheduling extension: `EVENT` entries

This is an additive extension to the format.
It does not change the meaning
of any existing task, update, or clock syntax.

### 7.1 EVENT heading syntax

```
{HASHES} EVENT [DATETIME--DATETIME[ RECUR {RULE}]] {TITLE} [:{TAG}:{TAG}:...]
```

| Component | Rule |
|---|---|
| `EVENT` | Literal keyword, case-sensitive in both modes. |
| `[DATETIME--DATETIME]` | Mandatory scheduled span. Both ends required. Same datetime rules as `CLOCK:` (§4.5), except that both ends may omit the offset together, for local time. The end must not be before the start; how a span ending before it starts is treated is implementation-defined. |
| `{TITLE}` | Free text describing the event. |
| `RECUR {RULE}` | Optional recurrence rule (§7.3), inside the brackets after the span, separated from it and from the rule by whitespace. `RECUR` is case-sensitive in both modes. Outside the brackets it is ordinary title text. |
| Tag block | Same `:tag1:tag2:` syntax as tasks. |

Example:

```markdown
## EVENT [2025-09-01T10:00+01:00--2025-09-01T11:00+01:00] Sprint planning :meeting:
## EVENT [2025-09-03T09:00+01:00--2025-09-03T11:00+01:00 RECUR +1w] Focus: parser work :block:
## EVENT [2025-09-04T08:30--2025-09-04T08:45 RECUR +1d] Standup :meeting:
```

### 7.2 EVENT body structure

An event may be top-level or nested inside a task or another event.
It has a description
followed by any combination of clocks, updates, and deeper events,
using the same body ownership rules as tasks (section 4).
Clocks record actual attendance or work.
The event's heading records its scheduled span.
Clocks are not tied to occurrences of a recurring event.
Time summaries take scheduled time from the occurrences in their range
and actual time from the clocks,
counting only the part of each clock inside the range,
and placing it by its own time.
Schedule views show times, days and weeks in the reader's local time.
Tasks cannot be nested inside events.
Tags are inherited from enclosing tasks and events
using the rules in section 3.1.

Two event occurrences conflict when their scheduled spans overlap.
An event never conflicts with an event it is nested inside, at any depth,
including any occurrence of a recurring enclosing event:
it is a planned part of that event.
Events nested side by side, and unrelated events, can conflict.

### 7.3 Recurrence rules

```
RULE      := PREFIX INTERVAL UNIT [WEEKDAYS] [UNTIL]
PREFIX    := "+" | "++" | ".+"
INTERVAL  := integer >= 1
UNIT      := "d" | "w" | "m" | "y"
WEEKDAYS  := weekday selector, only valid with unit "w" or "m"
UNTIL     := "@" YYYY-MM-DD
```

The prefix, interval, and unit are adjacent.
A weekday selector and an UNTIL date
are each separated from the preceding component by whitespace.
Units are lowercase.
Weekday names are uppercase `MON`, `TUE`, `WED`,
`THU`, `FRI`, `SAT`, or `SUN`.

Weekly selectors are a single weekday
or a comma-separated list without spaces (`MON,WED`).
Monthly selectors are a nonzero integer followed by a weekday:
`2MON` means the second Monday,
and `-1FRI` the last Friday.
Positive indices count from the start of the month.
Negative indices count from its end.
A selector with no matching date produces no occurrence that month.
Selectors are not valid for daily or yearly rules.

For an anchored recurrence,
the event's start supplies the initial date, time, and UTC offset.
Every occurrence keeps that offset,
so across a daylight saving change
an event written with an offset moves by an hour in local time.
An event written without offsets (section 4.5)
takes one local offset for all its occurrences,
so schedule views show it at its written local time on every date;
on dates across a daylight saving change from the day it is read,
that stands for an instant an hour away.
Occurrences do not precede the anchor.
Calendar rules:

- Daily intervals count calendar days from the anchor.
- Weekly intervals count Monday-based weeks from the anchor's week.
  Without a selector, use the anchor's weekday.
- Monthly intervals count months from the anchor's month.
  Without a selector, use the anchor's day of the month.
- Yearly intervals count years from the anchor's year,
  using its month and day.
- Invalid calendar dates are skipped, not shifted:
  a monthly recurrence on the 31st skips months without that date,
  and a yearly recurrence on February 29 skips non-leap years.
- UNTIL is a valid calendar date and is inclusive,
- compared with each occurrence's date in the anchor's timezone.

All three prefixes give the same occurrences from a given anchor.
They differ in how the anchor moves
when occurrences are unrolled (section 7.4).

In strict mode an unrecognised rule string is a parse error,
including an empty one after `RECUR`.
In lenient mode it is kept as a raw string with a warning,
and the event does not recur.

### 7.4 Unrolling occurrences

Unrolling turns occurrences of a recurring event
into non-recurring events of their own,
and moves the recurring event's anchor past them.
Each unrolled event is a sibling written just before the recurring event,
at the same heading level.
It copies the title and tags,
and its span is the occurrence's,
written with offsets only if the anchor has them (section 4.5).
It holds no `RECUR`, description or updates,
and nothing links it to the recurring event.
Events nested in the recurring event are copied into it,
shifted by the occurrence's offset from the anchor.

The new anchor keeps the length of the old span,
and is always an occurrence of the rule,
never a date its weekday selector skips.
It moves even past the UNTIL date,
leaving the recurring event with no further occurrences.
Clocks already inside a recurring event stay there.

Unrolling for a clock unrolls the occurrence
whose start is nearest the clock's start,
the earlier one on a tie;
the clock is recorded inside it.
The prefix then decides the rest:

- `+` also unrolls every earlier occurrence from the anchor,
  as events without clocks.
  The new anchor is the first occurrence after the clocked one.
- `++` unrolls only the clocked occurrence,
  dropping earlier ones.
  The new anchor is the first occurrence after it.
- `.+` unrolls only the clocked occurrence
  and restarts the cadence from the clock's start date.
  The rule is counted from that date, at the anchor's time of day,
  and the new anchor is its first occurrence
  on or after that date plus one interval.
  Where a month or year lacks that date,
  counting starts at the first day of the month after it,
  so a clock on January 31 with `.+1m` gives March 31.

Unrolling up to a date unrolls every occurrence starting on or before it,
whatever the prefix.
The new anchor is the first occurrence after that date.

---

## 8. Versioning of this document

Changes to this spec that add new syntax (such as section 7) are additive
and backward compatible.
Existing `taskmd` files remain valid.
Changes that alter the meaning of existing syntax
will bump the major version,
or the minor version while it is a 0.x draft,
and be called out explicitly at the top of this document.
