# Converting a record to 8.1.0

Convert only at the user's request.
Until then, the record keeps working with the version it names.
A record older than 8.0 is first converted to 8.0.0,
with `versions/8.0.0/converting.md`.

## From version 8.0

The layout does not change.
The helper adds `record status DIR`,
which reports a record's open work to scripts outside the project
(`index.md`, "What `record status` reports");
it reads only records that name its version.

1. In `OBJECTIVES.md`, change the version line to
   `Follows the objectives-record skill, version 8.1.0.`
2. Run `record check` and fix what it reports:
   it now reports missing fixed lines,
   and a status that is not one of its entry type's.
3. Log the conversion,
   such as `record log "Converted to objectives-record 8.1.0."`,
   and commit, for example `Convert the record to objectives-record 8.1.0.`
