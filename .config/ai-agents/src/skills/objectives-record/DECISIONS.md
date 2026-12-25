# Decisions: objectives-record

Why this skill is as it is,
and changes that were rejected.
Read before proposing a change to it; not needed to use it.
Records start at 5.1.0; earlier reasons were not kept.

- **D-1** `[accepted]` 5.1.0: Convert an older record
  only with the user's approval.
  - Change: until converted, follow the record's own rules block;
    "Find the record" covers older locations.
  - Reason: the skill said how to convert but not when,
    and conversion moves a worktree and rewrites the rules block,
    so it is not a routine choice.
    Found by an agent, 2026-10-27, on a 4.0.0 record under 5.0.0.
- **D-2** `[accepted]` 5.1.2: `Next action` must still be current.
  - Change: invariant 8 adds "and `Next action` belongs to it
    or to the task that comes next"; invariant 9 adds
    "that has not been done yet"; step 5 says to update
    `Current task`, `Position` and `Next action` together
    when a task changes status.
  - Reason: a task was recorded done
    while `Next action` still described it,
    and invariant 9 accepted any concrete, executable step.
    User, 2026-10-30: "Why was "Next Action" not updated?
    Does `objectives-record` need updating for this?"
- **D-3** `[accepted]` 5.2.0: Data files under `data/<ID>/`.
  - Change: a `data/` directory per ID for files a task needs
    that are not code, named by their entry; invariant 14;
    small text only, large or private data stays outside;
    data no longer needed may be deleted with a log line;
    finishing an objective decides keep or delete;
    the rules block changes.
  - Reason: a Windows spike and its outputs were kept
    in an uncommitted drafts folder, which is meant for drafts
    under review, and a cited output file went missing unnoticed.
    User, 2026-10-30: "Suggest changes to the `objectives-record`
    skill to accomodate for data files needed for tasks,
    but should not be part of the code base, as in this case."
    Rejected: listing data files in `Artifacts`;
    keeping them outside the record.
- **D-4** `[accepted]` 5.3.0: Log lines only in daily files.
  - Change: `log/<YYYY-MM-DD>.md`, one file per day;
    no `## Log` section in the index; invariant 16;
    the rules block changes; conversion from 5.0 to 5.2.
  - Reason: an index log of about 85 lines was read every session
    and used for no decision. User, 2026-10-30:
    "Is the log usually used? Consider splitting the logs by day
    instead, and may be always write logs outside of the index."
- **D-5** `[superseded]` 5.3.0, replaced by D-6 in 6.0.0:
  Always archive finished tasks
  and objectives, each in a commit of its own.
  - Change: done tasks and completed or cancelled objectives move
    to detail files in the commit right after the one that marks them,
    changing nothing else; invariant 15; the rules block changes;
    "Finishing" archives after the final merge.
  - Reason: an index reached 563 lines with done tasks still in it,
    since they moved only "once their notes are no longer needed".
    User, 2026-10-30: "Consider changing the skill to always archive
    completed tasks and objectives." And: "Consider having task and
    objective update commits, such ask marking as completed,
    as separate commit from archiving them,
    so the last update before archiving is easily seen."
- **D-6** `[accepted]` 6.0.0: One file per entry; the index lists
  open entries rebuilt from their headers.
  - Change: `entries/<ID>.md` for every objective, task, decision,
    constraint and assumption, authoritative over the index;
    `list.awk` rebuilds `Open entries`; only `Status`, `Next action`,
    `Handoff` and `Artifacts` are hand-written; objectives list their
    tasks in order without statuses; rejected approaches are
    decisions; header rules for searching (one key per line,
    a parent key `objective`, IDs in full, never ranges);
    nothing moves when work finishes, replacing D-5's archive commits;
    `details.md` becomes `entries.md`; invariants rewritten.
  - Reason: a 413-line index was about half irrelevant to the next
    task, and archiving still moved entries. User, 2026-10-30:
    "what about always storing objective information in the details
    directory? This avoids moving." Then: "Objectives and tasks all get
    their own files. [...] If status drift apart, I would expect the
    details files to be more up to date." And: "This looks more and
    more like a database than a document, which is fine."
    Rejected: one file per objective holding its tasks
    (done tasks accumulate; still moves); a stored index of tasks by
    parent (searchable from headers, and would drift).
- **D-7** `[accepted]` 6.0.0: Logs hold events; entries hold state.
  - Change: log lines record events naming full IDs, in daily files;
    entries hold current state and findings, edited in place,
    with meaningful rewrites logged; a finding goes to the entry
    that will use it, citing its source; conventions become
    constraints, not `Handoff` items.
  - Reason: an earlier proposal appended dated notes to entry files.
    User, 2026-10-30: "Not sure about keeping logs in decision or
    details file. Are logs not mostly events that happened?"
- **D-8** `[accepted]` 6.0.0: ID allocation.
  - Change: entries with files get record-wide IDs, the next from
    `entries/` and `log/`, created only if no file exists; acceptance
    criteria keep record-wide IDs (`AC-020`), defined once as
    `- AC-020:` in their objective, with an invariant for duplicates;
    one session writes the record at a time.
  - Reason: user, 2026-10-30: "How would IDs be kept unique for other
    types such as AC?" and "Is a similar numbering pattern relevant
    for tasks?" Tasks are referenced in code and commits and may
    change objective, so parent-qualified task IDs were rejected.
    Parent-qualified criteria (`O-008.AC-1`) were drafted, then
    dropped; user, 2026-10-30: "If AC can be searched easily as with
    tasks, can they be kept without an objective ID prefix for now?"
    Studied: git-issue (one directory per issue, status as a tag,
    no stored index); not copied: identity and dates from git history.
- **D-9** `[superseded]` 6.1.0, narrowed by D-12 in 6.2.0:
  `record.sh` replaces `list.awk`.
  - Change: one POSIX shell helper per record with `list`, `update`
    (rewrites `Open entries` in place), `check` (the invariants a
    script can check), `applies <path>` (entries naming the path or a
    directory above it) and `next <prefix>`; the rules block and
    session loop use it.
  - Reason: a test session had to write its own loops to check the
    record and to splice the list into the index, and four searches to
    find what applied to one file (backlog, 2026-10-30, after a test
    report). User, 2026-10-30: "Draft the change." The checker found a
    real ID range left by the 6.0.0 conversion.
