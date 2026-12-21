# Starting and finishing

## Starting

When no record exists:

1. Agree the objective with the user,
   with observable acceptance criteria and how to check each.
2. In git, create the objectives branch as an orphan
   checked out at `.meta/objectives/<trunk>`,
   with the exclusion and worktree commands
   in [git-setup.md](git-setup.md).
   Without git, create `.meta/objectives/` in the working directory.
3. In `objectives/`, create `entries/` and `log/`.
4. Write the entries ([entries.md](entries.md)):
   at least one objective with its criteria
   and an ordered first plan in its `## Tasks`,
   a file for each of those tasks,
   and known decisions, constraints and assumptions.
5. Write `objectives/OBJECTIVES.md` with the layout in [index.md](index.md):
   the version line and `Status` with an exact next action;
   run `record list` and `record check`.
6. In git, where the trunk has commits,
   cite its newest with `record cite <trunk>`,
   naming the trunk rather than `HEAD`, which may be a task branch,
   so that `record unrecorded` lists only work after the start.
   Skip this without git or without code beside the record.
7. Log the start, with the stable ID if cited,
   for example `- OR-O001 started; trunk at commit_… (<subject>).`,
   and commit, for example `Add OR-O001: <outcome>.`,
   before doing substantial project work.

## Finishing

Before marking an objective complete:

1. Check the actual artifacts and every acceptance criterion.
2. Resolve or explicitly close remaining blockers and decisions,
   and cancel tasks that are no longer needed, with the reason.
3. In the objective's entry, set `status: completed`
   and `completed: <date>`,
   and write `## Delivered`:
   what was delivered, where (paths, commits),
   what was left out or not verified,
   and the evidence for each criterion.
   Make sure `applies` names the delivered paths.
4. For each of its `data/` directories,
   keep or delete it, and log which.
5. Set `Current task: none`,
   replace `Next action` with follow-up or maintenance guidance,
   if any, and run `record check`.
6. Cite the final commit by stable ID in `## Delivered`,
   commit the update, and log it.

Nothing moves: the entry stays where it is,
and leaves `record list` because of its status.
The record keeps finished objectives
as the audit trail and the starting point for later maintenance.
