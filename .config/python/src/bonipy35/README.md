# bonipy35

## Installation

Using pipenv

```sh
# Install into insolated environment.
pipenv install .

# Test installation.
pipenv run python3 -m bonipy35 logging_ext 'Hello, World!'
```

Using uv

```bash
# Creates .venv and install into it.
uv venv
uv pip install --editable '.[dev]'

uv run -m bonipy35 logging_ext 'Hello, World!'
```

Using winget and uv on Windows

```powershell
# Install uv and rclone if they are missing.
winget install --exact --id astral-sh.uv
winget install --exact --id Rclone.Rclone  # For syncpick
```

Open a new terminal so that `%PATH%` includes them.
Install a virtual environment into `.venv`.

```powershell
uv venv --python 3.14
uv pip install --editable ".[curses]"  # For terminal interfaces.
uv pip install --editable ".[curses,dev]"  # For development tools.

uv run -m bonipy35 logging_ext "Hello, World!"
```

## Asyncio and ncurses

See the [curses_ext documentation](src/bonipy35/curses_ext/README.md)
for event-loop usage, examples, and the mini-editor demonstration.

## File system monitoring

`bonipy35.fsmonitor` yields file system events into asyncio
from Linux inotify, with an API following watchdog.
Log events of directories and their subdirectories:

```sh
python3 -m bonipy35 fsmonitor --recursive PATH...
```

## Maildir reader

See the [mailpeek documentation](src/bonipy35/mailpeek/README.md)
for listing the messages of a maildir and reading them in an editor.

## tmux tray

See the [tmuxtray documentation](src/bonipy35/tmuxtray/README.md)
for showing icons from a directory in tmux's status line.

## Interactive Python helpers

Start Python and import the REPL helpers:

```python
from bonipy35.repl import *
git = Command("git")
git["status"] = "status --short"
process = U(git.status)
process.returncode
```

`U` waits for the command and returns its completed process; `oops` keeps
processes available through tab completion. `Command()` expands the last REPL
result, including a returned process's command arguments. Strings accept shell
quoting, but commands execute without a shell. `pip.install.user` and
`pip.uninstall` use the current Python interpreter.

Curses examples, including the tower defence game, run through
`python -m bonipy35.curses_ext tower`; see
[the curses examples](src/bonipy35/curses_ext/README.md).
