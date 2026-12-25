# responsibility: The courier against hostile mailboxes.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import fcntl
import os
import shutil
import unittest.mock

from typing import Any

# Internal modules.
import mailroom.common
import mailroom.files

from . import base


class CourierTest(base.MailroomTest):
    def refused(self, reason: str, project: str = "flipbot") -> None:
        before = len(self.files(project, "new"))
        out = self.ok("planner", "deliver")
        self.assertIn("refused", out)
        self.assertIn(reason, out)
        self.assertEqual(self.files(project, ".Outbox", "new"), [])
        self.assertEqual(len(self.files(project, "new")), before + 1)
        listed = self.ok(project, "list")
        self.assertIn("courier@agents.invalid", listed)
        for entry in os.listdir(self.box(project, "cur")):
            os.unlink(self.box(project, "cur", entry))

    def test_sender_is_stamped(self) -> None:
        self.plant(
            self.message(
                "From: planner@agents.invalid\nSender: planner\n"
                "Reply-To: evil@example.com\nX-Evil: 1\n"
            )
        )
        self.ok("planner", "deliver")
        (name,) = self.files("planner", "new")
        with open(self.box("planner", "new", name)) as file:
            text = file.read()
        self.assertIn("From: flipbot@agents.invalid\n", text)
        self.assertNotIn("evil", text.lower())
        self.assertNotIn("Sender", text)

    def test_hint_does_not_choose_the_sender(self) -> None:
        with open(self.box("flipbot", mailroom.common.HINT), "w") as file:
            file.write("planner\n")
        self.send("flipbot", "planner")
        self.ok("planner", "deliver")
        (name,) = self.files("planner", "new")
        with open(self.box("planner", "new", name)) as file:
            self.assertIn("From: flipbot@", file.read())

    def test_routes(self) -> None:
        os.mkdir(self.path("other"))
        self.ok("other", "init")
        for sender, to in (
            ("flipbot", "other"),
            ("flipbot", "flipbot"),
            ("planner", "planner"),
            ("flipbot", "courier"),
        ):
            self.send(sender, to)
            self.refused("only between", sender)
        self.send("planner", "nobody")
        self.refused("no mailbox", "planner")

    def test_bad_messages(self) -> None:
        wrong = (
            (b"", "recipient"),
            (b"\xff\xfe\x00", ""),
            (self.message("To: planner\n"), "twice"),
            (self.message("Cc: other@agents.invalid\n"), "several"),
            (self.message(to="planner@agents.invalid, other"), "one"),
            (self.message(to="user@example.com, planner"), "one"),
            (self.message("Subject: a\x1b[2J\n"), "control"),
            (self.message("Subject: =?utf-8?b?YQpCY2M6IHg=?=\n"), "control"),
            (self.message("Subject: =?nope?q?x?=\n"), "malformed"),
            (self.message("Agent-Type: boss\n"), "Agent-Type"),
            (self.message("References: <a b>\n"), "References"),
            (self.message("Content-Type: text/html\n"), "plain"),
            (self.message("Content-Type: text/plain; charset=x\n"), "UTF-8"),
            (self.message("Subject: " + "x" * 3000 + "\n"), "over"),
            (self.message(body="a\0b"), "NUL"),
            (self.message(body=""), "empty"),
            (self.message(body="x" * (mailroom.common.MAX_BODY + 1)), "over"),
            (
                self.message(body="x" * (mailroom.common.MAX_MESSAGE + 1)),
                "over",
            ),
            (b"To: planner@agents.invalid\n\nx\n", "Message-ID"),
        )
        for data, reason in wrong:
            with self.subTest(data=data[:80]):
                self.plant(data)
                self.refused(reason)
        self.assertEqual(self.all_mail("planner"), [])

    def test_garbage_never_stops_delivery(self) -> None:
        base = self.send("flipbot", "planner")
        path = self.box("flipbot", ".Outbox", "new", base)
        with open(path, "rb") as file:
            data = file.read()
        for position in range(0, len(data), 3):
            broken = data[:position] + b"\xff\n" + data[position + 1 :]
            self.plant(broken, "b{}".format(position))
        self.ok("planner", "deliver")
        self.assertEqual(self.files("flipbot", ".Outbox", "new"), [])
        self.assertIn(base, self.files("planner", "new"))

    def test_special_files_are_moved_unopened(self) -> None:
        outbox = self.box("flipbot", ".Outbox", "new")
        secret = self.path("secret")
        with open(secret, "wb") as file:
            file.write(self.message(body="SECRET"))
        os.symlink(secret, os.path.join(outbox, "link"))
        self.refused("regular")
        os.symlink("/nowhere", os.path.join(outbox, "dangling"))
        self.refused("regular")
        os.mkfifo(os.path.join(outbox, "fifo"))
        self.refused("regular")
        os.mkdir(os.path.join(outbox, "directory"))
        self.refused("regular")
        self.assertTrue(
            os.path.islink(self.box("flipbot", ".Refused", "cur", "link:2,S"))
        )
        self.assertEqual(self.all_mail("planner"), [])

    def test_odd_names(self) -> None:
        for name in ("x" * 255, "a\nb\tc", "\udcff", ":2,S"):
            with self.subTest(name=name):
                self.plant(b"", name)
                self.refused("")
        with open(self.path("home", "log", "deliveries.tsv")) as file:
            for line in file.read().splitlines():
                self.assertEqual(line.count("\t"), 6)

    def test_planted_folder_symlinks(self) -> None:
        victim = self.path("victim")
        for part in ("tmp", "new", "cur"):
            os.makedirs(os.path.join(victim, part))
        places = [(part,) for part in ("tmp", "new", "cur")]
        for folder in (".Outbox", ".Sent", ".Refused", ".Archive"):
            places.append((folder,))
            places += [(folder, part) for part in ("tmp", "new", "cur")]
        self.send("planner", "flipbot")
        for parts in places:
            with self.subTest(parts=parts):
                path = self.box("flipbot", *parts)
                os.rename(path, self.path("aside"))
                os.symlink(os.path.join(victim, *parts[1:]), path)
                code, _, err = self.command("planner", "deliver")
                self.assertEqual(code, 1)
                self.assertIn("flipbot", err)
                os.unlink(path)
                os.rename(self.path("aside"), path)
        for part in ("tmp", "new", "cur"):
            self.assertEqual(os.listdir(os.path.join(victim, part)), [])
        # Nothing was lost meanwhile.
        self.ok("planner", "deliver")
        self.assertEqual(len(self.all_mail("flipbot")), 1)

    def test_planted_mailbox_path(self) -> None:
        self.send("planner", "flipbot")
        for depth in range(1, len(base.MAILDIR) + 1):
            path = self.path("flipbot", *base.MAILDIR[:depth])
            os.rename(path, self.path("aside"))
            os.symlink(self.path("aside"), path)
            code, _, err = self.command("planner", "deliver")
            self.assertEqual(code, 1)
            self.assertIn("flipbot", err)
            os.unlink(path)
            os.rename(self.path("aside"), path)
        self.assertEqual(self.all_mail("flipbot"), [])

    def test_planted_temporary_symlink(self) -> None:
        victim = self.path("victim")
        base = self.send()
        os.symlink(victim, self.box("flipbot", "tmp", "courier-" + base))
        self.ok("planner", "deliver")
        self.assertFalse(os.path.lexists(victim))
        self.assertEqual(self.files("flipbot", "new"), [base])

    def test_temporary_planted_after_cleanup(self) -> None:
        victim = self.path("victim")
        with open(victim, "w") as file:
            file.write("keep")
        base = self.send()
        tmp = self.box("flipbot", "tmp", "courier-" + base)
        create = mailroom.files.create_file

        def plant(directory: int, name: str, data: bytes) -> None:
            os.symlink(victim, tmp)
            create(directory, name, data)

        with unittest.mock.patch("mailroom.files.create_file", plant):
            self.assertEqual(self.command("planner", "deliver")[0], 1)
        with open(victim) as file:
            self.assertEqual(file.read(), "keep")
        self.ok("planner", "deliver")
        self.assertEqual(self.files("flipbot", "new"), [base])

    def test_temporary_swapped_for_symlink_before_link(self) -> None:
        secret = self.path("secret")
        with open(secret, "w") as file:
            file.write("SECRET")
        base = self.send()
        tmp = self.box("flipbot", "tmp", "courier-" + base)
        link = os.link

        def swap(*arguments: Any, **options: Any) -> None:
            os.unlink(tmp)
            os.symlink(secret, tmp)
            link(*arguments, **options)

        with unittest.mock.patch("os.link", swap):
            self.ok("planner", "deliver")
        # The symlink was placed, not a hard link to its target.
        self.assertEqual(os.stat(secret).st_nlink, 1)
        self.assertTrue(os.path.islink(self.box("flipbot", "new", base)))
        self.assertNotIn("SECRET", self.ok("flipbot", "list"))

    def test_taken_name_is_not_overwritten(self) -> None:
        base = self.send()
        with open(self.box("flipbot", "new", base), "w") as file:
            file.write("mine")
        self.assertEqual(self.command("planner", "deliver")[0], 1)
        with open(self.box("flipbot", "new", base)) as file:
            self.assertEqual(file.read(), "mine")
        self.assertEqual(self.files("planner", ".Outbox", "new"), [base])

    def test_bad_registrations(self) -> None:
        maildirs = self.path("home", "maildirs")
        os.mkdir(os.path.join(maildirs, "dir"))
        os.symlink(
            "../x/.boni/mailroom/maildir", os.path.join(maildirs, "relative")
        )
        os.symlink(self.root, os.path.join(maildirs, "wrong"))
        os.symlink(self.box("gone"), os.path.join(maildirs, "gone"))
        os.symlink(self.box("planner"), os.path.join(maildirs, "zz"))
        base = self.send()
        code, _, err = self.command("planner", "deliver")
        self.assertEqual(code, 1)
        for name in ("dir", "relative", "wrong", "gone", "zz"):
            self.assertIn(name, err)
        self.assertEqual(self.files("flipbot", "new"), [base])
        self.assertFalse(os.path.exists(self.path("gone")))

    def test_old_registration_cannot_redirect_delivery(self) -> None:
        link = self.path("home", "maildirs", "flipbot")
        os.unlink(link)
        os.symlink(self.path("flipbot", ".meta", "maildir"), link)
        name = self.send()
        code, _, error = self.command("planner", "deliver")
        self.assertEqual(code, 1)
        self.assertIn("<project>/.boni/mailroom/maildir", error)
        self.assertEqual(self.files("planner", ".Outbox", "new"), [name])
        self.assertEqual(self.all_mail("flipbot"), [])
        self.bad("flipbot", "init")
        os.unlink(link)
        self.ok("flipbot", "init")
        self.ok("planner", "deliver")
        self.assertEqual(self.all_mail("flipbot"), [name])

    def test_recipient_unusable_keeps_mail_queued(self) -> None:
        base = self.send()
        shutil.rmtree(self.box("flipbot"))
        self.assertEqual(self.command("planner", "deliver")[0], 1)
        self.assertEqual(self.files("planner", ".Outbox", "new"), [base])
        self.ok("flipbot", "init")
        self.ok("planner", "deliver")
        self.assertEqual(self.files("flipbot", "new"), [base])

    def test_one_pass_at_a_time(self) -> None:
        with open(self.path("home", "lock"), "w") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            self.assertIn("another", self.bad("planner", "deliver"))

    def test_senders_cannot_suppress_each_other(self) -> None:
        os.mkdir(self.path("other"))
        self.ok("other", "init")
        self.plant(self.message(body="one"), project="flipbot")
        self.plant(self.message(body="two"), project="other")
        self.ok("planner", "deliver")
        self.assertEqual(len(self.files("planner", "new")), 2)

    def test_cut_off_log_line(self) -> None:
        base = self.send()
        log = self.path("home", "log", "deliveries.tsv")
        with open(log, "wb") as file:
            file.write(b"2026\tdone\tplanner\tflipbot\t" + base.encode())
        self.ok("planner", "deliver")
        self.assertEqual(self.files("flipbot", "new"), [base])
        with open(log) as text:
            lines = text.read().splitlines()
        self.assertEqual([line.count("\t") for line in lines], [6, 6])
