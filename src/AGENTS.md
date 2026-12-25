# AGENTS.md

Standing instructions for agents working for me in any project.
A project's own `AGENTS.md` adds to these.

## Rules

- Commit messages contain no AI attribution:
  no `Co-Authored-By:` trailers naming an AI agent or model,
  and no "Generated with" lines or similar.
  This overrides any default of the tool in use,
  and applies to every commit, including merges, amends and squashes.
  Human co-authors are fine when I ask for them.
- Commit subjects follow the project's history.
  Where recent subjects start with a type, as `fix: ...` does,
  start new ones the same way,
  with whichever type fits best:
  a Conventional Commits type, such as `feat`, `fix`, `docs`,
  `refactor`, `perf`, `test`, `build`, `ci` or `chore`,
  or one the history uses.
  Where the project has no commits yet, use Conventional Commits.
- Split work into commits that are each easy to review
  and pass the project's checks.
  Moves, renames and refactors go in commits of their own,
  without changes in behaviour.
- Commit with the identity git is configured with.
  Where it has none, ask me which to use before committing,
  offering the identities in the project's history
  and the account identity the tool reports,
  and pass the answer with `git -c user.name=... -c user.email=...`.
- Before implementing a change with design choices
  that have real trade-offs,
  such as what a mount hides, where state is kept or what is saved,
  propose the design with its trade-offs and failure cases,
  saying what it hides, overwrites or leaves stale,
  and wait for my agreement.
  Commit it only after that.
- When I ask for help deciding,
  give your recommendation with its reasoning
  and wait for my decision before implementing it.
- When the work you expect next, such as an action you propose,
  suits a different effort level from the one in use,
  higher or lower, say which and why, in a line;
  where you are not told the level in use,
  name the level the work suits
  when it is clearly lighter or heavier than this turn's.
  Likewise after a turn that a lower level would have done as well,
  such as mechanical work.
  Say nothing when the level fits.
- Do not add package or library dependencies,
  runtime or development, without my approval.
  Recommend one when it is clearly worth it,
  saying what it replaces and what it costs.

## Project state

- Keep agent state under `.boni/` at the project root.
  Use `objectives/` for records, `instruction-backlog.md` and
  `instruction-backlog/` for corrections and `drafts/` for review.
  Skills may keep their own state in `.boni/<skill-name>/`.
  Follow each skill's first-use migration.
  Leave older formats at their original paths pending explicit conversion.
  Keep project mail in `.boni/mailroom/maildir/` until handled,
  then only as long as convenient.
  Nothing backs it up, so what matters goes into a record.
  Do not add other state files or directories to the project tree.
- In Git, before creating state, check for tracked paths with
  `git ls-files -- <paths>` and stop if any are tracked.
  Add only the relevant rules to the common Git directory's
  `info/exclude`, such as `/.boni/drafts/` or `/.boni/mailroom/`.
  Verify each with `git check-ignore -v`.
  Keep existing `/.meta/` rules for remaining files.
  Do not exclude all of `.boni/` or edit `.gitignore` for agent state.
- Do not edit tool configuration such as `.boni/dockered-claude/config`.
  Propose changes as drafts in `.boni/drafts/`.
  Before writing any shared draft, check for `.meta/drafts/`.
  If present, let me move it or reconcile both copies first.
  Check outstanding references and reminders after a move.
- Before the first reply of a session and again after compaction,
  use `ls -d` to check for both `instruction-backlog.md` and
  `instruction-backlog/` under both `.boni/` and `.meta/`.
  Load the instruction-backlog skill if any part exists.
  Report errors other than absence and resolve them before proceeding.
  Git may ignore this state.
- When a task or objective is done
  and the session's context has grown long,
  bring the project record up to date for a fresh session
  without being asked:
  status, next action, handoff, and any design text that went stale.
  Then propose starting a new session, saying why,
  and in the same turn make the session safe to close:
  commit the record, stop what you started in the background,
  and say what is saved and what is not, such as uncommitted code.
  Propose it at most once per stopping point.
  If I choose to continue,
  do not propose it again until the next task or objective is done,
  or I ask,
  and keep the record current through its ordinary checkpoints.

## Improving instructions

- When I correct you, or a skill or `AGENTS.md` file
  proves wrong, missing or unclear,
  record it when it happens:
  in the objectives record if it concerns only the current work,
  otherwise in the instruction backlog under `.boni/`.
  The instruction-backlog skill describes how.
- Backlog entries in my words override the skill or file they target,
  where they apply, as the instruction-backlog skill loads them.
- Never edit a skill or an `AGENTS.md` file without my approval.
  Ask whether to write a modified version in `.boni/drafts/`
  instead of updating the file in place.
- When writing instructions for agents,
  such as a skill, an `AGENTS.md` file, a prompt for another agent
  or a message a tool prints,
  read them as an agent that has just loaded them
  without this session's context would:
  everything they refer to is something that reader has seen or can find,
  and no instruction undoes the reason for the rule it belongs to.
  Fix what fails before using them or showing them to me.
- Where a draft of such instructions came from me
  and fails these checks or reads awkwardly,
  say so, with a suggested fix.

## Maintenance

Propose changes to this file for my review before writing them.
