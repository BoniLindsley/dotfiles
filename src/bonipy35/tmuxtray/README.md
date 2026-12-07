# tmuxtray

Show icons in tmux's status line
from the names of files in a tray directory.

## Start the tray

Inside tmux, run:

```sh
python3 -m bonipy35.tmuxtray run &
```

To start it with tmux, add to `tmux.conf`:

```tmux
run-shell -b 'python3 -m bonipy35.tmuxtray run'
```

The tray shows at the start of `status-right`.
With no icons, the status line looks as before.
Starting it again for the same server does nothing.
It adds a session named `_tray`; leave it running.
The tray stops by itself when the last other session closes.

## Add an icon

Create a file, directory or symlink in `~/.local/state/tmuxtray/icons`
(`$XDG_STATE_HOME/tmuxtray/icons`)
named `<order>_<icon>.bonipy.tray`.
The tray shows `<icon>`:

```sh
cd ~/.local/state/tmuxtray/icons
touch 50-mail_M.bonipy.tray
```

Icons are sorted by their full names,
so the order part places them:
with `10-backup_B.bonipy.tray` added, the tray shows `B M`.

To change an icon, rename it.
To remove it, delete it.
To write a file before it shows, give it another name,
then rename it into place.

An icon's name cannot contain `;`, `"`, `\` or `$`,
or start with `.`.
Such files do not show.

## Show notifications

Put notifications as files in
`~/.local/state/tmuxtray/notifications`
(`$XDG_STATE_HOME/tmuxtray/notifications`).
While it has any entries, the tray shows `N`:

```sh
echo 'Backup done.' > ~/.local/state/tmuxtray/notifications/backup
```

`N` is a symlink named `200-notifications_N.bonipy.tray`
in the tray directory,
so opening the tray lets you enter it to read them.
Delete them to remove `N`.
When the tray stops, `N` goes,
but the notifications stay.

### Add notifications with a command

To add a notification
the way `notify-send` would show one, run:

```sh
python3 -m bonipy35.tmuxtray notify 'Backup done.' 'Copied 3 files.'
```

The file holds the summary,
then a blank line and the body if given.
It is named `YYYYmmddTHHMMSS_APP_ID`,
such as `20261207T004512_notify-send_1`,
so notifications sort oldest first.
It shows only once complete.

Options shared with `notify-send`:

- `-a APP`, `--app-name APP`: put `APP` in the name
  instead of `notify-send`.
- `-p`, `--print-id`: print the notification's ID.
- `-r ID`, `--replace-id ID`: replace the notification with that ID,
  keeping its name.
  Without one, a new notification is added with a new ID.

To show progress in one notification:

```sh
id=$(python3 -m bonipy35.tmuxtray notify -p 'Backup at 0%')
python3 -m bonipy35.tmuxtray notify -r "$id" 'Backup at 50%'
```

Other `notify-send` options, such as `-u` and `-t`, are refused,
and so is `-h`: use `--help` for help.
Notifications stay until deleted.
Give `--notifications PATH` as given to `run`.

IDs are counted in `~/.local/state/tmuxtray/notification-id`.
Files are written in `~/.local/state/tmuxtray/tmp` first,
then moved into the notifications directory,
which must be on the same filesystem.

## Open the tray

To print the tray directory, run:

```sh
python3 -m bonipy35.tmuxtray directory
```

To open it in nvim in a new window with `prefix T`,
add to `tmux.conf`:

```tmux
bind-key T new-window -n tray 'cd "$(python3 -m bonipy35.tmuxtray directory)" && exec nvim .'
```

In netrw, `D` deletes an icon, `R` renames it,
and `%` or `d` adds a file or directory.
Any other program can take its place, such as `lf`.

If the tray runs with `--directory PATH`,
give `directory` the same option.

## Colour an icon

Put tmux styles in the name,
and end with `#[default]`
so that the colour does not carry on to what follows:

```sh
touch '10-alert_#[fg=red,bold]!#[default].bonipy.tray'
```

For tmux 2.3, use colour names such as `red`,
or numbers such as `colour208`.

## Place the tray elsewhere

The tray stays where `tmux.conf` puts `@tray` in `status-right`,
such as at the end:

```tmux
set-option -g status-right '"#{=21:pane_title}" %H:%M %d-%b-%y#{?@tray, #{@tray},}'
```

Do the same if the tray does not show
because `status-right` contains `;`.
After reloading a `tmux.conf` that sets `status-right` without `@tray`,
restart the tray to show it again.
If icons are cut off, raise `status-right-length`.

## Other options

- `--directory PATH`: use another tray directory.
- `--notifications PATH`: use another notifications directory.
- `--notification-icon NAME`: name the notifications icon `NAME`,
  such as `90-notes_#[fg=yellow]N#[default].bonipy.tray`.
- `--socket PATH`: show the tray on another tmux server.
- `-v`: log more.

To stop the tray, interrupt it with Ctrl+C, or `kill` it;
it clears the tray from the status line as it exits.
