# Instruction backlog 3.3.0

Agents never edit skills or the user's `AGENTS.md`,
and a project's `AGENTS.md` changes only with the user's approval.
Lessons about them are easy to lose:
by the end of a session the user's exact words are gone,
and the next session repeats the mistake.

The instruction backlog keeps each lesson as it is found,
with the change it suggests, in files of its own,
so that a session loads only a short description of each,
the user can apply it later,
and agents in the meantime can follow it.

## Where things go

| What was found | Where it goes |
| --- | --- |
| Applies only to the current work | The objectives record, if there is one |
| A change to a skill, the user's `AGENTS.md`, or the project's `AGENTS.md` | The instruction backlog, until resolved |
| Why a change was applied or rejected | The target's decision record |

Agent memory is read only by one tool,
so do not use it in place of the backlog.

## The backlog

The backlog is the directory `.boni/instruction-backlog/`,
beside an empty file `.boni/instruction-backlog.md`
that tells a session start, by name alone, to load this skill,
with `.boni/` at the root of the project,
or in the working directory without one.
`.boni/` holds agent state for the project.
In Git, run `git ls-files -- .boni/instruction-backlog{,.md}`
in Bash at the project root before creating a backlog.
Stop if anything is tracked.
Add both rules to the common Git directory's local exclusions
and verify them before writing.

```sh
exclude="$(git rev-parse --git-common-dir)/info/exclude"
mkdir -p "$(dirname "$exclude")"
for rule in /.boni/instruction-backlog/ /.boni/instruction-backlog.md; do
  grep -qxF "$rule" "$exclude" || printf '\n%s\n' "$rule" >> "$exclude"
done
git check-ignore -v -- .boni/instruction-backlog/probe .boni/instruction-backlog.md
```

`git clean -fdx` deletes excluded files, so it would delete the backlog.
Warn before running it.

Do not keep it in `/tmp`, a scratchpad or another temporary directory.
If it cannot be written,
say so and give the entry in the reply instead.

```text
.boni/instruction-backlog.md      Empty: marks that there is a backlog.
.boni/instruction-backlog/
  version                 3.3.0: the skill version the backlog follows.
  I-004/description.md    Always read while in effect: target, and when it applies.
  I-004/instructions.md   Read when it applies: the override.
  I-004/decisions.md      Read when recording or resolving: status, findings, reasons.
```

Start a new backlog by writing its `version` file,
one line holding this version,
then creating `.boni/instruction-backlog.md`, empty.
Keep both while the backlog has no entries.
For upgrades follow the skill’s [version policy](../../versions.md).

## Decision records

Keep the reasons for applied and rejected changes
in `DECISIONS.md` next to the target,
or for a project's `AGENTS.md` in its commit message.
One entry per decision:
`D-<n>`, status (`accepted`, `rejected`, `superseded`),
the target's version if any, the change,
and the reason in the user's words with the date,
without project names.
Read it before proposing a change to the target,
and do not propose a rejected change again
unless something new speaks for it.

## Read it

Print the description of each entry in effect
with this version's `load.sh`, run from the project root:

```sh
bash <this skill's directory>/versions/3.3.0/load.sh
```

Where a description applies to the work at hand,
read the entry's `instructions.md`
and follow it over the file it targets, until the target is changed.
Where two entries change the same instruction, the later ID wins.
If `load.sh` fails, fix the entry it names.

## Record as found

Add an entry when it happens, not at the end of the session:

- the user corrects the agent, rejects an approach,
  or repeats an instruction;
- a skill or `AGENTS.md` turns out to be wrong, missing, unclear,
  out of date, or in conflict with another instruction;
- following an instruction cost real effort
  that a better instruction would have saved.

Keep an entry only if a future agent would act differently because of it.
If an unresolved entry already covers it, add to that entry.

Each entry is a directory named after its ID, with three files:

```text
I-004/description.md
  Target: skill:objectives-record
  Applies when the objectives index grows past a few hundred lines.

I-004/instructions.md
  Keep the index short: summarize long decisions in it,
  with details in `details/D-xxx.md`.

I-004/decisions.md
  status: active

  - 2026-10-27, user, on an index of 1000 lines: "Keep the index short."
```

