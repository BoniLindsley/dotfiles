# Layout of a chat, version 0.1.0

Where each part of a project's chat lives, and what holds it there.
For reviewing or changing the tool, and converting a chat;
not needed to chat.
Why it is so is in the skill's [DECISIONS.md](../../DECISIONS.md).

## The user's repository

`~/.local/share/boni/repo-chat/repositories/<name>.repo-chat.git`
on the host by default.
An absolute `XDG_DATA_HOME` replaces `~/.local/share`.
Use the same base on the host and in containers, including for clones.
Keep project bundles and the repositories on the same filesystem
so delivery can rename bundles into the incoming directory.
This is a bare repository that `repo-chat init` makes,
named by the project's directory unless the user names it,
in up to 63 lower-case letters, digits and hyphens.
A plain `git clone` of it beside the project
makes `<name>.repo-chat`, apart from the project's directory.
`repositories/` also holds `.lock`,
which `init`, `deliver` and `sync` hold while they work;
`repo-chat/` holds nothing else yet.
Agents only read it: in a container it is mounted read-only,
and agent commands there refuse it otherwise.
The user replies in a clone of it, anywhere outside a project,
and `sync` there pushes to it;
no tool knows where the clone is,
and `sync` finds the repository from the clone's `origin`.

- `config`, besides Git's keys:
  - `ai-agents.repo-chat.version`: the version the chat follows,
    which the launcher runs for every command but `init`;
  - `ai-agents.repo-chat.project`: the project's absolute path,
    which must be the directory the launcher runs in;
  - `receive.denyNonFastForwards` and `receive.denyDeletes`, `true`,
    so that pushes only add to what is there;
    the user may change them after.
- `main`: one empty commit, the root that threads start from.
- `chat/<thread>`: a thread's branch,
  which `deliver` fast-forwards to the agent's messages
  and the user's pushes move on with replies.
- `refs/remotes/ai-agents/repo-chat/<thread>`:
  the agent's latest commit that `deliver` took in.
  The user's reply is what `chat/<thread>` holds after it.
- `repo-chat/incoming/`: where `deliver` moves each bundle
  out of the agent's reach, and its copy, which alone Git reads.
- `repo-chat/refused/`: the bundles `deliver` refused, kept for the user.

## The project

Under `.boni/repo-chat/`:

- `user`: a symbolic link to the user's repository,
  exactly `<data home>/boni/repo-chat/repositories/<name>.repo-chat.git`
  with the data home selected above.
  Agents can write it, so it is read, never followed,
  and used only in that form,
  the repository's `project` key confirming the pair.
- `agent/`: the agent's repository, bare,
  made by `repo-chat new` in the directory that `init` makes:
  - `chat/<thread>`: a thread's branch, with the agent's messages,
    moved on to the user's reply by `read`;
  - `refs/remotes/user/`: the user's branches, as last fetched,
    which bundles leave out.
- `bundles/<thread>.bundle`: one per thread,
  replaced on each `send`:
  the thread's branch, less what the user's branches hold.
  `deliver` and `sync` leave other entries there, reporting them.
- `drafts/<thread>/`: the message and documents an agent writes
  before `send`, which removes them once sent.

`.boni/dockered-claude/config` gets a line `mount = <repository>`
from `init`.
The launcher must read this path for new containers
to mount the repository read-only.
The launcher owner handles configuration migration.

## A thread

- Its name: a slug, a hyphen and the date it started in UTC,
  `<slug>-YYYY-MM-DD`, the slug in up to 63 lower-case letters,
  digits and hyphens, starting with a letter or digit.
- Its files, at the top of its branch:
  `chat.md`, and documents beside it,
  named as the slug is, then `.md`.
  Other files the user adds are shown by `read` but not written by agents.
- The agent's commits: by `Agent <agent@repo-chat.invalid>`,
  subject `agent: ` and the message's first line,
  up to 72 characters.
  Each appends the message to `chat.md` under `## Agent`,
  ending it with an empty `## User`,
  makes or appends to documents, the latter under `## Agent`,
  and removes the documents settled.
- Limits: a message or a document up to 1 MiB, a bundle up to 16 MiB.

## The round

1. `send`: a commit on the agent's `chat/<thread>`,
   and the thread's bundle replaced.
2. `deliver`, or `sync` in the project's root, on the host:
   each bundle moved into `incoming/`,
   refused across filesystems, checked to be a regular file
   with one link and within the size limit, copied,
   verified and indexed with Git's strict checks,
   then `chat/<thread>` and deliver's ref fast-forwarded to it.
   A bundle holding nothing new is removed.
   So is one not building on deliver's ref, or diverging from the branch,
   either having moved since the agent sent it:
   its messages are not delivered.
3. `sync`, in the user's clone, on the host:
   the clone's top found by its `.git`, which must be a directory,
   and refused within any project that a repository of the user's names,
   without running Git there;
   its `origin` read from `.git/config` alone,
   which must name the repository in the one form.
   Then, holding the lock:
   refused where the project's link names another repository,
   while a rebase, merge, cherry-pick or revert is half done,
   or where conflicts are left;
   the bundles delivered as in 2;
   the repository's branches fetched into `refs/remotes/origin/`;
   given PART, a switch to the thread named so,
   else the one alone whose name holds it;
   on `main` without, to the thread
   whose newest commit by the agent is the newest;
   refused with changes not committed, staged or not,
   and the branch made from `origin/chat/<thread>` where missing,
   not tracking it;
   without a switch, on `chat/<thread>`,
   what is staged committed as `user: reply`;
   where `origin/chat/<thread>` holds commits that HEAD lacks,
   `git rebase --autostash` onto it, pushing nothing;
   else HEAD pushed to `chat/<thread>` where ahead of it.
   A branch that the repository lacks is not pushed.
   Off `chat/`, only the delivery and the fetch.
   With `--wait`, where the fetch moved no `origin/chat/` branch
   and no rebase took anything in:
   every 5 seconds, without the lock,
   a look for a thread's bundle waiting in the project
   or a `chat/<thread>` in the repository
   other than the clone last fetched;
   then all of 3 again, with no PART,
   until a run takes something in.
4. `read`: deliver's ref (P) and `chat/<thread>` (U)
   read from the user's repository, then fetched into the agent's.
   The reply runs from P to U,
   or from R, the newest commit the agent's branch and U both hold,
   where R builds on P and U on R.
   The agent's branch moves to U;
   its commits that U lacks are printed as not delivered,
   and the thread's bundle deleted.
   Refused: U not building on P, and U or P missing without the other.
5. `copy`, at any time: the user's branches fetched into the agent's,
   then R, the newest commit that the agent's branch and U both hold,
   which must be in the user's repository: what the agent last read,
   or its own message where the user has not replied.
   The files are read from the user's repository at R,
   regular files only, and written under DIR
   through directory descriptors, as new files only,
   files private to the user, as are the directories made.
6. `wait`, after each `send`, in the background:
   the agent's branch read once, holding the agent's repository,
   then, without holding it, every 5 seconds:
   it ends where the agent's branch has moved,
   or where `chat/<thread>` (U) in the user's repository
   is a commit that the agent's repository lacks,
   or one that the agent's branch does not hold.
   It fetches nothing and moves nothing.
