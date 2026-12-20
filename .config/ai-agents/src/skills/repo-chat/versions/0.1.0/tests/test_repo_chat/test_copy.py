# responsibility: `copy` writes files and directories of a thread
# as the agent last read them, from the user's repository,
# |- under a directory of the agent's choosing, overwriting nothing.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os

from typing import Dict

# Internal modules.
from . import base

THREAD = base.THREAD
LAYOUT = "# Layout\n\nA branch each?\n"
ANSWERED = LAYOUT + "\nYes.\n"
# Not text: copied as it is.
DRAWING = b"\x89PNG\r\n\x1a\n\x00\xff"


class CopyTest(base.ThreadTest):
    def setUp(self) -> None:
        super().setUp()
        self.ok(
            "send",
            THREAD,
            self.message("See layout.md.\n"),
            self.document("layout.md", LAYOUT),
        )
        self.ok("deliver")
        self.target = self.path("data")

    def answer(self) -> str:
        """Push the user's answer, with a directory of notes,
        and read it, returning the answer's commit."""

        def write(clone: str) -> None:
            with open(os.path.join(clone, "layout.md"), "a") as file:
                file.write("\nYes.\n")
            notes = os.path.join(clone, "notes", "old")
            os.makedirs(notes)
            with open(os.path.join(clone, "notes", "a.md"), "w") as file:
                file.write("See [the drawing](old/drawing.png).\n")
            with open(os.path.join(notes, "drawing.png"), "wb") as file:
                file.write(DRAWING)

        commit = self.push_reply(write)
        self.ok("read", THREAD)
        return commit

    def copied(self) -> Dict[str, bytes]:
        """Return each file under the target by its path there."""
        found = {}
        for directory, _, names in os.walk(self.target):
            for name in names:
                path = os.path.join(directory, name)
                with open(path, "rb") as file:
                    found[os.path.relpath(path, self.target)] = file.read()
        return found

    def test_copies_files_and_directories_as_last_read(self) -> None:
        commit = self.answer()
        out = self.ok("copy", THREAD, "layout.md", "notes/", self.target)
        self.assertEqual(
            self.copied(),
            {
                "layout.md": ANSWERED.encode(),
                "notes/a.md": b"See [the drawing](old/drawing.png).\n",
                "notes/old/drawing.png": DRAWING,
            },
        )
        self.assertEqual(
            out,
            "Copied from {} as the agent last read it, at commit {},"
            " into {}:\n"
            "layout.md\n"
            "notes/a.md\n"
            "notes/old/drawing.png\n".format(THREAD, commit[:12], self.target),
        )

    def test_copies_what_was_read_not_what_came_after(self) -> None:
        self.answer()
        # Pushed after the read: not yet seen, so not copied.
        self.edit("layout.md", lambda text: text + "\nOr not.\n")
        self.ok("copy", THREAD, "layout.md", self.target)
        self.assertEqual(self.copied(), {"layout.md": ANSWERED.encode()})

    def test_copies_after_the_agent_sends_again(self) -> None:
        self.answer()
        self.ok("send", THREAD, self.message("Thanks.\n"))
        self.ok("copy", THREAD, "layout.md", self.target)
        self.assertEqual(self.copied(), {"layout.md": ANSWERED.encode()})

    def test_copies_the_agent_own_files_before_any_reply(self) -> None:
        self.ok("copy", THREAD, "layout.md", self.target)
        self.assertEqual(self.copied(), {"layout.md": LAYOUT.encode()})

    def test_refuses_a_path_not_in_the_thread(self) -> None:
        self.answer()
        err = self.bad("copy", THREAD, "layout.md", "nope.md", self.target)
        self.assertIn("nope.md is not in the thread", err)
        self.assertFalse(os.path.lexists(self.target))

    def test_refuses_paths_outside_the_thread(self) -> None:
        self.answer()
        for path in ("../layout.md", "/layout.md", "notes/../layout.md", ""):
            with self.subTest(path=path):
                err = self.bad("copy", THREAD, path, self.target)
                self.assertIn("not a path in the thread", err)
        self.assertFalse(os.path.lexists(self.target))

    def test_overwrites_nothing(self) -> None:
        self.answer()
        os.makedirs(os.path.join(self.target, "notes"))
        with open(os.path.join(self.target, "notes", "a.md"), "w") as file:
            file.write("Mine.\n")
        err = self.bad("copy", THREAD, "layout.md", "notes", self.target)
        self.assertIn(os.path.join("notes", "a.md") + " is already in", err)
        # Checked before anything is written.
        self.assertEqual(self.copied(), {"notes/a.md": b"Mine.\n"})

    def test_follows_no_symlink_in_the_target(self) -> None:
        self.answer()
        elsewhere = self.path("elsewhere")
        os.makedirs(self.target)
        os.mkdir(elsewhere)
        os.symlink(elsewhere, os.path.join(self.target, "notes"))
        err = self.bad("copy", THREAD, "notes", self.target)
        self.assertIn("symlinks are not followed", err)
        self.assertEqual(os.listdir(elsewhere), [])

    def test_refuses_a_symlink_in_the_thread(self) -> None:
        def write(clone: str) -> None:
            os.symlink("layout.md", os.path.join(clone, "link.md"))

        self.push_reply(write)
        self.ok("read", THREAD)
        err = self.bad("copy", THREAD, "link.md", self.target)
        self.assertIn("link.md in the thread is not a regular file", err)
        self.assertFalse(os.path.lexists(self.target))

    def test_refuses_a_thread_not_started(self) -> None:
        err = self.bad("copy", "other-2026-12-19", "layout.md", self.target)
        self.assertIn("no thread other-2026-12-19", err)

    def test_refuses_a_thread_the_user_has_not_delivered(self) -> None:
        thread = self.ok("new", "second").strip()
        self.ok("send", thread, self.message("Second.\n"))
        err = self.bad("copy", thread, "chat.md", self.target)
        self.assertIn("the agent's messages are not delivered yet", err)
        self.assertFalse(os.path.lexists(self.target))
