# Versions of repo-chat

Each project's chat follows the release of this skill
that its user's repository names in `ai-agents.repo-chat.version`,
which `repo-chat --version` prints.
Every release is kept in full in `versions/<version>/`,
so that installing a newer release changes no chat.
Each release's skill text is kept as `description.md`,
its frontmatter's description,
and `instructions.md`, the rest,
so that no copy is taken for an installed skill.

`bin/repo-chat`, the launcher, runs the chat's version for each command,
and the latest installed for `init`,
which writes that version into a repository it makes,
and refuses a repository of another version.

## Upgrade a chat

Only when the user asks:
follow the `converting.md` of the version to upgrade to,
which says what to change in the user's repository,
the project's `.meta/repo-chat/` and its sessions,
and which steps the user runs on the host,
as agents cannot write the user's repository.
Its last step sets the repository's version.
Ask the user where a step cannot decide.

## Release a new version

A new release is a new `versions/<version>/` directory,
with its instructions in `instructions.md`,
its description in `description.md`,
its layout in `layout.md`,
the files they link to,
its tool, `bin/repo-chat`,
running the Python package in `src/`,
with its tests in `tests/`,
and a `converting.md` from earlier versions,
which may say that nothing changes;
0.1.0, the first, has none.
The package is Python 3.5 with its standard library only.
Run its tests from the version's directory with
`python3 -B -m unittest discover -s tests`,
and the launcher's from the skill's directory the same way:
`-B` leaves no `__pycache__` for an install to copy.
Update `SKILL.md`'s description and version to the new release's.

Never edit an existing version's directory, except at the user's request,
and remove one only at the user's request:
chats on other machines may still follow it.
0.1.0 is the exception until the first round trip with the user is done:
the user agreed it stays editable in place until then.
Keep `ai-agents.repo-chat.version`
and the launcher's rule for finding it as they are,
so that every release's chat runs through the same launcher.
