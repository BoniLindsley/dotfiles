---
name: repo-chat
description: >
  Chat with the user through Git branches,
  a thread per branch with a chat file and documents beside it,
  in place of the terminal.
  Use when the user asks to chat through repo-chat or the repository,
  asks the agent to read the chat,
  gives the name of a repo-chat thread,
  or asks to set repo-chat up for a project.
metadata:
  version: 0.1.0
---

# Repo chat

Each project's chat follows the version of this skill
that the user's repository of the chat names,
kept in full in `versions/<version>/`,
so that installing a newer release changes no chat.

`repo-chat` below stands for `<this skill's directory>/bin/repo-chat`,
run in the project's root directory:
the top of the checkout the agent works in,
not a subdirectory or an objectives record's worktree.
`repo-chat --help` describes the launcher,
and `repo-chat COMMAND --help` a command.

## Load

Before host setup, have the user verify that the launcher reads
`.boni/dockered-claude/config` and uses the same absolute XDG data home.
Check for tracked files under `.boni/repo-chat/` and
`.boni/dockered-claude/` first.
Exclude both directories locally and verify each rule
as the standing instructions require.
See [the layout](versions/0.1.0/layout.md) for paths and mounts.

Run `repo-chat --version`.

- It prints `repo-chat <version>`:
  read `versions/<version>/instructions.md` in this skill's directory,
  and follow it for the project's chat.
- It refuses, saying to run `repo-chat init`:
  the project's chat is not set up, or not visible here.
  Tell the user what it printed,
  and that `repo-chat init`, run by them in the project's root on the host,
  sets the chat up or repairs it;
  a container started before that needs starting again.
  Agents never run `init`, which refuses to run in a container.
- It refuses that the version is not installed:
  the chat is newer than this skill, or its version was removed.
  Do not chat through it; tell the user.

Upgrading a chat, at the user's request only,
and releasing a new version are in [versions.md](versions.md).
Reasons for the skill's design are in [DECISIONS.md](DECISIONS.md).
