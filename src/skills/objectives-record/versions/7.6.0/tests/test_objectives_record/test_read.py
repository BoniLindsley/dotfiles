# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os

# Internal modules.
from . import base


class TestList(base.RecordTest):
    def test_open_entries_by_type_then_objective(self) -> None:
        self.write(
            "entries/D-001.md",
            "---\nid: D-001\nstatus: accepted\nsummary: Trust the bubbles.\n"
            "applies: src/flip/\n---\n",
        )
        status, stdout, _ = self.main("list")
        self.assertEqual(status, 0)
        self.assertEqual(
            self.lines(stdout),
            [
                "- O-001 `[active]` Pancakes without touching the pan.",
                "- T-002 `[in_progress]` O-001: Flip when the bubbles stop.",
                "- D-001 `[accepted]` Trust the bubbles.",
            ],
        )


class TestApplies(base.RecordTest):
    def test_directory_covers_paths_below_it(self) -> None:
        _, stdout, _ = self.main("applies", "src/flip/watch.py")
        self.assertEqual(self.lines(stdout), ["O-001", "T-002"])

    def test_other_path(self) -> None:
        _, stdout, _ = self.main("applies", "src/heat.py")
        self.assertEqual(stdout, "")


class TestNext(base.RecordTest):
    def append_log(self, line: str) -> None:
        with open(
            os.path.join(self.record, "log", "2026-12-01.md"), "a"
        ) as file:
            file.write(line + "\n")

    def test_highest_entry_file_or_rename(self) -> None:
        self.append_log("- T-007 renamed: now T-003.")
        _, stdout, _ = self.main("next", "T")
        self.assertEqual(stdout, "T-008\n")

    def test_not_from_other_text(self) -> None:
        self.append_log("- T-001: as D-27, and flipbot:T-090.")
        _, stdout, _ = self.main("next", "T")
        self.assertEqual(stdout, "T-003\n")
        _, stdout, _ = self.main("next", "D")
        self.assertEqual(stdout, "D-001\n")

    def test_criteria_only_where_defined(self) -> None:
        self.write(
            "entries/O-001.md",
            self.read("entries/O-001.md")
            + "\n## Acceptance criteria\n- AC-004: Flips once.\n"
            "\n## Delivered\n- AC-009: evidence, not a definition.\n"
            "AC-012 by T-001.\n",
        )
        _, stdout, _ = self.main("next", "C")
        self.assertEqual(stdout, "C-001\n")
        _, stdout, _ = self.main("next", "AC")
        self.assertEqual(stdout, "AC-005\n")


class TestFind(base.RecordTest):
    def test_from_inside_the_record(self) -> None:
        os.chdir(os.path.join(self.record, "entries"))
        _, stdout, _ = self.main("next", "O")
        self.assertEqual(stdout, "O-002\n")

    def test_from_the_checkout_through_the_meta_branch(self) -> None:
        self.init_meta_branch()
        os.chdir(os.path.join(self.code))
        _, stdout, _ = self.main("next", "O")
        self.assertEqual(stdout, "O-002\n")

    def test_no_record(self) -> None:
        os.chdir(self.root)
        status, stdout, stderr = self.main("list")
        self.assertEqual(status, 1)
        self.assertEqual(stdout, "")
        self.assertIn("no objectives record found", stderr)


class TestUsage(base.RecordTest):
    def test_no_command(self) -> None:
        status, _, stderr = self.main()
        self.assertEqual(status, 2)
        self.assertIn("record list", stderr)
