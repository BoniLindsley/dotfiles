# responsibility: Agent commands in a container,
# where the user's repository must be mounted read-only.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import types
import unittest.mock

from typing import Any

# Internal modules.
from . import base

SESSION = base.SESSION
BRANCH = base.BRANCH


class ContainerTest(base.SessionTest):
    def setUp(self) -> None:
        # Set up on the host, as init refuses to run in a container.
        super().setUp()
        self.container = True

    def mount_read_only(self) -> None:
        """Have the user's repository look mounted read-only,
        as tests cannot mount it so."""
        statvfs = os.statvfs

        def fake(path: Any) -> Any:
            result = statvfs(path)
            if path != self.user:
                return result
            return types.SimpleNamespace(f_flag=result.f_flag | os.ST_RDONLY)

        patch = unittest.mock.patch("os.statvfs", fake)
        patch.start()
        self.addCleanup(patch.stop)

    def branches(self) -> str:
        return self.agent_git("for-each-ref", "--format=%(refname)")

    def test_works_with_the_repository_mounted_read_only(self) -> None:
        self.mount_read_only()
        self.ok("send", SESSION, self.message("Hello.\n"))
        self.assertEqual(self.agent_git("rev-parse", BRANCH + "^"), self.start)
        self.assertEqual(
            self.ok("new", "second-question"),
            "second-question-" + base.TODAY + "\n",
        )
        self.assertIn(
            "the agent's message is not delivered yet",
            self.ok("read", SESSION),
        )

    def test_refuses_a_writable_repository(self) -> None:
        branches = self.branches()
        for arguments in (
            ("new", "second-question"),
            ("send", SESSION, self.message("Hello.\n")),
            ("read", SESSION),
        ):
            with self.subTest(command=arguments[0]):
                err = self.bad(*arguments)
                self.assertIn(
                    "{} is writable in this container".format(self.user), err
                )
                self.assertIn("mount it read-only", err)
        self.assertEqual(self.branches(), branches)
        self.assertEqual(self.tip(), self.start)
        self.assertEqual(os.listdir(self.chat("bundles")), [])

    def test_refuses_a_repository_not_mounted(self) -> None:
        os.rename(self.user, self.path("elsewhere.git"))
        err = self.bad("send", SESSION, self.message("Hello.\n"))
        self.assertIn("{} is not in this container".format(self.user), err)
        self.assertIn("run `repo-chat init` in the project", err)
        self.assertIn("start the container again", err)
        self.assertEqual(self.tip(), self.start)

    def test_does_not_check_the_mount_on_the_host(self) -> None:
        self.container = False
        self.ok("send", SESSION, self.message("Hello.\n"))
        self.assertEqual(self.agent_git("rev-parse", BRANCH + "^"), self.start)
