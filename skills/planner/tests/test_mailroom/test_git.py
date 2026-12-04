# responsibility: Mail tracked by git stops sending; the host runs no git.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import shutil
import subprocess
import unittest

# Internal modules.
import mailroom.common

from . import base


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class GitTest(base.MailroomTest):
    def git(self, *arguments: str) -> None:
        subprocess.check_call(
            ["git", "-C", self.path("flipbot")] + list(arguments),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def test_tracked_mail_stops_sending(self) -> None:
        self.git("init")
        self.send("flipbot", "planner")
        self.git("add", "-f", ".meta/maildir/" + mailroom.common.HINT)
        arguments = ("send", "x", "planner")
        self.assertIn("git rm", self.bad("flipbot", *arguments, body="x"))
        self.git("rm", "-r", "--cached", ".meta/maildir")
        self.send("flipbot", "planner")
