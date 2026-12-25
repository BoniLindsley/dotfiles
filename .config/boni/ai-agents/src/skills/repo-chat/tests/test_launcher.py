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
        self.data = ""
        self.home = os.path.join(self.root, "home")
        self.project = os.path.join(self.root, "flipbot")
        os.makedirs(os.path.join(self.project, ".boni", "repo-chat"))
        self.repositories = os.path.join(
            self.home,
            ".local",
            "share",
            "boni",
            "repo-chat",
            "repositories",
        )

    def test_absolute_data_home(self) -> None:
        self.data = os.path.join(self.home, "data dir") + "/"
        self.repositories = os.path.join(
            self.data, "boni", "repo-chat", "repositories"
        )
        self.link(self.make_repository())
        self.assert_runs(["--version"], ["0.2.0", "--version"])
        self.data = "relative"
        self.assertNotEqual(self.run_launcher("--version").returncode, 0)

    def add_version(self, version: str) -> None:
        directory = os.path.join(self.skill, "versions", version, "bin")
        os.makedirs(directory)
        tool = os.path.join(directory, "repo-chat")
        with open(tool, "w") as file:
            file.write(FAKE_TOOL.format(version=version))
        os.chmod(tool, 0o755)

    def make_repository(
        self, name: str = "flipbot", version: str = "0.2.0", project: str = ""
    ) -> str:
        repository = os.path.join(self.repositories, name + ".repo-chat.git")
        subprocess.check_call(["git", "init", "-q", "--bare", repository])
        for key, value in (
            ("version", version),
            ("project", project or self.project),
        ):
            subprocess.check_call(
                [
                    "git",
                    "config",
                    "--file",
                    os.path.join(repository, "config"),
                    "ai-agents.repo-chat." + key,
                    value,
                ]
            )
        return repository

    def link(self, target: str) -> None:
        os.symlink(
            target, os.path.join(self.project, ".boni", "repo-chat", "user")
        )

    def make_checkout(self, directory: str, origin: str) -> str:
        """Make a git checkout whose origin is as given,
        as a clone of the user's repository is."""
        subprocess.check_call(["git", "init", "-q", directory])
        subprocess.check_call(
            ["git", "-C", directory, "remote", "add", "origin", origin]
        )
        return directory

    def run_launcher(
        self, *arguments: str, cwd: str = ""
    ) -> subprocess.CompletedProcess:
        return subprocess.run(
            [os.path.join(self.skill, "bin", "repo-chat")] + list(arguments),
            cwd=cwd or self.project,
            env=dict(os.environ, HOME=self.home, XDG_DATA_HOME=self.data),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )

    def assert_runs(
        self, arguments: List[str], expected: List[str], cwd: str = ""
    ) -> None:
        result = self.run_launcher(*arguments, cwd=cwd)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), expected)

    def assert_refuses(
        self, arguments: List[str], reason: str, cwd: str = ""
    ) -> None:
        result = self.run_launcher(*arguments, cwd=cwd)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn(reason, result.stderr)

    def test_init_runs_the_latest_version(self) -> None:
        self.assert_runs(["init", "x"], ["0.10.0", "init", "x"])

    def test_init_ignores_the_project_version(self) -> None:
        self.link(self.make_repository())
        self.assert_runs(["init"], ["0.10.0", "init"])

    def test_a_command_runs_the_version_of_the_repository(self) -> None:
        self.link(self.make_repository())
        self.assert_runs(["deliver", "--x"], ["0.2.0", "deliver", "--x"])

    def test_version_is_the_repository_version_tool(self) -> None:
        self.link(self.make_repository())
        self.assert_runs(["--version"], ["0.2.0", "--version"])

    def test_version_refuses_a_project_not_set_up(self) -> None:
        self.assert_refuses(["--version"], "repo-chat init")

    def test_help_is_the_launcher_own(self) -> None:
        result = self.run_launcher("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Usage: repo-chat", result.stdout)

    def test_refuses_no_command(self) -> None:
        self.assert_refuses([], "expected a COMMAND")

    def test_refuses_a_project_not_set_up(self) -> None:
        self.assert_refuses(["deliver"], "repo-chat init")

    def test_refuses_a_link_of_another_form(self) -> None:
        repository = self.make_repository()
        for target in (
            os.path.relpath(repository, os.path.join(self.project, ".boni")),
            repository + "/",
            os.path.join(self.repositories, ".", "flipbot.repo-chat.git"),
            os.path.join(
                self.repositories, "x", "..", "flipbot.repo-chat.git"
            ),
            os.path.join(self.root, "elsewhere", "flipbot.repo-chat.git"),
            os.path.join(self.repositories, "Flipbot.repo-chat.git"),
            os.path.join(self.repositories, "flipbot"),
            os.path.join(self.repositories, ".repo-chat.git"),
            os.path.join(self.repositories, "flipbot.git"),
            # As 0.1.0 named it before it took the repositories/ directory.
            os.path.join(os.path.dirname(self.repositories), "flipbot.git"),
        ):
            with self.subTest(target=target):
                self.link(target)
                self.assert_refuses(["deliver"], "not of the form")
                os.unlink(
                    os.path.join(self.project, ".boni", "repo-chat", "user")
                )

    def test_refuses_a_repository_that_is_missing(self) -> None:
        # As in a container started before init added the mount line.
        self.link(os.path.join(self.repositories, "flipbot.repo-chat.git"))
        self.assert_refuses(["deliver"], "is missing: run `repo-chat init`")
        self.assert_refuses(["deliver"], "start the container again")

    def test_refuses_a_repository_of_another_project(self) -> None:
        self.link(
            self.make_repository(project=os.path.join(self.root, "other"))
        )
        self.assert_refuses(["deliver"], "is not the repository of")

    def test_refuses_a_repository_without_a_version(self) -> None:
        repository = os.path.join(self.repositories, "flipbot.repo-chat.git")
        subprocess.check_call(["git", "init", "-q", "--bare", repository])
        self.link(repository)
        self.assert_refuses(["deliver"], "is not the repository of")

    def test_refuses_a_version_not_installed(self) -> None:
        self.link(self.make_repository(version="0.3.0"))
        self.assert_refuses(["deliver"], "0.3.0")

    def test_refuses_a_version_of_another_form(self) -> None:
        self.link(self.make_repository(version="../0.2.0"))
        self.assert_refuses(["deliver"], "not a version")

    def test_a_clone_runs_the_version_of_its_origin(self) -> None:
        clone = self.make_checkout(
            os.path.join(self.root, "clone"), self.make_repository()
        )
        self.assert_runs(["sync"], ["0.2.0", "sync"], cwd=clone)
        self.assert_runs(["--version"], ["0.2.0", "--version"], cwd=clone)

    def test_a_clone_runs_the_version_below_its_top(self) -> None:
        clone = self.make_checkout(
            os.path.join(self.root, "clone"), self.make_repository()
        )
        below = os.path.join(clone, "notes", "old")
        os.makedirs(below)
        self.assert_runs(["sync"], ["0.2.0", "sync"], cwd=below)

    def test_a_project_root_goes_by_its_link_not_its_origin(self) -> None:
        self.link(self.make_repository())
        other = self.make_repository(name="other", version="0.9.1")
        self.make_checkout(self.project, other)
        self.assert_runs(["sync"], ["0.2.0", "sync"])

    def test_refuses_a_clone_whose_origin_is_of_another_form(self) -> None:
        repository = self.make_repository()
        clone = self.make_checkout(
            os.path.join(self.root, "clone"), repository + "/"
        )
        self.assert_refuses(["sync"], "not of the form", cwd=clone)
        self.assert_refuses(["sync"], "repo-chat init", cwd=clone)

    def test_refuses_a_clone_whose_origin_is_missing(self) -> None:
        clone = self.make_checkout(
            os.path.join(self.root, "clone"),
            os.path.join(self.repositories, "flipbot.repo-chat.git"),
        )
        self.assert_refuses(["sync"], "is missing", cwd=clone)

    def test_refuses_a_checkout_whose_git_is_not_a_directory(self) -> None:
        worktree = os.path.join(self.root, "worktree")
        os.makedirs(worktree)
        with open(os.path.join(worktree, ".git"), "w") as file:
            file.write("gitdir: /elsewhere\n")
        self.assert_refuses(["sync"], "is not a directory", cwd=worktree)

    def test_refuses_outside_a_project_and_any_checkout(self) -> None:
        elsewhere = os.path.join(self.root, "elsewhere")
        os.makedirs(elsewhere)
        for reason in ("in no Git checkout", "repo-chat init"):
            with self.subTest(reason=reason):
                self.assert_refuses(["--version"], reason, cwd=elsewhere)


if __name__ == "__main__":
    unittest.main()