- **ID:** `I-` and three digits, permanent, never reused.
  IDs are unique only within one project.
- **`description.md`:** a line `Target: ` and the target,
  `skill:<name>`, `user:AGENTS.md` for `~/.agents/AGENTS.md`,
  or `project:AGENTS.md`:
  the narrowest file that every agent needing the lesson reads.
  Then when the entry applies, in a line or two,
  so that an agent can tell from it alone
  whether to read the instructions.
- **`instructions.md`:** the instruction, as the target would say it,
  naming the section it changes if any.
  It can be left for later in a `proposed` entry.
- **`decisions.md`:** a first line `status: ` and the status,
  then dated notes: what was found, the user's words,
  alternatives weighed, and each change of status with its reason.
  Statuses are `proposed` (an agent's finding),
  `active` (the user's instruction, or a proposal the user approved),
  `drafted` (with the draft's path and the version it starts from)
  and `rejected` (with the user's reason).
  `load.sh` prints the entries `active` or `drafted`.

Keep each file to a few lines.
An entry that needs more is probably several entries.
An agent's finding becomes `active` only when the user approves it.

Find the entries for one target across projects,
including backlogs still awaiting migration.
Read each one's status:

```sh
find ~ \( -path '*/.boni/instruction-backlog/I-*/description.md' -o \
  -path '*/.meta/instruction-backlog/I-*/description.md' \) \
  -exec grep -lx 'Target: skill:objectives-record' {} +
```

Do not interrupt the user's request to discuss entries.

## Resolve

When the user asks to address the backlog,
first check whether `.meta/drafts/` still exists.
If so, let the user move or reconcile shared drafts before drafting.
Check outstanding draft paths with the user after a move.
Keep historical notes and sent messages as written.
Add the current path to affected entries and flag stale reminders.
Before writing drafts in Git, check for tracked files,
exclude `/.boni/drafts/` locally and verify the rule.

1. Group the entries `proposed` or `active` by target
   and propose each change.
2. Write each change as a draft, even with the user's approval,
   for the user to install:
   for a skill, a copy of its whole directory
   in `.boni/drafts/skills/<name>/`;
   for the user's `AGENTS.md`, a copy with its `DECISIONS.md`
   in `.boni/drafts/user-agents/`.
   A project's `AGENTS.md` changes in place,
   only with the user's approval.
3. Follow the target's own conventions:
   its version, its maintenance rules,
   the agents-md-maintainer skill for a project's `AGENTS.md`.
4. Include the decision record entry in the draft,
   also for a rejected change, which then drafts only that entry.
   Build it from the entry's `decisions.md`,
   and the change from its `instructions.md`.
   Set each entry's status to `drafted` or `rejected`,
   noting for `drafted` the draft and the version it starts from,
   for example "drafted: `.boni/drafts/skills/objectives-record/`, from 4.0.0".
5. Where the project has a mailbox at `.boni/mailroom/maildir/`
   and the planner skill is installed,
   offer to mail the planner a reminder for each draft,
   so that the user integrates it later;
   show the message, and send it only when the user agrees.
   It is a note for the planner, as the planner skill's
   "A note for the planner" says, one line per entry,
   briefly describing the change so that the user remembers it:

   ```text
   Note for the planner, from myproject, 2026-12-05:
   - myproject:I-004 Integrate .boni/drafts/skills/objectives-record/, from 4.0.0: keep the index short.
   - myproject:I-007 Integrate .boni/drafts/skills/objectives-record/, from 4.0.0: rejected, list only open entries.
   ```

   Send it as that skill's `project.md` says under "Replying",
   with the subject `Integrate draft: <target>`
   and a key naming the entries, such as `backlog-I-004-I-007`.
   Add "mailed: <key>" with the date to each entry's `decisions.md`.
   No entry's files are sent: the draft and the entries stay here.
   Without a mailbox, or when the user declines, nothing is sent.
6. Once the installed target matches the draft,
   delete the entry's directory.
   Delete entries that became moot, such as superseded ones.

Never store secrets, credentials or tokens
in the backlog or a decision record.
