# Planner: mail

Draft, 2026-12-03, part of [design.md](design.md). Nothing is built.
The first version is a small two-way subset of it (agreed, `planner:D-008`):
project mail with the planner, as in [project.md](../project.md).
The rest is kept here for later.
Items are **agreed** (the user said so) or **proposed** (the agent's).
Decisions named `planner:D-` are in the planner directory's record.

## Aim

User, 2026-12-03, on where mail came from: "considering how agents
working on projects can send data to the planner asynchronously
without me haivng to copy and paste."

Mail is a means of communication, not durable storage (agreed, `planner:D-009`):

- Asynchronous: mail is delivered while its reader is offline.
- Resumable: unhandled mail is handled later.
- Handling moves what it says into the reader's record,
  so that the mail can be archived.
- Mail that is lost is discussed again in the planner.

## First version

| In it | Left out |
| --- | --- |
| planner and projects, two-way | other routes, several recipients, remote |
| `-s`, `-e`, `-H`, `--read`, `--reply`, `--handled`, `--key`, `--status` | `-t`, `--fetch`, `--wait`, `--who` |
| `amail --deliver` on the host | courier in a container, launcher, hub |
| opening a Maildir in a client to look | the user sending and receiving by client |

It tests the message format, opened and handled, resuming, keys
and what a useful message contains.
Anything it is found to need is added to the rest of this file.

## The two ends

Agreed: the user reaches agents with a maildir client,
agents use an executable, `amail`,
and delivery between them is an implementation detail
(`planner:D-001`, `planner:D-002`).

```text
user:   maildir client <-> Maildir <-> amail \
                                              couriers, or a mail server
agents: amail <-> Maildir                    /
```

Mail is asynchronous and resumable, not a chat (agreed).
A stopped agent answers when next started.

Whatever is in the middle must promise (proposed):

- The sender is stamped or authenticated, never taken from the message.
- Only allowed routes work.
- Nothing accepted is lost; repeats are possible.
- A refusal is always reported to the sender.

## States of a message

Agreed (`planner:D-004`, `planner:D-005`).
The sender sees none of these: if it needs to know, it asks for a reply.

| State | Files in the reader's Maildir | User | Agent |
| --- | --- | --- | --- |
| Received | `new` | delivery | delivery |
| Noticed | `cur`, without `S` | client lists it | `amail -H` |
| Opened | `cur`, with `S` | client opens it | `amail --read` |
| Handled | moved to the archive folder | client's archive command | `amail --handled` |

- The inbox is what still needs attention, opened or not.
- Opened without handled: an earlier session may have acted on it,
  so look for its message ID in the record first.
- Handled means its content is safe elsewhere,
  not that a task has started or finished: the record holds that.
  A finished task is reported in a new message.
- The archive folder's name is configurable.

## Executable

Proposed. Only the first four rows follow `mailx`, or sendmail for `-t`;
it has its own name so that nobody expects the rest.

| Command | Does |
| --- | --- |
| `amail -s SUBJECT ADDRESS... < body` | send |
| `amail -t [-i] [-oi] [-f ADDR] < message` | send from a mail client; `-f` is ignored |
| `amail -e` | exit 0 if the inbox holds mail |
| `amail -H` | list the inbox with stable IDs and states |
| `--key KEY`, `--type TYPE`, `--ref ID` | options when sending |
| `amail --read ID` | print, and mark seen |
| `amail --reply ID < body` | send with recipient and thread filled in |
| `amail --handled ID` | move to the archive folder |
| `amail --deliver` | on the host only: one delivery pass |
| `amail --fetch [MAILDIR]` | later: receive from a remote or other store |
| `amail --wait SECONDS`, `--who`, `--status [ID]` | wait; allowed recipients; fate of sent mail |

- Changes apply at once: there is no session to quit.
  POSIX `mailx` applies its own at `quit`,
  and treats reading as handling unless `hold` is set.
- A body is never interpreted: no `~` escapes or `!` commands.
- Unknown options fail with usage. Errors name the fix.
- `--read` prints the stamped headers apart from the body,
  labels the body as data, marks lines quoted with `>`,
  decodes plain text, and lists attachments without opening them.
- Sending returns once the message is safely in the outbox.

`--key D-012` gives the message an ID that does not change,
so sending again after a crash makes no second copy.
The same key with other text fails.
`amail` keeps the IDs and hashes it sent;
without its home, a repeat is possible.

Order for an agent: record the result, send any reply with a key,
then `--handled`.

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

Agreed (`planner:D-009`). Details below are proposed.

```text
~/.local/share/amail/           host only
  maildirs/planner -> <planner directory>/.meta/maildir
  maildirs/flipbot -> <flipbot>/.meta/maildir
  log/                          delivery log, out of agents' reach

<project>/.meta/maildir/
  tmp/ new/ cur/                inbox
  .Outbox/ .Sent/ .Refused/ .Archive/    ordinary Maildir folders
```

Agents use `./.meta/maildir` and never see the symlinks.
`amail --deliver` makes one pass on the host, by hand or on a timer.
For each message in each outbox it:

1. copies it out and checks it;
2. stamps the sender from the symlink's name and checks the route;
3. writes it to the recipient's `tmp`, syncs and renames it into `new`;
4. logs it, and moves the original to `.Sent`.

- Received is being in `new`; accepted is being in `.Sent`.
  A refusal is a message from `courier`, and the original in `.Refused`.
- Fixed names and the log catch most repeats after a crash;
  a receiver must be able to handle one.
- **Symlinks:** agents can write everything under `.meta`.
  `amail` trusts the project directory that the user's symlink names,
  and opens each component below it without following symlinks.
  Tried: a plain path followed a planted symlink; this refused it.
- It takes only regular files, without blocking on FIFOs, and caps the size.
- It refuses a mailbox that holds files tracked by git.
- A worktree or clone has no mailbox: `amail` says so, and creates none.

The courier is an ordinary program with no language model,
here the host's run of `amail`.
It is `bin/amail.py` in this skill, with `bin/test_amail.py` (proposed names;
the user: "inside the `planner` skil, with `test_amail`", "`planner/bin/`"),
in Python 3.5's standard library, tested with `unittest`,
since a shell cannot open hostile paths safely.
Python 3.5 is best effort (agreed), by limiting the language
and library features used, and need not be tested on.
It has no f-strings, variable annotations, `secrets`,
or `os.scandir` on a descriptor, and its newer `email` API is provisional.
Agents have `~/.agents` read-only, so they cannot change
the program that the host runs.
Tests leave no `__pycache__` in a draft (`python3 -B`), since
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

Agreed (`planner:D-003`), in force once `SKILL.md` says so.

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
- No channel specific to a harness is used (agreed, `planner:D-006`).
  Mail must work without hooks: instructions in `AGENTS.md`
  and a skill say when to run `amail`, and the launcher checks on exit.
  Hooks may enhance this, and nothing relies on them
  (agreed, `planner:D-007`). Where a harness has them (proposed):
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
- The project's `.meta/` holds its mail, so it is in no git backup.

## Order

1. Pasted notes, as step 2 of [steps.md](steps.md).
2. The first version, step 2b: `amail`, delivered by hand.
3. A timer for delivery, if wanted.
4. The user's client, other routes, the launcher and remote mail,
   each only once wanted.
5. MCP around `amail`, only if using a shell proves the obstacle.

Not surveyed: existing mail tools for agents.
No mail tools or packages are depended on.
