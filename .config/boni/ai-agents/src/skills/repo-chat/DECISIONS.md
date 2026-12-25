# Decisions: repo-chat

Why the repo-chat skill is as it is,
and what was rejected.
Read before proposing a change to it; not needed to use it.
Each entry is the design as it stands;
designs that no release had are among its rejected options.
Where each part lives is in each version's `layout.md`.

- **D-1** `[accepted]` Chat through Git repositories,
  with a skill and a tool of its own.
  - Reason: user, 2026-12-18:
    "A repository accessible by user and agent. [...]
    Diff shows content by which user."
    Then: "May be one directory per session, and a main chat document.
    [...] Visible merge conflict is probably a good thing.
    Separate steps, but steps developers are accustomed to,
    and hopefully have a smooth workflow for."
    On the setup: "A new skill can set this up.
    Requires `repo-chat init` similar to `mailroom` [...]
    If this goes well, `mailroom` may be dropped in favour of this."
  - Rejected, for now: building it on the planner's hub service,
    which stays for later.
  - Rejected: a branch of the project's own repository,
    checked out under `.meta/`,
    and threads on the objectives record's branch,
    which mixes durable records with disposable chats.
- **D-2** `[accepted]` The user's side is a bare repository
  outside the project, which agents only read:
  `~/.local/share/ai-agents/repo-chat/repositories/<name>.repo-chat.git`,
  linked from `.meta/repo-chat/user` and mounted read-only;
  the user replies in a clone of it, anywhere outside a project,
  and pushes with `sync` (D-19).
  - Reason: what agents read as the user's
    must be what agents cannot write.
    User, 2026-12-18: "Mount `~/.local/share/ai-agents/repo-chat/<project>`
    which `init` would create, add as `mount` and symlink
    from `.meta/repo-chat/user`."
    Then, 2026-12-19, on a bare repository in place of a mounted clone:
    "Switch."; and "Use `NAME.git`."
    A mounted clone holds the user's unsent drafts in its working tree,
    and, once pulled, the agent's commits beside the user's.
    Then, 2026-12-20, asking for the pros and cons of nesting it
    "so that other `repo-chat` data has a place in the future"
    and of a name "so that a normal clone inside `~/base/src/`
    in the same directory as the project would work by default":
    "As recommended. Your form."
    A plain clone of `ai-agents.git` beside the project `ai-agents`
    clashes with it; `<name>.repo-chat` sorts beside it,
    and a dot cannot be in a name, so the name is read back unambiguously.
  - Rejected: `~/.local/share/ai-agents/repo-chat/<name>.git`,
    leaving other data of repo-chat's no place apart from the repositories,
    and a plain clone beside the project clashing with it.
  - Rejected: `repositories/repo-chat_<name>.git`,
    the user's form, which groups the chats' clones together
    rather than each beside its project.
  - Rejected: `<name>.git`, with `init` printing a clone command
    that names the clone's directory: a plain clone still clashes.
  - Rejected: the user's clone inside the project,
    at `.meta/repo-chat/user`, as first proposed;
    the user moved it out, the hazard that led there not kept.
  - Rejected: `init` making the clone:
    it prints the `git clone` command, and no tool knows where the clone is.
  - Rejected: a repository both sides write:
    the user's commits could be forged,
    and a hook or configuration there is code that agents control
    running on the host.
  - Not caught: a second, writable path to the same directory,
    which only the user's container settings could add.
- **D-3** `[accepted]` Agent to user by bundle:
  the user never fetches from a repository that agents write.
  - Reason: the planner's design (`design/design.md`, "Hub")
    found that an `objects/info/alternates` written by an agent
    leaks other repositories' objects into a fetch.
  - Rejected, for now: SSH or GPG signing of commits,
    needed only where both sides write one place.
- **D-4** `[accepted]` Versioned as objectives-record is:
  each release in `versions/<version>/`,
  the chat's version in its user's repository,
  under Git configuration keys in `ai-agents.repo-chat.`;
  a launcher runs the chat's version,
  and `repo-chat --version` prints it for agents.
  - Reason: user, 2026-12-18:
    "Please version the skill similar to `objectives-record`.
    There is a good chance we will change layout or convention
    as the skill is tested."
    And: "Name space the Git config under `ai-agents.`"
    The version lives where agents cannot write it.
  - Rejected: agents reading the version key themselves,
    which would repeat the launcher's checks of the link.
