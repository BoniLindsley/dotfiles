# responsibility: Sending, reading and handling mail from end to end.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.

# Internal modules.
import mailroom.common

from . import base


class FlowTest(base.MailroomTest):
    def test_ambiguous_and_unknown_ids(self) -> None:
        for name in ("aa1", "aa2"):
            with open(self.box("flipbot", "cur", name + ":2,"), "wb") as file:
                file.write(self.message())
        self.assertIn("several", self.bad("flipbot", "read", "aa"))
        self.assertIn("no message", self.bad("flipbot", "read", "b"))

    def test_usage(self) -> None:
        for arguments in (
            [],
            ["send", "x"],
            ["send", "x", "a", "b"],
            ["list", "x"],
            ["list", "--key", "k"],
            ["send", "x", "a", "--ke", "k"],
            ["-s", "x", "a"],
            ["stat"],
        ):
            self.assertIn("usage", self.bad("planner", *arguments))

    def test_bodies_refused_when_sending(self) -> None:
        for body in ("", " \n", "a\0b", "x" * (mailroom.common.MAX_BODY + 1)):
            self.bad("planner", "send", "x", "flipbot", body=body)
        self.bad("planner", "send", "x\ny: z", "flipbot", body="x")
        self.assertEqual(self.files("planner", ".Outbox", "new"), [])

    def test_display_is_safe(self) -> None:
        data = self.message("Subject: a\x1b[2J\n", "x\x1b]0;y\x07\u202ez\n")
        with open(self.box("flipbot", "new", "hand"), "wb") as file:
            file.write(data)
        for option in (["list"], ["read", "hand"]):
            shown = self.ok("flipbot", *option)
            for character in "\x1b\x07\u202e":
                self.assertNotIn(character, shown)

    def test_attachments_are_listed(self) -> None:
        data = (
            b"To: x\nMIME-Version: 1.0\n"
            b"Content-Type: multipart/mixed; boundary=B\n\n"
            b"--B\nContent-Type: text/plain\n\nhello\n"
            b"--B\nContent-Type: application/zip; name=evil.zip\n\nSECRET\n"
            b"--B--\n"
        )
        with open(self.box("flipbot", "new", "hand"), "wb") as file:
            file.write(data)
        shown = self.ok("flipbot", "read", "hand")
        self.assertIn(" | hello", shown)
        self.assertIn("evil.zip", shown)
        self.assertNotIn("SECRET", shown)
