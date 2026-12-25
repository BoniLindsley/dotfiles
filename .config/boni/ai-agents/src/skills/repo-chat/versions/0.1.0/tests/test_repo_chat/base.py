# responsibility: A project and a home for each test,
# with repo-chat run in-process.
# |- ThreadTest adds a chat that init has set up, with a thread started,
#    and the user's clone of their repository, where they reply.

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

from typing import Callable, Dict, Iterator, Tuple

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
# The thread that ThreadTest starts.
THREAD = "first-question-" + TODAY
BRANCH = "chat/" + THREAD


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
        for name in (
            "XDG_CONFIG_HOME", "XDG_DATA_HOME"
        ) + repo_chat.git.REPOSITORY_VARIABLES:
            os.environ.pop(name, None)
        # Tests run as on the host, whether or not they run in a container.
        self.container = False
        patch = unittest.mock.patch(
            "repo_chat.common.in_container", lambda: self.container
        )
        patch.start()
        self.addCleanup(patch.stop)
        self.repositories = self.path(
            "home", ".local", "share", "boni", "repo-chat", "repositories"
        )
        self.project = self.make_project("flipbot")

    def path(self, *parts: str) -> str:
        return os.path.join(self.root, *parts)

    def make_project(self, name: str) -> str:
        """Make a project: the top of a git worktree, as init needs."""
        project = self.path(name)
        subprocess.check_call(["git", "init", "-q", project])
        return project

    def meta(self, *parts: str, project: str = "") -> str:
        return os.path.join(project or self.project, ".boni", *parts)

    def chat(self, *parts: str, project: str = "") -> str:
        return self.meta("repo-chat", *parts, project=project)

    def repository_path(self, name: str = "flipbot") -> str:
        return os.path.join(self.repositories, name + ".repo-chat.git")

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
        return "mount = {}\n".format(self.repository_path(name))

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

    def set_key(self, repository: str, key: str, value: str) -> None:
        subprocess.check_call(
            [
                "git",
                "config",
                "--file",
                os.path.join(repository, "config"),
                KEY_PREFIX + key,
                value,
            ]
        )

    @contextlib.contextmanager
    def explicit_bare_repositories(self) -> Iterator[None]:
        """Have git refuse a bare repository it finds by searching,
        as safe.bareRepository=explicit makes it, which some users set."""
        # Where git config --global writes.
        os.makedirs(os.environ["HOME"], exist_ok=True)
        subprocess.check_call(
            ["git", "config", "--global", "safe.bareRepository", "explicit"]
        )
        try:
            yield
        finally:
            subprocess.check_call(
                ["git", "config", "--global", "--unset", "safe.bareRepository"]
            )

    def fix_clock(self) -> None:
        """Make it NOW for the rest of the test, as time.time tells."""
        patch = unittest.mock.patch("time.time", return_value=NOW)
        patch.start()
        self.addCleanup(patch.stop)

    def keys(self, repository: str) -> Dict[str, str]:
        found = {}
        for key in ("version", "project"):
            result = subprocess.run(
                [
                    "git",
                    "config",
                    "--file",
                    os.path.join(repository, "config"),
                    "--get",
                    KEY_PREFIX + key,
                ],
                stdout=subprocess.PIPE,
                universal_newlines=True,
            )
            if result.returncode == 0:
                found[key] = result.stdout.rstrip("\n")
        return found

    def make_repository(
        self, name: str = "flipbot", version: str = "", project: str = ""
    ) -> str:
        """Make a bare repository as by hand, with keys given."""
        repository = self.repository_path(name)
        subprocess.check_call(["git", "init", "-q", "--bare", repository])
        for key, value in (("version", version), ("project", project)):
            if value:
                self.set_key(repository, key, value)
        return repository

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


class ThreadTest(ChatTest):
    """A chat that init has set up, with a thread started,
    and the user's clone of their repository."""

    def setUp(self) -> None:
        super().setUp()
        self.ok("init")
        self.fix_clock()
        self.ok("new", "first-question")
        self.user = self.repository_path()
        self.start = self.git(self.user, "rev-parse", "main")
        # Where the user writes replies, pushing them to their repository.
        self.clone = self.path("clone")
        self.git(self.root, "clone", "-q", self.user, self.clone)

    def message(self, text: str) -> str:
        return self.message_data(text.encode("utf-8"))

    def message_data(self, data: bytes) -> str:
        """Write a message file, outside the project, as an agent may."""
        path = self.path("message.md")
        with open(path, "wb") as file:
            file.write(data)
        return path

    def document(self, name: str, text: str) -> str:
        """Write a document's file, outside the project, as an agent may."""
        directory = self.path("documents")
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, name)
        with open(path, "wb") as file:
            file.write(text.encode("utf-8"))
        return path

    def tip(self) -> str:
        return self.agent_git("rev-parse", BRANCH)

    def text(self, name: str) -> str:
        """Return the text of a file of the thread, on the agent's branch."""
        return subprocess.check_output(
            [
                "git",
                "--git-dir=" + self.chat("agent"),
                "cat-file",
                "blob",
                "{}:{}".format(BRANCH, name),
            ],
            universal_newlines=True,
        )

    def chat_text(self) -> str:
        return self.text("chat.md")

    def bundle(self) -> str:
        return self.chat("bundles", THREAD + ".bundle")

    def push_reply(self, write: Callable[[str], None]) -> str:
        """Reply as the user does: in their clone, on the thread's branch
        as their repository has it, with the changes that write makes
        to the files of the clone at the path it is given;
        commit them, push them, and return the reply's commit."""
        self.git(self.clone, "fetch", "-q", "origin")
        self.git(
            self.clone, "checkout", "-q", "-B", BRANCH, "origin/" + BRANCH
        )
        write(self.clone)
        self.git(self.clone, "add", "-A")
        self.git(self.clone, "commit", "-q", "-m", "Reply")
        self.git(self.clone, "push", "-q", "origin", BRANCH)
        return self.git(self.clone, "rev-parse", "HEAD")

    def reply(self, text: str, extra: str = "") -> str:
        """Push the user's reply, and a file named extra if given,
        returning the reply's commit."""

        def write(clone: str) -> None:
            with open(os.path.join(clone, "chat.md"), "a") as file:
                file.write(text)
            if extra:
                with open(os.path.join(clone, extra), "w") as file:
                    file.write("Drawn by the user.\n")

        return self.push_reply(write)

    def edit(self, name: str, change: Callable[[str], str]) -> str:
        """Push the user's change to a file of the thread,
        returning the commit."""

        def write(clone: str) -> None:
            path = os.path.join(clone, name)
            with open(path, encoding="utf-8") as file:
                text = file.read()
            with open(path, "w", encoding="utf-8") as file:
                file.write(change(text))

        return self.push_reply(write)

    def read_reply(self) -> None:
        """Move the agent's branch to the user's, as reading it does."""
        user = "refs/remotes/user/" + BRANCH
        self.agent_git(
            "fetch",
            "-q",
            self.user,
            "+refs/heads/{}:{}".format(BRANCH, user),
        )
        self.agent_git("update-ref", "refs/heads/" + BRANCH, user)
