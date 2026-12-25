# Where the record lives

## In git

A repository has one objectives branch,
named after its trunk, `meta/<trunk>/objectives`,
for example `meta/main/objectives` for `main`.
The objectives directory is `objectives/` at its root, and only there.

- **One record per repository.**
  Work on any code branch is recorded there,
  so IDs never collide and records never need merging.
  Work on the trunk.
  Before switching to another branch for work
  expected to add objectives, ask the user.
- **Code branches never contain it.**
  Code commits never add or change anything under `objectives/`.
- **The branch runs parallel to the code.**
  `meta/<trunk>/objectives` is an orphan branch:
  it shares no history with the code and holds only `objectives/`,
  so git refuses to merge it into a code branch
  without `--allow-unrelated-histories`; never pass that.
  Nothing under `objectives/` is cherry-picked into a code branch.
  The record follows the code by citing its commits
  by stable ID (below), which survives rebases;
  a merge would point at commits that a rebase replaces.
- **The `meta/` prefix** marks the branch as about the project,
  not part of it.
  Other branches of this kind,
  such as `meta/<trunk>/time-tracking`,
  belong in the same namespace.

Check the objectives branch out at `.boni/objectives/<trunk>`
inside the code checkout,
so that it is within reach of tools that work in the project directory.
Before creating a worktree, check `.meta/objectives/`
and `.boni/objectives/` for existing records.
Run `git ls-files -- .boni/objectives` from the code root
and stop if it lists any files.
Set up the local exclusion for a new or existing branch, then verify it.
Stop on any error or if the rule does not apply.

```sh
exclude="$(git rev-parse --git-common-dir)/info/exclude"
mkdir -p "$(dirname "$exclude")"
grep -qxF '/.boni/objectives/' "$exclude" ||
  printf '\n/.boni/objectives/\n' >> "$exclude"
git check-ignore -v -- .boni/objectives/probe
```

For a new branch only, start it as an orphan.

```sh
git worktree add --detach --no-checkout .boni/objectives/<trunk>
git -C .boni/objectives/<trunk> switch --orphan meta/<trunk>/objectives
```

An existing orphan branch is checked out with
`git worktree add .boni/objectives/<trunk> meta/<trunk>/objectives`.
A branch started from the trunk before 7.2.0,
for which `git merge-base <trunk> meta/<trunk>/objectives` prints a commit,
still holds the code files;
check it out with a sparse checkout limited to `objectives/`:

```sh
git worktree add --no-checkout .boni/objectives/<trunk> meta/<trunk>/objectives
git -C .boni/objectives/<trunk> sparse-checkout init --no-cone
git -C .boni/objectives/<trunk> sparse-checkout set '/objectives/'
git -C .boni/objectives/<trunk> checkout
```

The index is then `.boni/objectives/<trunk>/objectives/OBJECTIVES.md`.

- `.boni/` holds agent state for the project, not only this record,
  such as the instruction backlog.
  Keep the record under `.boni/objectives/` and nothing else there.
- The exclusion goes in `.git/info/exclude`, not `.gitignore`,
  so that no code commit mentions it.
  The command adds it only if it is missing.
- The orphan branch has no code commits,
  so pushing it publishes none,
  and it keeps no rewritten code commit reachable.
- `git clean -fdx` in the code checkout skips the worktree,
  because it holds its own repository link;
  only `git clean -ffdx` would remove it.
- Tools that skip hidden directories,
  such as pytest's default collection, also skip it.

Read the index without a worktree with
`git show meta/<trunk>/objectives:objectives/OBJECTIVES.md`.

Work on other code branches cites their commits by stable ID, as below.
A commit cited on a branch deleted without merging
leaves an ID that `check` reports.

## Recording changes

In git, every change to the record is a commit on its objectives branch.
Each commit describes the change to objectives, tasks or decisions,
not the code.
The record itself keeps the history, in its entries and its log:
git makes it easy to share and to see when things changed,
but nothing should be recoverable only from git.

### Commit record updates

Every update is an ordinary commit on the objectives branch
that changes only files under `objectives/`.
The message describes only the change,
for example `Record OR-T053 done for OR-O008.`
or `Accept OR-D027: the first pancake goes to the cook.`

