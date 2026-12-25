# responsibility: How read shows a file's change, from its two versions.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import unittest

from typing import List, Union

# Internal modules.
import repo_chat.changes

QUESTIONS = (
    "# What read prints\n"
    "\n"
    "1. A marker on every line of the user's,\n"
    "   or the user's text as written?\n"
    "\n"
    "Recommended: a marker on every line.\n"
    "\n"
    "2. Line numbers in each hunk's header?\n"
    "\n"
    "Recommended: none.\n"
)


class ChangesTest(unittest.TestCase):
    def change(
        self, old: Union[None, str], new: Union[None, str], name: str = "x.md"
    ) -> List[str]:
        return repo_chat.changes.file_change(name, old, new)

    def test_shows_text_added_at_the_end_under_the_line_above(self) -> None:
        old = "## Agent\n\nSee output.md.\n"
        new = old + "\n## User\n\nAnswered inline.\n\n"
        self.assertEqual(
            self.change(old, new, "chat.md"),
            [
                "=== chat.md",
                "@@",
                "  See output.md.",
                "+ ## User",
                "+",
                "+ Answered inline.",
            ],
        )

    def test_shows_each_answer_inline_under_its_question(self) -> None:
        new = QUESTIONS.replace(
            "every line.\n", "every line.\n\nAgreed: markers.\n"
        ).replace("none.\n", "none.\nFor now.\n")
        self.assertEqual(
            self.change(QUESTIONS, new),
            [
                "=== x.md",
                "@@",
                "  Recommended: a marker on every line.",
                "+ Agreed: markers.",
                "@@",
                "  Recommended: none.",
                "+ For now.",
            ],
        )

    def test_shows_lines_changed_as_removed_then_added(self) -> None:
        new = QUESTIONS.replace("Recommended: none.", "Recommended: one.")
        self.assertEqual(
            self.change(QUESTIONS, new),
            [
                "=== x.md",
                "@@",
                "  2. Line numbers in each hunk's header?",
                "- Recommended: none.",
                "+ Recommended: one.",
            ],
        )

    def test_shows_lines_removed(self) -> None:
        new = QUESTIONS.replace("Recommended: a marker on every line.\n", "")
        self.assertEqual(
            self.change(QUESTIONS, new),
            [
                "=== x.md",
                "@@",
                "     or the user's text as written?",
                "- Recommended: a marker on every line.",
            ],
        )

    def test_shows_a_change_at_the_top_without_a_line_above(self) -> None:
        self.assertEqual(
            self.change("\nSecond.\n", "First.\n\nSecond.\n"),
            ["=== x.md", "@@", "+ First."],
        )

    def test_joins_changes_with_only_blank_lines_between(self) -> None:
        old = "Question.\n\nNext question.\n"
        new = "Question.\nFirst answer.\n\nSecond answer.\nNext question.\n"
        self.assertEqual(
            self.change(old, new),
            [
                "=== x.md",
                "@@",
                "  Question.",
                "+ First answer.",
                "+",
                "+ Second answer.",
            ],
        )

    def test_leaves_out_changes_of_blank_lines_alone(self) -> None:
        new = QUESTIONS.replace("\n\n", "\n\n\n").replace(
            "every line.\n\n", "every line.\n"
        )
        self.assertEqual(
            self.change(QUESTIONS, new), ["=== x.md (blank lines only)"]
        )

    def test_leaves_out_white_space_at_the_ends_of_lines(self) -> None:
        new = QUESTIONS.replace("\n", "\r\n").replace("none.", "none.  ")
        self.assertEqual(
            self.change(QUESTIONS, new), ["=== x.md (blank lines only)"]
        )
        self.assertEqual(
            self.change("Question.\n", "Question.\r\nAnswer.  \r\n"),
            ["=== x.md", "@@", "  Question.", "+ Answer."],
        )

    def test_marks_lines_that_look_like_its_own(self) -> None:
        self.assertEqual(
            self.change("Options?\n", "Options?\n- one\n@@\n=== two\n"),
            [
                "=== x.md",
                "@@",
                "  Options?",
                "+ - one",
                "+ @@",
                "+ === two",
            ],
        )

    def test_shows_a_new_file_in_full(self) -> None:
        self.assertEqual(
            self.change(None, "\n# Sketch\n\nA branch each.\n", "sketch.md"),
            [
                "=== sketch.md (new)",
                "@@",
                "+ # Sketch",
                "+",
                "+ A branch each.",
            ],
        )
        self.assertEqual(
            self.change(None, "\n"), ["=== x.md (new, blank lines only)"]
        )

    def test_shows_a_removed_file_by_its_heading(self) -> None:
        self.assertEqual(self.change(QUESTIONS, None), ["=== x.md (removed)"])

    def test_replaces_characters_that_could_control_a_terminal(self) -> None:
        self.assertEqual(
            self.change(
                "Red?\n", "Red?\n\tYes, \x1b[31mred\x1b[0m.\n", "a\x1bb.md"
            ),
            [
                "=== a\ufffdb.md",
                "@@",
                "  Red?",
                "+ \tYes, \ufffd[31mred\ufffd[0m.",
            ],
        )

    def test_heading_names_a_file_with_notes(self) -> None:
        self.assertEqual(
            repo_chat.changes.heading(
                "sketch.png", ["new", "not text: 2048 bytes"]
            ),
            "=== sketch.png (new, not text: 2048 bytes)",
        )
        self.assertEqual(repo_chat.changes.heading("x.md"), "=== x.md")
