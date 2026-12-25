# Working with a record

The aim is that any later session,
by any agent with this skill,
can start useful work after reading one short file
and the few entries that file points to,
without reconstructing earlier reasoning.

## The objectives directory

```text
objectives/
  OBJECTIVES.md       Index: always read in full.
  entries/OR-O008.md  One objective: outcome, criteria, ordered tasks.
  entries/OR-T053.md  One task.
  entries/OR-D027.md  One decision.
  entries/OR-C002.md  One constraint.
  entries/OR-A006.md  One assumption.
  log/2026-10-18.md   Events of one day, one line each.
  data/OR-T053/       Files an entry needs that are not code.
```

- Entry files are authoritative.
  The index holds where work stands and the next step,
  and no lists of entries; where it and an entry disagree,
  the entry wins.
  When work finishes, only the entry's status changes, in place.
  Only data no longer needed may be deleted,
  so the record's history does not depend on git.
- A log line names the full IDs it concerns,
  so `grep -H OR-T053 log/*.md` gives an entry's history;
  one about the whole record, such as a conversion, names none.
- `record <command>` stands for
  `python3 <skill directory>/versions/8.1.0/bin/record <command>`,
  run from the code checkout or inside the record.
  The record holds no copy of the skill.
- In git, the record is `objectives/` on branch `meta/<trunk>/objectives`,
  checked out at `.meta/objectives/<trunk>`,
  never merged with code branches;
  without git, it is `.meta/objectives/`.
  Never keep it in a temporary directory.

## Session loop

### 1. Load and reconcile

1. Find the record: the skill's `version.sh` prints where its index is.
2. Read the whole of `OBJECTIVES.md` before planning or acting,
   and again after compaction,
   since a summary can drop the position and the decisions.
3. Run `record list` for the open entries,
   and `record check`.
   Where the index and the entries differ, the entries are right.
4. Compare the record with the project:
   unrecorded code commits
   (`record unrecorded`),
   the working tree, and current user instructions.
   Rerun tests only when something changed since `Last verified`,
   or the next action depends on them.
5. Repair contradictions before relying on the record:
   statuses that disagree with evidence,
   decisions still open that were answered,
   deferred decisions whose trigger has fired.
   Log material repairs.
6. If the revalidation interval has passed,
   or the next action depends on something that may have changed
   (dependencies, services, external facts),
   recheck only what could change the next work.
   Do not redo stable work because time has passed.
7. When useful, brief the user:
   current objective, where work stopped,
   open decisions or blockers, and the recommended next task.

### 2. Read the entries the work needs

Read an entry when the work at hand needs it:

- `Next action` or the current task names it;
- it is the current task's objective, or a task it depends on;
- its `applies:` covers what the work changes:
  `record applies <path>`, for each file or directory,
  including finished objectives that delivered that code;
- its summary is not enough to apply it,
  or the work may contradict it;
- the user asks about it;
- reconciling needs its evidence.

Read only the entries that apply.
A summary from `record list` is enough to know that something exists.
Entries not listed there are finished;
find them with `record applies` or `grep`
when the work touches what they cover.

### 3. Choose work

Pick the most valuable ready task:
dependencies met, no open decision blocking it,
and small enough to reach a clean checkpoint in the session.
Follow the order in its objective's `## Tasks`
unless a reason to change it is recorded.
If the user gives a time budget, use it to choose;
otherwise do not ask unless it would change the choice.
Normally keep one task `in_progress`.
Record intentional parallel work.

### 4. Ask decisions well

Make routine implementation choices without asking.
For choices that belong to the user:

- Ask one decision at a time, in plain text,
  with a recommendation first and the main alternatives.
- Record it as a decision entry, `awaiting_user`,
  with the question under `## Question` and the date in `asked`
  ([entries.md](entries.md) has the rest of its lifecycle).
- Continue with unrelated ready work while waiting.
- Record the answer in the user's own words, with the date.

### 5. Work and checkpoint

Update the record at meaningful points, not only at the end:
starting or switching a task,
finishing a meaningful step,
finding a blocker, constraint or risk,
making or receiving a decision,
completing, failing, cancelling or reopening a task,
changing an objective,
and before risky, long or interruption-prone work.
A checkpoint should let someone resume
even if the session stops without warning.

An update changes the entries it concerns,
adds one log line per event,
and, when a task changes status,
updates `Current task`, `Position` and `Next action` together,
then runs `record check`.
Make the mechanical part with the helper,
which writes header keys in order with their dates,
logs the event and runs `check`:

- `record set <ID> <status> "<log text>"` changes a status,
  with `--summary` where a decision's summary becomes its answer,
  and `--decision -` reading from stdin its `## Decision`
  and `## Consequences`, put above `## Question`;
- `record new <prefix> "<summary>" --body -`, with the body on stdin
  and a prefix such as `OR-T`,
  adds an entry with the next free ID,
  and a task to its objective's `## Tasks`;
  objectives, decisions, constraints and assumptions need `--applies`,
  and a task `--objective`;
  `record --help` lists its options for header keys;
- `record log "<text>"` logs any other event.

It never edits `OBJECTIVES.md` or commits;
write the index, and the body text that needs judgement, yourself.
Put each piece of content where [entries.md](entries.md) says.

If someone else may edit the record,
re-read it just before writing and merge their changes.

The record holds what applies to the current work.
A correction or lesson that applies beyond it
belongs in the project's `AGENTS.md`,
or in the instruction backlog for skills and the user's `AGENTS.md`,
as the instruction-backlog skill describes.

### 6. Verify before marking done

A task is `done` only with evidence:
commands and results, tests, inspected output,
commits, or user confirmation
where the criterion depends on the user's judgement.
Say where the evidence came from,
for example a sandbox without a required service,
and what was not verified.
Set `completed:` to the date.

An objective is `completed` only when its acceptance criteria pass.
An empty task list is not enough.
If all tasks are done but a criterion fails,
add tasks to fix it.
If later evidence contradicts a `done` task,
reopen it, say why in the entry, and log it.
Finishing an objective is in [lifecycle.md](lifecycle.md).

### 7. Hand off

Before the session ends,
make `Status` concrete enough to start the next session immediately:
the exact position,
one executable next action with its expected result,
open decisions and blockers,
and what to recheck after a long gap.
Avoid handoffs such as `continue implementation`.
Rewrite `Status`, `Next action` and `Handoff` to say what holds now,
rather than adding to them; history belongs in the log.
Notes that outlast the next task go to the entry they concern,
and conventions go to constraints or `AGENTS.md`.
Run `record check`.
The index's layout and the rules for each field
are in [index.md](index.md): read it before writing the index.

## Reference files

Read these only when the work needs them:

- [index.md](index.md): the layout of `OBJECTIVES.md`,
  what each field holds, what `record list` shows,
  and what `record status` reports to scripts outside the project.
- [entries.md](entries.md): header keys, statuses and body headings
  of each entry type, IDs, what goes where, data files, invariants.
- [git-setup.md](git-setup.md): where the record lives in git and why,
  the worktree commands, commits, citing code commits
  (`record cite`, `commit`, `unrecorded`),
  the record without git.
- [bin/record](bin/record): the helper; `record --help` lists its commands.
- [lifecycle.md](lifecycle.md): starting a record, finishing an objective.
- [converting.md](converting.md): converting an older record.
