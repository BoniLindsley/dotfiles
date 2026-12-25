# Decisions: instruction-backlog

Why this skill is as it is,
and changes that were rejected.
Read before proposing a change to it; not needed to use it.
Records start at 2.0.0; earlier reasons were not kept.

- **D-1** `[accepted]` 2.0.0: Reasons live with the instructions;
  resolved entries leave the backlog.
  - Change: `DECISIONS.md` next to each skill and AGENTS.md,
    written through the same drafts as the change;
    read before proposing a change;
    rejections recorded there too;
    the backlog keeps only open, drafted and rejected entries.
  - Reason: resolved entries were most of a backlog
    read in every session. User, 2026-10-30: "is it appropriate
    to keep applied and rejected skills in the document?"
    Then: "Would it be appropriate to store the reason alongside
    skills? Like how a README does in a code project?"
    The reasons concern the instructions in every project,
    while a backlog belongs to one.
    Rejected: an archive of resolved entries in each project.
  - Kept short: agents mostly write these records
    and rarely read them, so the skill describes them
    in one paragraph. User, 2026-10-30: "is it worth adding 50%
    to the `instruction-backlog` in length to achieve this?"
    Rejected: a header template, an example entry with a field list,
    `decisions/` files, and conversion steps (about 80 lines).
- **D-2** `[accepted]` 2.1.0: Skill drafts in `.meta/drafts/skills/`.
  - Change: "Resolve" step 2 puts a skill's draft
    in `.meta/drafts/skills/<name>/`, as a copy of the whole directory;
    other targets keep a directory named after the target.
  - Reason: user, 2026-11-15, on a script installing skill drafts:
    "Would it be better to have a `skills` subdirectory for this?"
    Drafts named only after their target mix skills with AGENTS.md drafts,
    so a script would have to guess which are skills.
    A whole copy lets it replace the skill directory as it is.
- **D-3** `[accepted]` 2.1.0: Drafts only, even with approval.
  - Change: "Resolve" step 2 always writes a draft
    for skills and the user's `AGENTS.md`,
    no longer asking whether to edit in place;
    the user's `AGENTS.md` is drafted in `.meta/drafts/user-agents/`.
    A project's `AGENTS.md` still changes in place with approval.
  - Reason: as D-4 of the user's `AGENTS.md`;
    user, 2026-11-15: "Yes, record and draft."
    Version kept at 2.1.0, not yet committed.
- **D-4** `[accepted]` 3.0.0: Entries in directories; every release kept.
  - Change: an entry is a directory `.meta/instruction-backlog/I-<n>/`
    with `description.md` (target, and when it applies),
    `instructions.md` (the override) and `decisions.md`
    (a first line `status: `, then findings and reasons);
    statuses `proposed`, `active`, `drafted` and `rejected`,
    and only `active` and `drafted` entries are loaded,
    so agents' proposals no longer apply until the user approves them.
    The backlog's `version` file names the release it follows;
    the skill keeps every release in `versions/<version>/`,
    each with its instructions, its scripts and a `converting.md`;
    `version.sh` prints the backlog's version,
    and `SKILL.md` says to read that release's instructions,
    which say how to load the backlog.
    Upgrading backlogs and releasing new versions
    are in `versions.md`, read only for those.
    Backlogs upgrade only at the user's request, with judgment allowed.
    2.1.0 is kept as it was.
    From 3.0.0, `.meta/instruction-backlog.md` stays, empty,
    so that the user's `AGENTS.md` and the skill's description
    can name one file that shows there is a backlog.
  - Reason: user, 2026-11-28: "The idea is that loading the backlog
    should not require loading all the status, reasons and decisions
    along with it."
    On the files: "`.meta/instruction-backlog/I-001/instructions.md`
    contains the overrides. The `decisions.md` document alongside it
    is similar to the skill counterpart, but for the new instructions."
    "Add a `description.md` similar to that in a skill frontmatter.
    That would always be read if the override is on."
    "Consider creating a script that loads every active override."
    "What about having status stored in decisions? The script would grep for it."
    On versions, rejecting a copy of `load.sh` in each backlog:
    "This will have a lot of problems with versioning."
    "Conversion with judgement should be possible for future conversions.
    Instead of asking agents to read the instruction backlog file,
    as them to use the skill if it is available.
    Fine to ignore the backlog if the skill is not available.
    Older versions needs to continue working
    until upgrade is requested and completed
    since that is a potential risk.
    Storing the skill information alongside the record
    is mainly a workaround for that."
    Then: "Consider using a script to detect a version."
    "Use version instead of format, tracking the skill version."
    "Keep all versions, not just the major version."
    "Do not ask agents to directly follow instructions from a script.
    Have the script print the version number
    and the agent read based on that."
    "Split upgrade and release instructions into a separate document."
    "Have `AGENTS.md` explicitly check for `instructions-backlog.md`,
    and load the skill if either exists.
    The skill should create the `.md` to help with this, even if empty."
    The description lost its implementation details:
    "Consider slimming the skill description.
    It has a lot of implementation details."
  - Rejected: one index line per entry with its `When`;
    a list of active IDs in a file, which could disagree with the entries;
    `load.sh` copied into each backlog, which goes stale
    and differs between projects;
    one script reading only the latest format, converting on install;
    a format number apart from the skill version;
    a directory per major version, bumping the backlog's version on write;
    keeping `.meta/instruction-backlog.md` as a header holding the version,
    which the separate `version` file keeps apart from the marker;
    a script that names the instructions to follow
    and loads the entries itself.
  - Cost: a full copy of the instructions per release, including patches;
    a fix reaches an older backlog only when it is upgraded.
    Releases before 2.1.0 were not kept.
