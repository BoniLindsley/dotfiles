# responsibility: A project and a home for each test,
# with repo-chat run in-process.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import contextlib
import io
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
import unittest.mock

from typing import Dict, Tuple

# Internal modules.
import repo_chat.__main__
import repo_chat.git

# Options that dockered-claude saved, before init adds to them.
CONFIG = (
    "# dockered-claude options for this project, saved from the command line\n"
    "# (see dockered-claude --help).\n"
    "tools = shfmt shellcheck\n"
)
KEY_PREFIX = "ai-agents.repo-chat."
# 23:30 UTC on 2026-12-19, which is already the next day east of London.
NOW = 1797723000.0
TODAY = "2026-12-19"


class ChatTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.addCleanup(os.chdir, os.getcwd())
        environment = {
            "HOME": self.path("home"),
            # Commits in tests must not depend on the user's configuration.
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Tester",
            "GIT_AUTHOR_EMAIL": "tester@example.invalid",
            "GIT_COMMITTER_NAME": "Tester",
            "GIT_COMMITTER_EMAIL": "tester@example.invalid",
        }
        patch = unittest.mock.patch.dict(os.environ, environment)
        patch.start()
        self.addCleanup(patch.stop)
        # Set when tests run from a hook, for one.
        for name in ("XDG_CONFIG_HOME",) + repo_chat.git.REPOSITORY_VARIABLES:
            os.environ.pop(name, None)
        # Tests run as on the host, whether or not they run in a container.
        self.container = False
        patch = unittest.mock.patch(
            "repo_chat.common.in_container", lambda: self.container
        )
        patch.start()
        self.addCleanup(patch.stop)
        self.clones = self.path(
            "home", ".local", "share", "ai-agents", "repo-chat"
        )
        self.project = self.make_project("flipbot")

    def path(self, *parts: str) -> str:
        return os.path.join(self.root, *parts)

    def make_project(self, name: str) -> str:
        project = self.path(name)
        os.mkdir(project)
        return project

    def meta(self, *parts: str, project: str = "") -> str:
        return os.path.join(project or self.project, ".meta", *parts)

    def chat(self, *parts: str, project: str = "") -> str:
        return self.meta("repo-chat", *parts, project=project)

    def clone_path(self, name: str = "flipbot") -> str:
        return os.path.join(self.clones, name)

    def config_path(self) -> str:
        return self.meta("dockered-claude", "config")

    def write_config(self, text: str) -> None:
        os.makedirs(os.path.dirname(self.config_path()), exist_ok=True)
        with open(self.config_path(), "w") as file:
            file.write(text)
        os.chmod(self.config_path(), 0o600)

    def read_config(self) -> str:
        with open(self.config_path()) as file:
            return file.read()

    def mount_line(self, name: str = "flipbot") -> str:
        return "mount = {}\n".format(self.clone_path(name))

    def git(self, directory: str, *arguments: str) -> str:
        return subprocess.check_output(
            ["git", "-C", directory] + list(arguments),
            universal_newlines=True,
        ).strip()

    def agent_git(self, *arguments: str) -> str:
        """Run git on the agent's repository, which is bare."""
        return subprocess.check_output(
            ["git", "--git-dir=" + self.chat("agent")] + list(arguments),
            universal_newlines=True,
        ).strip()

    def set_key(self, clone: str, key: str, value: str) -> None:
        subprocess.check_call(
            [
                "git",
                "config",
                "--file",
                os.path.join(clone, ".git", "config"),
                KEY_PREFIX + key,
                value,
            ]
        )

    def fix_clock(self) -> None:
        """Make it NOW for the rest of the test, as time.time tells."""
        patch = unittest.mock.patch("time.time", return_value=NOW)
        patch.start()
        self.addCleanup(patch.stop)

    def keys(self, clone: str) -> Dict[str, str]:
        found = {}
        for key in ("version", "project"):
            result = subprocess.run(
                [
                    "git",
                    "config",
                    "--file",
                    os.path.join(clone, ".git", "config"),
                    "--get",
                    KEY_PREFIX + key,
                ],
                stdout=subprocess.PIPE,
                universal_newlines=True,
            )
            if result.returncode == 0:
                found[key] = result.stdout.rstrip("\n")
        return found

    def make_clone(
        self, name: str = "flipbot", version: str = "", project: str = ""
    ) -> str:
        """Make a clone as by hand, with keys given."""
        clone = self.clone_path(name)
        subprocess.check_call(["git", "init", "-q", clone])
        for key, value in (("version", version), ("project", project)):
            if value:
                subprocess.check_call(
                    [
                        "git",
                        "config",
                        "--file",
                        os.path.join(clone, ".git", "config"),
                        KEY_PREFIX + key,
                        value,
                    ]
                )
        return clone

    def assert_private_directory(self, path: str) -> None:
        status = os.lstat(path)
        self.assertTrue(stat.S_ISDIR(status.st_mode), path)
        self.assertEqual(stat.S_IMODE(status.st_mode), 0o700, path)

    def command(
        self, *arguments: str, project: str = ""
    ) -> Tuple[int, str, str]:
        os.chdir(project or self.project)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = repo_chat.__main__.main(["repo-chat"] + list(arguments))
            except SystemExit as error:
                code = int(error.code or 0)
        return code, out.getvalue(), err.getvalue()

    def ok(self, *arguments: str, project: str = "") -> str:
        code, out, err = self.command(*arguments, project=project)
        self.assertEqual((code, err), (0, ""))
        return out

    def bad(self, *arguments: str, project: str = "") -> str:
        code, out, err = self.command(*arguments, project=project)
        self.assertEqual((code, out), (2, ""), err)
        return err
