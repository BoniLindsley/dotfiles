# Converting to objectives-record 8.2.0

The skill runs `record migrate <project root>` on first use.
Here `record` means `python3 <this release's directory>/bin/record`.
The root must be absolute.
From 8.0.0 and 8.1.0 the entry format stays the same.
This adopts the stricter checks and status report introduced in 8.1.0.
For older records, convert to 8.0.0 only at the user's request,
following [its conversion instructions](../8.0.0/converting.md).

## Before moving an older record

Stop older sessions and other writers.
Keep a verified backup outside the checkout for standalone data.
For Git, save outstanding changes and check the worktree registration
with `git worktree list --porcelain`.
Use the code checkout that owns the worktree.
Do not move a parent directory containing registered worktrees.

## What changes

The command validates the old record with the new checks.
In Git it protects `/.boni/objectives/` locally
and uses `git worktree move` for a registered worktree.
It preserves `meta/<trunk>/objectives`, HEAD, history and stable IDs.
A standalone directory moves by rename.
After rediscovery and validation it replaces the index's version line.
There is no change when already current.

After a conversion run the new `record check`,
review active paths in the handoff and update them where needed.
Log the conversion with `record log`.
In Git commit the changed index and log on the record branch.
The command itself never commits.

## Recovery

Stop on competing records, missing data, a locked or dirty worktree
or a failed check. Keep both copies if they differ.
Resolve the reported condition before trying again.
If interrupted after the move, rerun with the same project root.
An old pin under the new path can finish the upgrade.
With the new pin already written, finish the checks, log and commit.
If Git registration disagrees with the filesystem,
repair it before retrying.

To reverse, stop writers and preserve the latest data including new edits.
Check that the old destination is free and excluded.
Move the current worktree back with `git worktree move`
or rename the standalone directory back to `.meta/objectives/`.
Restore the prior version line, run that release's checks,
log the reversal and commit in Git before resuming the old installation.