- **D-5** `[accepted]` 3.1.0: Offer to mail the planner a reminder at resolve.
  - Change: "Resolve" step 5: where the project has a mailbox
    and the planner skill is installed,
    offer to send the planner a note for each draft,
    one line per entry describing its change in brief,
    and send it only when the user agrees;
    each entry notes "mailed: <key>".
    Entry files and drafts stay in the project.
  - Reason: lessons found in one project were reached
    only by copying them, or by `find ~`, which fails in containers.
    User, 2026-12-05: "Use the mail as request to remind user
    to integrate once the changes have been determined to be appropriate."
    "The mail should briefly descibe the changes,
    so that the user can remember what it is. Ask to send for now."
  - Rejected for now: mailing the entries to the repository
    that maintains the skill, to draft them there,
    since mail is not storage and that route does not exist yet;
    mailing each finding as recorded,
    which floods the planner with proposals the user has not approved;
    replacing the backlog with mail,
    since overrides must load locally in every session;
    sending without asking.
- **D-6** `[accepted]` `version.sh` takes the project root and checks it.
  - Change: `version.sh` takes a required absolute `PROJECT_ROOT`,
    not the current directory, and refuses it
    where it is in an objectives record's worktree,
    on a branch `meta/*/objectives` or at `.meta/objectives/<name>`,
    where it is in git below the top of its worktree,
    and, without git, where it is in `.meta/objectives`,
    suggesting the project's root where it can find it,
    for the agent to check rather than take.
    The check is the objectives-record skill's, copied,
    since each skill is installed on its own.
  - Reason: an agent's shell moves between the checkout
    and an objectives record's worktree,
    where the script found no backlog and printed nothing,
    so the backlog's overrides were not loaded.
    User, 2026-12-14: "Agreed."
  - Cost: the copy must change with the objectives-record skill's.
- **D-7** `[accepted]` 3.2.0 checks `.boni/mailroom/maildir/`
  before offering a planner reminder.
  - The user approved the project mailbox move on 2026-12-25.
    Reminders must look in the same place as the planner.
  - A backlog pinned to 3.1.0 retains its original check
    until the user requests an upgrade.
- **D-8** `[accepted]` 3.3.0 moves the marker and entries on first use.
  - User, 2026-12-25: "Versioned skills can do the migration automatically."
    The user approved upgrading 3.0.0 through 3.2.0 automatically,
    including the newer reminder behaviour.
    Converting 2.1.0 still needs judgement.
  - Check both project roots for incomplete moves before loading.
    Stop on conflicting copies so no correction disappears.
    Shared drafts move separately, by hand.