- **D-5** `[accepted]` The link to the user's repository is read,
  never followed, and used only in its one form,
  `<home>/.local/share/ai-agents/repo-chat/repositories/<name>.repo-chat.git`,
  whose `project` key must name the project.
  - Reason: agents can write the link.
    User, 2026-12-18: "Resolve `.meta/repo-chat/user` without opening
    and make sure it is of the correct form."
  - Rejected: scanning the user's repositories for the project's.
- **D-6** `[accepted]` `init`, on the host only, sets up a chat
  or repairs it:
  the user's repository with an empty root commit on `main`,
  its keys, and `receive.denyNonFastForwards` and `receive.denyDeletes`;
  the mount line, making a missing `.meta/dockered-claude/config`;
  the link and the directories under `.meta/repo-chat/`.
  Run again, it changes nothing where all is right,
  replaces a link of the wrong form,
  reports what it leaves, and refuses a repository
  without its keys, of another project or of another version.
  It runs only at the top of a git worktree,
  found by its `.git` without running git there,
  naming the top where run below one;
  its first line names the project and its directory.
  - Reason: agents cannot write the container's config,
    and must not write the user's repository,
    so the user runs `init` on the host.
    On repairs, user, 2026-12-18: "1. No renaming. Tell me the problem.
    2. No `--moved`."
    So something other than a link at `user` is reported and left,
    and a moved project is set up again under a new name.
  - The `receive.deny*` settings make pushes only add to what is there,
    so that replies build on what `deliver` took in;
    the user may change them after.
  - The guard and the first line: user, 2026-12-20,
    "Agreed with recommended.", after a first `init` ran in `~`,
    setting up a chat for the home directory.
    The guard misses a home directory that is itself a checkout;
    the first line shows it at once.
    Git is not run in the project:
    on the host it would obey configuration that agents can write.
- **D-7** `[accepted]` A branch per thread in both repositories,
  `chat/<slug>-<UTC date>`, starting from the root on `main`,
  with `chat.md` at its top and documents beside it.
  In `chat.md`, the agent's messages start with `## Agent`
  and end with an empty `## User`, under which the user writes;
  nothing parses them.
  The agent commits as `Agent <agent@repo-chat.invalid>`,
  subject `agent: ` and the message's first line.
  - Reason: user, 2026-12-19: "Yes." to a branch per thread;
    "Agreed to `pull` ref and all four." to the name and headings.
    The user's commits are their message,
    and `git blame` shows who wrote each line.
  - The empty `## User`: user, 2026-12-20, "Agreed with recommended.",
    after finding the heading easy to forget in the first round trip.
    Where the user replies only in documents,
    it stays empty above the next `## Agent`.
  - The slug first: user, 2026-12-20, agreeing to `sync PART` (D-20):
    "Start the branch name with the slug instead of the datetime.
    Git autocomplete would then work as well."
    Names of the earlier form, the date first, are refused;
    their one thread, a test, ended with the change (D-16).
  - Rejected: one branch with a directory per thread.
  - Rejected: the user writing the `## User` heading.
- **D-8** `[accepted]` Moving the thread's branch sends:
  the user may commit drafts on another branch first.
  The agent sends with `send`, one commit per send,
  and one bundle per thread, replaced on each send,
  holding the branch less what the user's branches hold.
  - Reason: user, 2026-12-18: "Commit means send is fine."
    Sending by the branch, not each commit, was agreed after,
    so that drafts can be committed.
- **D-9** `[accepted]` `deliver` moves a bundle out of the agent's reach,
  into the user's repository's `repo-chat/incoming/`,
  checks it, then copies it, Git reading only the copy;
  it only fast-forwards the thread's branch and its own ref.
  It deletes a stale bundle, keeps a broken one in `repo-chat/refused/`,
  and reports other entries in `bundles/`, at most 10 lines,
  leaving dot-names, which `send` writes while it works, without a word.
  - Reason: user, 2026-12-18: "Can the script move the bundle first
    and then ensure it is a regular file?"
    Then, 2026-12-19: "Agreed with recommended,
    and with copying bundle instead of moving."
    An agent holding the bundle open cannot change the copy.
    The move is refused across filesystems:
    `bundles/` and the user's repository share one.
  - Named `deliver`, at first `pull`:
    in the first round trip, 2026-12-20, the user found `pull` misleading,
    since from the project's side it pushes;
    agreed with the plan for a `sync` command; 0.1.0 changed in place.
