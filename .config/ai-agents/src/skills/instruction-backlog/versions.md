# Versions of the instruction backlog

Each backlog follows the release of this skill
it was started or last upgraded with, named in its version,
which `version.sh` prints.
Every release is kept in full in `versions/<version>/`,
so that installing a newer release changes no backlog.

## Upgrade a backlog

Only when the user asks:
follow, in order, the `converting.md` of each version
after the backlog's, up to the one the user names, or the latest.
Judgment is allowed; ask the user where a step cannot decide.
Each step writes the backlog's version last,
so that an interrupted upgrade leaves a backlog that still loads.

## Release a new version

A new release of this skill is a new `versions/<version>/` directory,
with `instructions.md`, any scripts it uses,
and `converting.md` from the previous release,
which may say that nothing changes.
Never edit an existing version's directory, except at the user's request,
and remove one only at the user's request:
backlogs on other machines may still follow it.
`version.sh` finds a backlog's version:
keep its rule as it is, since every version relies on it.