Code commits describe the code on their own,
never pointing into the record (`entries.md`, "IDs"):
the record cites them by stable ID, not the other way round.
When code completes a task or an objective,
cite the commit that completes it by stable ID
in the entry's `## Evidence` or `## Delivered`,
in the same update that marks it done.
When several tasks were finished before being recorded,
cite each one's own completing commit.

### Find what has not been recorded

```sh
record unrecorded
```

This lists the code commits on the trunk
newer than the newest commit the record cites,
which is work the record may not describe yet.
Check it at the start of every session.
Commits that complete nothing,
such as a refactor before a task's code,
stay listed until a later commit is cited.
If the newest cited commit loses its stable ID,
the list starts from an older one:
it shows more, never less.
If no cited commit is on the trunk,
the list would be its whole history, which says nothing about the record:
it says why on stderr, lists only the newest 10 commits,
and exits with status 1.
Treat that as unknown, not as unrecorded work:
fix what it names, such as a missing notes ref, then run it again.

### Cite commits by stable ID

Rebasing or amending the code branch gives its commits new hashes,
so a hash in the record stops naming the commit.
Cite a code commit by a stable ID instead,
such as `commit_qurnxwovwwourvty`,
followed by its subject for readers:

```sh
record cite <commit>
```

`<commit>` resolves where `record` runs:
inside the record, `HEAD` is the record's own commit,
so run it from the code checkout or give the commit's hash.
`cite` refuses a commit that no code branch has.

`cite` prints the commit's stable ID, creating it if needed:
`commit_` and 16 random letters from `k` to `z`,
which are never hex digits, so it cannot be taken for a hash.
It keeps the ID as a note in `refs/notes/stable-id`,
and adds that ref to `notes.rewriteRef`,
so that `git rebase` and `git commit --amend`
copy the note to the rewritten commit.
Nothing is noted or configured until a commit is cited,
which a new record does when it starts ([lifecycle.md](lifecycle.md)).

`record commit <ID>` lists the commits on code branches
whose note holds the ID,
and `record check` reports IDs that no such commit holds,
unless the log marks them dropped.

- **Squashing** keeps the notes of all the commits squashed,
  so every ID still names the result.
- **Lost IDs:** splitting a commit, `git cherry-pick`,
  merges by a hosting service, `git filter-repo`,
  and rewrites in a clone without the configuration
  copy no notes.
  Find the commit by the subject cited with it,
  and cite it again.
- **Dropped commits:** when a cited commit leaves every code branch,
  dropped by a rebase or with its branch,
  leave the lines citing it as they are,
  and log, starting the line with its ID,
  `record log "<ID> dropped: <why, and where its work went>"`,
  citing any commit that took its work.
  `record check` then accepts the ID,
  and reports it again if a code branch still has it.
- **Stops in `git rebase`,** such as `edit`,
  misplace notes: rebase copies them only when it finishes,
  so a commit amended at a stop keeps no note,
  and a commit added at a stop receives the note
  of the commit stopped at.
  After such a rebase, check each cited ID with `record commit <ID>`,
  and move a misplaced note with
  `git notes --ref=stable-id copy <from> <to>`,
  then `git notes --ref=stable-id remove <from>`.
- **Not shared by default:** `git push` does not send notes.
  Push `refs/notes/stable-id` with the objectives branch,
  only when the user asks,
  and set `notes.rewriteRef` in the other clone.
- Cite a hash only for a commit
  that has been published on a branch that is never rewritten.

### Publishing

Push objectives branches only when the user asks.
Unpublished commits on an objectives branch may be rewritten
to improve them.
Published ones may not.

## Without git

Keep the objectives directory at `.boni/objectives/` in the working directory,
and skip the branch rules.
If the location is not writable,
say that progress cannot be kept between sessions.
Never claim persistence without a successful write.

## Not in temporary directories

Do not keep the record in `/tmp`, a scratchpad or another temporary directory,
even when it is easier to reach.
They are cleared on restart or by cleaners,
and session scratch directories can be wiped between sessions,
so a record there can vanish without warning.
Copies there are fine for scratch work, never as the record.
