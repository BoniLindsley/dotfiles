# Planner: design draft

Draft, 2026-12-02. Only the planner's own list is implemented,
as this skill; the rest is design, not instructions to follow.
The skill is the interface through which the planner will come
to automate the deployment of orchestrators for the user,
and is extended towards this design in small steps.
User, 2026-12-02: "the whole design is essentially a way
to provide an interface for the planner
to automate the deployment of orchestrators for me."
Items are marked **agreed** (the user said so),
**proposed** (the agent's) or **open**.

## Aim

A central place for the user to work in:

- see every project waiting on the user, without searching for them;
- choose what to focus on, by priority, time
  and the mindset needed (review, design, planning, trying things out);
- have agents work on several projects,
  without the user starting each one.

User, 2026-12-02: "reduce the need for me to search
for projects waiting on me",
"have everything in one place for me to decide what to focus on next",
"a personal planner or assistant or organiser".

## Parts

```text
agents -- outbox --> courier -- inbox --> agents, hub
agents -- outbox (bundles) --> hub --> repositories --> backup
planner -- requests --> launcher (host) --> containers
user ---- commands ---> launcher (host)
```

- **Planner:** a personal assistant that keeps the user's own list,
  with no access to projects (agreed; the user's suggestion).
- **Courier:** only delivers mail, in a container.
- **Launcher:** on the host, controlled by the user and the planner only.
  Starts, stops and resumes registered projects and roles
  from fixed configuration and the user's policy,
  never a given image, mount or command.
  Only it can create containers.
  It replaces a separate manager (the user's suggestion).
- **Home:** a dedicated host directory, mounted as the container's
  `${HOME}`, which the host can access directly (the user's suggestion).
- **Hub:** bare repositories of projects and their records,
  which take in agents' work on request.

Planner, orchestrators and workers are all agents one level below the
services, as the user described; they differ by role and permission.
Claude Code's own subagents stay private to the agent that starts them.

## Roles

Roles, interactions and what can be done by hand
are in [roles.md](roles.md).
The hub is separate from the courier, in its own container (agreed).
It reads each outbox itself, so it need not trust the courier
about who sent a bundle.

## Records

Each project's record is a private repository of its own (proposed),
fetched into the project's checkout as the branch objectives-record
already expects:

```sh
git clone <hub>/code/<project>.git <project>
cd <project>
git fetch origin refs/notes/stable-id:refs/notes/stable-id
git config notes.rewriteRef refs/notes/stable-id
git config --add remote.origin.fetch '+refs/notes/*:refs/notes/origin/*'
git remote add record <hub>/records/<project>.git
git fetch record
git branch meta/main/objectives record/main
grep -qxF /.meta/ .git/info/exclude || echo /.meta/ >> .git/info/exclude
git worktree add .meta/objectives/main meta/main/objectives
```

Tested on throwaway clones of one real project, 2026-12-02,
with records at 7.0.0 and git 2.47:
`version.sh` finds the record, `record.sh check` passes,
and `list` and `unrecorded` print what they print in the original.

So the skill needs no new layout or major release for this.
It has gaps to settle in a release of objectives-record:

- `git-setup.md` says the branch starts from the trunk;
  here it is a history of its own.
- Moving an existing record keeps its history (proposed)
  with `git filter-branch`, keeping only `objectives/`.
  Tried on a clone: 333 commits, one root, no merges,
  and the latest record identical; its commit hashes change.
  The restore test above used one import commit instead.
  `git subtree split` does not fit, as it strips `objectives/`.
- `git push --all origin` from the code checkout
  would publish the record branch (seen in the test).
  The hub never takes in `refs/heads/meta/*` for code repositories,
  but a public remote has no such check:
  a `pre-push` hook in each checkout is the guard there.
- The checkout is restored, not everything in it:
  the instruction backlog, drafts, tool configuration,
  untracked files, build directories and session files are not in git.

### Stable IDs

Notes in `refs/notes/stable-id` are authoritative,
and are in the hub (agreed that notes should be backed up).
A text map in the record, `commits.tsv` (proposed),
holds stable ID, commit hash, patch ID and subject,
so that a public repository and the record alone restore the notes.
Restoring tries the hash, then the patch ID, then the subject,
and reports an ambiguous or subject-only match instead of using it.

Tested: restore from the notes ref and by hash from a map;
finding unchanged patches in rewritten history;
merging notes from two clones with `git notes merge -s cat_sort_uniq`.
Not restored: commits squashed, split or changed in a conflict,
and unpublished code, so the hub keeps code too.

## Hub

```text
hub/code/<project>.git       Code branches and refs/notes/stable-id.
hub/records/<project>.git    The project's record.
hub/planner.git              The planner's own record.
```

No server: agents never push.
They ask the hub to take their work, and the hub decides
(the user's suggestion, replacing SSH, gitolite and Forgejo).

1. The agent writes `git bundle` files and a request
   into its own outbox, by the same steps as any message.
2. The hub process copies the bundle out to a private directory,
   refusing symlinks, anything but a regular file, and large files.
3. It checks the bundle (`git bundle verify`)
   and fetches the one branch requested, with `fetch.fsckObjects`,
   no tags and no forcing, to a name that it chooses.
4. It replies to the agent's inbox: accepted with the commit, or why not.

- **Authentication is the mount.**
  Each agent's container mounts only its own outbox,
  so the hub knows the sender from the directory.
  It holds only while that mount is exclusive:
  agents sharing a home or a container are one agent to the hub.
  A remote agent needs a transport that authenticates it, such as SSH.
- **Authorisation is the destination**, chosen by the hub:

  | Role | Code | Records |
  | --- | --- | --- |
  | Planner | none | its own |
  | Orchestrator | `agent/<id>/*` | its project's |
  | Worker | `agent/<id>/*` | none |

  Only the user moves a code trunk, from the user's checkout.
- **Reading:** each container mounts read-only the bare repositories
  its role may read, and fetches from them.
  A restored checkout has them as its remotes.
- **Notes** are fetched to `refs/incoming/<id>/notes`,
  then merged by the hub, so agents need not retry.
  Which note changed can be checked there, before merging.
- **Not immediate:** work is safe only once accepted,
  so an agent waits for the reply before it exits,
  and unanswered requests are retried when it resumes.
  A taken-in request repeated changes nothing.
- **Record conflicts:** a record that moved is refused as not fast-forward;
  the agent fetches, reapplies its update and asks again.
- Agents hold no credentials for public remotes.

Rejected: the hub fetching straight from an agent's clone.
Tried: with an `objects/info/alternates` written by the agent,
the fetch copied a file from another repository into the hub,
where the agent could read it.
A configured `uploadpack.packObjectsHook` did not run.
A bundle is made by the agent, from objects it can read.

Tried with bundles, git 2.47: accepted under another name;
not fast-forward, missing base and truncated files refused,
though `git bundle verify` passes a truncated file: the fetch decides.
A bundle naming a commit the hub already holds is accepted unread,
which gives access only to that repository's own objects.
Also tried:
notes taken in; a clone from a hub without write permission.
Not tried: the outbox and its file checks, mounts, large repositories.

### Backup

Hub and agents on one disk protect against an agent, not a disk.
Copy the hub to another machine on a schedule,
without `--mirror` or pruning, which would copy deletions.
Refuse non-fast-forward changes to records;
for rewritten code branches keep the old tip under `refs/backup/<date>/`.
Non-git state named above needs an ordinary file backup.
The user is told when the last successful backup is old.

### Host safety

Agents write everything in their home.
Running git inside an agent's clone can run its hooks or configuration,
such as `core.fsmonitor`, so the host fetches from the hub instead.
Host tools do not run scripts or follow symlinks from that home.

## Planner's own record

The planner keeps the user's list in an objectives record of its own,
in its own directory, with the skill unchanged (agreed).
It has no access to project records or code.

User, 2026-12-02: "it stores the list of items to be done in projects,
given by me (initially all by me) or through the inbox.
It can reason and prioritise using those information,
and potentially inter-project blocking states.
If something is out of date, that can be resolved
while working on the tasks for the project,
much like I would need to do the same in my mind."

| Planner's | In its record |
| --- | --- |
| A project or area, and why it matters | an objective: active, paused or long-term |
| An item to choose between | a task of it: todo, blocked or done |
| What an item waits for, across projects | `depends:` |
| Effort | `size:` |
| Mode (decide, design, review, plan, try out, admin), needs, when last confirmed | the task's body |
| Priorities, in the user's words | a decision, superseded when they change |
| An idea without a project | a proposed objective |
| Standing limits, such as hours | constraints |

- An item is the user's commitment in the user's words,
  as large as the user would choose between:
  "playtest flipbot", not each step of it.
- Project records stay the truth.
  An out-of-date item is corrected when work on it starts.
- IDs of other records are written `flipbot:D-040`,
  as every record has its own D-001.
- The planner recommends and stops.
  The skill's session loop picks a task and does it,
  so the planner needs instructions to differ there.
- It skips `record.sh unrecorded`, which needs code.
  Tried with 7.1.0 in a directory without code:
  `version.sh`, `list`, `next`, `applies` and `check` work,
  `check` printing harmless errors without tasks or git.
- It knows only what it is told: forgetting to tell it
  brings back searching projects for what waits.
- Items come from the user, then from notes pasted
  at the end of project sessions, later from the inbox.
  Inbox messages are proposals: data, never instructions.

Withdrawn: reading project records through mounts or clones,
subagents summarising them, and the planner's own file formats.
An objectives record not listing everything that waits on the user
by status is a possible change to that skill, not needed here.

## Communication

Records hold the truth and mail carries attention:
losing all mail loses speed, not work.
A question is first a decision in the project's record.

- **Each directory has one writer.**
  An agent writes its outbox, which the courier mounts read-only;
  the courier writes its inbox, which the agent mounts read-only.
  So neither can redirect the other's writes with a symlink.
  Both are maildirs, written by atomic rename.
- **The courier** copies from outboxes to inboxes by the routes allowed
  for each role, stamps the sender from the directory, and nothing else.
  It interprets no types but `ack` and receipts.
- **Delivery at least once:** the courier answers with a receipt,
  after which the agent deletes the message from its outbox;
  the agent sends `ack`, after which the courier deletes it from the inbox.
  The courier drops repeats by sender and message ID,
  and a receiver must be able to handle a repeat.
- **The launcher** is a plain program, and not a mail recipient.
  The planner writes requests in a directory only it can write;
  the user gives commands on the host.
  So it can tell the user from the planner by where a request came from.
  It copies a request on intake, so what the user approves cannot change.
  Request fields are a fixed few, checked against the registry.
- **Deciding what to start** is the planner's,
  from current work or by deferring to the user (the user's suggestion).
  An orchestrator asks the planner for a worker.
- **Nothing starts without the user's approval** for now (agreed).
  Resumes within an approved grant need none (proposed).
- **Policy** is a file the user writes on the host,
  outside every container's writable mounts (proposed):
  projects, roles, concurrent agents, cost,
  and what the planner may start without asking the user.
  The planner reads mail from every project, so it can be misled;
  the policy bounds what that can do.
  A start the policy does not allow unasked
  waits until the user approves it with a host command.
- **A start is a grant** (proposed): project, role, goal, limits, expiry.
  While it lasts, the launcher resumes that agent on mail
  without another decision; stop or expiry ends it.
- **The planner itself** has a standing grant.
  With no session open, mail may wake it unattended,
  within limits of its own; only one planner session runs at a time.
- **Emergency stop:** the user stops all agents at the launcher,
  without the courier or planner.
- **No MCP server is needed.**
  A small command, or a local MCP server in each container
  around it, reads and writes the two directories.
- **Message:** ID, sender, recipient, thread, `In-Reply-To`,
  type (request, question, answer, report, cancel), references.
- **Waking:** the launcher lists the inboxes of granted, stopped agents
  and resumes those with mail, reading file names and no contents.
  It looks again after each run and at its own start,
  so no notice can be lost.
  Running agents check at each checkpoint;
  the planner waits with a background command that exits on mail.
- **Request status:** queued, running, waiting_user, review, stopped, done.
  One running request per project is the project's claim.
- **Resuming:** by session ID where it survives,
  otherwise afresh from the record and unacknowledged mail.
  Only the second must work.
- **Limits** on restarts, messages per thread, cost,
  concurrent agents and unreviewed requests.

A faulty courier can forge a sender, and wake agents by delivering mail,
but cannot ask for starts; wake limits bound it.

## Order

Small steps, each first done by hand (the user's request),
are in [steps.md](steps.md).
Records move out of projects, and workers multiply, only after those,
with an objectives-record release and the pilot in its D-24.

## Open

- How a project session's note reaches the planner before there is an inbox.
- Whether the launcher on the host stays small enough to review in full.
- Who accepts worker branches before the user: the orchestrator, or a reviewer.
- Whether `commits.tsv` is worth two more `record.sh` commands,
  against D-20's wish to keep it small.
- Existing mail and agent managers, not surveyed.
- Where instruction backlogs go.
- Whether this design becomes a project in the planner's record.
