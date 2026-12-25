# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import json
import os
import subprocess
import sys
import tempfile
import unittest.mock

from typing import Dict, Tuple

# Internal modules.
import objectives_record.layout
import objectives_record.status

from . import base
from . import test_launcher


class TestStatus(base.RecordTest):
    def status(self, record: str = "") -> Tuple[int, Dict[str, object], str]:
        status, stdout, stderr = self.main("status", record or self.record)
        return status, json.loads(stdout) if status == 0 else {}, stderr

    def report(self) -> Dict[str, object]:
        status, found, stderr = self.status()
        self.assertEqual((status, stderr), (0, ""))
        return found

    def test_good_record(self) -> None:
        self.assertEqual(
            self.report(),
            {
                "format": 1,
                "version": objectives_record.layout.VERSION,
                "entries": [
                    {
                        "id": "OR-O001",
                        "type": "objective",
                        "status": "active",
                        "summary": "Pancakes without touching the pan.",
                    },
                    {
                        "id": "OR-T002",
                        "type": "task",
                        "status": "in_progress",
                        "summary": "Flip when the bubbles stop.",
                        "objective": "OR-O001",
                        "blocked_by": [],
                    },
                ],
                "index": {
                    "current_task": "OR-T002",
                    "blockers": "none",
                    "waiting_on_the_user": "none",
                    "next_action": "Flip the pancake.",
                },
                "problems": [],
                "problems_total": 0,
            },
        )

    def test_output_is_stable_json(self) -> None:
        _, first, _ = self.main("status", self.record)
        _, second, _ = self.main("status", self.record)
        self.assertEqual(first, second)
        self.assertTrue(first.endswith("}\n"))

    def test_entries_reported_and_blocked_by(self) -> None:
        entries = {
            "OR-D001": "accepted",
            "OR-D002": "awaiting_user",
            "OR-D003": "deferred",
            "OR-D004": "rejected",
            "OR-C001": "active",
            "OR-C002": "retired",
            "OR-A001": "holds",
            "OR-A002": "unverified",
            "OR-O002": "completed",
        }
        for entry_id, entry_status in entries.items():
            self.write(
                "entries/%s.md" % entry_id,
                "---\nid: %s\nstatus: %s\nsummary: %s.\n%s---\n"
                % (
                    entry_id,
                    entry_status,
                    entry_id,
                    "revisit: when the pan is hot\n"
                    if entry_id == "OR-D003"
                    else "",
                ),
            )
        self.write(
            "entries/OR-T003.md",
            "---\nid: OR-T003\nstatus: todo\nsummary: Serve.\n"
            "objective: OR-O001\n"
            "depends: OR-T001, OR-T002, OR-D001, OR-D002, OR-D004, OR-C001,"
            " OR-C002, OR-A001, OR-A002, OR-T009, OR-T002, flipbot:OR-T001,"
            " the user's review\n"
            "---\n",
        )
        found = self.report()["entries"]
        self.assertEqual(
            [(row["id"], row["status"]) for row in found],
            [
                ("OR-O001", "active"),
                ("OR-T002", "in_progress"),
                ("OR-T003", "todo"),
                ("OR-D002", "awaiting_user"),
                ("OR-D003", "deferred"),
            ],
        )
        self.assertEqual(
            found[2]["blocked_by"],
            ["OR-T002", "OR-D002", "OR-A002", "OR-T009"],
        )
        self.assertTrue(found[2]["depends"].endswith(", the user's review"))
        self.assertNotIn("depends", found[1])
        self.assertEqual(found[4]["revisit"], "when the pan is hot")
        self.assertNotIn("revisit", found[3])

    def test_entries_by_number_and_header_only(self) -> None:
        for entry_id in ("OR-T999", "OR-T1000"):
            self.write(
                "entries/%s.md" % entry_id,
                "---\nid: %s\nstatus: todo\nsummary: Serve.\n"
                "objective: OR-O001\n\ndepends: OR-T009\n" % entry_id,
            )
        self.write(
            "entries/OR-D001.md",
            "---\nid: OR-D001\nstatus: deferred\nsummary: Jam.\n---\n"
            "revisit: never read\n",
        )
        found = self.report()["entries"]
        self.assertEqual(
            [row["id"] for row in found],
            ["OR-O001", "OR-T002", "OR-T999", "OR-T1000", "OR-D001"],
        )
        self.assertEqual(found[2]["blocked_by"], [])
        self.assertIsNone(found[4]["revisit"])

    def test_index_text(self) -> None:
        index = base.INDEX.replace(
            "- Blockers: none\n",
            "- Blockers: the pan,\n  still cold.\n"
            "- Position: here,\n  and on.\n",
        ).replace("- Waiting on the user: none\n", "")
        self.write("OBJECTIVES.md", index)
        long_action = "x" * (objectives_record.status.TEXT_LIMIT + 1)
        self.write(
            "OBJECTIVES.md",
            self.read("OBJECTIVES.md").replace(
                "Flip the pancake.", long_action
            ),
        )
        found = self.report()["index"]
        self.assertEqual(found["blockers"], "the pan,\nstill cold.")
        self.assertIsNone(found["waiting_on_the_user"])
        self.assertEqual(
            len(found["next_action"]), objectives_record.status.TEXT_LIMIT
        )
        self.assertTrue(found["next_action"].endswith("x..."))

    def test_index_text_continued_or_missing(self) -> None:
        index = base.INDEX.replace(
            "- Current task: OR-T002\n",
            "- Current task: OR-T002,\n  then on.\n",
        ).replace("### Next action\n\nFlip the pancake.\n\n", "")
        self.write("OBJECTIVES.md", index)
        found = self.report()["index"]
        self.assertEqual(found["current_task"], "OR-T002,\nthen on.")
        self.assertIsNone(found["next_action"])

    def test_long_problem(self) -> None:
        line = "x" * objectives_record.status.TEXT_LIMIT
        self.write("log/2026-12-02.md", "# Log: 2026-12-02\n\n%s\n" % line)
        problem = self.report()["problems"][0]
        self.assertEqual(len(problem), objectives_record.status.TEXT_LIMIT)
        self.assertTrue(problem.endswith("x..."))

    def test_problems_without_git(self) -> None:
        self.init_git()
        self.write(
            "log/2026-12-02.md",
            "# Log: 2026-12-02\n\nnot a log line\n"
            "- commit_kkkkkkkkkkkkkkkk cited, on no branch.\n"
            "- commit_kkk too short.\n",
        )
        with unittest.mock.patch.object(
            objectives_record.status, "PROBLEMS_LIMIT", 1
        ), unittest.mock.patch(
            "subprocess.run", side_effect=AssertionError("ran a command")
        ), unittest.mock.patch(
            "subprocess.Popen", side_effect=AssertionError("ran a command")
        ):
            found = self.report()
        self.assertEqual(
            found["problems"],
            ["log/2026-12-02.md:3:not a log line  (log line format)"],
        )
        self.assertEqual(found["problems_total"], 2)
        status, stdout, _ = self.main("check")
        self.assertEqual(status, 1)
        self.assertIn("(no commit on a code branch has this ID)", stdout)

    def test_runs_without_git_on_path(self) -> None:
        empty = tempfile.mkdtemp(dir=self.root)
        completed = subprocess.run(
            [sys.executable, test_launcher.RECORD, "status", self.record],
            cwd=empty,
            env={"PATH": empty, "HOME": self.root},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            check=False,
        )
        self.assertEqual((completed.returncode, completed.stderr), (0, ""))
        self.assertEqual(json.loads(completed.stdout)["format"], 1)

    def test_broken_fixed_lines(self) -> None:
        self.write("entries/OR-T004.md", "---\nid: OR-T004\n")
        status, _, stderr = self.status()
        self.assertEqual(status, 3)
        self.assertIn("entries/OR-T004.md:3: (missing)", stderr)
        os.remove(os.path.join(self.record, "entries", "OR-T004.md"))
        self.write(
            "entries/OR-T003.md",
            "---\nid: OR-T003\nstatus: bogus\nsummary: Serve.\n"
            "objective: OR-O001\n---\n",
        )
        self.assertEqual(
            self.status(),
            (
                3,
                {},
                "record: fixed lines not in their form:\n"
                "entries/OR-T003.md:3: status: bogus\n",
            ),
        )

    def test_version_line(self) -> None:
        index = self.read("OBJECTIVES.md")
        version = objectives_record.layout.VERSION
        self.write(
            "OBJECTIVES.md",
            index.replace("version %s." % version, "version 7.0.0."),
        )
        self.assertEqual(
            self.status(),
            (
                4,
                {},
                "record: OBJECTIVES.md: version 7.0.0; this helper is %s\n"
                % version,
            ),
        )
        for broken in ("version some.", "version ."):
            self.write(
                "OBJECTIVES.md",
                index.replace("version %s." % version, broken),
            )
            status, _, stderr = self.status()
            self.assertEqual(status, 3)
            self.assertIn("no single version line", stderr)
        self.write("OBJECTIVES.md", index + index)
        self.assertEqual(self.status()[0], 3)

    def test_unreadable(self) -> None:
        os.symlink(
            os.path.join(self.record, "entries", "OR-T001.md"),
            os.path.join(self.record, "entries", "OR-T003.md"),
        )
        self.assertEqual(
            self.status(),
            (
                5,
                {},
                "record: entries/OR-T003.md: "
                "a symlink, or not what a record has\n",
            ),
        )
        os.remove(os.path.join(self.record, "entries", "OR-T003.md"))
        with open(
            os.path.join(self.record, "log", "2026-12-02.md"), "wb"
        ) as file:
            file.write(b"- \xff\n")
        status, _, stderr = self.status()
        self.assertEqual(status, 5)
        self.assertIn("record: not UTF-8: ", stderr)
        self.assertEqual(self.status(self.root)[0], 5)

    def test_messages(self) -> None:
        os.mkdir(os.path.join(self.record, "entries", "OR-T009.md"))
        self.assertEqual(
            self.status(),
            (5, {}, "record: entries/OR-T009.md: Is a directory\n"),
        )
        os.rmdir(os.path.join(self.record, "entries", "OR-T009.md"))
        os.mkfifo(os.path.join(self.record, "log", "a\x1b[31m\nforged.md"))
        self.assertEqual(
            self.status(),
            (
                5,
                {},
                "record: log/a\\x1b[31m\\nforged.md: not a regular file\n",
            ),
        )

    def test_host_side_error(self) -> None:
        with unittest.mock.patch(
            "tempfile.mkdtemp", side_effect=OSError(28, "No space left")
        ):
            self.assertEqual(
                self.status(),
                (
                    1,
                    {},
                    "record: cannot copy the record: "
                    "[Errno 28] No space left\n",
                ),
            )

    def test_usage(self) -> None:
        with self.assertRaises(SystemExit) as raised:
            self.main("status")
        self.assertEqual(raised.exception.code, 2)
