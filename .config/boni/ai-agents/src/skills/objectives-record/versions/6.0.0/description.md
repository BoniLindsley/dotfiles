Keep long-running work resumable across infrequent or interrupted sessions
by tracking objectives, tasks and decisions in an objectives directory:
a short OBJECTIVES.md index read every session,
and one file per objective, task, decision, constraint and assumption,
read when the work needs it.
In git it lives on a meta/BRANCH/objectives branch
that runs parallel to a code branch and merges it in as work completes,
checked out at .meta/objectives/BRANCH inside the code checkout.
Use when an objective is unlikely to finish in one session,
when sessions may be separated by long gaps,
or whenever OBJECTIVES.md, a .meta/objectives or .objectives directory
or a meta/BRANCH/objectives branch
is in the project or mentioned in the conversation.
Formerly named resumable-objective.
