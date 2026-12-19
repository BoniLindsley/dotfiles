# responsibility: `send` appends a message to a session's chat.md,
# makes, appends to or removes documents beside it, commits it all
# |- and bundles what the user's clone lacks, or changes nothing.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import shutil
import subprocess
import unittest.mock

from typing import Callable, List, Tuple

# Internal modules.
from . import base

SESSION = base.SESSION
BRANCH = base.BRANCH


class SendTest(base.SessionTest):
    def bundle_header(self) -> Tuple[List[str], List[str]]:
        """Return the commits that the bundle requires, and its refs."""
        with open(self.bundle(), "rb") as file:
            self.assertEqual(file.readline(), b"# v2 git bundle\n")
            lines = [
                line.decode("utf-8").rstrip("\n")
                for line in iter(file.readline, b"\n")
            ]
        return (
            [line[1:].split(" ")[0] for line in lines if line[0] == "-"],
            [line for line in lines if line[0] != "-"],
        )

    def assert_bundled(self, requires: str) -> None:
        self.assertEqual(
            self.bundle_header(),
            ([requires], ["{} refs/heads/{}".format(self.tip(), BRANCH)]),
        )
        self.assertEqual(
            os.listdir(self.chat("bundles")), [SESSION + ".bundle"]
        )
        verified = subprocess.run(
            ["git", "-C", self.clone, "bundle", "verify", self.bundle()],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )
        self.assertEqual(verified.returncode, 0, verified.stderr)

    def pull(self) -> None:
        """Take the bundle into the user's clone, fast-forward only."""
        self.git(
            self.clone, "fetch", "-q", self.bundle(), "{0}:{0}".format(BRANCH)
        )
        os.unlink(self.bundle())

    def assert_unchanged(self, tip: str, *paths: str) -> None:
        self.assertEqual(self.tip(), tip)
        for path in paths:
            self.assertTrue(os.path.exists(path), path)
        self.assertEqual(os.listdir(self.chat("bundles")), [])

    def document(self, name: str, text: str) -> str:
        """Write a document's file, outside the project, as an agent may."""
        directory = self.path("documents")
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, name)
        with open(path, "wb") as file:
            file.write(text.encode("utf-8"))
        return path

    def session_files(self) -> List[str]:
        return self.agent_git("ls-tree", "--name-only", BRANCH).split("\n")

    def edit(self, name: str, change: Callable[[str], str]) -> str:
        """Commit the user's change to a file of the session,
        returning the commit."""
        self.git(self.clone, "checkout", "-q", BRANCH)
        path = os.path.join(self.clone, name)
        with open(path, encoding="utf-8") as file:
            text = file.read()
        with open(path, "w", encoding="utf-8") as file:
            file.write(change(text))
        self.git(self.clone, "commit", "-q", "-am", "Reply")
        commit = self.git(self.clone, "rev-parse", "HEAD")
        self.git(self.clone, "checkout", "-q", "main")
        return commit

    def send_layout(self) -> None:
        """Send a question in a document, layout.md, and pull it."""
        self.ok(
            "send",
            SESSION,
            self.message("See layout.md.\n"),
            self.document("layout.md", "# Layout\n\nA branch each?\n"),
        )
        self.pull()

    def test_sends_the_first_message(self) -> None:
        path = self.message(
            "What form should a session take?\n\n"
            "One branch with a directory per session, or a branch each.\n"
        )
        out = self.ok("send", SESSION, path)
        tip = self.tip()
        self.assertEqual(
            out, "Sent to {}, as commit {}.\n".format(SESSION, tip[:12])
        )
        self.assertEqual(
            self.chat_text(),
            "## Agent\n\nWhat form should a session take?\n\n"
            "One branch with a directory per session, or a branch each.\n",
        )
        # Whatever identity the environment gives.
        self.assertEqual(
            self.agent_git("log", "-1", "--format=%an <%ae>%n%cn <%ce>", tip),
            "Agent <agent@repo-chat.invalid>\nAgent <agent@repo-chat.invalid>",
        )
        self.assertEqual(
            self.agent_git("log", "-1", "--format=%B", tip),
            "agent: What form should a session take?",
        )
        self.assertEqual(self.agent_git("rev-parse", tip + "^"), self.start)
        self.assertFalse(os.path.lexists(path))
        self.assert_bundled(self.start)

    def test_bundles_every_message_the_user_has_not_pulled(self) -> None:
        self.ok("send", SESSION, self.message("First.\n"))
        first = self.tip()
        self.ok("send", SESSION, self.message("Second.\n"))
        self.assertEqual(
            self.chat_text(), "## Agent\n\nFirst.\n\n## Agent\n\nSecond.\n"
        )
        self.assertEqual(self.agent_git("rev-parse", BRANCH + "^"), first)
        self.assert_bundled(self.start)

    def test_bundles_only_what_the_user_lacks(self) -> None:
        self.ok("send", SESSION, self.message("First.\n"))
        first = self.tip()
        self.pull()
        self.ok("send", SESSION, self.message("Second.\n"))
        self.assert_bundled(first)
        self.pull()
        self.assertEqual(self.git(self.clone, "rev-parse", BRANCH), self.tip())

    def test_refuses_while_the_user_has_replied(self) -> None:
        self.ok("send", SESSION, self.message("First.\n"))
        self.pull()
        self.reply("\n## User\n\nYes.\n")
        tip = self.tip()
        path = self.message("Second.\n")
        err = self.bad("send", SESSION, path)
        self.assertIn("the user has written in the session " + SESSION, err)
        self.assertIn("`repo-chat wait {}`".format(SESSION), err)
        self.assert_unchanged(tip, path)

    def test_sends_after_the_reply_is_read(self) -> None:
        self.ok("send", SESSION, self.message("First.\n"))
        self.pull()
        # Without a newline at the end, which send adds.
        reply = self.reply("\n## User\n\nYes.", extra="sketch.txt")
        self.read_reply()
        self.ok("send", SESSION, self.message("Second.\n"))
        self.assertEqual(
            self.chat_text(),
            "## Agent\n\nFirst.\n\n## User\n\nYes.\n\n## Agent\n\nSecond.\n",
        )
        self.assertEqual(
            self.agent_git("ls-tree", "--name-only", BRANCH),
            "chat.md\nsketch.txt",
        )
        self.assert_bundled(reply)

    def test_refuses_a_chat_md_that_is_not_a_file(self) -> None:
        self.ok("send", SESSION, self.message("First.\n"))
        self.pull()
        self.git(self.clone, "checkout", "-q", BRANCH)
        os.unlink(os.path.join(self.clone, "chat.md"))
        os.symlink("elsewhere.md", os.path.join(self.clone, "chat.md"))
        self.git(self.clone, "commit", "-q", "-am", "Linked")
        self.git(self.clone, "checkout", "-q", "main")
        self.read_reply()
        tip = self.tip()
        path = self.message("Second.\n")
        err = self.bad("send", SESSION, path)
        self.assertIn("chat.md in the session is not a regular file", err)
        self.assert_unchanged(tip, path)

    def test_shortens_a_long_first_line_for_the_subject(self) -> None:
        line = "A first line" + " that goes on" * 8 + " and ends here."
        self.ok("send", SESSION, self.message(line + "\nMore.\n"))
        subject = self.agent_git("log", "-1", "--format=%s", BRANCH)
        self.assertLessEqual(len(subject), 72)
        self.assertTrue(subject.endswith("..."), subject)
        # Cut at the end of a word.
        self.assertTrue(("agent: " + line).startswith(subject[:-3] + " "))
        self.assertEqual(self.chat_text(), "## Agent\n\n" + line + "\nMore.\n")

    def test_trims_blank_lines_around_the_message(self) -> None:
        self.ok(
            "send",
            SESSION,
            self.message("\n \n\tAn  indented line.\nThe last.  \n\n\n"),
        )
        self.assertEqual(
            self.chat_text(), "## Agent\n\n\tAn  indented line.\nThe last.\n"
        )
        self.assertEqual(
            self.agent_git("log", "-1", "--format=%s", BRANCH),
            "agent: An indented line.",
        )

    def test_refuses_a_message_that_is_not_plain_text(self) -> None:
        for data, problem in (
            (b"Caf\xe9 in Latin-1.\n", "is not UTF-8 text"),
            (b"Red \x1b[31mtext\x1b[0m.\n", "holds U+001B"),
            (b"Over\rwritten.\n", "holds U+000D"),
            ("Right \u202eto left.\n".encode("utf-8"), "holds U+202E"),
        ):
            with self.subTest(data=data):
                path = self.message_data(data)
                self.assertIn(problem, self.bad("send", SESSION, path))
                self.assert_unchanged(self.start, path)

    def test_refuses_an_empty_message(self) -> None:
        for text in ("", "\n \t\n"):
            with self.subTest(text=text):
                path = self.message(text)
                err = self.bad("send", SESSION, path)
                self.assertIn("holds no message", err)
                self.assert_unchanged(self.start, path)

    def test_refuses_a_message_over_a_mebibyte(self) -> None:
        path = self.message("a" * 1024 * 1024 + "\n")
        self.assertIn("over 1048576 bytes", self.bad("send", SESSION, path))
        self.assert_unchanged(self.start, path)

    def test_refuses_a_message_file_that_is_not_there(self) -> None:
        err = self.bad("send", SESSION, self.path("missing.md"))
        self.assertIn("is not there", err)
        err = self.bad("send", SESSION, self.root)
        self.assertIn("is not a regular file", err)

    def test_refuses_a_session_not_started(self) -> None:
        path = self.message("Hello.\n")
        err = self.bad("send", base.TODAY + "-other", path)
        self.assertIn("start one with `repo-chat new SLUG`", err)
        self.assertTrue(os.path.exists(path))

    def test_refuses_a_name_not_of_a_session(self) -> None:
        err = self.bad("send", "first-question", self.message("Hello.\n"))
        self.assertIn("is not a session's name", err)

    def test_refuses_before_any_session(self) -> None:
        shutil.rmtree(self.chat("agent"))
        os.mkdir(self.chat("agent"))
        err = self.bad("send", SESSION, self.message("Hello.\n"))
        self.assertIn("the agent has started no session", err)
        self.assertEqual(os.listdir(self.chat("agent")), [])

    def test_needs_the_user_link(self) -> None:
        os.unlink(self.chat("user"))
        path = self.message("Hello.\n")
        err = self.bad("send", SESSION, path)
        self.assertIn("ask the user to run `repo-chat init`", err)
        self.assert_unchanged(self.start, path)

    def test_changes_nothing_if_the_bundle_cannot_be_kept(self) -> None:
        path = self.message("Hello.\n")
        with unittest.mock.patch("repo_chat.common.BUNDLE_LIMIT", 100):
            err = self.bad("send", SESSION, path)
        self.assertIn("over the 100 bytes", err)
        self.assert_unchanged(self.start, path)

    def test_sends_new_documents_as_written(self) -> None:
        path = self.message("Two questions: see layout.md and names.md.\n")
        layout = self.document(
            "layout.md", "\n# Layout\n\nOne branch, or a branch each?\n\n"
        )
        names = self.document("names.md", "# Names\n\nWhich form?\n")
        out = self.ok("send", SESSION, path, layout, names)
        tip = self.tip()
        self.assertEqual(
            out, "Sent to {}, as commit {}.\n".format(SESSION, tip[:12])
        )
        self.assertEqual(
            self.chat_text(),
            "## Agent\n\nTwo questions: see layout.md and names.md.\n",
        )
        # Trimmed of blank lines around it, as a message is.
        self.assertEqual(
            self.text("layout.md"),
            "# Layout\n\nOne branch, or a branch each?\n",
        )
        self.assertEqual(self.text("names.md"), "# Names\n\nWhich form?\n")
        # In one commit, its subject from the message.
        self.assertEqual(self.agent_git("rev-parse", tip + "^"), self.start)
        self.assertEqual(
            self.agent_git("log", "-1", "--format=%s", tip),
            "agent: Two questions: see layout.md and names.md.",
        )
        for sent in (path, layout, names):
            self.assertFalse(os.path.lexists(sent), sent)
        self.assert_bundled(self.start)

    def test_appends_to_a_document_under_the_heading(self) -> None:
        self.send_layout()
        # The user answers inline, under the question.
        reply = self.edit(
            "layout.md",
            lambda text: text.replace("each?\n", "each?\n\nA branch each.\n"),
        )
        self.read_reply()
        self.ok(
            "send",
            SESSION,
            self.message("Answered in layout.md.\n"),
            self.document("layout.md", "Agreed: a branch each.\n"),
        )
        self.assertEqual(
            self.text("layout.md"),
            "# Layout\n\nA branch each?\n\nA branch each.\n\n"
            "## Agent\n\nAgreed: a branch each.\n",
        )
        self.assertEqual(
            self.chat_text(),
            "## Agent\n\nSee layout.md.\n\n"
            "## Agent\n\nAnswered in layout.md.\n",
        )
        self.assert_bundled(reply)

    def test_removes_documents_settled(self) -> None:
        self.ok(
            "send",
            SESSION,
            self.message("See all three.\n"),
            self.document("layout.md", "# Layout\n"),
            self.document("names.md", "# Names\n"),
            self.document("bundles.md", "# Bundles\n"),
        )
        names = self.document("names.md", "Still open.\n")
        # Options before the session, or after the documents.
        self.ok(
            "send",
            "--remove",
            "layout.md",
            SESSION,
            self.message("layout.md and bundles.md are settled.\n"),
            names,
            "--remove",
            "bundles.md",
        )
        self.assertEqual(self.session_files(), ["chat.md", "names.md"])
        self.assertEqual(
            self.text("names.md"), "# Names\n\n## Agent\n\nStill open.\n"
        )
        self.assertEqual(
            self.chat_text(),
            "## Agent\n\nSee all three.\n\n"
            "## Agent\n\nlayout.md and bundles.md are settled.\n",
        )
        self.assertFalse(os.path.lexists(names))
        self.assert_bundled(self.start)

    def test_refuses_a_name_not_of_a_document(self) -> None:
        for name in (
            "Layout.md",
            "layout.txt",
            "lay_out.md",
            "layout.md.md",
            "a" * 64 + ".md",
        ):
            with self.subTest(name=name):
                path = self.message("See it.\n")
                document = self.document(name, "# Layout\n")
                err = self.bad("send", SESSION, path, document)
                self.assertIn(
                    "{!r} cannot name a document".format(name), err
                )
                self.assert_unchanged(self.start, path, document)
                err = self.bad("send", "--remove", name, SESSION, path)
                self.assertIn(
                    "{!r} cannot name a document".format(name), err
                )
                self.assert_unchanged(self.start, path)

    def test_refuses_chat_md_as_a_document(self) -> None:
        path = self.message("See it.\n")
        document = self.document("chat.md", "More.\n")
        err = self.bad("send", SESSION, path, document)
        self.assertIn("chat.md is the session's chat", err)
        err = self.bad("send", "--remove", "chat.md", SESSION, path)
        self.assertIn("chat.md is the session's chat", err)
        self.assert_unchanged(self.start, path, document)

    def test_refuses_a_document_given_twice(self) -> None:
        path = self.message("See it.\n")
        first = self.document("layout.md", "# Layout\n")
        second = self.path("layout.md")
        shutil.copy(first, second)
        err = self.bad("send", SESSION, path, first, second)
        self.assertIn("two documents are named layout.md", err)
        err = self.bad(
            "send",
            "--remove",
            "layout.md",
            SESSION,
            path,
            "--remove",
            "layout.md",
        )
        self.assertIn("layout.md is to be removed twice", err)
        err = self.bad("send", "--remove", "layout.md", SESSION, path, first)
        self.assertIn("layout.md is both sent and removed", err)
        # The message's own file, named as a document may be.
        err = self.bad("send", SESSION, path, path)
        self.assertIn("is both the message and a document", err)
        self.assert_unchanged(self.start, path, first, second)

    def test_refuses_removing_a_document_the_session_lacks(self) -> None:
        self.send_layout()
        tip = self.tip()
        path = self.message("names.md is settled.\n")
        err = self.bad("send", "--remove", "names.md", SESSION, path)
        self.assertIn("the session has no document names.md to remove", err)
        self.assert_unchanged(tip, path)

    def test_refuses_a_document_that_is_not_plain_text(self) -> None:
        path = self.message("See it.\n")
        for text, problem in (
            ("Red \x1b[31mtext\x1b[0m.\n", "holds U+001B"),
            ("\n \n", "holds no document"),
        ):
            with self.subTest(text=text):
                document = self.document("layout.md", text)
                err = self.bad("send", SESSION, path, document)
                self.assertIn(problem, err)
                self.assert_unchanged(self.start, path, document)
        err = self.bad("send", SESSION, path, self.path("missing.md"))
        self.assertIn("is not there: write the document in it", err)
        self.assert_unchanged(self.start, path)

    def test_refuses_a_document_in_the_session_not_a_file(self) -> None:
        self.send_layout()
        self.git(self.clone, "checkout", "-q", BRANCH)
        os.unlink(os.path.join(self.clone, "layout.md"))
        os.symlink("chat.md", os.path.join(self.clone, "layout.md"))
        self.git(self.clone, "commit", "-q", "-am", "Linked")
        self.git(self.clone, "checkout", "-q", "main")
        self.read_reply()
        tip = self.tip()
        path = self.message("See it.\n")
        document = self.document("layout.md", "More.\n")
        err = self.bad("send", SESSION, path, document)
        self.assertIn("layout.md in the session is not a regular file", err)
        self.assert_unchanged(tip, path, document)
        err = self.bad("send", "--remove", "layout.md", SESSION, path)
        self.assertIn("layout.md in the session is not a regular file", err)
        self.assert_unchanged(tip, path)
