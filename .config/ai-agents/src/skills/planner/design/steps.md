# Planner: adopting it in small steps

Proposed, 2026-12-02.
Steps 2b, 1 and 2 are built and in use, as of 2026-12-13;
they leave the planner's list out of step with projects,
to be fixed moving into the next steps.
Step 2b was taken first (user):
using the planner without the communication is a bit awkward.
Notes pasted by hand remain the way without it.
See [roles.md](roles.md) for the roles.

Each step adds one thing to daily work, is done by hand first,
and can be stopped without undoing another.
Automate a part only once doing it by hand is familiar and annoying.

| Step | Add | Plays by hand | Understood after | To stop |
| --- | --- | --- | --- | --- |
| 2b | two-way mail with `mailroom`, delivered by hand | courier | what a useful message says; opened, handled and resuming | paste notes |
| 1 | a planner session: tell it items, ask what to focus on | planner | what a list alone is worth | a text file |
| 2 | at the end of project sessions, a note to paste to it | courier | what the planner needs to be told | tell it in your words |
| 3 | corrections you keep repeating, put in the skill | | what a planner is beyond the record | repeat them |
| 4 | a bundle of one project, copied away and restored once | backup | what git does and does not keep | delete the copy |
| 5 | one small task in a separate clone, returned as a bundle | worker, hub | why the trunk stays the user's | work in the checkout |
| 6 | the task given and answered as files in two directories | courier | what mail carries that the record does not | talk to it |
| 7 | start, stop and resume that agent in its own container | launcher | which mounts give which access | a session as today |
| 8 | one script for whichever of 5 to 7 annoys most | | what the script may not do | the step by hand |

Step 4 needs no other step, and no other step needs it.
Go on when a step has been used for about a week
and you can say what would break without it.
Stopping after step 3 is a good result if the list is enough.

## Step 2b

Built: see [project.md](../project.md).
On the host, link `bin/mailroom` as `mailroom` in a directory on `PATH`.
Before creating mail in each Git checkout,
[exclude Mailroom's directory](../project.md#preparing-a-git-checkout-for-mail).
Run `mailroom init` in each project's directory,
and `mailroom init planner` in the planner's.
Keep the project's `.boni/mailroom/` writable in its container
with the same user ID as on the host,
and run `mailroom deliver` whenever mail should move.

## Step 1

Install the skill.
In a new, empty directory or git repository, such as `~/planner`,
with no project mounted, start Claude Code and use the skill:
it copies in the directory's `AGENTS.md`.
By hand instead: without the skill, paste the prompt

> Start an objectives record here. You are my planner:
> keep my list of things to do across projects,
> one objective per project or area, one task per item.
> Recommend what to focus on, with reasons, but do not do the work.
> Note for each item when I last confirmed it, and ask about old ones.

Then tell it a few items, and each day ask,
for example, "I have 30 minutes and do not want to design".

## Step 2

Before ending a project session, ask:

> What should my planner know? For each item in a line:
> the project and entry ID, what I have to do,
> whether it is deciding, designing, reviewing or trying something out,
> its size, what it unblocks or waits for, and what is finished.

Paste the answer to the planner.

## Step 4

```sh
git bundle create <project>.bundle --all
git init --bare restored.git
git -C restored.git fetch <copied>/<project>.bundle '+refs/*:refs/*'
```

Tried on one project: code, record branch and 19 stable-ID notes restored.
`git clone` of the bundle restores the branches but **not the notes**.
The bundle omits uncommitted and untracked files,
including project mail and other state under `.boni/` and `.meta/`.

## Step 5

```sh
git clone <project> <elsewhere>        # A clone for the worker.
git bundle create w.bundle main..work  # In the clone, when done.
# In the project; agent/w1 is a name you choose.
git -c fetch.fsckObjects=true fetch --no-tags <path>/w.bundle \
  refs/heads/work:refs/heads/agent/w1/work
git diff main...agent/w1/work
```
