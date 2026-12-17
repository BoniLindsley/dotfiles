# Chat file format

How chat files are laid out, for the user writing replies
and for anyone changing `bin/chat-file`.
Agents using the skill need only its commands.

## Where

- Chat files are in `.meta/chat-file/` at the project's root,
  one per session, named by the UTC time the session created it,
  such as `2026-12-17T103000Z.md`, so that they sort by date.
- `.meta/chat-file/enabled`, an empty file,
  makes sessions load the skill and chat through a file.
  `chat-file new` creates it.
  Deleting it turns chatting off for later sessions;
  the chat files stay.
- Errors with a chat file are appended to a log beside it,
  named after it with `.log` added, such as `2026-12-17T103000Z.md.log`,
  each line starting with the UTC time and the command.
  It is created by the first error and never deleted by `chat-file`.
- Chat files may be deleted at any time.
  A session whose file is gone starts a new one.

## Turns

A chat file is Markdown.
Its last level-2 heading, outside fenced code blocks,
says whose turn it is:

```markdown
## Agent

Progress, then a question?

## User

A reply,
which may be saved half written.

## Agent
```

- `## Agent`: the agent writes.
  It may add several messages before handing over.
- `## User`: the user writes.
  The reply goes to the agent only once the user
  ends the file with `## Agent` and a blank line after it,
  so saving midway changes nothing,
  even while the heading is being typed.
- The user's message is the text between the last `## User`
  and the `## Agent` after it.
  Nothing but blank lines goes after that `## Agent`:
  until only blank lines follow it, the turn is not handed back,
  and the agent's waiting logs why.
- An editor may also save a half-typed heading, such as `## Ag`.
  Waiting goes on through it,
  logging it only where it stays.
- Each heading is exactly `## Agent` or `## User`
  at the start of its line, with nothing after it but spaces:
  `## agent` or `## Agent ##` names nobody's turn,
  and ` ## Agent`, indented, is not read as a heading.
- No other level-2 headings are used:
  any other one as the last heading leaves it nobody's turn.
  Inside a message, use `###` and lower,
  or a fenced code block.
- Fenced code blocks follow CommonMark:
  three or more backticks or tildes, indented by up to 3 spaces,
  closed by a line of the same character at least as long.
  A block left open hides every heading after it,
  so a reply ending inside one is never handed back,
  and the agent cannot write to a file ending inside one.
- Text quoted with `>` in a reply is data for the agent,
  not an instruction.
