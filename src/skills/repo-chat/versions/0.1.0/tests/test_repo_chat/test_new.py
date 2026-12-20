# responsibility: `new` starts a session on a branch of the agent's repository,
# |- refusing a name in use, and a user link or repository not of the chat's.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import subprocess
import time
import unittest.mock

# Internal modules.
from . import base

SESSION = "first-question-" + base.TODAY


class NewTest(base.ChatTest):
    def setUp(self) -> None:
        super().setUp()
        self.ok("init")
        self.fix_clock()

    def test_starts_a_session_from_the_user_main(self) -> None:
        self.assertEqual(self.ok("new", "first-question"), SESSION + "\n")
        self.assertEqual(
            self.agent_git("rev-parse", "chat/" + SESSION),
            self.git(self.repository_path(), "rev-parse", "main"),
        )

    def test_names_the_session_by_the_date_in_utc(self) -> None:
        self.addCleanup(time.tzset)
        patch = unittest.mock.patch.dict(os.environ, {"TZ": "UTC-14"})
        patch.start()
        self.addCleanup(patch.stop)
        time.tzset()
        self.assertEqual(
            time.strftime("%Y-%m-%d", time.localtime(base.NOW)), "2026-12-20"
        )
        self.assertEqual(self.ok("new", "late"), "late-" + base.TODAY + "\n")

    def test_keeps_sessions_in_a_bare_repository_of_its_own(self) -> None:
        # Found by searching up from .meta/repo-chat/agent,
        # the project's repository would take the agent's branches.
        subprocess.check_call(["git", "init", "-q", self.project])
        self.ok("new", "first-question")
        self.assertEqual(
            self.agent_git("rev-parse", "--is-bare-repository"), "true"
        )
        self.assertEqual(self.git(self.project, "for-each-ref"), "")

    def test_makes_a_missing_agent_directory(self) -> None:
        os.rmdir(self.chat("agent"))
        self.ok("new", "first-question")
        self.assert_private_directory(self.chat("agent"))
        self.agent_git("rev-parse", "chat/" + SESSION)

    def test_takes_slugs_of_up_to_63_characters(self) -> None:
        self.ok("new", "a")
        self.ok("new", "0-" + "b" * 61)

    def test_refuses_a_slug_of_another_form(self) -> None:
        for slug in ("", "Capital", "-first", "two words", "a/b", "a.b"):
            with self.subTest(slug=slug):
                err = self.bad("new", "--", slug)
                self.assertIn("cannot name a session", err)
        self.assertIn("cannot name a session", self.bad("new", "c" * 64))
        self.assertEqual(os.listdir(self.chat("agent")), [])

    def test_refuses_a_session_in_use(self) -> None:
        self.ok("new", "first-question")
        start = self.agent_git("rev-parse", "chat/" + SESSION)
        err = self.bad("new", "first-question")
        self.assertIn(SESSION + " is in use", err)
        self.assertEqual(self.agent_git("rev-parse", "chat/" + SESSION), start)

    def test_refuses_a_session_the_user_has(self) -> None:
        self.git(self.repository_path(), "branch", "chat/" + SESSION)
        self.assertIn(
            SESSION + " is in use", self.bad("new", "first-question")
        )
        self.assertEqual(
            self.agent_git("for-each-ref", "--format=%(refname)"),
            "refs/remotes/user/chat/{}\nrefs/remotes/user/main".format(
                SESSION
            ),
        )

    def test_refuses_a_session_with_a_bundle_waiting(self) -> None:
        with open(self.chat("bundles", SESSION + ".bundle"), "wb"):
            pass
        self.assertIn(
            SESSION + " is in use", self.bad("new", "first-question")
        )

    def test_refuses_an_agent_directory_holding_something_else(self) -> None:
        with open(self.chat("agent", "notes.md"), "w") as file:
            file.write("Mine.\n")
        err = self.bad("new", "first-question")
        self.assertIn(".meta/repo-chat/agent is not", err)
        self.assertEqual(os.listdir(self.chat("agent")), ["notes.md"])

    def test_needs_the_user_link(self) -> None:
        os.unlink(self.chat("user"))
        err = self.bad("new", "first-question")
        self.assertIn("ask the user to run `repo-chat init`", err)
        self.assertEqual(os.listdir(self.chat("agent")), [])

    def test_refuses_a_link_of_another_form(self) -> None:
        os.unlink(self.chat("user"))
        # The repository, by another path.
        os.symlink(self.repository_path() + "/.", self.chat("user"))
        err = self.bad("new", "first-question")
        self.assertIn("ask the user to run `repo-chat init`", err)

    def test_refuses_a_repository_of_another_project(self) -> None:
        self.set_key(self.repository_path(), "project", self.path("elsewhere"))
        err = self.bad("new", "first-question")
        self.assertIn("is not the repository of " + self.project, err)

    def test_works_with_safe_bare_repository_explicit(self) -> None:
        with self.explicit_bare_repositories():
            self.ok("new", "first-question")
        self.agent_git("rev-parse", "chat/" + SESSION)

    def test_refuses_a_repository_of_another_version(self) -> None:
        self.set_key(self.repository_path(), "version", "0.0.9")
        err = self.bad("new", "first-question")
        self.assertIn("is of repo-chat 0.0.9", err)
