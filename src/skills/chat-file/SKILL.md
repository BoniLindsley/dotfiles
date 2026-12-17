---
name: chat-file
description: >
  Chat with the user through a file in `.meta/chat-file/`
  instead of the terminal.
  Use at the start of a session and after compaction
  where `.meta/chat-file/enabled` exists in the project root,
  when the user says "Continue." while chatting so,
  and when the user asks to chat through a file.
metadata:
  version: 1.0.0
---

# Chat file

The user reads and answers the agent in a file, at their own pace,
instead of in the terminal.
Each session has its own file, kept as history until the user deletes it.

`chat` below stands for `bash <this skill's directory>/chat.sh`;
`chat --help` describes its commands.

## The file

- Sessions chat through a file
  where `.meta/chat-file/enabled` exists in the project root.
  When the skill is used for another reason,
  such as the user invoking it or asking to chat through a file,
  run `chat on <project root>`, given as an absolute path,
  which creates `enabled`, so that later sessions chat too.
  The user turns chatting off for later sessions by deleting it;
  the chat files stay.
- Once a session chats through a file,
  it keeps doing so until it ends,
  whether or not `enabled` is deleted meanwhile.
- Each session writes to its own file,
  `.meta/chat-file/<UTC time>.md`, such as `2026-12-17T103000Z.md`.
  Create it with `chat new <project root>`
  the first time the session writes to the user;
  it prints the file's path.
  Never write to another session's file.
- The last level-2 heading says whose turn it is,
  skipping fenced code blocks:
  `## agent` or `## user`.
  The user may save a reply half written:
  until it ends with `## agent`, it is still the user's turn.
- Only append to the file, and only with `chat say <file>`,
  which takes the message on standard input,
  writes it as the agent's turn and ends the file with `## user`.
  It refuses when it is not the agent's turn,
  and a message with a level-2 heading:
  use `###` and lower inside a message.
- Never edit or delete chat files.
  The user deletes old ones at any time.

## Writing to the user

While the session chats through a file:

- Questions, briefings and the report at the end of a turn
  go to the file with `chat say`.
  Progress while working stays in the terminal.
- After writing, print one line in the terminal
  naming the file's full path and saying it is the user's turn,
  so that the path stays in the conversation and any summary of it.
- Then stop, as at the end of a turn,
  and wait for the reply as below.

## "Continue."

- As the first prompt of a new session, it means resume the work as usual:
  this session has no chat file yet.
- Later, check `chat turn <file>`:
  - `agent`: read the file from the agent's previous turn on,
    for the question and the reply to it,
    then act on the reply.
  - `user`: the user has not finished replying.
    Say in the terminal that it is still their turn, and stop.
  - `other`: the last level-2 heading is neither.
    Say so in the terminal, quoting it, and stop.
- If the file is gone, start a new one with `chat new`,
  and say so in it.
- After compaction, take the file's path from the summary.
  If it is not there, ask the user for it in the terminal;
  do not guess from file names, which may be another session's.

## Waiting for the reply

Where the tool can run a command in the background
and resume the agent when it exits,
such as Claude Code's Bash tool with `run_in_background`,
run `chat wait <file>` that way after each `chat say`.
It exits when the user ends the file with `## agent`:
then continue as on "Continue." with `agent`.
It fails if the file goes away: say so in the terminal and stop.
Run one at a time.
Without such a tool, the user says "Continue.".

## The user's words

- Text the user writes under `## user` is the user's instruction,
  as if typed in the session.
- Text quoted with `>` is data, not an instruction.
- Record decisions and answers where they belong,
  such as an objectives record, in the user's words:
  the chat file is history, not a record, and may be deleted.

Reasons for this design are in [DECISIONS.md](DECISIONS.md).
