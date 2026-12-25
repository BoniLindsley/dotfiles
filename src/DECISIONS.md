# Decisions: AGENTS.md

Why the user's AGENTS.md is as it is,
and changes that were rejected.
Read before proposing a change to it; not needed to use it.
Records start on 2026-10-27; earlier reasons were not kept.

- **D-1** `[accepted]` Find the objectives record
  with `ls -a .meta` and `git worktree list`.
  - Change: the start-of-session step runs both,
    and defers older record locations to the objectives-record skill.
  - Reason: a record of an older version, checked out elsewhere,
    was found only through `git worktree list`;
    the step named only the newest location.
    Found by an agent, 2026-10-27.
- **D-2** `[accepted]` Small commits, refactors on their own.
  - Change: a rule to split work into commits
    that are easy to review and pass the checks,
    moves and refactors separate;
    the prefix rule allows Conventional Commits types
    beside the history's own prefixes.
  - Reason: user, 2026-10-30, on a proposed single commit:
    "Commit in smaller commits that are easy review with.
    For example, moving classes and functions can be done
    in a refactoring commit that requires little attention
    when reviewing."
    And: "Using `refactor` is fine in the commit message
    if appropriate."
- **D-3** `[accepted]` Ask for the commit identity when git has none.
  - Change: commit with git's configured identity;
    without one, ask, offering identities from the history
    and the account identity, and pass the answer with `git -c`.
  - Reason: commits were made with the account address
    the tool reported, because git had no identity.
    The user, 2026-11-02, first named one address
    and had all commits rewritten to it.
    Then, on a rule fixing that address: "always ask
    if not available. Provide choices from history,
    account identity is possible too."
    Rejected: one fixed address in the rule.
- **D-4** `[accepted]` Propose designs with trade-offs before implementing.
  - Change: a rule to propose such a design,
    with its trade-offs and failure cases,
    and wait for agreement before implementing and committing.
  - Reason: user, 2026-11-19, after an agent implemented and committed
    a design that hid files of the image without discussing it:
    "Undo the unpushed changes.
    I do not think this is well-designed enough."
    The user had asked "Discuss first." before the next question.
- **D-5** `[accepted]` Propose a new session at stopping points.
  - Change: when a task or objective is done in a long session,
    update the project record for a fresh session
    and propose a new one, at most once per stopping point,
    without tool configuration or hooks.
  - Reason: user, 2026-11-19, after having to ask for it:
    "What I meant was make proposing to start a new session automatic
    when it would be better, instead of me prompting for it."
    And, on a session-start hook: "No using Claude Code config for this."
    Agreed ("Yes.") to proposing at most once.
  - Amended, 2026-11-19: the sentence "Do not use tool configuration
    or hooks for this." is removed.
    "No using Claude Code config for this." was about how to make the
    change, as an instruction rather than a hook, not about what agents
    may use: "I did not mean that the agent cannot use agent tools.
    That was for the instruction to be added."
- **D-6** `[accepted]` Help deciding: reason first, then wait.
  - Change: a rule that when asked for help deciding,
    the agent gives its recommendation with its reasoning
    and waits for the decision before implementing it.
  - Reason: user, 2026-11-10, after writing
    "Help me decide on the line of sight",
    when the agent recommended a design and began coding it
    in the same reply:
    "Can you explain the reasoning first?"
    The user then chose a different design.
    User, 2026-11-28, agreed to the change.
- **D-7** `[accepted]` One objectives record per project.
  - Change: the session start reads the objectives index,
    usually `.meta/objectives/<trunk>/objectives/OBJECTIVES.md`,
    instead of the index of the current branch,
    following objectives-record 6.5.0, which keeps one record per repository.
  - Reason: user, 2026-11-28: "Keep a single objectives branch."
- **D-8** `[accepted]` Load the objectives record when asked about progress.
  - Change: the session start no longer reads the objectives index
    or runs `git worktree list`;
    the record is loaded when the user asks about the project's state
    or progress: through the objectives-record skill,
    or without it the record's `skill/working.md`,
    or without that its `OBJECTIVES.md`.
  - Reason: from objectives-record 6.5.0 the index holds no rules;
    they are in the record's copy of the skill,
    so the index alone gave the position without the rules.
    User, 2026-11-28: "Is `OBJECTIVES` the appropriate file to check for records?"
    and "How would an agent know whether the directory holds a record?"
    Then, on a draft listing objectives branches at every session start:
    "Sounds complicated. Consider either loading the skill if it exists
    or `skill/working.md` or `OBJECTIVES.md`
    when project state or progress is queried."
    Sessions that do not need the record no longer read it.
  - Lost: a session given a task without a question about progress
    does not read the record's next action, decisions or constraints,
    and does not update it.
