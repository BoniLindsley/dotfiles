# responsibility: Finding the project's mailbox, and refusing others.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import shutil

# Internal modules.
import mailroom.agent

from . import base


class PlaceTest(base.MailroomTest):
    def test_subdirectory(self) -> None:
        os.mkdir(self.path("flipbot", "src"))
        os.chdir(self.path("flipbot", "src"))
        self.assertEqual(mailroom.agent.find_project(), self.path("flipbot"))

    def test_clone_and_worktree_have_none(self) -> None:
        for kind in ("directory", "file"):
            inner = self.path("flipbot", kind)
            os.mkdir(inner)
            if kind == "directory":
                os.mkdir(os.path.join(inner, ".git"))
            else:
                with open(os.path.join(inner, ".git"), "w") as file:
                    file.write("gitdir: /nowhere\n")
            error = self.bad(os.path.join("flipbot", kind), "list")
            self.assertIn("worktree", error)
            self.assertEqual(os.listdir(inner), [".git"])

    def test_agent_refuses_symlinked_folder(self) -> None:
        shutil.rmtree(self.box("flipbot", "cur"))
        os.symlink(self.root, self.box("flipbot", "cur"))
        self.assertIn("no usable mailbox", self.bad("flipbot", "list"))
