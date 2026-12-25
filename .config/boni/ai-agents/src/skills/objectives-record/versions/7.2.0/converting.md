# Converting a record to 7.2.0

Convert only at the user's request.
Until then, the record keeps working with the version it names.
A record older than 7.0 is first converted to 7.0.0,
with `versions/7.0.0/converting.md`.

## From version 7.0 or 7.1

The layout does not change:
new objectives branches start as orphans,
and an existing branch keeps its history and its sparse checkout.

1. In `OBJECTIVES.md`, change the version line to
   `Follows the objectives-record skill, version 7.2.0.`
2. Run `record.sh check` and fix what it reports.
3. Commit, for example `Convert the record to objectives-record 7.2.0.`,
   and log the conversion.

Recreating an existing branch as an orphan rewrites it:
do it only at the user's request,
and only while the branch is unpublished.
