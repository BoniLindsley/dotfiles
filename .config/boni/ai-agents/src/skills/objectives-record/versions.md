# Versions of the objectives record

Each record follows the release of this skill its index names,
which `version.sh` prints.
Every release is kept in full in `versions/<version>/`.
Each release's `SKILL.md` is kept as `description.md`,
its frontmatter's description,
and `instructions.md`, the rest,
so that no copy is taken for an installed skill.
Before 6.5, the index names the version of its rules block,
which is the last release that changed the block,
and can be older than the release that wrote the record;
the layout is that version's.
Releases not kept, such as 6.4.1,
changed only explanations, not the layout.

## Upgrade a record

The [first-use migration to 8.2.0](versions/8.2.0/converting.md)
runs automatically for the compatible versions listed there.
For other upgrades wait for the user's request,
then follow the `converting.md` of the version to upgrade to.
Each covers a range of earlier versions;
a record older than the range is first upgraded
with the `converting.md` of the newest version that covers it,
such as `versions/6.5.0/converting.md`
for any record from version 3 to 6.4.
Judgment is allowed; ask the user where a step cannot decide.
Each conversion changes the index's version line
at the point after which the record works with the new version,
so that an interrupted upgrade leaves a record that still works.

## Release a new version

A new release of this skill is a new `versions/<version>/` directory,
with its full instructions in `instructions.md`,
its description in `description.md`,
the files they link to, its helper,
and a `converting.md` from earlier versions,
which may say that nothing changes.
From 7.3.0, the helper is `bin/record`,
running the Python package in `src/`,
with its tests in `tests/`,
run from the version's directory with
`python3 -B -m unittest discover -s tests`,
which leaves no `__pycache__` for an install to copy.
Before 7.3.0, it is `record.sh`.
Never edit an existing version's directory, except at the user's request,
and remove one only at the user's request:
records on other machines and branches may still follow it.
`version.sh` finds a record's version from the index's sentence
"Follows the objectives-record skill, version X.Y.Z.":
keep that sentence in every version's index, and the script's rule as it is.
