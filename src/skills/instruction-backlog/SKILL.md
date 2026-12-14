---
name: instruction-backlog
description: >
  A project's backlog of corrections to skills and AGENTS.md files,
  which agents may not edit; the user's corrections apply until resolved.
  Use at the start of a session when `.meta/instruction-backlog.md` exists,
  whenever the user corrects the agent, rejects an approach
  or repeats an instruction,
  whenever a skill or AGENTS.md proves wrong, missing, unclear
  or in conflict with another,
  and when the user asks to review or apply pending instruction changes.
metadata:
  version: 3.1.0
---

# Instruction backlog

Each backlog follows the version of this skill it was started
or last upgraded with, kept in full in `versions/<version>/`,
so that installing a newer release changes no backlog.

## Load

At the start of a session, and again after compaction,
find the backlog's version with this skill's `version.sh`,
given the project's root as an absolute path:

```sh
bash <this skill's directory>/version.sh <project root>
```

- Make sure `<project root>` is the top of the checkout you are working in,
  not a subdirectory or an objectives record's worktree,
  such as `.meta/objectives/<name>`.
  The script refuses such a path,
  and prints a likely project root where it can:
  run it again with that path
  if it is the root of the project you are working in.
- It prints nothing without a backlog.
- Otherwise it prints the version.
  Read `versions/<version>/instructions.md` in this skill's directory,
  and follow it for the backlog: loading, recording and resolving.
- Where this skill has no directory for that version,
  newer than the skill or removed,
  ignore the backlog and tell the user.

A project without a backlog starts one with the latest version,
the highest under `versions/`, as its instructions say.

When the user asks to upgrade a backlog,
or to change this skill, read [versions.md](versions.md).
Reasons for the skill's design are in [DECISIONS.md](DECISIONS.md).
