# AGENTS.md

## Commands

`bonipy` depends on `bonipy35`, which is not on PyPI.
Build its wheel from a clone of `../bonipy35`,
so that the build does not write into that working tree,
and install from it:

```bash
d=$(mktemp -d)
git clone -q ../bonipy35 "$d/bonipy35"
uv build -q --wheel --out-dir "$d/wheels" "$d/bonipy35"
uv venv
uv pip install --find-links "$d/wheels" --editable '.[dev]'
```

Then:

- Full validation: `PIP_FIND_LINKS="$d/wheels" .venv/bin/python -m tox`
  (the wheel is needed only when tox creates its environment)
- Remove the clone and wheel afterwards: `rm -rf "$d"`

## Rules

- Runtime code may use the latest version of Python.
- Check the README install instructions
  when changing them, packaging or the entry points:
  follow them in temporary clones of this repository and `../bonipy35`,
  with uncommitted changes applied,
  and remove the clones afterwards:

  ```bash
  d=$(mktemp -d)
  git clone -q ../bonipy35 "$d/bonipy35"
  git clone -q . "$d/bonipy"
  git diff HEAD | git -C "$d/bonipy" apply --allow-empty
  cd "$d/bonipy"
  uv venv
  uv pip install --editable ../bonipy35 --editable '.[dev]'
  uv run -m bonipy logging_ext 'Hello, World!'
  ```

  Report any steps that cannot run, such as pipenv or Windows ones.

## Maintenance

Update commands when they change.
Propose substantive rule changes for user review before writing them.
