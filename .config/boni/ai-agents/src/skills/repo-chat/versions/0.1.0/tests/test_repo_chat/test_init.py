# responsibility: `init` sets up a project's chat on the host and repairs it,
# |- refusing what it cannot repair and following no link below the project.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import fcntl
import os
import shutil
import stat
import subprocess

from typing import Tuple

# Internal modules.
import repo_chat
import repo_chat.user_repository

from . import base

# A git that fails to commit, as it does without the user's name.
FAILING_GIT = """#!/bin/sh
for argument in "$@"; do
  if [ "$argument" = commit-tree ]; then
    echo "planned failure" >&2
    exit 1
  fi
done
exec '{git}' "$@"
"""


class InitTest(base.ChatTest):
    def state(self) -> Tuple[object, ...]:
        """What a run that changes nothing leaves as it was."""
        with open(os.path.join(self.repository_path(), "config")) as file:
            config = file.read()
        return (
            self.read_config(),
            os.lstat(self.chat("user")).st_ino,
            sorted(os.listdir(self.chat())),
            sorted(os.listdir(self.repositories)),
            self.git(self.repository_path(), "for-each-ref"),
            config,
        )

    def first_line(self, name: str = "flipbot", project: str = "") -> str:
        """The line naming the project and its directory, first."""
        return "Setting up repo-chat for {} in {}.\n".format(
            name, project or self.project
        )

    def clone(self) -> str:
        """Clone the user's repository, as the user does to reply."""
        clone = self.path("clone")
        self.git(self.root, "clone", "-q", self.repository_path(), clone)
        return clone

    def test_sets_up_the_chat(self) -> None:
        self.write_config(base.CONFIG)
        out = self.ok("init")
        repository = self.repository_path()
        self.assertEqual(
            self.keys(repository),
            {"version": repo_chat.VERSION, "project": self.project},
        )
        self.assertEqual(
            self.git(repository, "rev-parse", "--is-bare-repository"), "true"
        )
        self.assertEqual(
            self.git(repository, "symbolic-ref", "HEAD"), "refs/heads/main"
        )
        # One empty commit: the root that both sides' commits share.
        self.assertEqual(
            self.git(repository, "log", "--format=%T %s", "main"),
            self.git(repository, "hash-object", "-t", "tree", os.devnull)
            + " Start the chat of flipbot",
        )
        for key in ("receive.denyNonFastForwards", "receive.denyDeletes"):
            self.assertEqual(
                self.git(repository, "config", "--get", key), "true"
            )
        # The one form of target that bin/repo-chat accepts.
        self.assertEqual(
            os.readlink(self.chat("user")),
            os.environ["HOME"]
            + "/.local/share/boni/repo-chat/repositories"
            + "/flipbot.repo-chat.git",
        )
        for path in (repository, self.chat("agent"), self.chat("bundles")):
            self.assert_private_directory(path)
        self.assertEqual(self.read_config(), base.CONFIG + self.mount_line())
        # The project and its directory first, to catch a wrong directory.
        self.assertTrue(out.startswith(self.first_line()), out)
        self.assertIn(repository, out)
        self.assertIn(".git/info/exclude", out)
        # On a line of its own, indented, to copy.
        self.assertTrue(
            out.endswith(
                "wherever you like:\n    git clone {}\n".format(repository)
            )
        )

    def test_custom_home_leaves_old_config_alone(self) -> None:
        old = os.path.join(self.project, ".meta", "dockered-claude")
        os.makedirs(old)
        config = os.path.join(old, "config")
        with open(config, "w") as file:
            file.write("old")
        data = self.path("data dir")
        os.environ["XDG_DATA_HOME"] = data + "/"
        self.repositories = os.path.join(
            data, "boni", "repo-chat", "repositories"
        )
        self.ok("init")
        self.ok("init")
        self.assertEqual(os.readlink(self.chat("user")), self.repository_path())
        self.assertEqual(self.read_config(), self.mount_line())
        with open(config) as file:
            self.assertEqual(file.read(), "old")

    def test_makes_a_missing_config(self) -> None:
        self.ok("init")
        self.assertEqual(self.read_config(), self.mount_line())
        mode = os.stat(self.config_path()).st_mode
        self.assertEqual(stat.S_IMODE(mode), 0o600)

    def test_ends_the_last_line_of_the_config(self) -> None:
        self.write_config("tools = shfmt")
        self.ok("init")
        self.assertEqual(
            self.read_config(), "tools = shfmt\n" + self.mount_line()
        )

    def test_runs_on_the_host_only(self) -> None:
        self.container = True
        self.assertIn("host", self.bad("init"))
        self.assertFalse(os.path.lexists(self.path("home")))
        self.assertFalse(os.path.lexists(self.meta()))

    def test_names(self) -> None:
        for name in ("Flipbot", "-x", ".x", "a_b", "a/b", "x.git", "x" * 64):
            with self.subTest(name=name):
                self.assertIn("NAME", self.bad("init", "--", name))
        self.assertFalse(os.path.lexists(self.path("home")))
        self.assertFalse(os.path.lexists(self.meta()))
        project = self.make_project("Big Name")
        self.assertIn("NAME", self.bad("init", project=project))
        self.assertFalse(os.path.lexists(self.meta(project=project)))
        self.ok("init", "big", project=project)
        self.assertEqual(
            os.readlink(self.chat("user", project=project)),
            self.repository_path("big"),
        )
        self.assertEqual(
            self.keys(self.repository_path("big"))["project"], project
        )

    def test_refuses_a_directory_not_in_a_git_worktree(self) -> None:
        directory = self.path("loose")
        os.mkdir(directory)
        err = self.bad("init", project=directory)
        self.assertIn(directory + " is not in a git worktree", err)
        self.assertIn("the top of its checkout", err)
        self.assertFalse(os.path.lexists(self.path("home")))
        self.assertFalse(os.path.lexists(self.meta(project=directory)))

    def test_refuses_a_directory_below_the_top_of_its_worktree(self) -> None:
        directory = os.path.join(self.project, "docs", "notes")
        os.makedirs(directory)
        err = self.bad("init", project=directory)
        self.assertIn(
            "{} is inside the git worktree {}, not at its top".format(
                directory, self.project
            ),
            err,
        )
        self.assertFalse(os.path.lexists(self.path("home")))
        self.assertFalse(os.path.lexists(self.meta(project=directory)))
        self.assertFalse(os.path.lexists(self.meta()))

    def test_takes_a_worktree_whose_git_is_a_file(self) -> None:
        project = self.path("flipbot-branch")
        self.git(self.project, "commit", "-q", "--allow-empty", "-m", "Root")
        self.git(self.project, "worktree", "add", "-q", project)
        self.assertTrue(os.path.isfile(os.path.join(project, ".git")))
        out = self.ok("init", project=project)
        self.assertTrue(
            out.startswith(self.first_line("flipbot-branch", project)), out
        )

    def test_refuses_a_home_of_another_form(self) -> None:
        home = os.environ["HOME"]
        for value in ("", "home", home + "/", os.path.join(home, ".")):
            with self.subTest(home=value):
                os.environ["HOME"] = value
                self.assertIn("HOME", self.bad("init"))
        self.assertFalse(os.path.lexists(self.meta()))

    def test_running_again_changes_nothing(self) -> None:
        self.write_config(base.CONFIG)
        self.ok("init")
        # The user's work, pushed from their clone.
        clone = self.clone()
        self.git(clone, "commit", "-q", "--allow-empty", "-m", "Hello")
        self.git(clone, "push", "-q", "origin", "main")
        before = self.state()
        out = self.ok("init")
        self.assertTrue(
            out.startswith(
                self.first_line()
                + "Nothing to repair: the chat's repository is {}.\n".format(
                    self.repository_path()
                )
            ),
            out,
        )
        self.assertNotIn(".git/info/exclude", out)
        self.assertNotIn("git clone", out)
        self.assertEqual(self.state(), before)

    def test_takes_only_pushes_adding_to_what_is_there(self) -> None:
        self.ok("init")
        clone = self.clone()
        self.git(clone, "commit", "-q", "--allow-empty", "-m", "Hello")
        self.git(clone, "push", "-q", "origin", "main", "main:chat/x")
        hello = self.git(clone, "rev-parse", "HEAD")
        self.git(clone, "commit", "-q", "--amend", "--allow-empty", "-m", "Hi")
        for arguments in (
            ("--force", "origin", "main"),
            ("origin", ":chat/x"),
        ):
            with self.subTest(arguments=arguments):
                result = subprocess.run(
                    ["git", "-C", clone, "push", "-q"] + list(arguments),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )
                self.assertNotEqual(result.returncode, 0)
        self.assertEqual(
            self.git(self.repository_path(), "rev-parse", "main", "chat/x"),
            hello + "\n" + hello,
        )

    def test_leaves_the_settings_to_the_user_once_made(self) -> None:
        self.ok("init")
        repository = self.repository_path()
        self.git(repository, "config", "receive.denyDeletes", "false")
        self.assertIn("Nothing to repair", self.ok("init"))
        self.assertEqual(
            self.git(repository, "config", "--get", "receive.denyDeletes"),
            "false",
        )

    def test_keeps_the_name_in_use(self) -> None:
        self.ok("init", "chat-x")
        self.assertIn("Nothing to repair", self.ok("init"))
        self.assertFalse(os.path.lexists(self.repository_path()))

    def test_a_new_name_leaves_the_old_repository(self) -> None:
        self.ok("init")
        out = self.ok("init", "chat-y")
        self.assertEqual(
            os.readlink(self.chat("user")), self.repository_path("chat-y")
        )
        self.assertIn("Replaced", out)
        # The old repository's line, reported and left.
        self.assertIn(self.mount_line().strip(), out)
        self.assertEqual(
            self.read_config(), self.mount_line() + self.mount_line("chat-y")
        )
        self.assertEqual(
            self.keys(self.repository_path())["project"], self.project
        )

    def test_repairs_what_is_missing(self) -> None:
        self.write_config(base.CONFIG)
        self.ok("init")
        os.unlink(self.chat("user"))
        os.rmdir(self.chat("bundles"))
        self.write_config(base.CONFIG)
        out = self.ok("init")
        self.assertEqual(
            os.readlink(self.chat("user")), self.repository_path()
        )
        self.assert_private_directory(self.chat("bundles"))
        self.assertEqual(self.read_config(), base.CONFIG + self.mount_line())
        for made in ("user", "bundles", "mount"):
            self.assertIn(made, out)

    def test_makes_a_missing_repository_again(self) -> None:
        self.ok("init")
        shutil.rmtree(self.repository_path())
        out = self.ok("init")
        self.assertIn("Made the user's repository", out)
        self.assertIn("git clone", out)
        self.assertEqual(
            self.keys(self.repository_path())["project"], self.project
        )
        self.assertEqual(self.read_config(), self.mount_line())

    def test_replaces_a_link_of_another_form_or_target(self) -> None:
        self.ok("init")
        repository = self.repository_path()
        victim = self.path("victim")
        os.mkdir(victim)
        for target in (
            os.path.relpath(repository, self.chat()),
            repository + "/",
            os.path.join(self.repositories, ".", "flipbot.repo-chat.git"),
            os.path.join(self.repositories, "flipbot.git"),
            os.path.join(os.path.dirname(self.repositories), "flipbot.git"),
            os.path.join(self.repositories, "flipbot"),
            victim,
            self.repository_path("other"),
            "\x1b[31m",
        ):
            with self.subTest(target=target):
                os.unlink(self.chat("user"))
                os.symlink(target, self.chat("user"))
                out = self.ok("init")
                self.assertEqual(os.readlink(self.chat("user")), repository)
                self.assertIn("Replaced", out)
                self.assertNotIn("\x1b", out)
        self.assertEqual(os.listdir(victim), [])

    def test_replaces_a_link_to_the_repository_of_another_project(
        self,
    ) -> None:
        other = self.make_project("other")
        self.ok("init", project=other)
        self.ok("init")
        os.unlink(self.chat("user"))
        os.symlink(self.repository_path("other"), self.chat("user"))
        self.assertIn("Replaced", self.ok("init"))
        self.assertEqual(
            os.readlink(self.chat("user")), self.repository_path()
        )
        self.assertEqual(
            self.keys(self.repository_path("other"))["project"], other
        )

    def test_leaves_what_is_not_a_link_at_user(self) -> None:
        os.makedirs(self.chat("user"))
        with open(self.chat("user", "keep"), "w") as file:
            file.write("Kept.\n")
        err = self.bad("init")
        self.assertIn(os.path.join(".boni", "repo-chat", "user"), err)
        self.assertEqual(os.listdir(self.chat("user")), ["keep"])
        shutil.rmtree(self.chat("user"))
        with open(self.chat("user"), "w") as file:
            file.write("Kept.\n")
        self.bad("init")
        with open(self.chat("user")) as file:
            self.assertEqual(file.read(), "Kept.\n")
        self.assertFalse(os.path.lexists(self.repository_path()))

    def test_leaves_what_is_not_a_directory_at_agent_or_bundles(self) -> None:
        victim = self.path("victim")
        os.mkdir(victim)
        os.makedirs(self.chat())
        for name in ("agent", "bundles"):
            with self.subTest(name=name):
                os.symlink(victim, self.chat(name))
                self.assertIn(name, self.bad("init"))
                os.unlink(self.chat(name))
        self.assertEqual(os.listdir(victim), [])
        self.assertFalse(os.path.lexists(self.repository_path()))

    def test_follows_no_symlink_below_the_project(self) -> None:
        victim = self.path("victim")
        os.mkdir(victim)
        victim_file = self.path("victim-file")
        with open(victim_file, "w") as file:
            file.write("Kept.\n")
        for number, (parts, target) in enumerate(
            (
                ((".boni",), victim),
                ((".boni", "repo-chat"), victim),
                ((".boni", "dockered-claude"), victim),
                ((".boni", "dockered-claude", "config"), victim_file),
            )
        ):
            with self.subTest(parts=parts):
                name = "p{}".format(number)
                project = self.make_project(name)
                path = os.path.join(project, *parts)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                os.symlink(target, path)
                err = self.bad("init", project=project)
                self.assertIn("symlinks are not followed", err)
                self.assertFalse(os.path.lexists(self.repository_path(name)))
        self.assertEqual(os.listdir(victim), [])
        with open(victim_file) as file:
            self.assertEqual(file.read(), "Kept.\n")

    def test_reports_lines_mounting_other_repositories(self) -> None:
        self.write_config(base.CONFIG + self.mount_line("old"))
        out = self.ok("init")
        self.assertIn(self.repository_path("old"), out)
        self.assertEqual(
            self.read_config(),
            base.CONFIG + self.mount_line("old") + self.mount_line(),
        )

    def test_refuses_a_repository_not_its_own(self) -> None:
        repository = self.repository_path()
        other = self.path("other")
        for make, reason in (
            (lambda: os.makedirs(repository), "NAME"),
            (lambda: self.make_repository(), "NAME"),
            (lambda: self.make_repository(version=repo_chat.VERSION), "NAME"),
            (
                lambda: self.make_repository(
                    version=repo_chat.VERSION, project=other
                ),
                other,
            ),
            (
                lambda: self.make_repository(
                    version="0.0.1", project=self.project
                ),
                "0.0.1",
            ),
        ):
            make()
            before = sorted(os.listdir(repository))
            self.assertIn(reason, self.bad("init"))
            self.assertEqual(sorted(os.listdir(repository)), before)
            self.assertFalse(os.path.lexists(self.meta()))
            shutil.rmtree(repository)
        with open(repository, "w") as file:
            file.write("Kept.\n")
        self.assertIn("NAME", self.bad("init"))
        self.assertFalse(os.path.lexists(self.meta()))

    def test_refuses_while_another_is_at_work(self) -> None:
        os.makedirs(self.repositories)
        descriptor = os.open(
            os.path.join(self.repositories, repo_chat.user_repository.LOCK),
            os.O_RDWR | os.O_CREAT,
            0o600,
        )
        self.addCleanup(os.close, descriptor)
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        self.assertIn("try again", self.bad("init"))
        self.assertFalse(os.path.lexists(self.meta()))

    def test_a_failure_leaves_no_repository(self) -> None:
        directory = self.path("bin")
        os.mkdir(directory)
        git = os.path.join(directory, "git")
        with open(git, "w") as file:
            file.write(FAILING_GIT.format(git=shutil.which("git")))
        os.chmod(git, 0o755)
        os.environ["PATH"] = directory + os.pathsep + os.environ["PATH"]
        code, out, err = self.command("init")
        # After the first line, which comes before any change.
        self.assertEqual((code, out), (2, self.first_line()))
        self.assertIn("planned failure", err)
        self.assertEqual(
            os.listdir(self.repositories), [repo_chat.user_repository.LOCK]
        )
        self.assertFalse(os.path.lexists(self.meta()))

    def test_ignores_variables_naming_another_repository(self) -> None:
        decoy = self.path("decoy")
        self.git(self.root, "init", "-q", decoy)
        variables = {
            "GIT_DIR": os.path.join(decoy, ".git"),
            "GIT_WORK_TREE": decoy,
            "GIT_INDEX_FILE": os.path.join(decoy, ".git", "index"),
        }
        os.environ.update(variables)
        self.ok("init")
        for name in variables:
            del os.environ[name]
        self.assertEqual(
            self.keys(self.repository_path())["project"], self.project
        )
        self.assertEqual(self.keys(os.path.join(decoy, ".git")), {})
        self.assertEqual(self.git(decoy, "rev-list", "--all"), "")

    def test_works_with_safe_bare_repository_explicit(self) -> None:
        with self.explicit_bare_repositories():
            self.ok("init")
            self.assertIn("Nothing to repair", self.ok("init"))
        self.assertEqual(
            self.keys(self.repository_path())["project"], self.project
        )
