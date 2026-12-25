---
name: instruction-backlog
description: >
  A project's backlog of corrections to skills and AGENTS.md files,
  which agents may not edit; the user's corrections apply until resolved.
  Use at session start when the instruction-backlog marker or directory
  exists under .boni/ or .meta/,
  whenever the user corrects the agent, rejects an approach
  or repeats an instruction,
  whenever a skill or AGENTS.md proves wrong, missing, unclear
  or in conflict with another,
  and when the user asks to review or apply pending instruction changes.
metadata:
  version: 3.3.0
---

# Instruction backlog

Each backlog names its release.
Releases are kept in full in `versions/<version>/`.

## Load

At session start, after compaction and before creating a backlog,
use the absolute project root, outside record worktrees.
Before upgrading, stop older writers and follow the backup guidance in
[conversion and recovery](versions/3.3.0/converting.md).

```sh
bash <this skill's directory>/version.sh --migrate <project root>
```

This automatically upgrades 3.0.0, 3.1.0 and 3.2.0 to 3.3.0
and moves the entries and marker to `.boni/`.
Without `--migrate`, the same command only reports the version.

- On failure stop and report the problem.
  Follow [conversion and recovery](versions/3.3.0/converting.md).
  Never interpret an error as an empty backlog.
  For a complete 2.1.0 backlog, load its corrections in place
  under `versions/2.1.0/instructions.md` until the user requests conversion.
  Before resolving such a backlog, check for existing `.boni/drafts/`.
  If present, stop and agree on conversion before drafting.
- On success read `versions/<version>/instructions.md`
  for the printed version and follow it to load the entries.
- Success with no output means there is no backlog.
  Start one only when needed, following
  [the current instructions](versions/3.3.0/instructions.md).

Other upgrades require a user request.
See [versions.md](versions.md) for conversions and releases
and [DECISIONS.md](DECISIONS.md) for the reasons.