- **D-10** `[accepted]` The user's reply is what their thread branch holds
  after deliver's ref, `refs/remotes/ai-agents/repo-chat/<thread>`,
  or after what the agent last read, where that builds on the ref.
  Where the agent's undelivered messages do not build on the reply,
  `read` drops them and their bundle, printing their text once.
  - Reason: user, 2026-12-19: "Yes." to the protocol,
    with undelivered messages dropped and shown.
    On the ref: "Can we have `refs/remotes/ai-agents/repo-chat/<session>`
    istead of `chat` in the middle?"
    The user's commit messages do not reach the agent.
  - Possible future: user, 2026-12-19:
    "We may consider moving `meta` in other places to `ai-agents`
    in the future, such as in the branch name and in `.meta` directory,
    if this skill works out okay."
- **D-11** `[accepted]` The agent learns of a reply
  through `repo-chat wait THREAD`, run in the background after each send,
  which polls the user's repository every 5 seconds, with no time limit,
  and ends once the user has pushed what the agent has not read;
  then the agent runs `read`, which never waits.
  The user asking the agent to read the chat stays the fallback.
  - Reason: user, 2026-12-20, "Agreed with recommended.",
    asked once `sync` (D-19) made the user's round one command:
    "That workflow also needs some automation host side
    in that I also need a way to monitor for changes from you."
    First, 2026-12-19, "Agreed." to the user starting each reading,
    which works with any agent harness, and stays as the fallback.
  - A wait also ends once the agent's branch moves,
    by a later `send` or a `read`,
    so that one wait at most runs per thread,
    and none reports a reply already read.
    It polls without the agent's lock, so `send` and `read` go on.
  - Rejected: the host's `sync` starting `claude -p` through `docker exec`,
    a new conversation each round, outside the one open.
  - Rejected: `send --wait`, sending then waiting:
    the agent would end its turn before knowing that the send worked.
  - Rejected: a host-side hook signalling the agent.
  - To decide after the first round trip:
    a slash command running `read`, as a skill invoked by the user only.
    User, 2026-12-20: "Okay for 5, as long as there is a fallback
    that is not specific to Claude."
    It may only be a shortcut beside asking the agent.
- **D-12** `[accepted]` A document per question beside `chat.md`,
  answered inline; the agent only appends, never editing text,
  and removes a settled document, saying where it went.
  Several questions may be asked at once.
  - Reason: user, 2026-12-19: "Agreed."
    The documents present are the open questions.
- **D-13** `[accepted]` `read` prints a marked diff per file:
  under `=== <name>`, each change after `@@`,
  the nearest non-blank line above it indented,
  lines removed marked `- ` and lines added `+ `.
  - Reason: user, 2026-12-20: "Agreed with recommended for 1 to 4."
    The user's Markdown can hold any line,
    such as a list item, a quote or `@@`:
    only a marker on every line keeps it from reading as the tool's.
  - Rejected: the user's text unmarked,
    which reads more naturally where the user only appended,
    but leaves where their text ends, and any change, to guesswork.
- **D-14** `[accepted]` In a container, agent commands refuse
  a user's repository that is missing or not on a read-only mount.
  - Reason: user, 2026-12-20, in the answer quoted in D-13.
    A wrong mount shows at `new`, before any message is sent.
  - Rejected: the check in `read` alone.
- **D-15** `[accepted]` The skill's text:
  `SKILL.md` finds the version, which holds the instructions;
  agents write messages and documents in
  `.meta/repo-chat/drafts/<thread>/` before `send`.
  - Reason: user, 2026-12-20: "Agreed." to the outline.
- **D-16** `[accepted]` 0.1.0 stays editable in place
  until the first chat meant to last;
  from then on, changes go in releases.
  - Reason: user, 2026-12-18, agreed that throwaway conversions
    are allowed while the skill is tried;
    agreed again with the outline, 2026-12-20.
    Extended the same day, after the first round trip,
    whose thread was a test:
    "Agreed with recommended." to changing 0.1.0 in place
    for what that round trip found.
  - Rejected: a release for each of those changes,
    converting a chat that nothing needs to keep.
- **D-17** `[accepted]` After `send`, the agent says in the terminal
  only that a message waits,
  naming the thread and the documents that ask something.
  - Reason: user, 2026-12-20, in the first round trip:
    "You repeat a lot of information between `chat.md` here
    and the terminal. Can this cause a problem?"
    Then "Agreed with recommended." to limiting the line:
    a second version costs a second reading, can differ from the chat,
    and is gone with the conversation.
  - Rejected: "in a line" alone, which agents read as a minimum.
