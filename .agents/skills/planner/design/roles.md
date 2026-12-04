# Planner: roles

Reference tables for [design.md](design.md).
Draft, 2026-12-02. Only the planner's own list is implemented.

## Roles

| Role | Runs as | Does | Writes | Never |
| --- | --- | --- | --- | --- |
| User | person | priorities, policy, answers, review, approval, merging, publishing | anything; alone moves code trunks | |
| Planner | agent, one | keeps the user's list across projects, recommends, requests starts, passes on answers | its own record, launch requests | do project work, access projects |
| Orchestrator | agent, one per project | keeps the record, chooses tasks, checks results, asks questions | its project's record, `agent/<id>/*` | other projects, the trunk |
| Worker | agent, one per task or objective | does the work, reports | `agent/<id>/*` | records |
| Subagent | inside an agent | summaries, searches, reviews | what its parent may | have a mailbox |
| Courier | service, container | delivers mail, stamps the sender | Maildirs, its log | repositories, starting agents |
| Hub | service, container | checks bundles and takes them in | bare repositories | mail beyond replies, containers |
| Launcher | service, host | starts, stops, resumes within policy | containers, mounts, its registry | mail contents, given images or commands |
| Backup | job, host | copies hub and non-git state elsewhere | the copy | the originals |

Agents write records and branches through the hub:
they commit in their clone, and the hub takes in the bundle.
Planner and projects each have a Maildir with an outbox folder,
as [mail.md](mail.md) describes; the user and others may later.
A reviewer role is left for later (agreed);
an orchestrator can start a review subagent.

## Interactions

| From | To | What | How |
| --- | --- | --- | --- |
| User | Planner | items, priorities, answers, choices | conversation, mail |
| User | Orchestrator, worker | answers, requests | mail |
| Orchestrator | User | questions, reports | mail |
| Worker | User | replies only | mail |
| User | Launcher | start, approve, stop, list | host commands |
| User | Launcher | policy | file on the host |
| User | Hub | merged trunk, review | git on the host |
| Planner | User | waiting list, recommendations, approvals needed | conversation, mail |
| Planner | Launcher | start and stop requests | its request directory |
| Launcher | Planner | accepted, refused, ended | result directory |
| Planner | Orchestrator | goals, the user's answers, cancel | mail |
| Orchestrator | Planner | questions, reports, requests for workers | mail |
| Orchestrator | Worker | task, clarifications, cancel | mail |
| Worker | Orchestrator | questions, reports | mail |
| Planner, orchestrator, worker | Hub | bundle and request (the planner only its own record) | own outbox, read by the hub |
| Hub | That agent | accepted or refused | mail |
| Orchestrator, worker | Repositories | what the role may read | read-only mount |
| Launcher | Planner, orchestrator, worker | start, resume, stop | containers |
| Launcher | Maildirs | whether mail waits for a stopped agent | file names only |
| Subagent | Its parent | result | Claude Code |

All mail passes through the courier. Not allowed:
workers mailing the planner or another project;
orchestrators mailing each other or starting workers;
any agent but the planner reaching the launcher;
any agent moving a code trunk.

## Expectations

"Model" says whether a language model can be relied on
for what others expect.
Partly: it needs a check outside the model.

| Role | Others expect | Model | Check | By hand |
| --- | --- | --- | --- | --- |
| User | answers, current policy | no | | already |
| Planner | to keep what it was told, recommend with reasons, invent nothing | partly | the list is plain text; old items are asked about | a text file |
| Planner | to be told what changed | no | the end-of-session note | tell it yourself |
| Planner | valid launch requests | partly | the launcher validates | run the launcher, or start it yourself |
| Orchestrator | a true record, evidence for `done` | partly | `record.sh check` covers form only; the user's merge | a session in the project |
| Orchestrator | clear tasks and answers for workers | yes | | write the task |
| Worker | work in scope, an honest report | partly | tests rerun by another; the diff | a session on a branch |
| Subagent | an accurate, complete result | partly | citations, spot checks | read it yourself |
| Courier | nothing lost, no forged sender, allowed routes | no | | move files between directories |
| Hub | only allowed branches, no forced updates | no | | `git fetch` from the bundle |
| Launcher | only approved starts, right mounts, stop always works | no | | start and stop containers |
| Backup | a copy that restores | no | a test restore | `git bundle`, copy it away |

## One task, end to end

1. The planner shows what could be done; the user chooses.
2. It requests an orchestrator; the user approves at the launcher.
3. The orchestrator reads the record, and asks the planner for a worker.
   The planner requests one; the user approves.
4. The launcher starts the worker; the orchestrator mails it the task.
5. The worker sends a bundle, the hub accepts it,
   and the worker reports and exits.
6. The orchestrator reviews the branch,
   records the task as waiting for the user's review,
   mails the planner, and exits.
7. The planner adds it to its list.
   The user merges, or replies through the planner.
8. The launcher resumes the orchestrator on the planner's mail;
   it cites the merged commit and marks the task done.
