# responsibility: Mail tracked by git stops sending; the host runs no git.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import shutil
import subprocess
import unittest
import unittest.mock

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
        mailbox = ".boni/mailroom/maildir"
        self.git("add", "-f", mailbox + "/" + mailroom.common.HINT)
        arguments = ("send", "x", "planner")
        error = self.bad("flipbot", *arguments, body="x")
        self.assertIn("git rm -r --cached " + mailbox, error)
        self.assertIn("exclude /.boni/mailroom/ in .git/info/exclude", error)
        self.git("rm", "-r", "--cached", mailbox)
        self.send("flipbot", "planner")

    def test_suggested_exclusion_covers_only_mailroom(self) -> None:
        self.git("init")
        output = self.ok("flipbot", "init")
        rule = "/.boni/mailroom/"
        self.assertIn("exclude {} in .git/info/exclude".format(rule), output)
        exclude = self.path("flipbot", ".git", "info", "exclude")
        with open(exclude, "a") as file:
            file.write(rule + "\n")
        name = self.send("flipbot", "planner")
        self.git("check-ignore", "-q", ".boni/mailroom/settings")
        queued = self.box("flipbot", ".Outbox", "new", name)
        self.git("check-ignore", "-q", queued)
        with open(self.path("flipbot", ".boni", "other"), "w"):
            pass
        self.git("add", ".boni/other")

    def test_fsmonitor_is_not_run(self) -> None:
        ran = self.path("ran")
        hook = self.path("hook")
        with open(hook, "w") as file:
            file.write("#!/bin/sh\ntouch '{}'\n".format(ran))
        os.chmod(hook, 0o755)
        self.git("init")
        with open(self.path("flipbot", "f"), "w"):
            pass
        self.git("add", "f")
        self.git("config", "core.fsmonitor", hook)
        self.send("flipbot", "planner")
        self.ok("planner", "deliver")
        self.assertFalse(os.path.exists(ran))

    def test_host_runs_no_program(self) -> None:
        self.send()
        with unittest.mock.patch("subprocess.Popen") as popen:
            self.ok("planner", "deliver")
            self.ok("flipbot", "init")
        popen.assert_not_called()