- **D-10** `[accepted]` 6.1.0: Log events take one physical line.
  - Change: never wrapped, as data rather than prose,
    so `grep` shows whole events; the date stays in the file name.
  - Reason: wrapped log entries showed only their first line in
    `grep -H T-029 log/*.md` in the test session.
- **D-11** `[accepted]` 6.1.0: Smaller SKILL.md; clarified entries.
  - Change: IDs, data files and invariants move to `entries.md`,
    commits and merges to `git-setup.md` (SKILL.md 515 to about 300
    lines); tasks gain `## Scope`; a decision's lifecycle
    (`## Question` stays, summary from question to answer, task
    `blocked` only if no other work is possible); `applies:` paths
    relative to the repository root; `Current task` only an ID or
    `none`; `Waiting on the user` allows reviews and answers owed;
    conventions such as skills to load are constraints; tests rerun
    at start only when something changed; conversion from 6.0.
  - Reason: the test session's friction report (2026-10-30): SKILL.md
    was the largest fixed cost at session start; the other points were
    guesses it had to make.
- **D-12** `[accepted]` 6.2.0: A fixed entry start instead of a checker.
  - Change: every entry starts with `---`, `id:`, `status:`,
    `summary:`, and for tasks `objective:`, so `record.sh` reads them
    by position; the index holds no `Open entries` (agents run
    `sh record.sh list`), so nothing can drift; `record.sh` keeps
    `list`, `applies`, `next` and a `check` of the fixed lines,
    task objectives, ID ranges and log line format (154 to 78 lines);
    `update` and the other checks go; monthly log files are split into
    daily files on conversion instead of being kept; conversion paths
    from 5.3.0, 6.0.0 and 6.1.0 are dropped, since those versions were
    never used outside the session that made them.
  - Reason: user, 2026-10-30: "The `record.sh` script is complicated.
    Can record format be enforced better to make it simpler?" and
    "You may assume version migration is not necessary for versions
    created by this session."
  - Rejected: rules for marking a task done without meeting
    `Done when`, for answers that pick no option, and for
    `Last verified` after partial checks. They came from a test that
    staged those situations. User, 2026-10-30: "Are those really worth
    putting in the instructions? Feels adversarial if an agent wants to
    do that."
- **D-13** `[accepted]` 6.2.1: The description says only when to load.
  - Change: the description names only what the skill keeps
    and when to load it: an objective unlikely to finish
    in one session, work stopping to be resumed later,
    or an existing record, by the names that show one:
    OBJECTIVES.md, `.meta/objectives`, `.objectives`
    and `meta/*/objectives`.
    It drops the index and entry files, the git branch,
    its merges and its checkout location, long gaps between sessions,
    and the former name.
    `When to use` goes, as does the opening sentence
    repeating the description; the body opens with the aim.
    The overview states as "when X, do Y" that finished entries
    stay in place and only unneeded data is deleted.
  - Reason: user, 2026-10-30: "There is a lot of implementation detail
    in its description." The former name only mattered for conversion,
    which is started on purpose and reads `lifecycle.md`.
    User, 2026-10-30: "Migration can be explicitly triggered
    if necessary, which will necessitate reading related documents."
    The body is read only after the description has matched,
    so repeating when to use the skill there adds nothing.
    User, 2026-10-30, on the opening paragraph:
    "The whole paragraph largely repeats the header information."
    The wording of the first two lines and the stop condition
    are the user's, 2026-10-30: "Keep work resumable across
    interrupted sessions with a record of objectives, tasks and
    decisions. Use when an objective is unlikely to finish in one
    session, a session is interrupted, or whenever OBJECTIVES.md [...]"
    The overview kept its rule against moving and deleting,
    since agents tidy finished items away by habit and D-5 once
    archived them, but its double negative was hard to read.
    User, 2026-10-30: "Conditional negative instructions feel harder
    to follow. "When X, do Y" is probably simpler for agents."
  - Rejected: "a session is interrupted" as worded; an agent learns
    of a sudden interruption only once it can no longer write,
    so the condition is work stopping to be resumed later.
    Long gaps, costly context, and "the user asks for persistent
    or resumable tracking" as reasons, and an exception for trivial
    one-session work: long gaps imply several sessions,
    costly context comes with them, asking for a skill's work
    loads it anyway, and trivial work fails the first condition.
