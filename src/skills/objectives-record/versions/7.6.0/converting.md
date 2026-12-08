# Converting a record to 7.6.0

Convert only at the user's request.
Until then, the record keeps working with the version it names.
A record older than 7.0 is first converted to 7.0.0,
with `versions/7.0.0/converting.md`.

## From version 7.0, 7.1, 7.2, 7.3, 7.4 or 7.5

The layout does not change.
From 7.5, `record next` reads IDs only from entry file names,
criteria under `## Acceptance criteria`,
and log lines `- <old> renamed: now <new>` (`entries.md`, "IDs");
`record check` reports a log line naming an entry ID with no file;
`record log` accepts a line naming no ID;
and `record cite` refuses a commit on no code branch.
From 7.4, the helper reads `commit_` stable IDs only as whole words,
`record check` reports `commit_` words of the wrong length,
accepts a cited commit the log marks dropped
(`git-setup.md`, "Dropped commits"),
and `record unrecorded`, with no cited commit on the trunk,
says why on stderr, lists only the newest 10 and exits with status 1.
A record started from 7.5.0 cites the trunk when it starts;
an existing record needs nothing for it.
From 7.3, `record set` gains `--decision -`.
From 7.0, 7.1 or 7.2, the helper `record.sh` becomes `bin/record`,
in Python, with the same commands and `set`, `new` and `log` added.
It needs `python3`.

1. In `OBJECTIVES.md`, change the version line to
   `Follows the objectives-record skill, version 7.6.0.`
2. Run `record check` and fix what it reports.
   For a log line naming an ID with no entry, leave the line as it is:
   if the entry was renamed, or the ID never got an entry,
   log `record log "<ID> renamed: now <new ID, or none: why>"`.
3. Commit, for example `Convert the record to objectives-record 7.6.0.`,
   and log the conversion.

New objectives branches start as orphans, from 7.2.0;
recreating an existing branch as an orphan rewrites it:
do it only at the user's request,
and only while the branch is unpublished.
