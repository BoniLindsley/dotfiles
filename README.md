# bonipy

## Installation

Using pipenv

```sh
# Install into isolated environment.
pipenv install .

# Test installation.
pipenv run python3 -m bonipy logging_ext 'Hello, World!'
```

Using uv

```bash
# Creates .venv and install into it.
uv venv
uv pip install --editable '.[dev]'

uv run -m bonipy logging_ext 'Hello, World!'
```

Using winget and uv on Windows

```powershell
# Install uv if they are missing.
winget install --exact --id astral-sh.uv
```

Open a new terminal so that `%PATH%` includes them.
Install a virtual environment into `.venv`.

```powershell
uv venv --python 3.14
uv pip install --editable ".[dev]"

uv run -m bonipy logging_ext "Hello, World!"
```
