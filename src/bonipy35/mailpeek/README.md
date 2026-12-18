# mailpeek

List the messages of a maildir in the terminal,
and read them in your editor.
mailpeek never changes the maildir:
it marks nothing as read, and moves and deletes nothing.
Runs on Linux.

## List messages

```sh
python3 -m bonipy35.mailpeek ~/Mail/inbox
```

The directory must have `cur` and `new` subdirectories.
Messages show newest first, with their date, sender and subject.
New mail shows as it arrives.

The first column marks messages:
`N` for unread, `F` for flagged and `R` for replied.
Unread messages are bold.

| Key | Action |
| --- | --- |
| Up, Down, `k`, `j`, PgUp, PgDn | Move |
| Home, `g`, End, `G` | Go to the newest or oldest message |
| Enter | Open the message in the editor |
| `q` | Quit |

## Browse folders

Give the top of a Maildir++ maildir,
as Dovecot, Courier or mbsync with `SubFolders Maildir++` keep it:

```sh
python3 -m bonipy35.mailpeek ~/Mail
```

If it has folders, such as `.Sent` or `.Archive.2025`,
mailpeek lists them first,
starting with the top as `Inbox`,
and showing `.Archive.2025` as `Archive/2025`.
Each shows its unread and total messages,
and folders with unread messages are bold.
The counts are updated when you return to the list.

| Key | Action |
| --- | --- |
| Up, Down, `k`, `j`, PgUp, PgDn, Home, End | Move |
| Enter | Show the messages of the folder |
| Left, `h`, Backspace | From the messages, return to the folders |
| `q` | Quit |

## Read a message

Enter opens the message file itself in `$VISUAL`,
or `$EDITOR` if that is not set, or else `vi`.
Arguments in the variable are kept, such as `EDITOR='code --wait'`.
The list returns when the editor exits.

The file shows as it is stored,
so encoded bodies, such as base64, show encoded.

Saving in the editor changes the message in the maildir.
To be safe, use a read-only mode of your editor:

```sh
EDITOR='vim -R' python3 -m bonipy35.mailpeek ~/Mail/inbox
```

The status line tells you
if the message was modified while open,
if it was moved, such as by a mail sync,
or if the editor exited with an error.
