# responsibility: `wait` ends once the user has pushed what the agent
# has not read, or once the agent's branch moves, saying which;
# |- it looks every few seconds, sleeping between looks, with no time limit.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import unittest.mock

from typing import Callable, List

# Internal modules.
import repo_chat.agent

from . import base

SESSION = base.SESSION
REPLIED = "The user has replied in {0}: read it with `repo-chat read {0}`.\n"
MOVED = (
    "The agent's branch of {} moved while waiting, by a send or a read:"
    " this wait ends, and a send starts another.\n"
)


class WaitTest(base.SessionTest):
    def send(self, text: str) -> None:
        self.ok("send", SESSION, self.message(text))

    def wait(self, *steps: Callable[[], object]) -> str:
        """Run wait, doing each step in turn in place of a sleep,
        and return what it printed, failing if it sleeps once more."""
        self.sleeps(*steps)
        return self.ok("wait", SESSION)

    def sleeps(self, *steps: Callable[[], object]) -> None:
        """Have each sleep do the next step, from the next wait on."""
        left = list(steps)  # type: List[Callable[[], object]]

        def sleep(seconds: float) -> None:
            self.assertEqual(seconds, repo_chat.agent.WAIT_INTERVAL)
            if not left:
                self.fail("wait slept once more than expected")
            left.pop(0)()

        patch = unittest.mock.patch("time.sleep", side_effect=sleep)
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(lambda: self.assertEqual(left, []))

    def test_ends_at_once_when_a_reply_is_unread(self) -> None:
        self.send("First question?\n")
        self.ok("deliver")
        self.reply("\nYes.\n")
        self.assertEqual(self.wait(), REPLIED.format(SESSION))

    def test_waits_for_delivery_then_the_reply(self) -> None:
        self.send("First question?\n")
        self.assertEqual(
            self.wait(
                lambda: self.ok("deliver"),
                lambda: self.reply("\nYes.\n"),
            ),
            REPLIED.format(SESSION),
        )

    def test_waits_while_the_reply_is_read(self) -> None:
        self.send("First question?\n")
        self.ok("deliver")
        self.reply("\nYes.\n")
        self.ok("read", SESSION)
        self.assertEqual(
            self.wait(lambda: self.reply("\nAnd more.\n")),
            REPLIED.format(SESSION),
        )

    def test_ends_on_a_reply_to_an_earlier_message(self) -> None:
        # The user replied to what was delivered, not to the agent's
        # latest message: the reply is still the agent's to read.
        self.send("First question?\n")
        self.ok("deliver")
        self.send("Second question?\n")
        self.assertEqual(
            self.wait(lambda: self.reply("\nYes.\n")),
            REPLIED.format(SESSION),
        )

    def test_ends_when_the_agent_sends_again(self) -> None:
        self.send("First question?\n")
        self.ok("deliver")
        self.assertEqual(
            self.wait(
                lambda: repo_chat.agent.send(
                    self.project, SESSION, self.message("More.\n")
                )
            ),
            MOVED.format(SESSION),
        )

    def test_ends_when_the_agent_reads_meanwhile(self) -> None:
        self.send("First question?\n")
        self.ok("deliver")

        def reply_and_read() -> None:
            self.reply("\nYes.\n")
            repo_chat.agent.read(self.project, SESSION)

        self.assertEqual(self.wait(reply_and_read), MOVED.format(SESSION))

    def test_stops_quietly_when_interrupted(self) -> None:
        self.send("First question?\n")

        def interrupt() -> None:
            raise KeyboardInterrupt

        self.sleeps(interrupt)
        self.assertEqual(self.command("wait", SESSION), (130, "", ""))

    def test_refuses_a_session_not_started(self) -> None:
        self.assertIn(
            "the agent has no session other-2026-12-19",
            self.bad("wait", "other-2026-12-19"),
        )

    def test_refuses_a_name_not_of_a_session(self) -> None:
        self.assertIn("is not a session's name", self.bad("wait", "Other"))
