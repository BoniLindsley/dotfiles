# AGENTS.md

## Commands

- Full validation: `python -m tox`

## Rules

- Keep runtime code compatible with Python 3.5;
  use current development tools.
- `bonipy` depends on `bonipy35`,
  which is not on PyPI.
  Install it from a checkout at `../bonipy35`
  before installing this package.
- Check the README install instructions
  when changing them, packaging or the entry points:
  follow them in temporary clones of this repository and `../bonipy35`,
  so that editable installs do not write into the working trees,
  and remove the clones afterwards:

  ```bash
  d=$(mktemp -d)
  git clone -q ../bonipy35 "$d/bonipy35"
  git clone -q . "$d/bonipy"
  cd "$d/bonipy"
  uv venv
  uv pip install --editable ../bonipy35 --editable '.[dev]'
  uv run -m bonipy logging_ext 'Hello, World!'
  ```

  Report any steps that cannot run, such as pipenv or Windows ones.

## Maintenance

Update commands when they change.
Propose substantive rule changes for user review before writing them.
