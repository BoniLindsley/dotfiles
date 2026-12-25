# Converting a backlog to 3.0.0

From 2.1.0, only at the user's request.
Entries move from `.meta/instruction-backlog.md`
into directories under `.meta/instruction-backlog/`,
as [instructions.md](instructions.md) describes.
Until the `version` file is written, the backlog is still 2.1.0,
so an interrupted conversion leaves it working.

1. For each entry under `## Open`, create `I-<n>/`,
   with its number padded to three digits,
   and write its three files:
   - `description.md`: `Target: ` and the entry's target,
     then its `When` line, reworded to say when it applies.
   - `instructions.md`: its `Change`, as the target would say it.
   - `decisions.md`: its status, then its `Found` line
     and any other notes, dated.
     An `open` entry quoting the user becomes `active`;
     an `open` entry without the user's words becomes `proposed`,
     no longer loaded until the user approves it.
     Ask the user where the entry does not show which it is.
     `drafted` and `rejected` keep their status and notes.
2. Check that every entry of the old file has a directory,
   and that each `decisions.md` starts with its status.
3. Write `version`, one line: `3.0.0`,
   then run `versions/3.0.0/load.sh`, which must succeed.
4. Empty `.meta/instruction-backlog.md`, which stays as the backlog's marker.
   While it still holds entries beside a `version` file, they are ignored;
   empty it once they are checked against the directories.
