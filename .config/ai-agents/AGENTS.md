# AGENTS.md

Instructions for agents working in this repository,
which holds the user's skills and their `AGENTS.md`.
They add to the user's `AGENTS.md`.

## Layout

- `src/` is what containers see, read-only, as `~/.agents`:
  the user's `AGENTS.md`, `DECISIONS.md` and `skills/`.
- `bin/` holds tools for maintaining it.

## Rules

- Lessons about a skill or an `AGENTS.md` file found here
  are work for this repository:
  record them in its objectives record,
  as objectives or tasks to change the file,
  not in an instruction backlog.
  A correction to follow until the file changes is a constraint.
- Changes to a skill or an `AGENTS.md` file here
  are made in place under `src/`,
  for the user to review in the working tree,
  not drafted in `.meta/drafts/`.
