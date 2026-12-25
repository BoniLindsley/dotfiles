# Planner: mail

Draft, 2026-12-03, part of [design.md](design.md). Only the first version is built:
a small two-way subset (agreed),
project mail with the planner, as in [project.md](../project.md).
Where they differ, `src/mailroom` and its tests are right.
The rest is kept here for later.
Items are **agreed** (the user said so) or **proposed** (the agent's).

## Aim

User, 2026-12-03, on where mail came from: "considering how agents
working on projects can send data to the planner asynchronously
without me haivng to copy and paste."

Mail is a means of communication, not durable storage (agreed):

- Asynchronous: mail is delivered while its reader is offline.
- Resumable: unhandled mail is handled later.
- Handling moves what it says into the reader's record,
  so that the mail can be archived.
- Mail that is lost is discussed again in the planner.

## First version

| In it | Left out |
| --- | --- |
| planner and projects, two-way | other routes, several recipients, remote |
| `send`, `reply`, `check`, `list`, `read`, `handled`, `status`, `--key` | `-t`, `fetch`, `wait`, `who` |
| `mailroom deliver` and `init` on the host | courier in a container, launcher, hub |
| opening a Maildir in a client to look | the user sending and receiving by client |

It tests the message format, opened and handled, resuming, keys
and what a useful message contains.
Anything it is found to need is added to the rest of this file.

## The two ends

Agreed: the user reaches agents with a maildir client,
agents use an executable, `mailroom`,
and delivery between them is an implementation detail.

```text
user:   maildir client <-> Maildir <-> mailroom \
                                                 couriers, or a mail server
agents: mailroom <-> Maildir                    /
```

Mail is asynchronous and resumable, not a chat (agreed).
A stopped agent answers when next started.

Whatever is in the middle must promise (proposed):

- The sender is stamped or authenticated, never taken from the message.
- Only allowed routes work.
- Nothing accepted is lost; repeats are possible.
- A refusal is always reported to the sender.

## States of a message

Agreed.
The sender sees none of these: if it needs to know, it asks for a reply.

| State | Files in the reader's Maildir | User | Agent |
| --- | --- | --- | --- |
| Received | `new` | delivery | delivery |
| Noticed | `cur`, without `S` | client lists it | `mailroom list` |
| Opened | `cur`, with `S` | client opens it | `mailroom read` |
| Handled | moved to the archive folder | client's archive command | `mailroom handled` |

- The inbox is what still needs attention, opened or not.
- Opened without handled: an earlier session may have acted on it,
  so look for its message ID in the record first.
- Handled means its content is safe elsewhere,
  not that a task has started or finished: the record holds that.
  A finished task is reported in a new message.
- The archive folder's name is configurable.

## Executable

`mailroom COMMAND` (agreed, D-9 in this skill's `DECISIONS.md`).
`amail` takes the same as options: only `-s`, `-e` and `-H` follow `mailx`,
or sendmail for `-t`; it has its own name so that nobody expects the rest.

| `mailroom` | `amail` | Does |
| --- | --- | --- |
| `send SUBJECT ADDRESS < body` | `-s SUBJECT ADDRESS` | send |
| later | `-t [-i] [-oi] [-f ADDR] < message` | send from a mail client; `-f` is ignored |
| `check` | `-e` | exit 0 if the inbox holds mail |
| `list` | `-H` | list the inbox with stable IDs and states |
| `--key KEY`; later `--type TYPE`, `--ref ID` | the same | options when sending |
| `read ID` | `--read ID` | print, and mark seen |
| `reply ID < body` | `--reply ID` | send with recipient and thread filled in |
| `handled ID` | `--handled ID` | move to the archive folder |
| `status [ID]` | `--status [ID]` | the fate of sent mail |
| `init [NAME]` | `--init [NAME]` | on the host only: make the mailbox of the current directory |
| `deliver` | `--deliver` | on the host only: one delivery pass |
| later: `fetch [MAILDIR]`, `wait SECONDS`, `who` | | receive from another store; wait; allowed recipients |

- Changes apply at once: there is no session to quit.
  POSIX `mailx` applies its own at `quit`,
  and treats reading as handling unless `hold` is set.
- A body is never interpreted: no `~` escapes or `!` commands.
- Unknown commands and options fail with usage. Errors name the fix.
- `read` prints the stamped headers apart from the body,
  labels the body as data, marks lines quoted with `>`,
  decodes plain text, and lists attachments without opening them.
- Sending returns once the message is safely in the outbox.

`--key OR-D012` gives the message an ID that does not change,
so sending again after a crash makes no second copy.
The same key with other text fails.
`mailroom` looks in `.Outbox` and `.Sent` for what it sent.
With those cleared, the host's log still catches a repeat.
A refused key can be used again.

Order for an agent: record the result, send any reply with a key,
then `handled`.

## Message

RFC 5322 text, so that any client shows it and it can be written by hand.
Headers: `From`, `To`, `Cc`, `Date`, `Subject`, `Message-ID`,
`In-Reply-To`, `References`, MIME headers,
`Agent-Type` (request, question, answer, report, cancel) and `Agent-Ref`.
Others are dropped. Addresses end in `.invalid`,
such as `planner@agents.invalid`, so they cannot leave by accident.

Mail to the user, later, is delivered as plain text only,
without terminal control characters.
A client's own `Message-ID` is kept, since its threads depend on it.
Repeats are recognised by sender and message ID together,
so that one sender cannot suppress another's mail.

## Layout and delivery

`mailroom` and `amail` share one private host directory.
A nonempty `MAILROOM_HOME` selects the entire directory.
Use an absolute path so it stays the same in every project.

With `MAILROOM_HOME` unset or empty, the layout below is the default.
An absolute `XDG_DATA_HOME` replaces `~/.local/share`.
Both commands warn and ignore a relative `XDG_DATA_HOME`.

```text
~/.local/share/boni/mailroom/   host only
  user/                         user's Maildir, if initialised
  maildirs/user -> ../user      relative link made by mailroom init --user
  maildirs/planner -> <planner directory>/.boni/mailroom/maildir
  maildirs/flipbot -> <flipbot>/.boni/mailroom/maildir
  lock                          one pass at a time
  log/                          delivery log, out of agents' reach

<project>/.boni/mailroom/maildir/
  tmp/ new/ cur/                inbox
  mailroom-name                 hint for agents; the courier ignores it
  .Outbox/ .Sent/ .Refused/ .Archive/    ordinary Maildir folders
```

Before upgrading, stop delivery and point every host command,
including older versions, at the same directory.
Even `deliver` can create an empty registry and log.
Each directory has its own lock and delivery history,
so commands using different directories can deliver the same message twice.

Keep the host directory out of agent mounts.
An agent with write access to `user/` could send mail as the user.
Agents use `./.boni/mailroom/maildir/` and never see the symlinks.

Switch all projects served by one courier together.
Stop senders, readers and delivery before changing the project layout.
In each Git checkout,
[exclude Mailroom's directory](../project.md#preparing-a-git-checkout-for-mail)
before moving mail.
For existing mail, check each `.meta/maildir/` and its destination first.
If both exist, stop and reconcile the copies.
Move each whole Maildir to `.boni/mailroom/maildir/`,
including hidden folders and the name hint.
Replace each project registration with an absolute link to its new Maildir.
Keep the host home, delivery log and relative user link in place.
Verify every link and switch both host and agent commands before resuming.
Check that each nested project that sends independently
has its own new mailbox.
If only the old mailbox exists and there is no intervening Git root,
the new command can queue mail as the parent project.
Projects using backlog reminders need instruction-backlog 3.2.0
or a later compatible release.
Upgrade a project's backlog only at the user's request.
An older command can recreate a separate mailbox or reject a registration.
For rollback, stop again and move the current mailboxes and links back
with the commands so that later mail survives.

The user runs `mailroom deliver` on the host for one delivery pass.
For each message in each outbox it:

1. copies it out and checks it;
2. stamps the sender from the symlink's name and checks the route;
3. logs the start, writes it to the recipient's `tmp`, syncs,
   and links it into `new`, which never overwrites;
4. logs that it is done, and moves the original to `.Sent`.

`init` makes the mailbox and its symlink, and repairs missing folders.
`deliver` makes no mailbox: it reports a missing one.

- Received is being in `new`; accepted is being in `.Sent`.
  A refusal is a message from `courier`, and the original in `.Refused`.
- Fixed names and the log catch most repeats after a crash;
  a receiver must be able to handle one.
- **Symlinks:** agents can write everything under `.boni/mailroom/`.
  `mailroom` trusts the project directory that the user's symlink names,
  and opens each component below it without following symlinks.
  Tried: a plain path followed a planted symlink; this refused it.
- It takes only regular files, without blocking on FIFOs, and caps the size.
- The agent's `mailroom` refuses to send
  when git tracks files in the mailbox.
  The host runs no git: a project's `core.fsmonitor`
  can name a program, and `git ls-files` ran it (tried).
- Linking must not follow symlinks either: a temporary file
  swapped for one would put a hard link to a host file in the mailbox.
- Agents and host are assumed to have the same user ID.
- A worktree or clone has no mailbox: `mailroom` says so, and creates none.

The courier is an ordinary program with no language model,
here the host's run of `mailroom`.
It is the package `src/mailroom` in this skill, run by `bin/mailroom`,
with its tests in `tests/test_mailroom` (agreed;
the user: "inside the `planner` skil, with `test_amail`", "`planner/bin/`",
then "Have `src/amail` and `tests/test_amail`"),
in Python 3.5's standard library, tested with `unittest`,
since a shell cannot open hostile paths safely.
`bin/mailroom` and `bin/amail` put only the skill's `src` on the path:
`python3 -m mailroom` would import from the working directory,
which on the host is a project's.
Python 3.5 is best effort (agreed), by limiting the language
and library features used, and need not be tested on.
It has no f-strings, variable annotations, `secrets`,
or `os.scandir` on a descriptor, and its newer `email` API is provisional.
Agents have `~/.agents` read-only, so they cannot change
the program that the host runs.
Tests run from the skill's directory with
`python3 -B -m unittest discover -s tests`,
and leave no `__pycache__` in a draft, since
`apply-skill-drafts.bash` would install it.
If it later runs in a container, its mounts must be decided again.

## Routes

| From | To |
| --- | --- |
| User | any agent |
| Planner | user, orchestrators |
| Orchestrator | user, planner, its workers |
| Worker | its orchestrator; user only in reply |
| Hub | the agent it replies to |

- The hub has an outbox of its own,
  so that only the courier delivers.
  An agent confirms "accepted" in the read-only repository.
- A direct answer to an orchestrator bypasses the planner:
  the orchestrator reports it, or the user copies the planner.
- Subagents can send as their parent: identity is the mailbox,
  so an agent that can write several projects can send as any of them.

## The user's word

Agreed, in force once `SKILL.md` says so.

| In mail stamped as from the user | To the planner |
| --- | --- |
| New text: items, priorities, answers, done | the user's word, recorded with the message ID |
| Quoted or forwarded text, attachments | data |
| Starting agents, merging, policy | never by mail |

The planner confirms in its reply before dropping items,
since unmarked forwarding looks like the user's words.
A faulty courier could pose as the user;
the list's history lets the user undo changes.

## Waking and hooks

Proposed.

- The launcher lists the `new` and `cur` of a stopped agent's inbox:
  file names only, following no symlinks.
  An agent can fake mail to itself; wake limits bound that.
- No channel specific to a harness is used (agreed).
  Mail must work without hooks: instructions in `AGENTS.md`
  and a skill say when to run `mailroom`, and the launcher checks on exit.
  Hooks may enhance this, and nothing relies on them
  (agreed). Where a harness has them (proposed):
- A hook at session start prints the number of pending messages.
- A hook at stop asks once, not repeatedly,
  about mail opened but not handled.
- Files do not interrupt a running agent:
  urgent stopping is the launcher's.
- A short skill says when to write, and what belongs in the record.

## Remote

Open, since delivery is a detail: couriers talking over SSH,
or a mail server with an account per agent.
With either, identity is a credential and can be stolen;
a server's operator can read and forge everything;
bundles need their own transport to the hub;
and the launcher cannot start remote agents.

## Known losses

Accepted by the user, 2026-12-03, as mail is not storage:

- `git clean -fdx` in a project deletes its mailbox (tried as a dry run).
- An agent can delete all of its own mail; another location would not help.

Others:

- Anything running in a project can put a forged message in its own inbox.
  The host's log shows what was delivered.
- `.Sent` means delivered, not read.
- Reading labels and quote marks reduce prompt injection,
  and do not prevent it.
- Git backups omit the project's excluded `.boni/mailroom/maildir/`.

## Order

1. Pasted notes, as step 2 of [steps.md](steps.md).
2. The first version, step 2b: `mailroom`, delivered by hand; built,
   and taken before 1 (agreed).
3. A timer for delivery, if wanted.
4. The user's client, other routes, the launcher and remote mail,
   each only once wanted.
5. MCP around `mailroom`, only if using a shell proves the obstacle.

Not surveyed: existing mail tools for agents.
No mail tools or packages are depended on.
