# responsibility: amail passes its options like mailx to the commands.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import subprocess
import sys

from typing import List

# Internal modules.
import mailroom.amail

from . import base

PROGRAM = os.path.join(base.SKILL, "bin", "amail")


class AmailTest(base.MailroomTest):
    """The mail of the other tests, through amail's options."""

    def setUp(self) -> None:
        super().setUp()
        # The mailboxes were made with mailroom; the rest uses amail.
        self.program = "amail"

    def main(self, argv: List[str]) -> int:
        if argv[0] == "amail":
            return mailroom.amail.main(argv)
        return super().main(argv)

    def send(
        self, project: str = "planner", to: str = "flipbot", *more: str
    ) -> str:
        arguments = ("-s", "Task", to) + more
        return self.ok(project, *arguments, body="Do it.\n").strip()

    def test_both_ways(self) -> None:
        base = self.send()
        self.assertIn("queued", self.ok("planner", "--status"))
        self.assertEqual(self.command("flipbot", "-e")[0], 1)
        self.ok("planner", "--deliver")
        self.assertIn("delivered", self.ok("planner", "--status", base))

        self.assertEqual(self.command("flipbot", "-e")[0], 0)
        self.assertIn("  new ", self.ok("flipbot", "-H"))
        self.assertIn("not opened", self.bad("flipbot", "--handled", base))
        shown = self.ok("flipbot", "--read", base[:6])
        self.assertIn(" | Do it.", shown)
        answer = self.ok("flipbot", "--reply", base, body="Done.").strip()
        self.ok("flipbot", "--handled", base)
        self.assertEqual(
            self.files("flipbot", ".Archive", "cur"), [base + ":2,S"]
        )
        self.assertEqual(self.command("flipbot", "-e")[0], 1)

        self.ok("planner", "--deliver")
        shown = self.ok("planner", "--read", answer)
        self.assertIn("Subject: Re: Task", shown)
        self.assertIn(" | Done.", shown)

    def test_key(self) -> None:
        first = self.send("planner", "flipbot", "--key", "k")
        self.assertEqual(self.send("planner", "flipbot", "--key", "k"), first)

    def test_init(self) -> None:
        os.mkdir(self.path("other"))
        self.ok("other", "--init", "another")
        self.assertEqual(
            os.readlink(self.path("home", "maildirs", "another")),
            self.box("other"),
        )
        self.assertIn("another", self.bad("other", "--init", "third"))

    def test_errors_name_amail(self) -> None:
        self.assertIn("amail: ", self.bad("flipbot", "--read", "nothing"))

    def test_usage(self) -> None:
        for arguments in (
            [],
            ["-s", "x"],
            ["-s", "x", "a", "b"],
            ["-H", "x"],
            ["-H", "--key", "k"],
            ["-t"],
            ["--stat"],
            ["-H", "-e"],
            ["send", "x", "a"],
        ):
            self.assertIn("usage", self.bad("planner", *arguments))

    def test_program(self) -> None:
        def call(project: str, *arguments: str, body: str = "") -> str:
            return subprocess.check_output(
                [sys.executable, "-B", PROGRAM] + list(arguments),
                input=body.encode("utf-8"),
                cwd=self.path(project),
            ).decode("utf-8")

        base = call("planner", "-s", "x", "flipbot", body="Hi.\n").strip()
        call("planner", "--deliver")
        self.assertIn(" | Hi.", call("flipbot", "--read", base))
