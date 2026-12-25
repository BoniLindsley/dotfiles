# Starting and finishing

## Starting

When no record exists:

1. Agree the objective with the user,
   with observable acceptance criteria and how to check each.
2. In git, create the objectives branch from the trunk
   and check it out as described in [git-setup.md](git-setup.md):
   `git branch meta/<trunk>/objectives <trunk>`,
   then the exclusion, worktree and sparse-checkout commands.
   Without git, create `.meta/objectives/` in the working directory.
3. In `objectives/`, create `entries/` and `log/`,
   and copy this skill's `SKILL.md`, `working.md`, `entries.md`,
   `git-setup.md`, `lifecycle.md` and `record.sh` into `skill/`,
   so that the record keeps the version it follows.
   `converting.md` and `DECISIONS.md` stay out:
   the installed skill converts, and the reasons are not needed to work.
4. Write the entries ([entries.md](entries.md)):
   at least one objective with its criteria
   and an ordered first plan in its `## Tasks`,
   a file for each of those tasks,
   and known decisions, constraints and assumptions.
5. Write `objectives/OBJECTIVES.md` with the layout in [working.md](working.md):
   the version line and `Status` with an exact next action;
   run `sh skill/record.sh list` and `sh skill/record.sh check`.
6. Log the start, and commit, for example `Add O-001: <outcome>.`,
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
   if any, and run `sh skill/record.sh check`.
6. Cite the final commit by stable ID in `## Delivered`,
   commit the update, and log it.

Nothing moves: the entry stays where it is,
and leaves `sh skill/record.sh list` because of its status.
The record keeps finished objectives
as the audit trail and the starting point for later maintenance.