- **D-18** `[accepted]` `repo-chat copy THREAD PATH... DIR`
  writes files and whole directories of the thread
  as the agent last read them, from the user's repository,
  under DIR with their paths kept, overwriting nothing.
  The agent's repository stays bare.
  - Reason: user, 2026-12-20, in the first round trip,
    asked how files other than text reach the agent:
    "It does not have to be an image. Extra documents to be read
    copied from somewhere else may be needed.
    Can `.meta/repo-chat/agent` be a non-bare checkout?"
    Then "Agreed with recommended." to `copy`.
    It also served at first to keep answered documents
    in an objectives record, which D-23 ended.
  - Rejected: the agent's repository as a checkout:
    one branch at a time across conversations,
    files the agent could edit outside `send`,
    and files no longer surely what the user pushed.
  - Overwriting nothing stays, as every copy goes into a new directory,
    so nothing is in its way, and a wrong directory keeps its files.
    User, 2026-12-20: "Current behaviour is fine then.
    Makes sense if every `copy` uses a new temporary directory."
    Rejected: `copy` overwriting regular files;
    `send --move DOC DIR`, copying a settled document
    in the send that removes it, which D-23 left nothing to do;
    and a copy per commit.
  - Left until it proves too much:
    `read` prints a large directory of text in full;
    it could list big files by path only, for `copy`.
- **D-19** `[accepted]` `repo-chat sync` is the user's one command.
  In a clone of the user's repository, on a thread's branch,
  it commits what is staged as `user: reply`,
  takes in the agent's bundles and fetches;
  then, where the branch has anything new,
  it rebases on it with `--autostash`, leaving conflicts to resolve,
  and pushes nothing that run;
  else it pushes, commits made by hand included.
  Off `chat/`, it only takes in.
  In the project's root, on the host, it does what `deliver` does.
  - Reason: user, 2026-12-20, after the first round trip,
    whose round took a shell in the project for `pull`
    and another in the clone:
    "Do only one direction at a time.
    If remote has changes, pull and rebase if necessary.
    If remote has no changes, check for staged changes,
    and then commit and push.
    The idea is to mimic pull, edit, push."
    Then "Agreed with 1.1, 2.1 and 3.":
    what is staged is committed first, always,
    and edits not staged are set aside and put back,
    conflicts left visible.
    Only what is staged is committed, so stray files stay out.
    Delivering before pushing keeps a reply
    from dropping an agent's message already waiting.
  - In the project: user, 2026-12-20, "Agreed with recommended.",
    for one command name wherever the user is.
  - The clone is found by its `.git` and its `origin`,
    which must name the repository in the one form, as the link must (D-5),
    and is refused within any project that a user's repository names:
    otherwise an agent could remove `.meta/repo-chat/`
    and point the project's `origin` at the user's repository,
    so that `sync` there ran Git on the host with hooks agents wrote.
  - Rejected: committing only where nothing is new, as first agreed:
    autostash would put staged changes back unstaged,
    and the next `sync` would send nothing.
  - Rejected: refusing to take in over edits not staged.
  - Rejected: `sync` in the project making a missing bundle:
    Git run on the agent's repository on the host
    would obey its configuration, such as `core.fsmonitor`.
  - Rejected: `sync --no-push`, and `sync` committing for the user to push.
  - What is staged is committed after the delivery and the fetch,
    which leave the clone's files alone,
    so that a switch (D-20) can refuse first.
- **D-20** `[accepted]` `repo-chat sync PART` switches threads in the clone:
  to the thread named PART, else the one alone whose name holds it;
  on `main` with no PART, to the thread with the agent's newest message;
  on a thread's branch with no PART, it stays.
  It refuses to switch with changes not committed, staged or not;
  untracked files go with it, unless Git refuses.
  It then syncs the thread it switched to,
  and says where the thread left has commits not sent.
  - Reason: user, 2026-12-20, on switching in the clone:
    "switching to the session in the chat clone
    needed autocompleting for a long name."
    Then "Agreed with recommendation.",
    switching being part of the one command the user runs (D-19).
  - The agent's newest message, by the dates of its commits,
    not the branch's newest commit, which may be the user's own reply.
  - The branch made is not set to track its remote branch:
    Git refuses that where the clone fetches only some branches,
    and `sync` pushes by name.
  - Rejected: shorter branch names without the date,
    and leaving it to Git's completion.
- **D-21** `[accepted]` `repo-chat sync --wait` tells the user
  of the agent's messages:
  where the sync took in nothing new,
  it waits, with no time limit and locking nothing,
  for the agent's next message in any thread,
  and takes it in as another `sync` would; Ctrl-C stops it.
  So after staging a reply, `sync --wait` sends it,
  then returns with the answer.
  - Reason: user, 2026-12-20, "Agreed with recommended.",
    after asking for "a way to monitor for changes from you".
  - It looks every 5 seconds for a thread's bundle waiting in the project,
    or a thread's branch in the repository
    other than the clone last fetched,
    as where the user delivered in the project's root meanwhile.
  - Each run still goes one way:
    the sync that sends takes nothing in, and the next one does.
  - Rejected: `repo-chat watch` in the project's root,
    delivering until stopped,
    which tells the user nothing in the clone they reply in.
  - Rejected: the agent's line in the terminal alone, as before.
