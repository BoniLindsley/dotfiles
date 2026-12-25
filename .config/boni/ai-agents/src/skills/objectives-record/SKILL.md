---
name: objectives-record
description: >
  Keep work resumable across interrupted sessions
  with a record of objectives, tasks and decisions.
  Use when an objective is unlikely to finish in one session,
  when work stops to be resumed later,
  when the user asks to continue at the start of a session,
  asks about the project's state or progress,
  or mentions the objectives record.
metadata:
  version: 8.2.0
---

# Objectives record

Each record names its release in its index.
Releases are kept in full in `versions/<version>/`.

## Load

Use the absolute root of the code checkout or standalone project.
Both commands refuse subdirectories of a checkout and record worktrees.

1. Find records without changing them.

   ```sh
   bash <this skill's directory>/version.sh <project root>
   ```

   Each line gives the version, a tab and the index.
   Stop on failure. For several records ask which to use.
   If a branch is shown as `<branch>:<path>`, check it out first.
   For 8.x use [the new setup](versions/8.2.0/git-setup.md),
   checking first for a missing registration or an existing copy.
   Run discovery again.
2. For 8.0.0, 8.1.0 or 8.2.0, and also for an empty result,
   follow the [first-use precautions](versions/8.2.0/converting.md)
   and run the migration check automatically.

   ```sh
   python3 <this skill's directory>/versions/8.2.0/bin/record migrate <project root>
   ```

   This moves a compatible older record to `.boni/objectives/`
   and changes its version to 8.2.0.
   Follow [conversion and recovery](versions/8.2.0/converting.md),
   including logging and committing a conversion.
   Stop on error, even when discovery printed nothing.
   Run discovery again and use the resulting version.
3. Read `versions/<version>/instructions.md` for that record.
   With no record, start one only as
   [lifecycle.md](versions/8.2.0/lifecycle.md) says.
   For earlier releases keep using the named version in place
   and mention that an upgrade is available.
   If its release is missing or the index says `unknown`,
   tell the user and leave it untouched.

Other upgrades require a user request.
See [versions.md](versions.md) for conversions and releases
and [DECISIONS.md](DECISIONS.md) for the reasons.
