# responsibility: `read` prints the user's reply since the agent last read it,
# file by file, marks it read, and drops the agent's messages
# |- that do not build on it; it never waits.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os

# Internal modules.
from . import base

SESSION = base.SESSION
BRANCH = base.BRANCH
DELIVERED_REF = "refs/remotes/ai-agents/repo-chat/" + SESSION
NEW = "New from the user in {}:\n".format(SESSION)
AGAIN = (
    "Nothing new from the user in {} since the agent read it;"
    " the last reply again:\n".format(SESSION)
)
ANSWER = "\n=== chat.md\n@@\n  ## User\n+ Yes.\n"


class ReadTest(base.SessionTest):
    def send(self, text: str, *documents: str) -> None:
        self.ok("send", SESSION, self.message(text), *documents)

    def read(self) -> str:
        return self.ok("read", SESSION)

    def write(self, clone: str, name: str, data: bytes) -> None:
        with open(os.path.join(clone, name), "wb") as file:
            file.write(data)

    def answer(self) -> str:
        """Ask a question, deliver it to the user, who answers it,
        and return the answer's commit."""
        self.send("First question?\n")
        self.ok("deliver")
        return self.reply("\nYes.\n")

    def test_prints_a_reply_at_the_end_of_chat_md(self) -> None:
        reply = self.answer()
        self.assertEqual(self.read(), NEW + ANSWER)
        # Read: the agent's branch holds the reply.
        self.assertEqual(self.tip(), reply)

    def test_prints_answers_in_documents_after_chat_md(self) -> None:
        self.send(
            "See layout.md.\n",
            self.document(
                "layout.md", "# Layout\n\nA branch each?\n\nNames?\n"
            ),
        )
        self.ok("deliver")

        def answer(clone: str) -> None:
            self.write(
                clone,
                "layout.md",
                b"# Layout\n\nA branch each?\n\nYes.\n\n"
                b"Names?\n- chat/<slug>\n",
            )
            with open(os.path.join(clone, "chat.md"), "a") as file:
                file.write("\nSee layout.md.\n")

        self.push_reply(answer)
        self.assertEqual(
            self.read(),
            NEW + "\n"
            "=== chat.md\n"
            "@@\n"
            "  ## User\n"
            "+ See layout.md.\n"
            "\n"
            "=== layout.md\n"
            "@@\n"
            "  A branch each?\n"
            "+ Yes.\n"
            "@@\n"
            "  Names?\n"
            "+ - chat/<slug>\n",
        )

    def test_prints_files_added_and_removed_and_not_text(self) -> None:
        self.send(
            "See both.\n",
            self.document("layout.md", "# Layout\n"),
            self.document("names.md", "# Names\n"),
        )
        self.ok("deliver")

        def change(clone: str) -> None:
            os.unlink(os.path.join(clone, "names.md"))
            self.write(clone, "sketch.md", b"# Sketch\n\nA branch each.\n")
            self.write(clone, "photo.png", b"\x89PNG\r\n\x1a\n\0\0")

        self.push_reply(change)
        self.assertEqual(
            self.read(),
            NEW + "\n"
            "=== names.md (removed)\n"
            "\n"
            "=== photo.png (new, not text: 10 bytes)\n"
            "\n"
            "=== sketch.md (new)\n"
            "@@\n"
            "+ # Sketch\n"
            "+\n"
            "+ A branch each.\n",
        )

    def test_says_when_the_reply_changes_no_file(self) -> None:
        self.send("First question?\n")
        self.ok("deliver")
        self.git(self.clone, "pull", "-q")
        self.git(self.clone, "checkout", "-q", BRANCH)
        self.git(self.clone, "commit", "-q", "--allow-empty", "-m", "Go on")
        self.git(self.clone, "push", "-q", "origin", BRANCH)
        self.assertEqual(
            self.read(), NEW + "\nNo change to the session's files.\n"
        )

    def test_prints_only_what_is_new_since_the_agent_read(self) -> None:
        self.answer()
        self.read()
        second = self.reply("\nOne more thing.\n")
        self.assertEqual(
            self.read(),
            NEW + "\n=== chat.md\n@@\n  Yes.\n+ One more thing.\n",
        )
        self.assertEqual(self.tip(), second)

    def test_prints_the_last_reply_again_when_nothing_is_new(self) -> None:
        reply = self.answer()
        self.read()
        self.assertEqual(self.read(), AGAIN + ANSWER)
        self.assertEqual(self.tip(), reply)
        # A message sent since builds on the reply: it is kept.
        self.send("Then I start.\n")
        tip = self.tip()
        self.assertEqual(self.read(), AGAIN + ANSWER)
        self.assertEqual(self.tip(), tip)
        self.assertTrue(os.path.exists(self.bundle()))

    def test_says_when_the_user_has_not_replied(self) -> None:
        self.send("First question?\n")
        self.ok("deliver")
        tip = self.tip()
        no_reply = (
            "No reply from the user in {}"
            " since the agent's last message was delivered.\n".format(SESSION)
        )
        self.assertEqual(self.read(), no_reply)
        self.assertEqual(self.tip(), tip)
        # Nor since the agent answered a reply.
        self.reply("\nYes.\n")
        self.read()
        self.send("Then I start.\n")
        self.ok("deliver")
        self.assertEqual(self.read(), no_reply)

    def test_says_when_nothing_is_delivered_yet(self) -> None:
        not_delivered = (
            "No reply from the user in {}:"
            " the agent's message is not delivered yet.\n".format(SESSION)
        )
        self.assertEqual(self.read(), not_delivered)
        self.send("First question?\n")
        tip = self.tip()
        self.assertEqual(self.read(), not_delivered)
        self.assertEqual(self.tip(), tip)
        self.assertTrue(os.path.exists(self.bundle()))

    def test_drops_messages_that_do_not_build_on_the_reply(self) -> None:
        self.answer()
        self.read()
        self.send("Then I start.\n", self.document("plan.md", "# Plan\n"))
        # The user writes again before that message is delivered.
        second = self.reply("\nWait.\n")
        self.assertEqual(
            self.read(),
            NEW + "\n"
            "=== chat.md\n"
            "@@\n"
            "  Yes.\n"
            "+ Wait.\n"
            "\n"
            "Not delivered, as it does not build on this reply;"
            " send again what still applies:\n"
            "\n"
            "=== chat.md\n"
            "@@\n"
            "  Yes.\n"
            "+ ## Agent\n"
            "+\n"
            "+ Then I start.\n"
            "+\n"
            "+ ## User\n"
            "\n"
            "=== plan.md (new)\n"
            "@@\n"
            "+ # Plan\n",
        )
        self.assertEqual(self.tip(), second)
        self.assertFalse(os.path.lexists(self.bundle()))
        # Sent again, it builds on the reply.
        self.send("Then I start, after all.\n")
        self.assertEqual(self.agent_git("rev-parse", BRANCH + "^"), second)

    def test_refuses_a_branch_not_building_on_delivers_ref(self) -> None:
        self.send("First question?\n")
        self.ok("deliver")
        tip = self.tip()
        self.git(self.user, "update-ref", "refs/heads/" + BRANCH, self.start)
        err = self.bad("read", SESSION)
        self.assertIn("does not build on " + DELIVERED_REF, err)
        self.assertEqual(self.tip(), tip)

    def test_refuses_delivers_ref_or_the_branch_alone(self) -> None:
        self.send("First question?\n")
        self.ok("deliver")
        delivered = self.git(self.user, "rev-parse", DELIVERED_REF)
        self.git(self.user, "update-ref", "-d", DELIVERED_REF)
        err = self.bad("read", SESSION)
        self.assertIn(
            "has the branch {}, but not {}".format(BRANCH, DELIVERED_REF), err
        )
        self.git(self.user, "update-ref", DELIVERED_REF, delivered)
        self.git(self.user, "update-ref", "-d", "refs/heads/" + BRANCH)
        err = self.bad("read", SESSION)
        self.assertIn("has no branch " + BRANCH, err)

    def test_refuses_a_session_not_started(self) -> None:
        err = self.bad("read", "other-" + base.TODAY)
        self.assertIn("start one with `repo-chat new SLUG`", err)
        err = self.bad("read", "first-question")
        self.assertIn("is not a session's name", err)
        # The form names had before, the date first.
        err = self.bad("read", base.TODAY + "-first-question")
        self.assertIn("is not a session's name", err)

    def test_works_with_safe_bare_repository_explicit(self) -> None:
        self.answer()
        with self.explicit_bare_repositories():
            self.assertEqual(self.read(), NEW + ANSWER)