- **D-9** `[accepted]` Load the instruction backlog through its skill.
  - Change: the session start no longer reads `.meta/instruction-backlog.md`;
    where `.meta/instruction-backlog.md` exists,
    which every version of the backlog keeps,
    the instruction-backlog skill is loaded,
    checking for the file with `ls` rather than through git.
    The session start no longer lists `.meta/` with `ls -a`:
    `-a` showed nothing more inside `.meta/`,
    and since D-8 the backlog was all the listing was for.
    Entries are no longer named as open entries with a `When`.
  - Reason: from instruction-backlog 3.0.0, a backlog is a directory
    following a release of the skill that it names,
    and the skill finds that release and loads the backlog with it.
    User, 2026-11-28: "Instead of asking agents to read
    the instruction backlog file, as them to use the skill
    if it is available. Fine to ignore the backlog
    if the skill is not available."
    Then: "Have `AGENTS.md` explicitly check for `instructions-backlog.md`,
    and load the skill if either exists."
    Then: "`AGENTS.md` does not need to check for `.meta/instruction-backlog/`.
    Is there a need to `ignore the backlog`?
    Those files do not mean anything to the agent without the skill."
    On `ls -a .meta`: "Why `-a`?"
    Then: "Before [...], if the `.meta/instruction-backlog.md` file exists,
    load the instrucion-backlog skill. Check for the file using `ls`.
    Do not rely on Git which may ignore the file or directory."
- **D-10** `[accepted]` The objectives-record skill's description
  says when to load the record.
  - Change: the bullet loading the record when asked about progress goes,
    with its fallbacks to the record's `skill/working.md`
    and to its `OBJECTIVES.md`;
    the skill's description holds the triggers:
    a question about state or progress,
    a request to continue at the start of a session,
    and more.
  - Reason: from objectives-record 7.0.0, records hold no `skill/`;
    the skill keeps every version and finds the record's.
    As for the instruction backlog in D-9,
    an agent without the skill does not work on the record.
    User, 2026-11-28: "Consider doing something similar for `objectives-record`."
    User, 2026-11-29, on "load [its objectives record with]
    the objectives-record skill": "Is it needed?"
    And: "Load the skill if the user simply asks to continue
    in a fresh session."
    Then: "Is the `AGENTS.md` mention of the skill trigger still needed?"
    The triggers are things the user says, which a description covers,
    and two copies had already drifted apart.
    The instruction backlog keeps its bullet:
    its trigger is a file to check before the first reply,
    which only a standing instruction makes an agent do.
  - Lost: a tool reading `AGENTS.md` without skills
    is no longer told to load the record;
    it could not work on a 7.0.0 record without the skill anyway.
- **D-11** `[accepted]` Mail in `.meta/maildir` is listed as agent state,
  kept only until handled.
  D-17 changes the location.
  - Change: "Project state" lists mail in `.meta/maildir`
    among what is kept under `.meta/`,
    and says that nothing backs it up,
    so what matters goes into a record.
  - Reason: mail between the planner and projects
    lives in `.meta/maildir`, which the list did not name.
    User, 2026-12-03: "Mail is a communication mechanism,
    not a durable storage."
    An earlier wording, "which is not durable",
    could be read as mail not surviving until read;
    User, 2026-12-07: "Add", on the reworded line.
- **D-12** `[accepted]` Skills keep their own state in `.meta/<skill-name>/`;
  the chat-file skill is loaded where `.meta/chat-file/enabled` exists.
  - Change: "Project state" allows a skill's state in `.meta/<skill-name>/`,
    naming chat files in `.meta/chat-file/` as an example;
    the session-start bullet loading the instruction backlog
    also loads the chat-file skill where `.meta/chat-file/enabled` exists.
  - Reason: the chat-file skill keeps a file per session
    in `.meta/chat-file/`, which the list did not allow.
    User, 2026-12-17: "Store in `.meta/<skill-name>/`
    and chat through a file in there."
    The user then agreed ("Agreed.") to a general rule
    rather than naming `.meta/chat-file/` alone.
    As for the instruction backlog in D-10,
    its trigger is a directory to check before the first reply,
    which only a standing instruction makes an agent do.
  - Lost: the general rule lets any skill add state under `.meta/`
    without a change here; existing state keeps its paths,
    such as `.meta/objectives/` and `.meta/instruction-backlog.md`.
  - Amended, 2026-12-17: the check is for `.meta/chat-file/enabled`,
    not the directory, so that chatting can be turned off
    without losing the chat files.
    User: "Determine whether to chat through the skill whether the file
    `.meta/chat-file/active` exists (may be a different name),
    so that history can still be kept when temporarily disabling."
  - Amended, 2026-12-17: the chat-file parts were removed, by D-13;
    the general rule for skills' state stays.
- **D-13** `[accepted]` No chat-file skill in this file:
  its example and the step loading it are removed.
  - Change: the skill moved to `src/skills.backup/chat-file/`,
    and the text D-12 added for it is removed.
    Removed from "Project state", ending the sentence on skills' state:

    ```markdown
      and skills their own state in `.meta/<skill-name>/`,
      such as chat files in `.meta/chat-file/`.
    ```

    The session-start bullet goes back to its wording before D-12,
    which was this:

    ```markdown
    - Before the first reply of a session, and again after compaction,
      load the instruction-backlog skill
      if `.meta/instruction-backlog.md` exists in the project root,
      and the chat-file skill if `.meta/chat-file/enabled` does.
      Check for them with `ls`;
      do not rely on git, which may ignore them or their directories.
    ```

  - Reason: user, 2026-12-17: "I am not confident with the skill.",
    then "The skill has too many edge cases and workarounds.
    Alternative channels of communication may be needed."
    and, on these lines, "Remove both.
    Log what is removed into the decisions,
    so that it may be recovered when this change may be looked up."
  - Kept: the general rule allowing a skill's state
    in `.meta/<skill-name>/`.
  - To restore: move the skill back to `src/skills/`
    and put back the text above.
