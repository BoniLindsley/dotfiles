---
name: objectives-record
description: >
  Keep work resumable across interrupted sessions
  with a record of objectives, tasks and decisions.
  Use when an objective is unlikely to finish in one session,
  when work stops to be resumed later,
  or whenever OBJECTIVES.md, a .meta/objectives or .objectives directory
  or a meta/*/objectives branch is in the project or mentioned.
metadata:
  version: 6.5.0
---

Find the record:
in git, `git worktree list` shows it at `.meta/objectives/<trunk>`,
or [git-setup.md](git-setup.md) says how to check it out.
Without one, start it as [lifecycle.md](lifecycle.md) says.

Follow the record's `skill/working.md` if it exists,
otherwise the rules in its `OBJECTIVES.md`.
If the record follows a version other than this one, 6.5.0,
tell the user it can be converted ([converting.md](converting.md)).
