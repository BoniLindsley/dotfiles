# responsibility: Host home selection shared by mailroom and amail.

# Standard libraries.
import fcntl
import os
import subprocess
import unittest.mock

# Internal modules.
import mailroom.host

from . import base


class HomeTest(base.MailroomTest):
    def setUp(self) -> None:
        super().setUp()
        del os.environ["MAILROOM_HOME"]
        os.environ.pop("XDG_DATA_HOME", None)
        self.default = self.path(".local", "share", "boni", "mailroom")
        self.old = self.path(".local", "share", "mailroom")

    def call(self, project: str, program: str, *arguments: str) -> str:
        result = subprocess.run(
            [os.path.join(base.SKILL, "bin", program)] + list(arguments),
            cwd=self.path(project),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual((result.returncode, result.stderr), (0, b""))
        return result.stdout.decode("utf-8")

    def test_launchers_share_the_default_and_delivery_history(self) -> None:
        self.call("planner", "mailroom", "init")
        self.call("flipbot", "amail", "--init")
        self.call("planner", "mailroom", "init", "--user")
        links = os.path.join(self.default, "maildirs")
        for project in ("planner", "flipbot"):
            self.assertEqual(
                os.readlink(os.path.join(links, project)), self.box(project)
            )
        self.assertEqual(os.readlink(os.path.join(links, "user")), "../user")

        name = self.send()
        self.call("planner", "amail", "--deliver")
        os.rename(
            self.box("planner", ".Sent", "cur", name + ":2,S"),
            self.box("planner", ".Outbox", "new", name),
        )
        self.assertIn("before", self.call("flipbot", "mailroom", "deliver"))
        self.assertEqual(self.all_mail("flipbot"), [name])
        with open(os.path.join(self.default, "log", "deliveries.tsv")) as log:
            events = [line.split("\t")[1] for line in log]
        self.assertEqual(events, ["start", "done", "repeat"])
        self.assertFalse(os.path.lexists(self.old))

    def test_absolute_data_home_and_empty_override(self) -> None:
        os.environ["MAILROOM_HOME"] = ""
        os.environ["XDG_DATA_HOME"] = self.path("data")
        self.call("planner", "amail", "--init")
        home = self.path("data", "boni", "mailroom")
        with open(os.path.join(home, "lock")) as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertIn("another", self.bad("flipbot", "deliver"))
            self.assertIn("another", self.bad("flipbot", "init", "--user"))
        self.assertFalse(os.path.exists(self.path(".local")))

    def test_empty_data_home_and_dangling_old_link(self) -> None:
        os.environ["XDG_DATA_HOME"] = ""
        os.makedirs(os.path.dirname(self.old))
        os.symlink("missing", self.old)
        self.ok("planner", "init")
        self.assertTrue(os.path.isfile(os.path.join(self.default, "lock")))
        self.assertEqual(os.readlink(self.old), "missing")

    def test_relative_data_home_warns_only_without_override(self) -> None:
        os.environ["XDG_DATA_HOME"] = "relative"
        os.environ["MAILROOM_HOME"] = "../chosen"
        self.ok("planner", "init")
        self.assertEqual(mailroom.host.mailroom_home(), self.path("chosen"))
        self.assertTrue(os.path.isfile(self.path("chosen", "lock")))
        del os.environ["MAILROOM_HOME"]
        code, _, err = self.command("flipbot", "deliver")
        self.assertEqual(code, 0)
        self.assertIn("XDG_DATA_HOME", err)
        self.assertTrue(os.path.isfile(os.path.join(self.default, "lock")))
        self.assertFalse(os.path.exists(self.path("flipbot", "relative")))

    def test_old_home_only_by_explicit_override(self) -> None:
        os.environ["MAILROOM_HOME"] = self.old
        os.environ["XDG_DATA_HOME"] = self.path("data")
        self.call("planner", "mailroom", "init", "--user")
        outbox = os.path.join(self.old, "user", ".Outbox", "new")
        with open(os.path.join(outbox, "queued"), "wb") as file:
            file.write(self.message())
        del os.environ["MAILROOM_HOME"]
        del os.environ["XDG_DATA_HOME"]
        self.call("planner", "amail", "--deliver")
        self.assertEqual(os.listdir(outbox), ["queued"])
        self.assertTrue(os.path.isfile(os.path.join(self.default, "lock")))
        self.assertFalse(os.path.exists(self.path("data")))

    def test_resolution_needs_no_filesystem_probes(self) -> None:
        with unittest.mock.patch("os.stat", side_effect=AssertionError):
            with unittest.mock.patch("os.lstat", side_effect=AssertionError):
                self.assertEqual(mailroom.host.mailroom_home(), self.default)

    def test_project_commands_need_no_host_home(self) -> None:
        with unittest.mock.patch(
            "mailroom.host.mailroom_home", side_effect=AssertionError
        ):
            name = self.send()
            self.assertIn("queued", self.ok("planner", "status", name))
            self.ok("flipbot", "list")
        self.assertFalse(os.path.exists(self.path(".local")))
