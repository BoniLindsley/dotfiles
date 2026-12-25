# Converting a record to 7.0.0

Convert only at the user's request.
Until then, the record keeps working with the version it names.
A record older than 6.5 is first converted to 6.5.0,
with `versions/6.5.0/converting.md`,
skipping its copy of the skill into `skill/`,
which this conversion would delete.
Where it runs `sh skill/record.sh`, run this version's `record.sh` instead,
which has the same commands,
and ignore its report that the versions differ until step 1 below.

## From version 6.5

The record no longer carries the skill:
the skill keeps every version, and `record.sh` runs from it.

1. In `OBJECTIVES.md`, change the version line to
   `Follows the objectives-record skill, version 7.0.0.`
2. In `objectives/`, delete `skill/`.
3. Run `record.sh check` and fix what it reports.
4. Commit, for example `Convert the record to objectives-record 7.0.0.`,
   and log the conversion.

Changing the version line first leaves a record that works
if the conversion stops: before it, a 6.5.0 record with its `skill/`;
after it, a 7.0.0 record, which ignores a `skill/` left behind.
