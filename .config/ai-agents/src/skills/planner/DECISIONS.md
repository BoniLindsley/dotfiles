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
  D-11 changes the project path.
  - Reason: user, 2026-12-03: "Mail is a communication mechanism,
    not a durable storage."
  - Rejected: a spool written by a courier or the planner.
  - Lost: `git clean -fdx` deletes it; forging within a project is possible.
- **D-8** `[accepted]` The first mail program, a package in `src/mailroom`
  run by `bin/mailroom`, with `init`,
  and `project.md` in force beside `SKILL.md`.
  - Reason: user, 2026-12-04, agreed to the proposed design,
    adding `--init`, with "Use current directory for project directory.
    Use current directory name by default."
  - `deliver` creates no mailbox, so that one lost is noticed.
  - Only agents check for mail tracked by git, as the host
    would run a program named in a project's git configuration.
  - Rejected: the host running git with `core.fsmonitor` off;
    reading the git index; an index of sent keys; base64 bodies.
  - Cost: agents can skip that check; the log is never pruned;
    a file system without hard links cannot hold a mailbox.
  - Step 2b comes first, as the user chose.
  - A package, so that it can be reviewed in parts:
    user, 2026-12-04, "Have `src/amail` and `tests/test_amail`.
    The launch script can setup Python paths to run the module
    `__main__.py`."
    Its modules are named so that no local variable hides them:
    `common`, `messages`, `files`, `host`, `agent`, `delivery`,
    and `commands`, which both command lines call.
  - Rejected: `python3 -m mailroom`, which imports from the working directory,
    a project's that agents can write; `pathlib` for hostile paths,
    which has no descriptor-relative operations.
- **D-9** `[accepted]` `mailroom COMMAND`, with `amail` for options like `mailx`.
  - Change: commands `send`, `reply`, `check`, `list`, `read`, `handled`,
    `status`, `init` and `deliver`; `bin/amail` runs `mailroom.amail`,
    which takes the earlier options and runs the same commands.
    Its environment variables and hint file follow the name
    (`MAILROOM_HOME`, `MAILROOM_ARCHIVE` and `mailroom-name`).
    D-10 changes the host directory.
  - Reason: user, 2026-12-04: "Suggest another name for the package.
    Use normal `<command>` instead of `mailx` flag commands.
    Have `amail` run a `<package>.amail` that forwards to equivalent
    commands." The name was left to the agent ("Your pick."):
    a mailroom holds the mailboxes, and sorts and delivers the mail.
  - Rejected: `agentmail`, the name of an existing product;
    `postbox`, which names only the mailbox;
    names for the planner alone, wrong once other routes come.
  - Cost: two command lines to keep equal, which `test_amail.py` checks.
- **D-10** `[accepted]` Both host commands use `boni/mailroom/`
  under the XDG data directory, normally `~/.local/share/`.
  - The user agreed on 2026-12-24 to move host data
    into the `boni` namespace independently of project mailboxes.
    A nonempty `MAILROOM_HOME` still selects the entire directory.
  - Choosing by configuration alone keeps the location predictable
    even when an earlier installation left files behind.
  - Each home has its own lock and delivery history.
    Commands that disagree on the home can process the same queue twice.
    Existing installations need to move the whole home
    or set the override before switching.
- **D-11** `[accepted]` Project mail lives in `.boni/mailroom/maildir/`.
  - On 2026-12-25 the user approved the nested layout
    to allow for "potential mailroom config and data".
    A direct move avoids switching the registration links twice.
  - Other skills may own a `.boni/` directory.
    Search for Mailroom's own directory and stop there,
    so a broken mailbox cannot send through a parent project.
  - Use one path for both commands and the planner's startup check.
    Each courier and the projects it serves must switch together.
  - The user agreed on 2026-12-25 to exclude each skill's own directory.
    Exclude `/.boni/mailroom/` before setup so other files stay visible.
    The agent handles Git in the checkout because of D-8.
- **D-12** `[accepted]` Follow the new record and shared draft paths.
  - User, 2026-12-25: "Instead of the staged approach,
    consider replacing them all in one go."
    The user approved a joint change.
    The record skill handles its own upgrade.
    Leave shared drafts to the user and avoid starting another copy.
