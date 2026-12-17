# Decisions: chat-file

Why the chat-file skill is as it is,
and what was rejected.
Read before proposing a change to it; not needed to use it.
The chat file's format is in [format.md](format.md).

- **D-1** `[accepted]` A Markdown file per session in `.meta/chat-file/`,
  whose last level-2 heading says whose turn it is.
  - Reason: user, 2026-12-17: "Use case: starting a session with
    "Continue." The agent should output messages to me to a file."
    The exchange is kept as history for the agent or the user.
    Then, on the design: "Store in `.meta/<skill-name>/`
    and chat through a file in there.
    The last `##` heading denotes who is to respond next.
    User ends the file with `## agent` manually to ask for a response."
    And: "The `##` check is to allow the file to be saved mid reply
    to not lose changes, without triggering the hook.
    The file is intended to per session. New session uses a new file.
    Use a date-ordered unique file for the chat
    to allow keeping in history. [...]
    Old chat files can be removed at any time,
    mostly allowing for `/resume`."
  - Rejected: a mail route from the user to project agents
    through the planner skill's `mailroom`,
    which needs a mailbox for the user, a way to send from a mail client,
    and a delivery pass each turn;
    user, 2026-12-17: "Conversation file."
  - Rejected: timestamps in turn headings,
    which the user cannot easily write by hand.
  - Lost: anything that can write `.meta/` can write a turn as the user;
    saving a stale copy in an editor overwrites the agent's turn;
    chat files are in no backup.
- **D-2** `[accepted]` `bin/chat-file`, first `chat.sh`,
  creates, appends to, checks and waits on chat files,
  rather than agents editing them by hand.
  - Reason: names unique without overwriting,
    appending only on the agent's turn,
    and refusing level-2 headings in a message
    are easy to get wrong by hand, and testable in a script.
  - Appending, not replacing the file,
    so that nothing the user wrote is lost
    and an editor with the file open keeps it.
- **D-3** `[accepted]` Waiting is a background `chat-file wait`, not a hook.
  - Reason: a hook cannot start or wake a stopped session;
    a background command that exits on the agent's turn
    resumes a session that is still open.
    User, 2026-12-17, agreed to it in the first version.
    Nothing depends on it: the user can ask the agent
    to read the chat file.
- **D-4** `[accepted]` `.meta/chat-file/enabled` turns chatting on
  for a project's sessions; using the skill otherwise creates it.
  - Reason: user, 2026-12-17: "Determine whether to chat through the skill
    whether the file `.meta/chat-file/active` exists
    (may be a different name), so that history can still be kept
    when temporarily disabling."
    Then: "No need to handle disabling mid-session.
    When the skill is used directly, enable it automatically.
    Once enabled, keep using the chat file until the end of the session."
  - `enabled`, not `active`, which reads as the current session's chat file.
  - Before: the directory `.meta/chat-file/` turned it on,
    so turning it off meant moving or deleting the history.
  - Lost: deleting `enabled` mid-session changes nothing
    until the session ends.
  - Amended, 2026-12-17: `chat-file new` creates `enabled`;
    there is no `on` command.
    User, on `chat-file on`: "Consider enabling on `new`.
    No need for a separate `on` step."
    Chatting once in a project turns it on for later sessions
    until the user deletes `enabled`, as intended;
    user: "Turning it on for later session is expected."
- **D-5** `[accepted]` The skill is only input and output:
  messages go out with `chat-file say`,
  and the user's message, the last `## user` section,
  comes in with `chat-file read`.
  - Reason: the agent was told to stop after each message,
    to read back from its own previous turn,
    and to treat the first "Continue." of a session apart.
    User, 2026-12-17: "Why does the agent need to read from `## agent`
    for a reply? It should already be in context.
    The `## user` is essentially just a prompt message.
    The skill itself should not enforce how the agent behave
    about "work on until something needs you".
    The skill is just about getting input and output
    to and from the agent."
  - How long the agent works before asking is left to other instructions,
    such as the objectives-record skill's.
- **D-6** `[accepted]` The command is `bin/chat-file`, with no `src/`.
  - Reason: user, 2026-12-17: "Consider moving the command to `bin/chat-file`.
    And also potentially use `src` as well."
    Agreed ("Yes.") to the move without `src/`:
    commands named after their skill in `bin/`, as the planner's `mailroom`;
    one Bash script needs no launcher and modules.
  - Revisit `src/` if the script grows into parts reviewed apart,
    or is rewritten in Python; `bin/chat-file` then becomes the launcher.
- **D-7** `[accepted]` `SKILL.md` says only what the agent acts on;
  the commands carry the rest.
  - Change: cut when sessions chat (loading the skill means chatting),
    staying on until the session ends,
    and the turn rule and append-only details that `chat-file`
    applies and explains in its help and refusals.
  - Reason: user, 2026-12-17, in notes on `SKILL.md`:
    "This skill being active means chatting through file.
    Is this relevant?", "This point does not change behaviour."
    and, on the turn rule,
    "Does this matter if the reply is fetched by the script?"
