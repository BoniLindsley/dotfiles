# responsibility: bin/repo-chat choosing the version to run.
# |- Runs a copy of the launcher in a temporary skill
#    whose versions only print what they were given.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import shutil
import subprocess
import tempfile
import unittest

from typing import List

SKILL = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
LAUNCHER = os.path.join(SKILL, "bin", "repo-chat")

# A version's tool, printing its version and arguments.
FAKE_TOOL = """#!/usr/bin/env bash
printf '%s\\n' "{version}" "$@"
"""


class LauncherTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.skill = os.path.join(self.root, "skill")
        os.makedirs(os.path.join(self.skill, "bin"))
        shutil.copy(LAUNCHER, os.path.join(self.skill, "bin", "repo-chat"))
        for version in ("0.2.0", "0.10.0", "0.9.1"):
            self.add_version(version)
        self.home = os.path.join(self.root, "home")
        self.project = os.path.join(self.root, "flipbot")
        os.makedirs(os.path.join(self.project, ".meta", "repo-chat"))
        self.clones = os.path.join(
            self.home, ".local", "share", "ai-agents", "repo-chat"
        )

    def add_version(self, version: str) -> None:
        directory = os.path.join(self.skill, "versions", version, "bin")
        os.makedirs(directory)
        tool = os.path.join(directory, "repo-chat")
        with open(tool, "w") as file:
            file.write(FAKE_TOOL.format(version=version))
        os.chmod(tool, 0o755)

    def make_clone(
        self, name: str = "flipbot", version: str = "0.2.0", project: str = ""
    ) -> str:
        clone = os.path.join(self.clones, name)
        subprocess.check_call(["git", "init", "-q", clone])
        for key, value in (
            ("version", version),
            ("project", project or self.project),
        ):
            subprocess.check_call(
                [
                    "git",
                    "config",
                    "--file",
                    os.path.join(clone, ".git", "config"),
                    "ai-agents.repo-chat." + key,
                    value,
                ]
            )
        return clone

    def link(self, target: str) -> None:
        os.symlink(
            target, os.path.join(self.project, ".meta", "repo-chat", "user")
        )

    def run_launcher(self, *arguments: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [os.path.join(self.skill, "bin", "repo-chat")] + list(arguments),
            cwd=self.project,
            env=dict(os.environ, HOME=self.home),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )

    def assert_runs(self, arguments: List[str], expected: List[str]) -> None:
        result = self.run_launcher(*arguments)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), expected)

    def assert_refuses(self, arguments: List[str], reason: str) -> None:
        result = self.run_launcher(*arguments)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn(reason, result.stderr)

    def test_init_runs_the_latest_version(self) -> None:
        self.assert_runs(["init", "x"], ["0.10.0", "init", "x"])

    def test_init_ignores_the_project_version(self) -> None:
        self.link(self.make_clone())
        self.assert_runs(["init"], ["0.10.0", "init"])

    def test_a_command_runs_the_version_of_the_clone(self) -> None:
        self.link(self.make_clone())
        self.assert_runs(["pull", "--x"], ["0.2.0", "pull", "--x"])

    def test_help_is_the_launcher_own(self) -> None:
        result = self.run_launcher("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Usage: repo-chat", result.stdout)

    def test_refuses_no_command(self) -> None:
        self.assert_refuses([], "expected a COMMAND")

    def test_refuses_a_project_not_set_up(self) -> None:
        self.assert_refuses(["pull"], "repo-chat init")

    def test_refuses_a_link_of_another_form(self) -> None:
        clone = self.make_clone()
        for target in (
            os.path.relpath(clone, os.path.join(self.project, ".meta")),
            clone + "/",
            os.path.join(self.clones, ".", "flipbot"),
            os.path.join(self.clones, "x", "..", "flipbot"),
            os.path.join(self.root, "elsewhere", "flipbot"),
            os.path.join(self.clones, "Flipbot"),
        ):
            with self.subTest(target=target):
                self.link(target)
                self.assert_refuses(["pull"], "not of the form")
                os.unlink(
                    os.path.join(self.project, ".meta", "repo-chat", "user")
                )

    def test_refuses_a_clone_of_another_project(self) -> None:
        self.link(self.make_clone(project=os.path.join(self.root, "other")))
        self.assert_refuses(["pull"], "is not the clone of")

    def test_refuses_a_clone_without_a_version(self) -> None:
        clone = os.path.join(self.clones, "flipbot")
        subprocess.check_call(["git", "init", "-q", clone])
        self.link(clone)
        self.assert_refuses(["pull"], "is not the clone of")

    def test_refuses_a_version_not_installed(self) -> None:
        self.link(self.make_clone(version="0.3.0"))
        self.assert_refuses(["pull"], "0.3.0")

    def test_refuses_a_version_of_another_form(self) -> None:
        self.link(self.make_clone(version="../0.2.0"))
        self.assert_refuses(["pull"], "not a version")


if __name__ == "__main__":
    unittest.main()
