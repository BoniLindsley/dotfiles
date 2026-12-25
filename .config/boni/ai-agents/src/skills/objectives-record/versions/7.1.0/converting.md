# Converting a record to 7.1.0

Convert only at the user's request.
Until then, the record keeps working with the version it names.
A record older than 7.0 is first converted to 7.0.0,
with `versions/7.0.0/converting.md`.

## From version 7.0

The layout does not change:
the index's template and field rules moved
from `instructions.md` to `index.md`.

1. In `OBJECTIVES.md`, change the version line to
   `Follows the objectives-record skill, version 7.1.0.`
2. Run `record.sh check` and fix what it reports.
3. Commit, for example `Convert the record to objectives-record 7.1.0.`,
   and log the conversion.
