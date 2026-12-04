# Decisions: planner

Why this skill is as it is, and changes that were rejected.
Read before proposing a change to it; not needed to use it.

- **D-1** `[accepted]` The planner has no access to projects.
  - Reason: user, 2026-12-02: "it stores the list of items to be done
    in projects, given by me (initially all by me) or through the inbox.
    [...] If something is out of date, that can be resolved
    while working on the tasks for the project,
    much like I would need to do the same in my mind.
    So the first use of the plannar would be very close
    to a personal assistant."
  - Rejected: summarising project records through mounts or clones;
    a list that never copies what a project's record holds.
  - Lost: it knows only what it is told.
- **D-2** `[accepted]` The list is an objectives record, unchanged.
  - Reason: it already has decisions, dependencies, sizes, logs,
    resuming and versions. User, 2026-12-02, asked whether it is
    appropriate, and agreed ("Yes.") to the drafts using it.
  - Rejected: file formats of its own.
  - Cost: the skill is written for agents that do the work,
    so this one states where the planner differs.
- **D-3** `[accepted]` A skill, loaded by the planner directory's `AGENTS.md`.
  - Reason: user, 2026-12-02: "Can this be converted into a skill?
    The planner directory would then have an `AGENTS.md`
    that loads the skill."
- **D-4** `[accepted]` The wider design is kept in `design/`,
  outside what the skill loads.
  - Reason: user, 2026-12-02: "Can you integrate the other `planner`
    documents into the skill? Fine as dangling files
    that the skill would not directly use. [...]
    And once the skill is installed, we can naturally extend
    the design from within this skill."
  - Cost: an agent reading it may take it as in force,
    so the skill says that it is not.
- **D-5** `[accepted]` The skill copies `AGENTS.md`
  into an empty directory or git repository.
  - Reason: user, 2026-12-02: "Use the `planner-directory-AGENTS.md`
    as part of the skill. So using the skill by itself
    on an empty directory or Git repository would copy in the file."
  - The template is not named `AGENTS.md`,
    so that no tool takes it for instructions about the skill's directory.
  - Only an empty directory, so that a project
    never becomes a planner directory by mistake.
- **D-6** `[proposed]` The mail design moves to `design/mail.md`:
  a maildir client for the user, `amail` for agents,
  and any delivery between them.
  - Reason: user, 2026-12-03: "The idea is that I may be able
    to interact with agents including the planner
    with a maildir compatible client." Also "Executable.",
    "Separate state." and, on archiving as handled, "Yes."
  - Rejected: agents editing the files directly; a network service;
    MCP first; `mailx`'s reading as handling; `S` as handled.
  - Cost: `SKILL.md`'s limits differ until mail exists.
- **D-7** `[proposed]` The first mail is one Maildir per project,
  in `.meta/maildir`, delivered by `amail --deliver` on the host.
  - Reason: user, 2026-12-03: "Mail is a communication mechanism,
    not a durable storage."
  - Rejected: a spool written by a courier or the planner.
  - Lost: `git clean -fdx` deletes it; forging within a project is possible.
