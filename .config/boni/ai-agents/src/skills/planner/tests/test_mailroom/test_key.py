# responsibility: --key sends a message once.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os

# Internal modules.
from . import base


class KeyTest(base.MailroomTest):
    def test_same_text_is_sent_once(self) -> None:
        first = self.send("planner", "flipbot", "--key", "OR-D012")
        self.assertEqual(
            self.send("planner", "flipbot", "--key", "OR-D012"), first
        )
        self.assertEqual(self.files("planner", ".Outbox", "new"), [first])
        self.ok("planner", "deliver")
        self.send("planner", "flipbot", "--key", "OR-D012")
        self.assertEqual(self.files("planner", ".Outbox", "new"), [])

    def test_other_text_fails(self) -> None:
        self.send("planner", "flipbot", "--key", "k")
        arguments = ("send", "Task", "flipbot", "--key", "k")
        self.assertIn("key", self.bad("planner", *arguments, body="Other."))
        self.ok("planner", "deliver")
        self.assertIn("key", self.bad("planner", *arguments, body="Other."))

    def test_lost_sent_folder(self) -> None:
        base = self.send("planner", "flipbot", "--key", "k")
        self.ok("planner", "deliver")
        os.unlink(self.box("planner", ".Sent", "cur", base + ":2,S"))
        self.send("planner", "flipbot", "--key", "k")
        self.assertIn("before", self.ok("planner", "deliver"))
        self.assertEqual(len(self.all_mail("flipbot")), 1)
        os.unlink(self.box("planner", ".Sent", "cur", base + ":2,S"))
        arguments = ("send", "Task", "flipbot", "--key", "k")
        self.ok("planner", *arguments, body="Other.")
        self.assertIn("other text", self.ok("planner", "deliver"))
        self.assertEqual(len(self.all_mail("flipbot")), 1)

    def test_refused_key_can_be_reused(self) -> None:
        for count in (1, 2):
            base = self.send("flipbot", "nobody", "--key", "k")
            self.assertIn("refused", self.ok("planner", "deliver"))
            # Each refusal is reported.
            self.assertEqual(len(self.files("flipbot", "new")), count)
            self.assertEqual(
                len(self.files("flipbot", ".Refused", "cur")), count
            )
        self.assertIn("refused", self.ok("flipbot", "status", base))
        os.mkdir(self.path("nobody"))
        self.assertTrue(self.send("flipbot", "nobody", "--key", "k"))
        self.assertIn("queued", self.ok("flipbot", "status", base))
