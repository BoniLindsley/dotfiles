# Decisions: chat-file

Why the chat-file skill is as it is,
and what was rejected.
Read before proposing a change to it; not needed to use it.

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
- **D-2** `[accepted]` `chat.sh` creates, appends to, checks and waits on
  chat files, rather than agents editing them by hand.
  - Reason: names unique without overwriting,
    appending only on the agent's turn,
    and refusing level-2 headings in a message
    are easy to get wrong by hand, and testable in a script.
  - Appending, not replacing the file,
    so that nothing the user wrote is lost
    and an editor with the file open keeps it.
- **D-3** `[accepted]` Waiting is a background `chat wait`, not a hook.
  - Reason: a hook cannot start or wake a stopped session;
    a background command that exits on the agent's turn
    resumes a session that is still open.
    User, 2026-12-17, agreed to it in the first version.
    Nothing depends on it: "Continue." always works.
