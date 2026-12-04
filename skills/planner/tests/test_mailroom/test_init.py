# responsibility: `init` makes and repairs mailboxes, refusing planted links.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import shutil
import stat

# Internal modules.
import mailroom.common

from . import base


class InitTest(base.MailroomTest):
    def test_names(self) -> None:
        os.mkdir(self.path("Big Name"))
        self.assertIn("init", self.bad("Big Name", "init"))
        self.assertFalse(os.path.exists(self.path("Big Name", ".meta")))
        self.bad("Big Name", "init", "courier")
        self.ok("Big Name", "init", "big")
        self.assertEqual(
            os.readlink(self.path("home", "maildirs", "big")),
            self.box("Big Name"),
        )

    def test_conflicts_change_nothing(self) -> None:
        os.mkdir(self.path("other"))
        self.assertIn("flipbot", self.bad("other", "init", "flipbot"))
        self.assertFalse(os.path.exists(self.path("other", ".meta")))
        self.assertIn("already named", self.bad("flipbot", "init", "second"))

    def test_repairs_and_keeps_mail(self) -> None:
        base = self.send()
        shutil.rmtree(self.box("planner", ".Sent"))
        code, _, err = self.command("planner", "deliver")
        self.assertEqual(code, 1)
        self.assertIn("init planner", err)
        self.assertFalse(os.path.exists(self.box("planner", ".Sent")))
        self.ok("planner", "init")
        self.assertEqual(self.files("planner", ".Outbox", "new"), [base])
        self.ok("planner", "deliver")

    def test_planted_symlinks(self) -> None:
        victim = self.path("victim")
        os.mkdir(victim)
        for parts in ((".meta",), (".meta", "maildir")):
            project = "p{}".format(len(parts))
            os.makedirs(self.path(project, *parts[:-1]))
            os.symlink(victim, self.path(project, *parts))
            self.assertIn("symlinks", self.bad(project, "init"))
            self.assertFalse(
                os.path.lexists(self.path("home", "maildirs", project))
            )
        self.assertEqual(os.listdir(victim), [])

    def test_planted_hint_is_replaced(self) -> None:
        victim = self.path("victim")
        with open(victim, "w") as file:
            file.write("keep")
        hint = self.box("flipbot", mailroom.common.HINT)
        os.unlink(hint)
        os.symlink(victim, hint)
        self.ok("flipbot", "init")
        self.assertFalse(os.path.islink(hint))
        with open(victim) as file:
            self.assertEqual(file.read(), "keep")

    def test_private_modes(self) -> None:
        mode = os.stat(self.box("flipbot")).st_mode
        self.assertEqual(stat.S_IMODE(mode), 0o700)