- **D-14** `[accepted]` 6.3.0: The index is rewritten, not appended to,
  and `check` limits it.
  - Change: `Status`, `Next action` and `Handoff` say what holds now,
    their history going to the log; `Last verified` only the latest;
    `Waiting on the user` by entry IDs, without optional questions;
    each `Handoff` item names the open entry it serves, and leaves
    when that entry finishes; no "do not redo" list; `record.sh check`
    reports the index's hand-written part past 4000 characters and
    `Handoff` items naming only finished entries (invariant 17);
    the rules block says the same; conversion from 6.2.
  - Reason: in a record of about 100 tasks, `Status` and `Handoff`
    reached 12.5 kB, with lines of 1600 characters: histories of
    verifications and branches, a dozen optional questions, and
    `Handoff` items for finished work, though the template already
    asked for a position "in a few lines" and D-7 for conventions as
    constraints. Sessions appended rather than replaced, and edits to
    such lines left stale fragments twice in one session; the wording
    alone had not held, so the limit is checked (the user's preference,
    from another backlog entry: "I prefer to not rely on agents
    following instructions in comments, if it can be enforced in code").
    User, 2026-11-14: "The number of objectives and tasks have grown
    significantly past what I had intended it for. [...] Any case of
    large swaths of unused information being pulled in when
    searching?", then, of drafting the changes: "Draft them now."
    The limit was set against that record: rewritten by these rules,
    its lasting facts moved to constraints, its index came to about
    1200 characters, and the checks passed; 4000 leaves room
    for work in progress.
  - Kept small, as D-12 asked of `record.sh`: two `awk` checks
    in `check`, no new commands.
- **D-15** `[accepted]` 6.3.0: A decision's outcome comes first.
  - Change: the decision template puts `## Decision` and
    `## Consequences` above `## Question`, `## Context` and
    `## Options`; a long discussion is quoted below the current
    decision or kept in `data/<ID>/discussion.md`.
  - Reason: answering a design question needed only one decision's
    outcome, but its 89 lines were mostly the dated exchange before
    it, so reading its first 80 lines was still mostly discussion.
    User, 2026-11-14: "Draft them now."
- **D-16** `[accepted]` 6.3.0: Conversion steps have their own file.
  - Change: `lifecycle.md` keeps starting and finishing;
    converting an older record moves to `converting.md`.
  - Reason: a session finishing an objective read every older
    version's conversion steps with it.
    User, 2026-11-14: "Consider moving migration steps to a different file."
- **D-17** `[accepted]` 6.4.0: Commits are cited by stable ID.
  - Change: `record.sh cite <commit>` gives a code commit
    a stable ID, `commit_` and 16 random letters from `k` to `z`,
    kept as a note in `refs/notes/stable-id`,
    and adds that ref to `notes.rewriteRef`,
    only when a commit is first cited;
    `record.sh commit <ID>` finds the commit on code branches;
    `check` reports IDs no such commit holds
    and a missing `notes.rewriteRef`;
    entries cite the ID followed by the subject;
    the rules block changes; conversion from 6.3.
  - Reason: in a record citing 76 short hashes,
    most no longer resolved after rebases of the code branch.
    User, 2026-11-26: "Consider making references to commits
    in `objectives-record` stable between rebase."
    and "Consider adding Git notes."
    Notes are copied by `git rebase` and `git commit --amend`
    only for refs in `notes.rewriteRef`; tested with git 2.47,
    including reword and squash, which joins the notes.
    User, 2026-11-26: "Consider only adding a note
    and adding the Git config when a reference to a commit is needed."
    "The note is for identifying the commit itself,
    not the tasks or objectives it may be for,
    in a way that is stable across rebase."
    "Consider using reference of the form `commit_jklmnopqr[...]`
    using randonmess for the hash part."
    and "Consider storing in `refs/notes/stable-id`."
    The letters `k` to `z`, as in Jujutsu change IDs,
    keep an ID from being read as a hash.
    `od`, `tr` and `/dev/urandom` are in Git for Windows' Git Bash,
    which `record.sh` already needs for `sh`.
  - Rejected: citing the subject with the hash as a hint,
    which breaks when a commit is reworded;
    trailers naming entries in code commit messages,
    which put the record's private IDs into published history;
    notes naming the entries a commit serves,
    since the note identifies the commit, not its purpose;
    the commit's first hash as its ID,
    since a dead hash can still resolve to the commit before a rebase;
    `git patch-id`, which changes when a conflict is resolved;
    setting the configuration when a record starts,
    adopted by D-31 in 7.5.0.
- **D-18** `[accepted]` 6.4.0: The objectives branch no longer merges code.
  - Change: every record update is an ordinary commit;
    the update that marks a task or objective done
    cites its completing commit by stable ID (D-17);
    `record.sh unrecorded` lists code commits
    newer than the newest one the record cites,
    replacing `git log meta/<branch>/objectives..<branch>`;
    the merge procedure and its rebase workaround go;
    existing merge history stays; conversion from 6.3
    cites the newest recorded commit in a log line.
  - Reason: a rebase of the code branch leaves every merge
    pointing at commits no longer on it,
    so the unrecorded list showed all rebased commits,
    merges conflicted and needed a workaround,
    and the merged commits stayed reachable,
    so lookups had to skip `meta/*` branches.
    Stable IDs keep the link from record to code through rebases.
    User, 2026-11-26, asked: "With this change, how useful is
    the merging commits into objectives / record branch?",
    and agreed to drop them.
  - Lost: code and record are no longer updated in one git operation.
    Code committed but not yet cited shows as unrecorded,
    which is what it is.
  - Deferred: starting new objectives branches as orphan branches
    holding only `objectives/`, without a sparse checkout.
- **D-19** `[accepted]` 6.4.1: Log line form and ID changes explained.
  - Change: entries.md says that each log event is a list item
    starting with `- `, with an example,
    and that `check` reads any `<ID> to <ID>` as a range,
    so a change of ID is written as "now T-007; it was T-003".
  - Reason: `check` rejected log lines without `- `
    and reported "Next action changed from T-003 to T-007"
    as an ID range, though neither rule was written down
    (found by agents, 2026-11-04 and 2026-11-05).
    User, 2026-11-28, agreed to both.
- **D-20** `[accepted]` 6.5.0: The record carries the skill in `skill/`,
  not a rules block.
  - Change: the index loses `How to maintain this record`
    and names the skill's version in one line under its title;
    `rules-block.md` goes;
    `SKILL.md` only finds the record and sends the agent
    to the record's own `skill/working.md`, which holds the rest,
    or, where there is none, to the rules in its index,
    saying when the installed version differs;
    every later version must keep its full instructions
    in `working.md`, so that this rule finds them in any record;
    `SKILL.md`, `working.md`, `entries.md`, `git-setup.md`, `lifecycle.md`
    and `record.sh` are copied into the record's `skill/`
    when it starts or is converted,
    and read only when the index's version differs from the skill's;
    `record.sh` moves there, run as `sh skill/record.sh`;
    `check` reports an index and `skill/SKILL.md`
    naming different versions;
    conversion from 6.4; conversions from older versions
    no longer write a rules block.
  - Reason: the rules block was about half of every index,
    read at the start of every session,
    and repeated what the skill says.
    User, 2026-11-28: "Drop the requirement that agents be able to work
    on objectives without the skill.
    Realistically, agents with access to the codebase
    will also have access to the skill."
    Also, on a proposed `record.sh status` printing only the index's
    current sections: "the scope of `record.sh` seems to be expanding too much.
    For example, the index itself should already be a minimal document
    for figuring out the current status and what to do next."
    The record keeps its version of the skill for version skew:
    the skill is not versioned anywhere older versions can be read,
    so a record without them could not be worked on
    after the skill changed its layout, until converted.
    User, 2026-11-28, asked: "If an existing project used a layout
    from an older version, then the project can longer be worked on
    without upgrading the record?"
    A copy of the rules alone left out statuses, body headings
    and the index layout. User, 2026-11-28, asked:
    "No other files from `objectives-record` to be preserved in projects
    to keep it usable between version changes?",
    and on copying the skill:
    "Consider storing the copied files in a subdirectory,
    so that they are easier to manage."
    A full `SKILL.md` is loaded whole when the skill is invoked,
    so on a mismatch an agent held two versions, about 24K characters,
    the newer one contradicting the record's.
    User, 2026-11-28, asked: "Is the whole of the latest `SKILL.md`
    still loaded when the version differs?",
    and agreed to a short `SKILL.md`.
    User, 2026-11-28, on a first draft that chose between the installed
    and the record's `working.md`: "That reads overly complicated.
    Does it in theory only do this: the skill should always read
    the version available in the project,
    and note that a new version is available if it differs?"
    And, on the router naming `skill/working.md`,
    a file older and later versions may not have:
    "What about reading `working.md` if it exists, otherwise `SKILL.md`?"
    No record ever held a `SKILL.md`: before 6.5,
    the rules were the index's rules block.
    User, 2026-11-28: "Either read `skill/working.md` or `OBJECTIVES.md`."
  - Rejected: `record.sh status`, for the reason above;
    dropping the rules from records, which forced conversion
    on a version mismatch;
    a `RULES.md` of the rules alone, which missed most of the format;
    a complete format spec in `RULES.md`,
    which the skill would have defined twice;
    describing older versions' differences in the skill,
    which grows with every version and covers only what was written down;
    `record.sh` at the record's root beside the copies;
    falling back to the record's `skill/SKILL.md`,
    which no record has ever had;
    accepting both versions loaded on a mismatch.
  - Cost: `SKILL.md` is read before `working.md`,
    about 450 characters more than before;
    the version is written twice in `SKILL.md`,
    in its metadata, which `check` reads, and in the router's text.
  - Lost: about 35K characters on disk in each record;
    `grep -r` over the record also finds the skill's example IDs,
    so search `entries/` and `log/`, as `record.sh` does;
    the copies' links to `converting.md` and `DECISIONS.md` lead nowhere.
- **D-21** `[accepted]` 6.5.0: One record per repository.
  - Change: a single objectives branch, `meta/<trunk>/objectives`,
    records work on every code branch; agents work on the trunk
    and ask the user before switching to another branch
    for work expected to add objectives;
    per-branch records and references across records go;
    conversion asks how to join other objectives branches.
  - Reason: a branch's record, started afresh, numbered from O-001,
    so its IDs collided with the trunk's when the branch merged,
    and its entries had to be renumbered.
    User, 2026-11-14: "stay on `main` branch so that objectives
    are not mixed up. Ask to change branch if adding objectives
    will be expected."
    And: "Branch off the objective branch for `main` as well."
    User, 2026-11-28, on starting branch records from the trunk's:
    "Keep a single objectives branch."
    The name and checkout path stay as before,
    so existing records need no move.
  - Rejected: a record per branch started from the trunk's record,
    which still needed merging records;
    renaming to `meta/objectives`, an orphan branch
    with the record at its root, which needed a migration.
  - Lost: `unrecorded` shows a branch's commits
    only once they are on the trunk;
    a commit cited on a branch deleted without merging,
    or merged by a hosting service, which copies no notes,
    leaves an ID that `check` reports.
- **D-22** `[accepted]` 7.0.0: The skill keeps every release;
  records no longer carry `skill/`.
  - Change: the skill keeps each release in full in `versions/<version>/`,
    4.0.0 to 6.5.0 exported from the skill's git history;
    `SKILL.md` only dispatches:
    `version.sh` prints each record's version and index,
    and the agent reads that version's `instructions.md`.
    Upgrading and releasing are in `versions.md`,
    upgrading only at the user's request.
    From 7.0.0, records hold no `skill/`,
    and `record.sh` runs from the skill,
    finding the record from the code checkout or inside it;
    `check` compares the index's version with its own release.
    Supersedes D-20's copy of the skill in each record;
    the rest of D-20 stands.
  - Reason: D-20 copied the skill into records
    because older versions could be read nowhere else.
    User, 2026-11-28, on the same design for instruction-backlog:
    "Older versions needs to continue working
    until upgrade is requested and completed
    since that is a potential risk.
    Storing the skill information alongside the record
    is mainly a workaround for that."
    "Keep all versions, not just the major version."
    Then: "Consider doing something similar for `objectives-record`."
    The releases were recovered from the skill's repository:
    "The skill is versioned, but you do not have access to the repository.
    Create a script that checks for changes in that directory,
    and copy only that directory into a separate directory."
    Two commits at 5.1.2 differed only in `DECISIONS.md`;
    the committed 6.5.0 lacked `working.md`,
    taken from the installed skill.
    6.4.1 was never committed apart from 6.5.0.
  - Rejected: keeping `skill/` in records alongside versions in the skill,
    which kept two copies to go stale;
    `record.sh` given the record's path by the agent on every call,
    instead of finding it.
  - Cost: about 1,600 lines on disk per release;
    `record.sh` grows by finding the record,
    against D-20's wish to keep its scope small.
    Per-release copies of `DECISIONS.md` were left out:
    this file holds every decision.
    Each release's `SKILL.md` is split into `description.md`,
    its frontmatter's description, and `instructions.md`, the rest,
    dropping only `name: objectives-record` and the version,
    which the directory names;
    `[SKILL.md](SKILL.md)` links in the other files
    became `[instructions.md](instructions.md)`, 34 of them.
    No other text of the exports changed.
    User, 2026-11-29: "Consider splitting copied `SKILL.md`
    into `instructions.md` and `description.md`."
    A converted record passing through 6.5.0 skips its copy of the skill.
    7.0.0's `working.md` is its `instructions.md`,
    so that every release is read the same way;
    6.5.0's `instructions.md`, its router,
    sends agents to the record's own `skill/working.md`.
    User, 2026-11-29: "Use `instructions.md` instead of `working.md`."
    The description's triggers no longer name the record's paths,
    which loaded the skill wherever a record was seen,
    against loading it only when asked, as the user's `AGENTS.md` does;
    `version.sh` finds the record once the skill is loaded.
    User, 2026-11-29: "Are paths helpful in the skill description?
    Consider adding similar wording as in `AGENTS.md`
    instead of searching for the paths."
    And: "Load the skill if the user simply asks to continue
    in a fresh session."
- **D-23** `[accepted]` 7.1.0: The index's template and field rules
  move from `instructions.md` to a reference file, `index.md`.
  - Change: `instructions.md` keeps the directory layout,
    the session loop unchanged, and the reference list;
    step 7 sends the agent to `index.md` before writing the index.
    The `record.sh` command list and the git layout paragraph
    are cut to what `entries.md` and `git-setup.md` do not already say.
    `lifecycle.md` links to `index.md` for the index's layout.
    The record's layout does not change.
  - Reason: every resume loads `instructions.md` in full,
    about 2,800 tokens, though a resume that only reads the index
    does not need its template or field rules.
    User, 2026-11-29, after a breakdown of context use:
    "Draft it", then "New version."
  - Cost: 1,693 to 1,167 words loaded per resume;
    rules for the index are one link away when writing it,
    which agents may skip.
- **D-24** `[deferred]` no release: Several agents on one record,
  one writer per objective. A concept kept so it is not lost;
  nothing in any release follows it yet.
  - Change, if adopted, replacing D-8's
    "One session writes the record at a time":
    - Every ID type is reserved by objective number,
      for reservation only: O-001 may create `T-00100` to `T-00199`,
      `AC-00100` to `AC-00199` and so on.
      An entry keeps its ID when it moves to another objective.
      A do-nothing objective reserves more IDs.
      Searches match whole IDs (`grep -w`),
      since `T-053` is a prefix of `T-05300`.
    - Logs are split by objective, such as `log/O-022/<date>.md`,
      with the orchestrator's events in a log of its own.
    - The index belongs to an orchestrator, which manages the agents.
    - An agent claims an objective with a marker on the trunk:
      who, when, and how to tell whether it still exists.
      Until it releases the claim, only it writes that objective's files;
      shared files (constraints, decisions across objectives, claims)
      change only on the trunk.
      Changes to a claimed objective, such as new or changed criteria,
      go through its owner.
    - The worker's position, next action and handoff
      go in its objective entry under `## Status`, not in the marker,
      which is written once at the claim and removed at the release.
      A stopped worker is resumable as now,
      if it commits at every checkpoint.
    - Liveness is the time of the worker's last commit,
      not a heartbeat committed to the trunk.
    - The trunk is updated by `git update-ref <ref> <new> <old>`,
      retrying when it moved, so no lock is held or left stale.
      `git worktree lock` only prevents pruning, so it is no lock here.
    - Workers merge the trunk in before choosing a task,
      before marking work done and before releasing,
      so they act on current criteria and constraints.
    - Unfinished work can be merged back at any time without conflicts,
      by `git merge-tree --write-tree` (git 2.38 or later)
      and `git commit-tree`, without a worktree.
  - Reason: user, 2026-11-30, asking whether the record can serve
    communication between agents: "an agent can leave a file to start
    a "subagent" to work on a specific objective or task".
    Then, recalling an earlier discussion of which nothing was kept:
    "an agent working on an objective creates a worktree, a file
    indicating it is being worked on with a timestamp and some way
    to check whether the agent still exists, and then remove
    the worktree. The agent then branches, and only it would change
    files for that objective except for any files specifically
    excluded. After it is done, the branch can be merged back
    essentially conflictness, and then remove the marker file
    under another worktree."
    And: "Reserve task IDs based on objective IDs. For example,
    only O-001 can use T-00100 up to T-00199. Since tasks can be moved
    between objectives, this association is for reservation only.
    [...] A do-nothing objective can be used to reserve more task IDs
    if necessary. Log files can be further split by objectives.
    The index should be used by the orchestrator to manage agents.
    Other agents may use the marker file or another file agreed upon.
    This is only a concept at the moment. I am not sure how this
    can be used efficiently with Claude Code."
    And: "even if a worker agent stops, it should still be resumable,
    much like the current setup. Can worker agents take "worktree" lock
    before allocating or modifying shared IDs? There might be a problem
    with synchronisation in that an agent may not be aware of new
    or modified ACs for example."
    User, 2026-11-30: "I do not want to lose this design again."
  - Extended, 2026-12-13, for the hub of the planner's design
    (`planner/design/design.md`),
    which takes in a record only as a fast-forward:
    - Reserving by objective leaves objective IDs
      as the only ones that can collide.
    - The hub gives out objective IDs through the claims:
      a claim is a commit on the trunk,
      and of two claims of one ID the second is refused as not fast-forward.
      The refused writer fetches, takes the next free ID,
      renames and asks again.
    - A writer offline takes the next free objective ID,
      and renames when the hub refuses it.
    - Decisions and constraints across objectives,
      in no objective's block,
      get their IDs from whoever creates them, the same way.
    - Stale claims are expected, as in any system assigning tasks;
      liveness is as above.
    - A rename changes only the writer's own copy of the record,
      before the hub takes it in;
      nothing the hub took in is renamed:
      nothing in the code points into the record,
      and the planner reads only what the hub took in,
      so it never sees an ID before it is allocated.
    - Reason: user, 2026-12-13: "Main issue may be ID reservation on the hub."
      Then: "Yes, the design isolates the uniqueness problem
      to objectives IDs. The hub can be responsible for handing out
      objective IDs, based on commits locking objectives to be worked on.
      An agent can work on new objectives "offline" and reserve
      an objectives ID later, renaming IDs to match afterwards."
      And: "Code commits and comments should not be citing objectives
      record content, including IDs. The codebase should sit independently
      from the objectives record. Stale claims is expected."
      "For decisions and constraints spanning multiple objectives,
      they one creating it would assign the IDs.
      Offline objectivs can simply pick the next available one to use,
      and rename aftewards."
      "The `planner` taking status from the `hub`
      would not have unallocated IDs."
  - Open: whether branches are needed at all.
    With one writer per objective and compare-and-swap,
    a worker could commit straight to the trunk at each checkpoint,
    rebasing its commit without conflicts when the trunk moved,
    and see trunk changes every time.
    Branches are kept for a worker that cannot reach the trunk
    at each checkpoint, or for reviewing an objective's changes.
  - Open: how to run it in Claude Code.
    Background subagents get completion and liveness from the harness
    and are continued with SendMessage, but end with the orchestrator's
    session and cannot ask the user, so their questions come back
    as decisions for the orchestrator to ask.
    `isolation: worktree` lacks the excluded `.meta/`,
    so the orchestrator passes the record's path.
    Separate sessions need the liveness check;
    whether sessions in a container and on its host see each other
    is unchecked. Cloud agents cannot reach a local record.
  - Cost: a persistent checkout of the trunk goes stale
    when another worktree moves the branch,
    so the trunk is checked out nowhere, changing `git-setup.md`;
    `record.sh` grows by claims, releases and ranges,
    against D-12, D-20 and D-22;
    a major release, with records converted.
    Outside the record: a build directory per code worktree,
    conflicts between objectives sharing code,
    and the user's attention for every worker's decisions.
  - Before adopting: a pilot needing no release,
    the orchestrator doing every record write as D-8 allows,
    on two objectives touching separate code,
    to see whether parallel work saves anything.
- **D-25** `[accepted]` 7.2.0: New objectives branches start as orphans.
  - Change: `git-setup.md` starts `meta/<trunk>/objectives`
    as an orphan branch holding only `objectives/`,
    with `git worktree add --detach --no-checkout`
    and `git switch --orphan`, which git 2.23 has,
    instead of `git worktree add --orphan`, which needs 2.42;
    the sparse checkout is kept only for branches started from the trunk.
    `lifecycle.md` step 2 follows.
    Branch name, directory, `record.sh` and `version.sh` are unchanged:
    they depend on the name and path, not on shared history.
    Existing records convert by changing the version line only;
    recreating a branch as an orphan rewrites it,
    so only at the user's request and while it is unpublished.
  - Reason: closes the item D-18 deferred.
    User, 2026-12-04, after a record was started from the trunk:
    "Consider having the objectives record branch orphaned,
    so that no merging happens back to trunk."
    Then: "Consider as a proposal for a skill change."
    "Draft it, inside this project."
    Git refuses to merge unrelated histories by default;
    the branch holds no code files, so no sparse checkout;
    pushing it publishes no unpublished code commits,
    and it keeps no rewritten or re-split code commits reachable.
    Tried on git 2.47: both ways of starting the worktree,
    `record.sh check`, `unrecorded`, `cite`, `commit` and `version.sh`
    worked on an orphan record, and `git merge` refused it.
  - Rejected: renaming to `meta/objectives` with the record at its root,
    as in D-21, which needed a migration.
  - Lost: `--allow-unrelated-histories` or files added by hand
    still get `objectives/` into code;
    `git log --graph --all` shows a second root.
- **D-26** `[accepted]` 7.3.0: A Python helper with commands for routine events.
  - Change: `record.sh` becomes `bin/record`,
    running the package in `src/objectives_record/`,
    with `unittest` tests in `tests/`, inside the version's directory;
    the commands and their output stay, `check` included.
    New: `set <ID> <status> "<text>"`
    (with `completed:`, `cancelled:` or `asked:`,
    and `--summary` for a decided decision),
    `new <prefix> "<summary>"`
    (next free ID, header keys, body from stdin,
    the task listed in its objective)
    and `log "<text>"`;
    each logs the event and runs `check`,
    and none edits `OBJECTIVES.md` or commits.
  - Reason: about a third of a session's tool calls kept the record,
    and hand edits failed `check`
    on where `completed:` goes in a header, twice in one session,
    or missed the log's heading and a `cancelled:` date.
    User, 2026-12-08: "Consider using `bin` or `src` with `tests`
    as in `planner`", then "Yes." to the code inside each version
    and to a Python port.
    Replaying the events of 2026-12-05 took 17 helper calls
    and gave the headers the record has.
  - Rejected: `bin/`, `src/` and `tests/` at the skill's root,
    as in `planner`: installing a release would change
    the tool that older records use;
    adding the commands to the POSIX shell script,
    where moving header lines with `sed` and `awk` is fragile
    and untested (D-12 found `record.sh` complicated already).
  - Cost: each release copies the code and its tests;
    records need `python3`, best effort for Python 3.5,
    as the planner's `mailroom`.
    `decide` and `note` wait: body text stays with the agent.
- **D-27** `[accepted]` 7.4.0: `record set --decision -` answers a decision in one call.
  - Change: `set` takes `--decision -`,
    reading from stdin the text from `## Decision` on,
    usually with `## Consequences`,
    and putting it first in the body, above `## Question`.
    It refuses an entry that is not a decision,
    a status of `proposed` or `awaiting_user`,
    text not starting with `## Decision`,
    and an entry that already has one.
  - Reason: answering a decision took `set` and a hand edit.
    The alternative, writing a decision asked and answered
    in one session only once, would have lost the question and options
    of a session ending before the answer.
    User, 2026-12-08: "Agreed with recommendation.",
    then, on how it takes its text, "stdin only".
  - Rejected: the text as an argument, or both forms:
    Markdown over several lines, quoting the user
    with quotes and backticks, needs shell escaping as an argument,
    and a second form is a second path to test;
    stdin matches `new --body -`.
  - Cost: a one-line answer still needs a heredoc or a pipe.
- **D-28** `[accepted]` 7.5.0: The helper reads `commit_` stable IDs only as whole words.
  - Change: the commit ID pattern is bounded by `\b` at both ends,
    in `check`, `unrecorded` and the log's ID check,
    and `check` reports `commit_` words of the wrong length.
  - Reason: unbounded, as `record.sh`'s `grep -oE` was before it,
    a mistyped ID one letter too long read as its 16-letter prefix,
    so `check` could accept it as a real commit,
    and `unrecorded` could stop at that commit.
    Reporting the wrong length keeps `check` flagging such a typo,
    which bounding alone would have silenced.
  - Rejected: fixing 7.4.0 in place, which would spare records converting;
    user, 2026-12-08: "New patch release 7.4.1",
    later merged with D-29 into 7.5.0 before 7.4.1 was pushed.
- **D-29** `[accepted]` 7.5.0: A log line marks a cited commit dropped.
  - Change: `- <ID> dropped: <why>` in the log
    accounts for a cited ID no code branch has,
    so `check` does not report it;
    `check` reports such a mark if a code branch still has the ID.
    The lines citing it stay as they are.
  - Reason: a commit dropped by a rebase, or with its branch,
    left `check` failing on every line citing it,
    and the only fix was rewriting them, logs included.
    The log says what became of the ID, in the record, in every clone.
    User, 2026-12-08: "Yes."
  - Rejected: ignoring unknown IDs, which hides typos and lost notes;
    a check failing for good, which teaches agents to skip it;
    accepting any ID in `refs/notes/stable-id`, silent about the drop,
    lost when the commit is pruned, and local to one clone;
    a ref keeping the dropped commit, more unpushed git state;
    rewriting the citing lines, which loses the history;
    a `record drop` command, since `record log` writes the line already.
- **D-30** `[accepted]` 7.5.0: `unrecorded` says why it finds no cited commit.
  - Change: with no cited commit on the trunk,
    `record unrecorded` says why on stderr
    (no commits cited yet, `refs/notes/stable-id` missing,
    or none of the cited commits on the trunk),
    lists only the newest 10 commits on stdout,
    and exits with status 1.
    Otherwise its output is as before, one commit per line.
  - Reason: in those cases it listed the trunk's whole history,
    as in a fresh clone without the notes,
    which an agent reconciling the record at the start of a session
    reads as unrecorded work, though it says nothing about the record.
    The reason goes to stderr so that stdout stays one commit per line;
    agents see both. User, 2026-12-08: "Yes."
  - Rejected: only telling agents to distrust a list
    reaching the first commit, which relies on noticing it;
    listing commits newer than the record's last commit,
    which misses older uncited ones and moves with rebases;
    fetching the notes, which by default no remote has;
    the reason on stdout, which breaks the line format for scripts.
  - Cost: "shows more, never less" no longer holds in that case:
    older genuinely unrecorded commits, such as ones merged
    by a hosting service without their notes, are counted, not listed.
- **D-31** `[accepted]` 7.5.0: A new record cites the trunk when it starts.
  - Change: starting a record in git, where the trunk has commits,
    runs `record cite <trunk>` and names the ID in the start's log line;
    skipped without git or without code beside the record.
  - Reason: until its first task cited a commit,
    `record unrecorded` had nothing to stop at
    and listed the trunk's whole history (D-30).
    User, 2026-12-08: "Consider also always noting a stable ID
    when a new record is created." then "Add."
  - Reverses part of D-17, which configured notes
    only when a commit is first cited:
    a record now sets `notes.rewriteRef` and adds a note when it starts,
    even in a project that never cites another commit.
  - Cost: the anchor is a cite with no task, kept only in the log;
    commits from before the start are never listed as unrecorded.
- **D-32** `[accepted]` 7.6.0: `cite` refuses a commit on no code branch.
  - Change: `record cite` resolves the commit, then refuses it
    unless a branch other than `meta/*` contains it;
    `git-setup.md` says that inside the record `HEAD` is the record's commit.
  - Reason: run inside the record, `record cite HEAD`
    noted the record's own commit, which `check` then reported
    on every line citing the ID; the note had to be moved by hand.
- **D-33** `[accepted]` 7.6.0: A log line may name no ID.
  - Change: `record log` no longer refuses a line naming no ID;
    a line about the whole record, such as a conversion, names none.
  - Reason: `converting.md` says to log a conversion,
    which concerns no entry, so the line had to name an unrelated one.
    User, 2026-12-08: "Allow no IDs."
  - Cost: a wrong-length `commit_` word in a log line
    is reported by `check` after it is written, not refused.
- **D-34** `[accepted]` 7.6.0: `next` reads IDs only where they are defined.
  - Change: `record next` takes the highest ID among entry file names,
    or for `AC` among `- AC-nnn:` lines under `## Acceptance criteria`,
    and IDs a log line `- <old> renamed: now <new>` names;
    `check` reports a log line naming an entry ID of three digits or more
    that has no file and was not renamed.
  - Reason: `next` counted any ID-like text in entries and logs,
    so a log line naming this skill's decision as "D-27"
    made it give a decision ID far above the next free one.
    User, 2026-12-08: "Can we limit search scope instead?",
    then, on keeping renamed IDs taken: "Agreed with the recommendation."
  - Rejected: reading only IDs of three digits or more,
    which still counted decisions from 100 on;
    forbidding renames, which leaves colliding IDs with no fix;
    stub entry files for renamed IDs, which fit no status.
  - Cost: an ID named before its entry exists can be given out again;
    `check` reports it once a log line names it.
    IDs reserved per objective (D-24) stay preferred for later.
- **D-35** `[accepted]` 8.0.0: Record IDs take the `OR-` namespace.
  - Change: every record ID is `OR-`, the type letters and the number,
    as `OR-O014`, `OR-T053`, `OR-D038`, `OR-AC012`;
    the helper's patterns, tests, text and examples change with it;
    `check` can tell record IDs from anything else.
  - Reason: a record's `D-027` and this skill's `D-27`
    were easily taken for each other,
    and a project's own IDs, such as tickets, could clash too.
    User, 2026-12-13: "Consider a change in objectives record instead.
    Use `OO`, `OT`, `OD` prefixes, etc."
    Then: "May be `OR` for objective records."
    Asked whether to drop the `O` in `OR-O`: "Keep."
    Criteria keep `AC`, agreed the same day.
  - Rejected: renaming this skill's decisions instead,
    since records exist in every project;
    fused prefixes such as `OT-053` or `ORT-053`,
    since `OT`, `OD` and `OC` are common abbreviations
    and `ORAC` reads poorly;
    `OR-014` for objectives,
    since the type is then not read off the ID outside the record,
    as in the planner or mail;
    `R` for criteria, which would rename the skill's term.
  - Cost: a major version, with every record converted.
- **D-36** `[accepted]` 8.0.0: The code stands on its own.
  - Change: `entries.md`, "IDs", says that nothing in the code,
    its commit messages or its comments takes its meaning from the record:
    say what matters in the code, quoting the record if useful,
    and never point into it, by ID or otherwise;
    code is everything in the project's repository outside the record.
    The sentence saying that code comments, commit messages and logs
    refer to record IDs, there since 6.0.0, goes;
    `git-setup.md` and D-24's wording follow.
  - Reason: the sentence contradicted D-17,
    which rejected record IDs in published history,
    and an ID is a reference a reader without the record cannot follow.
    User, 2026-12-13: "Code commits and comments should not be citing
    objectives records content, including IDs.
    The codebase should sit independently from the objectives record."
    Then: "Quoting is fine. Citing is fine as long as the project code
    stands on its own, and can be understood without needing
    the objective record documents."
    And, on IDs as pointers: "I would prefer without,
    if it raises confusion to readers."
  - Cost: a search for IDs finds mentions to review, not violations,
    such as examples of the format in text about records.
- **D-37** `[accepted]` 8.0.0: `next` and `new` take the whole prefix.
  - Change: `record next OR-T` and `record new OR-T`,
    refusing the type letters alone.
  - Reason: the argument is then the start of the ID it gives,
    one spelling to explain.
    User, 2026-12-13, asked: "Why take `T`?",
    then agreed to the whole prefix.
  - Rejected: the type letters, as before, kept only because they were;
    accepting both, two ways to say one thing.
  - Cost: three characters more per call.
- **D-38** `[accepted]` 8.0.0: Other forms are reported;
  other records' old IDs are not.
  - Change: `check` reports an ID in any other form,
    such as `T-053`, `OR-T53` or `OR-X012`;
    another record's ID in the form before 8.0.0, as `flipbot:D-040`,
    is clear by its project's name and not reported,
    but an ill-formed one, as `flipbot:OR-T53`, is;
    conversion rewrites other records' IDs with the record's own,
    and the planner writes them in the new form,
    so one search finds every mention.
  - Reason: user, 2026-12-13, first: "Refuse old format.",
    then: "Actually, does it matter?
    With a prefix, there is no real confusion."
  - Rejected: refusing the old form after a project name,
    which held up the planner's notes from a project until it converted;
    keeping each project's form until it converts,
    which needs to know which have.
  - Cost: until a project converts, its record says `D-040`
    where others say `flipbot:OR-D040`.
- **D-39** `[accepted]` 8.0.0: Conversion rewrites old log lines.
  - Change: `converting.md` renames entry files and data directories
    and rewrites IDs in entries, the index and the log,
    old log lines included, with a script in the document,
    logged as one line naming no ID.
  - Reason: so that `grep OR-T053 log/*.md`
    still gives an entry's whole history;
    the mapping only inserts a prefix, so it is mechanical,
    and git keeps the old lines.
    User, 2026-12-13: "Agreed."
  - Rejected: one rename line per ID, as for a single rename,
    hundreds of lines in a record of any size;
    a helper command, kept for one conversion in every later release.
  - Cost: an exception to leaving the log as it is;
    a project's own words that look like IDs, such as `A-123`,
    are rewritten too, and step 3 has them reviewed.
- **D-40** `[accepted]` `version.sh` takes the project root and checks it.
  - Change: `version.sh` takes a required absolute `PROJECT_ROOT`,
    not the current directory, and refuses it
    where it is in a record's worktree,
    on a branch `meta/*/objectives` or at `.meta/objectives/<name>`,
    where it is in git below the top of its worktree,
    and, without git, where it is in `.meta/objectives`,
    suggesting the project's root where it can find it,
    for the agent to check rather than take.
  - Reason: an agent's shell moves between the checkout
    and the record's worktree,
    and from either the script searched the wrong tree for records
    kept as directories, reporting none or the wrong one.
    User, 2026-12-14: "Agreed."
    User, on taking the suggestion: "Otherwise,
    it makes not sense to not just fallback automatically."
  - Rejected: only the record's worktree, leaving a subdirectory
    such as `src/` to miss `.meta/`;
    one signal of the two, each missing a case the other finds;
    falling back to the suggested root, which may be another checkout.
  - Cost: a record worktree both outside `.meta/objectives/`
    and on a detached HEAD is not found, as before.
- **D-41** `[accepted]` 8.1.0: `record status DIR` reports open work
  to scripts outside the project.
  - Change: `record status DIR`, given a record's `objectives/`,
    prints JSON with `"format": 1`: the version,
    objectives not finished, tasks `todo`, `in_progress` or `blocked`
    with their objective and `blocked_by`,
    decisions `proposed`, `awaiting_user` or `deferred`
    with `revisit`, four fields of the index as text to display,
    and what `record check` reports without git.
    It runs no git and never looks for a record from the current directory.
    It refuses, each with its own exit status,
    broken fixed lines or version line (3), another version (4),
    and what is not a record, unreadable or past the limits (5);
    the host's own errors exit with 1.
    `check` now reports missing fixed lines
    and a status of another entry type,
    which `status` would otherwise leave out without a word.
    `blocked_by` holds the `depends:` IDs not met:
    finished entries, accepted decisions, active constraints
    and assumptions that hold meet one.
    `depends`, as written, is reported for display,
    since `depends:` may name items outside the record,
    such as the user's review, which no script can judge met.
  - Reason: a host tool mails each project's status to the planner,
    and must not run git in a project nor read its record by eye.
    User, 2026-12-13, on splitting record files
    into scripted and agent-written ones:
    "We can leave this,
    if the `record` command can reliably provide a status for `mailroom`."
    The design was agreed with the user on 2026-12-16,
    including: "Done and dropped tasks are no longer of interest
    to a planner, other than perhaps knowing what has freshly
    become unblocked."
    On reporting `depends` as written, user, 2026-12-20:
    "Agreed with recommended."
    Assumptions that hold were not discussed:
    `holds` says the belief was checked, as `accepted` says of a decision.
  - Rejected: tab-separated output;
    finding records in `status`, kept for `version.sh`;
    reporting finished entries,
    or accepted decisions, constraints and assumptions;
    refusing a record for any `check` problem,
    which would leave the planner with a stale report, unaware;
    a list of the items in `depends:` besides IDs,
    which may hold commas, as in a path and a step in parentheses.
  - Cost: a record is reported only by the helper of its own version;
    the index's labels become a format scripts read,
    though only to display.
- **D-42** `[accepted]` 8.1.0: `status` reads a copy,
  following no symlinks.
  - Change: `status` copies the index, `entries/` and `log/`
    into a temporary directory,
    opening each name relative to its directory's descriptor
    without following symlinks,
    and refuses any symlink or file that is not a regular one,
    by its mode before opening it and again after,
    and a record over 1 MiB a file, 16 MiB in all,
    10000 files and directories or 8 levels;
    the checks then run on the copy, unchanged.
    Names in messages have control characters and line breaks escaped.
  - Reason: the host runs `status` on files that agents write;
    a symlink could put the host's own files into a mailed report,
    a FIFO, a device, a huge file or many directories could stall it,
    and a name could forge lines of a message the host logs or mails.
    The copy lets the existing checks run as they are.
  - Rejected: reading so in every command,
    which run inside the project, where nothing is gained;
    rewriting the checks to read through descriptors,
    a larger change for the same effect;
    skipping a symlink and reporting the rest,
    which a record never needs and a report would hide.
  - Cost: a stray symlink refuses the whole report;
    the directories above `DIR` are not checked:
    finding records safely is `version.sh`'s.
- **D-43** `[accepted]` 8.2.0 moves compatible records on first use.
  - User, 2026-12-25: "Versioned skills can do the migration automatically."
    The user approved this exception to upgrades by request
    for 8.0.0 and 8.1.0, which share the entry format.
  - Run the stricter checks before changing a pin.
    Move registered worktrees through Git to preserve their registration.
    Keep version queries read-only for discovery and planner setup.
