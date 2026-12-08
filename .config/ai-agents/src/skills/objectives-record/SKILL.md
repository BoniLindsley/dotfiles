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
  version: 7.3.0
---

# Objectives record

Each record follows the version of this skill its index names,
kept in full in `versions/<version>/`,
so that installing a newer release changes no record.

## Load

Find the records and their versions with this skill's `version.sh`,
run from the project root:

```sh
bash <this skill's directory>/version.sh
```

It prints one line per record: its version, a tab, and its index.

- Read `versions/<version>/instructions.md` in this skill's directory,
  and follow it for that record.
- An index printed as `<branch>:<path>` is on a branch not checked out:
  check it out as that version's instructions say.
- Where this skill has no directory for the version,
  newer than the skill or removed,
  do not work on the record; tell the user.
- `unknown` is an index older than version 4,
  or not a record: tell the user,
  and see `versions/6.5.0/converting.md` for converting it.
- Several lines: ask the user which record to work with.
- Nothing printed: there is no record.
  Start one only as the latest version's `lifecycle.md` says,
  the highest version under `versions/`.

Where a record's version is older than the latest,
mention in the briefing that it can be upgraded.
Upgrading, at the user's request only,
and releasing a new version are in [versions.md](versions.md).
Reasons for the skill's design are in [DECISIONS.md](DECISIONS.md).
