# responsibility: A record in a temporary directory, and the helper
# run in-process on it.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import contextlib
import io
import os
import shutil
import subprocess
import tempfile
import textwrap
import unittest
import unittest.mock

from typing import List, Tuple

# Internal modules.
import objectives_record.__main__
import objectives_record.layout

INDEX = """\
# Objectives: example

Follows the objectives-record skill, version {version}.
Updated: 2026-12-01. Recheck assumptions after: 30 days.

## Status

- Current task: OR-T002
- Position: flipping.
- Last verified: 2026-12-01.
- Blockers: none
- Waiting on the user: none

### Next action

Flip the pancake.

### Handoff

- OR-T002 needs the pan hot.

## Artifacts
"""


class RecordTest(unittest.TestCase):
    """A git repository on trunk `main` with a record at .boni/objectives."""

    def setUp(self) -> None:
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        environment = unittest.mock.patch.dict(
            os.environ,
            {
                "HOME": self.root,
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_AUTHOR_NAME": "Tester",
                "GIT_AUTHOR_EMAIL": "tester@example.com",
                "GIT_COMMITTER_NAME": "Tester",
                "GIT_COMMITTER_EMAIL": "tester@example.com",
            },
        )
        environment.start()
        self.addCleanup(environment.stop)
        self.code = os.path.join(self.root, "code")
        self.record = os.path.join(self.code, ".boni", "objectives")
        os.makedirs(os.path.join(self.record, "entries"))
        os.makedirs(os.path.join(self.record, "log"))
        self.write("OBJECTIVES.md", INDEX)
        self.write(
            "entries/OR-O001.md",
            """\
            ---
            id: OR-O001
            status: active
            summary: Pancakes without touching the pan.
            applies: src/flip/
            ---
            """,
        )
        self.write(
            "entries/OR-T001.md",
            """\
            ---
            id: OR-T001
            status: done
            summary: Heat the pan.
            objective: OR-O001
            completed: 2026-12-01
            ---
            """,
        )
        self.write(
            "entries/OR-T002.md",
            """\
            ---
            id: OR-T002
            status: in_progress
            summary: Flip when the bubbles stop.
            objective: OR-O001
            applies: src/flip/watch.py
            ---
            """,
        )
        self.write(
            "log/2026-12-01.md",
            """\
            # Log: 2026-12-01

            - OR-T001 done: the pan heats in two minutes.
            """,
        )
        os.chdir(self.code)

    def write(self, path: str, text: str) -> None:
        if not text.startswith("# Objectives"):
            text = textwrap.dedent(text)
        text = text.replace(
            "{version}", objectives_record.layout.VERSION
        )
        full_path = os.path.join(self.record, path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as file:
            file.write(text)

    def read(self, path: str) -> str:
        with open(os.path.join(self.record, path), encoding="utf-8") as file:
            return file.read()

    def main(self, *argv: str) -> Tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            with contextlib.redirect_stderr(stderr):
                status = objectives_record.__main__.main(
                    ["record"] + list(argv)
                )
        return status, stdout.getvalue(), stderr.getvalue()

    def git(self, *arguments: str, cwd: str = "") -> str:
        return subprocess.run(
            ["git"] + list(arguments),
            cwd=cwd or self.code,
            stdout=subprocess.PIPE,
            universal_newlines=True,
            check=True,
        ).stdout

    def commit_code(self, name: str) -> str:
        """Add a file `name` on the trunk, and return the commit's hash."""
        with open(os.path.join(self.code, name), "w") as file:
            file.write(name + "\n")
        self.git("add", name)
        self.git("commit", "-q", "-m", "add: " + name)
        return self.git("rev-parse", "HEAD").strip()

    def init_git(self) -> None:
        """Make the code a repository, the record excluded from it."""
        self.git("init", "-q", "-b", "main")
        with open(
            os.path.join(self.code, ".git", "info", "exclude"), "a"
        ) as file:
            file.write("/.boni/objectives/\n")
        self.commit_code("first")

    def lines(self, output: str) -> List[str]:
        return output.splitlines()

    def init_meta_branch(self) -> None:
        """Move the record to the worktree of `meta/main/objectives`."""
        self.init_git()
        worktree = os.path.join(self.code, ".boni", "objectives", "main")
        self.git(
            "worktree", "add", "-q", "--detach", "--no-checkout", worktree
        )
        self.git(
            "switch", "-q", "--orphan", "meta/main/objectives", cwd=worktree
        )
        record = os.path.join(worktree, "objectives")
        os.makedirs(record)
        for name in ("OBJECTIVES.md", "entries", "log"):
            os.rename(
                os.path.join(self.record, name), os.path.join(record, name)
            )
        self.record = record
        self.git("add", "objectives", cwd=worktree)
        self.git("commit", "-q", "-m", "update: start", cwd=worktree)
