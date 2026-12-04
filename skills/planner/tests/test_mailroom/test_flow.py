# responsibility: Sending, reading and handling mail from end to end.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os

# Internal modules.
import mailroom.common

from . import base


class FlowTest(base.MailroomTest):
    def test_both_ways(self) -> None:
        base = self.send()
        self.assertIn("queued", self.ok("planner", "status"))
        self.assertEqual(self.command("flipbot", "check")[0], 1)
        self.ok("planner", "deliver")
        self.assertIn("delivered", self.ok("planner", "status", base))

        self.assertEqual(self.command("flipbot", "check")[0], 0)
        self.assertEqual(self.files("flipbot", "new"), [base])
        self.assertIn("  new ", self.ok("flipbot", "list"))
        self.assertEqual(self.files("flipbot", "cur"), [base + ":2,"])
        self.assertIn("  noticed ", self.ok("flipbot", "list"))
        self.assertIn("not opened", self.bad("flipbot", "handled", base))
        shown = self.ok("flipbot", "read", base[:6])
        self.assertIn("From: planner@agents.invalid", shown)
        self.assertIn(" | Do it.", shown)
        self.assertIn("  opened ", self.ok("flipbot", "list"))
        self.assertIn("opened before", self.ok("flipbot", "read", base))
        answer = self.ok("flipbot", "reply", base, body="Done.").strip()
        self.assertEqual(self.files("flipbot", "cur"), [base + ":2,S"])
        self.ok("flipbot", "handled", base)
        self.ok("flipbot", "handled", base)
        self.assertEqual(
            self.files("flipbot", ".Archive", "cur"), [base + ":2,S"]
        )
        self.assertEqual(self.command("flipbot", "check")[0], 1)

        self.ok("planner", "deliver")
        shown = self.ok("planner", "read", answer)
        self.assertIn("Subject: Re: Task", shown)
        self.assertIn("In-Reply-To: <", shown)
        self.assertIn(" | Done.", shown)

    def test_message_id_finds_mail(self) -> None:
        base = self.send()
        self.ok("planner", "deliver")
        shown = self.ok("flipbot", "read", base)
        identifier = shown.split("Message-ID: ")[1].split("\n")[0]
        self.assertIn(base, self.ok("flipbot", "read", identifier))

    def test_ambiguous_and_unknown_ids(self) -> None:
        for name in ("aa1", "aa2"):
            with open(self.box("flipbot", "cur", name + ":2,"), "wb") as file:
                file.write(self.message())
        self.assertIn("several", self.bad("flipbot", "read", "aa"))
        self.assertIn("no message", self.bad("flipbot", "read", "b"))

    def test_archive_is_configurable(self) -> None:
        os.environ["MAILROOM_ARCHIVE"] = ".Done"
        for name in ("planner", "flipbot"):
            self.ok(name, "init")
        base = self.send()
        self.ok("planner", "deliver")
        self.ok("flipbot", "read", base)
        self.ok("flipbot", "handled", base)
        self.assertEqual(len(self.files("flipbot", ".Done", "cur")), 1)
        os.environ["MAILROOM_ARCHIVE"] = ".Sent"
        self.assertIn("MAILROOM_ARCHIVE", self.bad("flipbot", "list"))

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

    def test_text_survives(self) -> None:
        body = "From me\n~!ls\n.\n\u00e9\u4e16\n> q\n\n  indented\n"
        subject = "S\u00fcbject " + "long " * 40
        base = self.ok(
            "planner", "send", subject, "flipbot", body=body
        ).strip()
        self.ok("planner", "deliver")
        with open(self.box("flipbot", "new", base), "rb") as file:
            data = file.read()
        self.assertTrue(data.endswith(body.encode("utf-8")))
        shown = self.ok("flipbot", "read", base)
        self.assertIn("Subject: " + subject.strip() + "\n", shown)
        self.assertIn("quoted | > q\n", shown)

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
