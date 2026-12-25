# Converting a backlog to 3.2.0

From 3.1.0, only at the user's request.
Entries and drafts stay in place.
Resolve step 5 now looks for `.boni/mailroom/maildir/`.
If the project uses reminders, coordinate the upgrade with the planner
and the host courier so they use that mailbox too.
Converting the backlog moves no mail.

From the project root run
`bash <this skill's directory>/versions/3.2.0/load.sh`.
If it succeeds, write `3.2.0` as the only line
of `.meta/instruction-backlog/version`.
