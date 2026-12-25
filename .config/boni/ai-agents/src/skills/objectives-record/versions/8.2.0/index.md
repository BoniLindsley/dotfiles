# The index: OBJECTIVES.md

`OBJECTIVES.md` holds `Status`, `Next action`, `Handoff` and `Artifacts`,
all written by hand; it holds no lists of entries.
Where the index and an entry disagree, the entry wins.

```markdown
# Objectives: <project name>

Follows the objectives-record skill, version <version>.
Updated: <YYYY-MM-DD>. Recheck assumptions after: <N> days.

## Status

- Current task: <OR-Txxx or none>
- Position: <where work stands now, in a few lines>
- Last verified: <date, environment, result>
- Blockers: <none or what blocks>
- Waiting on the user: <OR-Dxxx, reviews or answers owed, or none>

### Next action

<One executable step, its inputs and its expected result,
naming the entries to read first.>

### Handoff

- <What the next session needs that no entry holds,
  naming the open entry it serves.>
- Recheck after a long gap: <OR-Axxx, ...>

## Artifacts
```

- The version line names the version of this skill
  that the record's layout follows,
  changed only by converting the record, at the user's request.
- `Current task` holds only a task ID or `none`;
  what comes next belongs in `Position` and `Next action`.
- `Position` says where work stands now, not how it got there:
  the story belongs in the log.
- `Last verified` is the latest verification only;
  earlier ones are log lines.
- `Waiting on the user` names decisions `awaiting_user`,
  and anything else owed by the user, such as a review,
  each by the ID of the entry that holds the question.
  An optional question, such as inviting comments, is not owed.
- `Handoff` holds what the next session needs and no entry holds,
  each item naming the open entry it serves.
  When that entry finishes, the item goes:
  to the log as history, or to a constraint if it still applies.
  What not to redo needs no list: finished statuses say it.
- `Artifacts` lists commands and external resources
  that no entry's `applies` names,
  such as a service, a dashboard, or a script to check the environment.

`record check` reports the index's hand-written part
past 4000 characters.
An objective with too many open tasks to read at a glance
is usually several objectives.

## What `record list` shows

One line each, the entries not finished:
objectives `proposed`, `active`, `paused` or `long-term`;
tasks `todo`, `in_progress` or `blocked`, with their objective;
decisions `proposed`, `awaiting_user`, `accepted` or `deferred`;
constraints `active`; assumptions `unverified` or `holds`.

## What `record status` reports

`record status DIR`, given the record's `objectives/` directory,
prints its open work as JSON for scripts outside the project,
such as a host mailing each project's status to a planner.
It runs no git.
It copies the index, `entries/` and `log/` before reading them,
following no symlinks and refusing any file that is not a regular one,
and refuses a record past its limits:
1 MiB a file, 16 MiB in all,
10000 files and directories, 8 levels.
`DIR` itself must not be a symlink,
but the directories above it are not checked:
a host passes a path that no agent can change,
or one found as a record's by a check of its own.

```json
{
  "entries": [
    {"id": "OR-O001", "status": "active", "summary": "...",
     "type": "objective"},
    {"blocked_by": ["OR-D002"], "depends": "OR-D002, the user's review",
     "id": "OR-T003", "objective": "OR-O001", "status": "todo",
     "summary": "...", "type": "task"},
    {"id": "OR-D002", "revisit": "when the pan is hot",
     "status": "deferred", "summary": "...", "type": "decision"}
  ],
  "format": 1,
  "index": {"blockers": "none", "current_task": "OR-T003",
            "next_action": "...", "waiting_on_the_user": null},
  "problems": ["log/2026-12-02.md:3:not a log line  (log line format)"],
  "problems_total": 1,
  "version": "8.2.0"
}
```

- `format` changes only when a script reading the report must change.
- `entries`, by type, then ID number:
  objectives not finished,
  tasks `todo`, `in_progress` or `blocked`
  and decisions `proposed`, `awaiting_user` or `deferred`.
  Tasks add their objective and `blocked_by`,
  the entry IDs in `depends:` not yet met:
  an entry meets one when it is finished, an accepted decision,
  an active constraint or an assumption that holds,
  and an ID with no entry never does.
  Tasks with `depends:` add it as `depends`, as written, to display,
  since items outside the record, such as a review, are words.
  Deferred decisions add their `revisit:`, `null` where they have none.
- `index`, as text to display, never to parse:
  the bullets `Current task`, `Blockers` and `Waiting on the user`,
  with their indented continuation lines,
  and the text under `### Next action`,
  each `null` where the index has none:
  keep those labels and headings as the layout above has them.
- `problems`: what `record check` reports without git,
  at most 100, with `problems_total` counting them all.
- Each text is cut to 1000 characters, ending in `...` where cut.
- Keys are sorted and the output is ASCII,
  so that an unchanged record gives the same report.

It exits with 0 having printed the report;
2 for usage;
3 where an entry's fixed lines or the index's version line are broken;
4 where the index names another version;
5 where `DIR` is not a record's `objectives/` directory,
or a file in it is unreadable or past the limits;
and 1 for the host's own errors, such as a full disk.
Messages go to stderr,
with characters that are not printable escaped,
line breaks in names included.