- **D-22** `[accepted]` A thread is carried on by conversations,
  not tied to one:
  a new conversation continues the thread the user names,
  else the one named in the project's notes for the next conversation,
  such as an objectives record's handoff, else asks;
  a new thread starts only when the user asks for one,
  carrying nothing over.
  - Reason: user, 2026-12-20, after a thread started
    by summing up the one before:
    "There seems to be persistent need for a new session
    to read the last reply of the previous session.
    [...] Agents seems to be able to continue the conversations okay,
    from the repo-chat log,
    but this contradicts the initial expectation
    of one branch per session."
    Then "Agreed with recommended."
    `read` gives a new conversation the reply it has not read,
    and the project's notes say where work stands,
    so nothing needs carrying over, even into a new thread.
  - Rejected: one thread per conversation, as first written,
    which broke the chat at each new conversation.
  - Rejected: a new thread quoting the last exchange of another,
    as `new SLUG --from THREAD`: the text in two places.
  - Rejected: a single thread per project,
    toward which the user leaned first:
    two conversations at once could not share it,
    as one's `read` would mark a reply read for the other,
    and each one's `send` would end the other's wait.
- **D-23** `[accepted]` The chat is a way to talk, not a store:
  an answer read in it is recorded where the project keeps such things,
  such as an objectives record, as one given in the terminal,
  in brief, quoting the user's own words where they matter,
  but naming nothing in the chat and keeping no copy of its files.
  A document per question holds
  even where other instructions ask one question at a time.
  - Reason: user, 2026-12-20, after answered documents
    had been copied into an objectives record:
    "Project code is standalone by itself.
    Objectives record is a place to store decisions and plans
    of the project with a one way dependence on the project code.
    The repo chat is another layer on top
    to discuss the decisions and plans.
    That is, the objectives records should themselves be independent
    from repo chat.
    Without repo chat and previously only working with terminal prompts,
    agents summarise my answers with no direct pointer to the prompts.
    Can be good to keep doing the same,
    and repo chat focus on providing an alternative communication method."
    Before that, on the copies: "the extra step in archiving
    repo-chat information into objectives-record
    creating a large corpus of chat log,
    alongside its own log history", and
    "This is similar to documentation, issue tracker and code
    potentially desyncing from each other."
  - Quoting stays: user, 2026-12-20, on a first wording,
    "copying nothing from it":
    "The "copying nothing" wording may be too strong.
    I remember objectives-record previous saying something similar
    on recording my decisions.
    In an attempt to not instruct agetns to copy my whole prompt
    as evidence, agents were instructed to not copy.
    This was then interpreted as banning quoting relevant parts as well,
    and agents end up paraphrasing just to get around the instruction."
  - Rejected: a copy of each answered document in the record,
    made with `copy`, as at first.
  - Rejected: the record naming the thread, document and commit
    in place of a copy.
  - Rejected: the user answering in the record itself, without committing,
    inline in its entries or in a file per question:
    the record's files are the user's there by convention only,
    and with no send, the agent needs the user's word to read an answer,
    a second place when chatting.
- **D-24** `[accepted]` A chat's branch is a thread, not a session:
  "session" also meant the agent's own session,
  now a conversation, which a thread outlasts.
  The word changed throughout 0.1.0, in place (D-16):
  commands, messages, code and docs, each use judged;
  where it meant the agent's session,
  it became "conversation", or "the agent" where that reads better.
  Quotes of the user keep the word, and no name on disk held it.
  - Reason: user, 2026-12-20:
    "Consider dropping the "session" terminology
    for describing what may now be the repo-chat thread.
    Originially, one thread per agent session coincide.
    But this no longer makes sense to keep."
    Then, on the rename to "thread":
    "since session means two different things,
    I am not sure the replacement can be entirely mechanical."
- **D-25** `[accepted]` Use the boni namespace in 0.1.0.
  - User, 2026-12-25: "Reference dockered-claude config in the new location
    if needed. The actual implementation migration for that config
    will be done elsewhere."
    The user approved changing the project and repository paths together.
  - Start fresh under `.boni/repo-chat/` and the XDG data home.
    The host, clone and agent need the same absolute repository path.
    Keep Git configuration keys and refs unchanged.
