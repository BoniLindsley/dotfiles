# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import io
import os
import unittest.mock

# Internal modules.
from . import base


class EditTest(base.RecordTest):
    def setUp(self) -> None:
        super().setUp()
        patcher = unittest.mock.patch(
            "objectives_record.edits.today", return_value="2026-12-02"
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def edit(self, *argv: str) -> str:
        """Run a command expected to edit, and return its output.

        Its exit status is the check's, run after the edit.
        """
        _, stdout, stderr = self.main(*argv)
        self.assertEqual(stderr, "")
        self.assertIn("Wrote ", stdout)
        return stdout

    def refused(self, *argv: str) -> str:
        status, stdout, stderr = self.main(*argv)
        self.assertEqual((status, stdout), (1, ""))
        return stderr

    def log(self) -> str:
        return self.read("log/2026-12-02.md")

    def read_log_or_empty(self) -> str:
        path = os.path.join(self.record, "log/2026-12-02.md")
        return self.log() if os.path.exists(path) else ""


class TestSet(EditTest):
    def test_done_task_gets_its_date_after_the_fixed_lines(self) -> None:
        stdout = self.edit("set", "OR-T002", "done", "flips at the bubbles.")
        self.assertIn(
            "Wrote entries/OR-T002.md, log/2026-12-02.md.", stdout
        )
        self.assertEqual(
            self.read("entries/OR-T002.md"),
            "---\nid: OR-T002\nstatus: done\n"
            "summary: Flip when the bubbles stop.\n"
            "objective: OR-O001\ncompleted: 2026-12-02\n"
            "applies: src/flip/watch.py\n---\n",
        )
        self.assertEqual(
            self.log(),
            "# Log: 2026-12-02\n\n- OR-T002 done: flips at the bubbles.\n",
        )

    def test_reports_what_the_index_now_gets_wrong(self) -> None:
        status, stdout, _ = self.main("set", "OR-T002", "done", "flipped.")
        self.assertEqual(status, 1)
        self.assertIn("(Handoff item names only finished entries)", stdout)

    def test_decided_with_its_answer_as_summary(self) -> None:
        self.write(
            "entries/OR-D001.md",
            "---\nid: OR-D001\nstatus: awaiting_user\n"
            "summary: Trust the bubbles?\nasked: 2026-12-01\n"
            "applies: src/flip/\n---\n",
        )
        self.edit(
            "set", "OR-D001", "accepted", "user agreed.",
            "--summary", "Trust the bubbles.",
        )
        self.assertEqual(
            self.read("entries/OR-D001.md"),
            "---\nid: OR-D001\nstatus: accepted\n"
            "summary: Trust the bubbles.\nasked: 2026-12-01\n"
            "applies: src/flip/\n---\n",
        )
        self.assertIn(
            "- OR-D001 accepted: summary rewritten; user agreed.\n", self.log()
        )

    def test_decided_with_its_decision_above_the_question(self) -> None:
        self.write(
            "entries/OR-D001.md",
            "---\nid: OR-D001\nstatus: awaiting_user\n"
            "summary: Trust the bubbles?\nasked: 2026-12-01\n"
            "applies: src/flip/\n---\n\n## Question\nBubbles?\n",
        )
        with unittest.mock.patch(
            "sys.stdin",
            io.StringIO(
                "\n## Decision\nUser: \"`bubbles`.\"\n\n"
                "## Consequences\nNeeds the camera.\n\n"
            ),
        ):
            self.edit(
                "set", "OR-D001", "accepted", "user agreed.",
                "--summary", "Trust the bubbles.", "--decision", "-",
            )
        self.assertEqual(
            self.read("entries/OR-D001.md"),
            "---\nid: OR-D001\nstatus: accepted\n"
            "summary: Trust the bubbles.\nasked: 2026-12-01\n"
            "applies: src/flip/\n---\n\n## Decision\nUser: \"`bubbles`.\"\n"
            "\n## Consequences\nNeeds the camera.\n\n## Question\n"
            "Bubbles?\n",
        )

    def test_decision_into_a_body_without_question(self) -> None:
        self.write(
            "entries/OR-D001.md",
            "---\nid: OR-D001\nstatus: proposed\nsummary: Bubbles.\n"
            "applies: src/flip/\n---\n",
        )
        with unittest.mock.patch(
            "sys.stdin", io.StringIO("## Decision\nYes.\n")
        ):
            self.edit(
                "set", "OR-D001", "accepted", "agreed.", "--decision", "-"
            )
        self.assertTrue(
            self.read("entries/OR-D001.md").endswith(
                "---\n\n## Decision\nYes.\n"
            )
        )

    def test_decision_refusals_write_nothing(self) -> None:
        self.write(
            "entries/OR-D001.md",
            "---\nid: OR-D001\nstatus: proposed\nsummary: Bubbles.\n"
            "applies: src/flip/\n---\n\n## Decision\nYes.\n",
        )
        self.write(
            "entries/OR-D002.md",
            "---\nid: OR-D002\nstatus: proposed\nsummary: Pan.\n"
            "applies: src/flip/\n---\n",
        )
        before = self.read("entries/OR-D002.md")
        for argv, stdin, message in (
            (("OR-T002", "done"), "## Decision\nx\n", "only a decision"),
            (
                ("OR-D002", "awaiting_user"),
                "## Decision\nx\n",
                "no ## Decision",
            ),
            (("OR-D002", "accepted"), "Yes.\n", "starts with ## Decision"),
            (("OR-D001", "accepted"), "## Decision\nx\n", "already has"),
        ):
            with self.subTest(argv=argv):
                with unittest.mock.patch("sys.stdin", io.StringIO(stdin)):
                    stderr = self.refused(
                        "set", *(argv + ("x.", "--decision", "-"))
                    )
                self.assertIn(message, stderr)
        self.assertEqual(self.read("entries/OR-D002.md"), before)
        self.assertNotIn("x.", self.read_log_or_empty())

    def test_reopening_drops_the_date(self) -> None:
        self.edit("set", "OR-T001", "in_progress", "the pan cooled.")
        self.assertNotIn("completed:", self.read("entries/OR-T001.md"))

    def test_cancelled_objective(self) -> None:
        self.edit("set", "OR-O001", "cancelled", "no pan.")
        self.assertEqual(
            self.read("entries/OR-O001.md").split("\n")[2:6],
            [
                "status: cancelled",
                "summary: Pancakes without touching the pan.",
                "cancelled: 2026-12-02",
                "applies: src/flip/",
            ],
        )

    def test_decision_awaiting_the_user_gets_asked(self) -> None:
        self.write(
            "entries/OR-D001.md",
            "---\nid: OR-D001\nstatus: proposed\nsummary: Trust the bubbles?\n"
            "applies: src/flip/\n---\n",
        )
        self.edit("set", "OR-D001", "awaiting_user", "asked.")
        self.assertIn(
            "\nasked: 2026-12-02\napplies:", self.read("entries/OR-D001.md")
        )

    def test_refuses_a_status_of_another_type(self) -> None:
        stderr = self.refused("set", "OR-O001", "done", "served.")
        self.assertIn("OR-O001 takes a status of: proposed, active", stderr)
        self.assertIn("status: active", self.read("entries/OR-O001.md"))

    def test_refuses_the_same_status(self) -> None:
        self.assertIn(
            "OR-T001 is already done",
            self.refused("set", "OR-T001", "done", "."),
        )

    def test_refuses_a_missing_entry(self) -> None:
        self.assertIn(
            "no entry OR-T009", self.refused("set", "OR-T009", "done", "x.")
        )


class TestNew(EditTest):
    def test_task_joins_its_objective(self) -> None:
        self.write(
            "entries/OR-O001.md",
            self.read("entries/OR-O001.md")
            + "\n## Tasks\n- OR-T001: Heat.\n- OR-T002: Flip.\n"
            "\n## Notes\nHot.\n",
        )
        stdout = self.edit(
            "new", "OR-T", "Serve warm.", "--objective", "OR-O001"
        )
        self.assertTrue(
            stdout.startswith("OR-T003\nWrote entries/OR-T003.md, ")
        )
        self.assertEqual(
            self.read("entries/OR-T003.md"),
            "---\nid: OR-T003\nstatus: todo\nsummary: Serve warm.\n"
            "objective: OR-O001\n---\n\n## Scope\n\n## Done when\n",
        )
        self.assertIn(
            "- OR-T002: Flip.\n- OR-T003: Serve warm.\n\n## Notes\n",
            self.read("entries/OR-O001.md"),
        )
        self.assertIn("- OR-T003 todo: Serve warm.\n", self.log())

    def test_header_keys(self) -> None:
        self.edit(
            "new", "OR-T", "Serve.", "--objective", "OR-O001",
            "--depends", "OR-T002", "--size", "XS", "--applies", "src/serve/",
        )
        self.assertTrue(
            self.read("entries/OR-T003.md").startswith(
                "---\nid: OR-T003\nstatus: todo\nsummary: Serve.\n"
                "objective: OR-O001\ndepends: OR-T002\nsize: XS\n"
                "applies: src/serve/\n---\n"
            )
        )
        self.edit(
            "new", "OR-C", "Wash the pan.", "--applies", "src/",
            "--source", "user, 2026-12-02",
        )
        self.assertIn(
            "applies: src/\nsource: user, 2026-12-02\n---\n",
            self.read("entries/OR-C001.md"),
        )

    def test_task_starts_tasks_of_an_objective_without_any(self) -> None:
        self.edit("new", "OR-T", "Serve warm.", "--objective", "OR-O001")
        self.assertTrue(
            self.read("entries/OR-O001.md").endswith(
                "---\n\n## Tasks\n- OR-T003: Serve warm.\n"
            )
        )

    def test_body_from_stdin_and_log_text(self) -> None:
        with unittest.mock.patch(
            "sys.stdin", io.StringIO("## Decision\nUser: \"Yes.\"\n")
        ):
            stdout = self.edit(
                "new",
                "OR-D",
                "Trust the bubbles.",
                "--status",
                "accepted",
                "--applies",
                "src/flip/",
                "--body",
                "-",
                "--log",
                "asked and answered.",
            )
        self.assertTrue(stdout.startswith("OR-D001\n"))
        self.assertEqual(
            self.read("entries/OR-D001.md"),
            "---\nid: OR-D001\nstatus: accepted\nsummary: Trust the bubbles.\n"
            "applies: src/flip/\n---\n\n## Decision\nUser: \"Yes.\"\n",
        )
        self.assertIn("- OR-D001 accepted: asked and answered.\n", self.log())

    def test_question_headings_while_awaiting_the_user(self) -> None:
        self.edit(
            "new",
            "OR-D",
            "Trust the bubbles?",
            "--status",
            "awaiting_user",
            "--applies",
            "src/flip/",
        )
        self.assertEqual(
            self.read("entries/OR-D001.md"),
            "---\nid: OR-D001\nstatus: awaiting_user\n"
            "summary: Trust the bubbles?\nasked: 2026-12-02\n"
            "applies: src/flip/\n---\n\n## Question\n\n## Context\n\n"
            "## Options\n",
        )

    def test_refusals_write_nothing(self) -> None:
        for argv, message in (
            (("OR-T", "Serve."), "a task needs --objective"),
            (("OR-T", "Serve.", "--objective", "OR-O009"), "a task needs"),
            (("OR-C", "Wash the pan."), "needs --applies"),
            (
                ("OR-C", "x", "--applies", "a", "--objective", "OR-O001"),
                "only a",
            ),
            (("X", "x"), "prefix is one of"),
            (("OR-A", "x", "--applies", "a", "--status", "done"), "status of"),
            (("OR-A", "", "--applies", "a"), "summary must be one line"),
            (("OR-C", "x", "--applies", "a", "--size", "S"), "only a task"),
            (
                ("OR-T", "x", "--objective", "OR-O001", "--size", "XL"),
                "size is",
            ),
            (("OR-D", "x", "--applies", "a", "--source", "me"), "--source"),
        ):
            with self.subTest(argv=argv):
                self.assertIn(message, self.refused("new", *argv))
        status, stdout, _ = self.main("next", "OR-T")
        self.assertEqual(stdout, "OR-T003\n")
        status, stdout, _ = self.main("check")
        self.assertEqual(status, 0)


class TestLog(EditTest):
    def test_starts_the_day_then_appends(self) -> None:
        self.edit("log", "OR-T002 needs a hotter pan.")
        self.edit("log", "commit_kkkkkkkkkkkkkkkk cited for OR-AC001.")
        self.assertEqual(
            self.log(),
            "# Log: 2026-12-02\n\n- OR-T002 needs a hotter pan.\n"
            "- commit_kkkkkkkkkkkkkkkk cited for OR-AC001.\n",
        )

    def test_accepts_a_line_naming_no_id(self) -> None:
        self.edit("log", "Converted to the new release.")
        self.assertEqual(
            self.log(),
            "# Log: 2026-12-02\n\n- Converted to the new release.\n",
        )
        self.assertIn("one line", self.refused("log", "OR-T001\nhot"))

    def test_check_reports_a_commit_id_of_the_wrong_length(self) -> None:
        status, stdout, _ = self.main("log", "commit_kkkkkkkkkkkkkkkkz cited.")
        self.assertEqual(status, 1)
        self.assertIn("not a stable ID", stdout)
