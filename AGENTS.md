# AGENTS.md

## Commands

`bonipy` depends on `bonipy35`, which is not on PyPI.
Build its wheel from a clone of `../bonipy35`,
so that the build does not write into that working tree,
and let installers find it:

```bash
d=$(mktemp -d)
git clone -q ../bonipy35 "$d/bonipy35"
uv build -q --wheel --out-dir "$d/wheels" "$d/bonipy35"
export UV_FIND_LINKS="$d/wheels" PIP_FIND_LINKS="$d/wheels"
```

Then:

- Set up a virtual environment for agents:

  ```bash
  uv venv --python 3.14 .venvs/agent-py314
  VIRTUAL_ENV=.venvs/agent-py314 uv pip install --editable '.[dev]'
  ```

- Full validation: `.venvs/agent-py314/bin/python -m tox`
- Remove the clone and wheel afterwards: `rm -rf "$d"`

## Rules

- Runtime code may use the latest version of Python.
- Check the README install instructions
  when changing them, packaging or the entry points:
  clone this repository with uncommitted changes applied
  beside the `bonipy35` clone above,
  follow the README steps in the clone,
  and report any steps that cannot run, such as pipenv or Windows ones.

  ```bash
  git clone -q . "$d/bonipy"
  git diff HEAD | git -C "$d/bonipy" apply --allow-empty
  cd "$d/bonipy"
  ```

## Maintenance

Update commands when they change.
Propose substantive rule changes for user review before writing them.
