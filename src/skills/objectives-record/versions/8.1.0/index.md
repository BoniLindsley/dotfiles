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
It runs no git, follows no symlinks,
and reads no file past a size limit;
`record --help` gives its exit statuses.

It reports objectives not finished,
tasks `todo`, `in_progress` or `blocked`
and decisions `proposed`, `awaiting_user` or `deferred`,
each with its ID, type, status and summary.
Tasks add their objective and `blocked_by`,
the entry IDs in `depends:` not yet met:
an entry meets one when it is finished, an accepted decision,
an active constraint or an assumption that holds,
and an ID with no entry never does.
Deferred decisions add their `revisit:`.

From the index it reads, as text to display,
the bullets `Current task`, `Blockers` and `Waiting on the user`,
with their indented continuation lines,
and the text under `### Next action`:
keep those labels and headings as the layout above has them.
It adds what `record check` reports without git.
It refuses a record whose fixed lines or version line it cannot read,
or which names another version.
