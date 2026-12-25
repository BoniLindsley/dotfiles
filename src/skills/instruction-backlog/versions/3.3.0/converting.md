# Converting to instruction-backlog 3.3.0

On first load the skill runs `version.sh --migrate <project root>`
with an absolute root.
It accepts 3.0.0, 3.1.0 and 3.2.0 automatically.
The entries keep their format.
This also adopts the current offer to send integration reminders
through `.boni/mailroom/maildir/`.
No mail or shared draft moves with the backlog.

Stop older sessions before first use.
Back up the marker and entries together outside the checkout.
The command checks the entries, protects both paths in Git,
moves the directory first and the empty marker second,
checks the loader and replaces the version file last.
Read the entries with this release's `load.sh`.
Check active draft references as described under
[Resolve](instructions.md#resolve).

## Recovery

On an error stop before recording or resolving anything.
Inspect `instruction-backlog.md` and `instruction-backlog/`
under both `.meta/` and `.boni/`.
Never overwrite or silently combine copies.
If interrupted after just the directory moved,
verify the entries against the backup and move the old empty marker
beside the new directory if its destination is free.
Then rerun the command.
With both parts moved it can finish updating the version.
An empty marker alone can mean lost entries.

For 2.1.0 the marker itself holds corrections.
Load it in place until the user requests
[conversion to 3.0.0](../3.0.0/converting.md),
then run the first-use command.

To reverse, stop writers and preserve current entries and references.
Check that the old paths are free and excluded.
Move both parts back, restore the previous version file
and run that version's loader.
Check current draft and mailbox paths before resuming older writers.