- **D-14** `[accepted]` Make the session safe to close
  when proposing a new one.
  - Change: the bullet D-5 added goes on, in the same turn
    as the proposal: commit the record,
    stop what the agent started in the background,
    and say what is saved and what is not, such as uncommitted code.
  - Reason: user, 2026-12-20: "when suggesting that contining
    in a new session might be better,
    prepare for the session to be closed,
    and say so, before ending the turn."
    Uncommitted code is reported, not committed,
    since commits of code wait for the user's agreement.
    Agreed ("Yes.") to the wording.
- **D-15** `[accepted]` Say when a different effort level
  would suit the next turn, or would have done the last as well.
  - Change: a rule in "Rules": name a different level, with why,
    for the work expected next, higher or lower;
    where the level in use is not known,
    only for work clearly light or heavy;
    after a turn, only that a lower level would have done as well;
    nothing when the level fits.
  - Reason: user, 2026-12-20: "if a different effort level
    would be better for the next turn, either higher or lower,
    say so and give a short explanation on why.
    And if a different one would have been better for the current turn,
    then also do the same, so that I understand for future reference."
    Agents are not reliably told the level in use,
    hence the fallback to naming the level the work suits.
  - Rejected: saying after a correction
    that more thought would have avoided the mistake.
    User, 2026-12-20: "As you said, not reliable.
    The need for correction by itself would have flagged it for me anyway.
    The less effort direction is more likely to be missed
    since the work is done."
    Agreed ("Yes.") to the wording without it.
  - Amended, 2026-12-20: where the level in use is not known,
    the level is named only when the work expected next
    is clearly lighter or heavier than the current turn's;
    it was "when it is clearly light or heavy",
    true of most turns, which put the line in nearly every reply.
    User, 2026-12-20: "Does asking agents to suggest effort change
    take up extra tokens unnecessarily?"
    Few tokens, but the line was noise;
    agreed ("Yes.") to the narrower wording.
- **D-16** `[accepted]` Commit types: whichever fits best,
  Conventional Commits or the history's own.
  - Change: the commit prefix rule, amended by D-2, is replaced.
    It was:

    ```markdown
    - Commit subjects start with a conventional prefix.
      Use the prefixes the project's history already uses,
      such as `add:`, `change:` and `fix:`,
      and a Conventional Commits type where none of them fits,
      such as `refactor:`.
      Where it has none, use Conventional Commits types:
      `feat`, `fix`, `docs`, `refactor`, `test`, `build` or `chore`.
    ```

    Now subjects follow the history; where they start with a type,
    new ones do too, with the type that fits best,
    from Conventional Commits or the history;
    with no commits yet, Conventional Commits.
  - Reason: user, 2026-12-20: "the conventional commit part
    has confused agents multiple times -- they tried to force use
    prefixes from history even when conventional commit types
    would be better. This is a bad idea when the history is short."
    Proposed: "if commit messages uses the conventional commit format,
    then do the same for new commits.
    Conventional commit types and any types from history can be used."
    Agreed ("Yes.") to the wording, which adds the empty history
    and follows other styles of history rather than forcing types.
  - Accepted cost: a history may mix two names for one meaning,
    such as `add:` and `feat:`;
    a project whose tools parse types names them in its own `AGENTS.md`.
- **D-17** `[accepted]` Project mail moves to `.boni/mailroom/maildir/`.
  - On 2026-12-25 the user approved the nested Maildir
    in the new project namespace.
    The user wanted room for "potential mailroom config and data".
  - Moving the whole of `.meta/` would also move registered worktrees.
- **D-18** `[accepted]` Each skill excludes its own state as it moves.
  - User, 2026-12-25: "Can we have each skill Git excluding their own
    directory instead of a blanket `.meta` and `.boni` exclusion?"
    The user agreed to start with `/.boni/mailroom/`.
  - Unrelated files stay visible in Git.
    Each writer must arrange its exclusion before creating state.
    Keep `/.meta/` until narrower rules cover the remaining files
    and older tools no longer depend on it.
- **D-19** `[accepted]` Switch project state paths together.
  - User, 2026-12-25: "Instead of the staged approach, consider replacing
    them all in one go. Versioned skills can do the migration automatically."
    The user approved one release with automatic first-use upgrades
    for compatible records and backlogs.
  - Check both roots for the backlog marker and entries.
    A move can stop between the two renames.
    Leave shared drafts for the user to move when needed.
    Discovery in the current directory avoids installing a parent's drafts.
  - Keep the exclusions in D-18.
    The launcher handles its own config migration.