- **D-8** `[accepted]` `chat-file say` adds to the agent's turn
  and may run repeatedly; `chat-file over` hands the turn to the user.
  - Reason: user, 2026-12-17: "Allow `say` command to be called repeatedly
    to update progress. Have another command to switch over
    to the user's turn."
  - Named `over`, as said at the end of a turn on a radio.
- **D-9** `[accepted]` The chat file's format is in `format.md`,
  not in `SKILL.md`, which does not link to it.
  - Reason: user, 2026-12-17: "Consider describing file format
    in a separate document. Skill use does not require it."
    Agreed ("Yes.") to the agent's proposal:
    `DECISIONS.md` and `chat-file --help` point to it,
    so that agents loading the skill do not read it for nothing.
- **D-10** `[accepted]` Fixes from a review by an agent without context,
  2026-12-17, applied as the agent recommended; user: "Yes.
  Agreed with recommended."
  - Fences open and close as in CommonMark,
    and `chat-file say` refuses a message leaving one open,
    which hid every heading after it.
  - `chat-file wait` fails on a last heading naming neither turn,
    and confirms a hand-back with a second check.
  - `chat-file read` strips Windows line endings;
    an empty message is not a refusal;
    D-13 leaves its meaning to the agent.
  - `chat-file new` adds `.meta/` to git's `info/exclude`.
  - Reading a reply is triggered either by `chat-file wait`
    or by "continue", never both, so that no reply is read twice.
    User: "Make the two conditions mutually exclusive."
    Where the harness can wait in the background,
    "continue" starts a `wait` if none is running.
  - `SKILL.md` drops text that changes nothing,
    including its link here, for the reason in D-9.
- **D-11** `[accepted]` No "continue" trigger in `SKILL.md`.
  - Reason: user, 2026-12-17: "Can we drop "continue" as the trigger?
    User can ask agent to "read chat file" instead
    which should trigger without explicitly linking it
    as a trigger in the skill."
    It also ends the last way a reply could be read twice:
    "continue" starting a `wait` while the agent still had the turn.
  - Supersedes the "continue" part of D-10.
- **D-12** `[accepted]` Turn headings are exactly `## Agent` and `## User`.
  - Reason: user, 2026-12-17, on a review finding that CommonMark
    also reads ` ## agent`, `##<tab>agent` and `## agent ##` as headings:
    "Use exact form. Change to use capital `User` and `Agent`."
  - Before: `## agent` and `## user`, which earlier entries quote.
- **D-13** `[accepted]` Fixes from a second review without context,
  2026-12-17, as the user decided.
  - `chat-file wait` acts on the last heading only once a blank line
    follows it; user: "Require at least one blank line after `## agent`
    to exit `wait`." A heading saved while typed, with autosave,
    had made `wait` fail.
  - `chat-file read` may return the same message again
    when the agent is asked to read the chat file;
    an empty message means nothing set by the skill.
    User: "Allow the repeated read if explicitly asked to from the terminal.
    Do not override the meaning of an empty prompt.
    Let the agent decide what to do with it."
  - On the user's turn, the agent answers in the terminal.
  - `chat-file new` creates a missing `info/exclude`.
  - An unclosed fence typed into an empty file before the agent's first
    message hides that message's heading: left as unlikely.
- **D-14** `[accepted]` Fixes from a third review without context,
  2026-12-17, as the user decided.
  The reviewer was not told of the choices above;
  user: "We want to know about confusion fresh agents would have."
  - The turn is handed back only where the last `## Agent`
    is followed by one line or more, all blank;
    user: "Reject if there is anything other than new lines
    of which there must be at least one."
    Text after it, such as a fence left open, had made `wait` return
    on a turn not handed back, and `read` give the previous reply again.
  - `chat-file wait` no longer fails on a last heading naming neither turn,
    such as `## Ag` saved while typed with blank lines below it:
    it keeps waiting and logs a state that stays.
    It fails only where the file stays gone for a second,
    since an editor saving by rename removes it for a moment.
  - Errors are logged to `<chat file>.log`;
    user: "On error, create and append to an error log file
    from the script that the user can notice and read."
    Beside the chat file, not one log for all sessions,
    so that it sorts next to the file it concerns.
  - `chat-file say` and `over` refuse a file ending inside an open fence,
    which would hide what they append;
    this also covers the case D-13 left as unlikely.
    `over` checks that the turn is the user's after appending.
  - `chat-file say` takes the message from a file in `drafts/`,
    removed once sent, not from standard input;
    user: "Write to a temporary file first.
    May use a path inside `.meta/`".
    A message piped through a shell could run command substitutions.
  - `wait` keeps polling, reading the file only when its modification time
    or size changed.
    Rejected: `inotifywait`, a new dependency,
    which may miss changes made from Windows under `/mnt` on WSL.
  - In `SKILL.md`: the file's turns are the session's;
    the agent says when it is no longer waiting on the file,
    and the user can ask it to wait again;
    after the user answers in the terminal,
    messages go there until the user hands back in the file;
    the project root is the directory the session started in;
    user: "The project directory is usually the agent starting directory."
  - Not changed: the same reply can still be read twice,
    such as when the user asks for a read while a `wait` runs;
    user: "Okay to skip this again.
    This can also happen from me sending a message from prompt history."
