# responsibility: The user's mailbox in the mailroom home,
# out of agents' reach, and mail between the user and any agent.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import shutil
import stat

from typing import List

# Internal modules.
from . import base


class UserTest(base.MailroomTest):
    def setUp(self) -> None:
        super().setUp()
        self.ok("planner", "init", "--user")

    def user_box(self, *parts: str) -> str:
        return self.path("home", "user", *parts)

    def user_files(self, *parts: str) -> List[str]:
        return sorted(os.listdir(self.user_box(*parts)))

    def plant_from_user(
        self, to: str = "flipbot", message_id: str = "<x@y>"
    ) -> None:
        path = self.user_box(".Outbox", "new", "from-client")
        data = self.message(to=to).replace(b"<x@y>", message_id.encode())
        with open(path, "wb") as file:
            file.write(data)

    def test_init_makes_a_private_maildir_linked_relatively(self) -> None:
        link = self.path("home", "maildirs", "user")
        self.assertEqual(os.readlink(link), "../user")
        for folder in ("", ".Outbox", ".Sent", ".Refused", ".Archive"):
            for part in ("tmp", "new", "cur"):
                self.assertTrue(os.path.isdir(self.user_box(folder, part)))
        mode = os.stat(self.user_box()).st_mode
        self.assertEqual(stat.S_IMODE(mode), 0o700)

    def test_init_repairs_and_keeps_mail(self) -> None:
        base = self.send("flipbot", "user")
        self.ok("planner", "deliver")
        shutil.rmtree(self.user_box(".Sent"))
        os.unlink(self.path("home", "maildirs", "user"))
        os.mkdir(self.path("elsewhere"))
        self.ok("elsewhere", "init", "--user")
        self.assertEqual(self.user_files("new"), [base])
        self.assertTrue(os.path.isdir(self.user_box(".Sent", "cur")))

    def test_init_refuses_another_link(self) -> None:
        link = self.path("home", "maildirs", "user")
        os.unlink(link)
        os.symlink(self.box("flipbot"), link)
        self.assertIn("remove it", self.bad("planner", "init", "--user"))
        self.assertEqual(os.readlink(link), self.box("flipbot"))

    def test_init_user_takes_no_name(self) -> None:
        self.assertIn("--user", self.bad("planner", "init", "--user", "x"))

    def test_no_project_is_named_user(self) -> None:
        os.mkdir(self.path("user"))
        self.assertIn("user", self.bad("user", "init"))
        self.assertIn("user", self.bad("flipbot", "init", "user"))

    def test_agents_mail_the_user(self) -> None:
        for sender in ("flipbot", "planner"):
            base = self.send(sender, "user")
            self.ok("planner", "deliver")
            self.assertIn(base, self.user_files("new"))
            with open(self.user_box("new", base)) as file:
                text = file.read()
            self.assertIn("From: {}@agents.invalid\n".format(sender), text)
            self.assertIn("To: user@agents.invalid\n", text)

    def test_the_user_mails_any_agent(self) -> None:
        for recipient in ("flipbot", "planner"):
            self.plant_from_user(recipient, "<{}@y>".format(recipient))
            self.ok("planner", "deliver")
            self.assertEqual(self.user_files(".Outbox", "new"), [])
            (name,) = self.files(recipient, "new")
            with open(self.box(recipient, "new", name)) as file:
                self.assertIn("From: user@agents.invalid\n", file.read())
            os.unlink(self.box(recipient, "new", name))
        self.assertEqual(len(self.user_files(".Sent", "cur")), 2)

    def test_agents_reply_to_the_user(self) -> None:
        self.plant_from_user()
        self.ok("planner", "deliver")
        (name,) = self.files("flipbot", "new")
        self.ok("flipbot", "reply", name, body="Done.\n")
        self.ok("planner", "deliver")
        (answer,) = self.user_files("new")
        with open(self.user_box("new", answer)) as file:
            self.assertIn("In-Reply-To: <x@y>\n", file.read())

    def test_the_user_cannot_mail_the_user(self) -> None:
        self.plant_from_user("user")
        out = self.ok("planner", "deliver")
        self.assertIn("refused", out)
        self.assertEqual(len(self.user_files(".Refused", "cur")), 1)
        (notice,) = self.user_files("new")
        with open(self.user_box("new", notice)) as file:
            self.assertIn("From: courier@agents.invalid\n", file.read())

    def test_projects_still_cannot_mail_each_other(self) -> None:
        os.mkdir(self.path("other"))
        self.ok("other", "init")
        self.send("flipbot", "other")
        self.assertIn("refused", self.ok("planner", "deliver"))
        self.assertEqual(self.files("other", "new"), [])

    def test_only_the_relative_link_names_the_user(self) -> None:
        link = self.path("home", "maildirs", "user")
        os.unlink(link)
        os.symlink(self.box("flipbot"), link)
        code, _, err = self.command("planner", "deliver")
        self.assertEqual(code, 1)
        self.assertIn("../user", err)
        base = self.send("flipbot", "user")
        self.assertEqual(self.command("planner", "deliver")[0], 1)
        self.assertEqual(self.files("flipbot", ".Outbox", "new"), [base])

    def test_planted_user_directory_symlink_is_refused(self) -> None:
        shutil.rmtree(self.user_box())
        os.symlink(self.box("flipbot"), self.user_box())
        base = self.send("flipbot", "user")
        code, _, err = self.command("planner", "deliver")
        self.assertEqual(code, 1)
        self.assertIn("init --user", err)
        self.assertEqual(self.files("flipbot", ".Outbox", "new"), [base])
        self.assertEqual(self.files("flipbot", "new"), [])

    def test_missing_user_mailbox_keeps_mail_queued(self) -> None:
        shutil.rmtree(self.user_box())
        base = self.send("flipbot", "user")
        code, _, err = self.command("planner", "deliver")
        self.assertEqual(code, 1)
        self.assertIn("init --user", err)
        self.assertEqual(self.files("flipbot", ".Outbox", "new"), [base])
        self.ok("planner", "init", "--user")
        self.ok("planner", "deliver")
        self.assertEqual(self.user_files("new"), [base])
