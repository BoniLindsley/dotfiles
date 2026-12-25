# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os

# Internal modules.
from . import base


class TestList(base.RecordTest):
    def test_open_entries_by_type_then_objective(self) -> None:
        self.write(
            "entries/OR-D001.md",
            "---\nid: OR-D001\nstatus: accepted\nsummary: Trust the bubbles.\n"
            "applies: src/flip/\n---\n",
        )
        status, stdout, _ = self.main("list")
        self.assertEqual(status, 0)
        self.assertEqual(
            self.lines(stdout),
            [
                "- OR-O001 `[active]` Pancakes without touching the pan.",
                "- OR-T002 `[in_progress]` OR-O001:"
                " Flip when the bubbles stop.",
                "- OR-D001 `[accepted]` Trust the bubbles.",
            ],
        )


class TestApplies(base.RecordTest):
    def test_directory_covers_paths_below_it(self) -> None:
        _, stdout, _ = self.main("applies", "src/flip/watch.py")
        self.assertEqual(self.lines(stdout), ["OR-O001", "OR-T002"])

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
        self.append_log("- OR-T007 renamed: now OR-T003.")
        _, stdout, _ = self.main("next", "OR-T")
        self.assertEqual(stdout, "OR-T008\n")

    def test_not_from_other_text(self) -> None:
        self.append_log("- OR-T001: as D-27, and flipbot:OR-T090.")
        _, stdout, _ = self.main("next", "OR-T")
        self.assertEqual(stdout, "OR-T003\n")
        _, stdout, _ = self.main("next", "OR-D")
        self.assertEqual(stdout, "OR-D001\n")

    def test_whole_prefix_only(self) -> None:
        for prefix in ("T", "OR-", "OR-X", "or-t"):
            with self.subTest(prefix=prefix):
                status, stdout, stderr = self.main("next", prefix)
                self.assertEqual((status, stdout), (1, ""))
                self.assertIn("prefix is one of: OR-O, OR-T", stderr)

    def test_criteria_only_where_defined(self) -> None:
        self.write(
            "entries/OR-O001.md",
            self.read("entries/OR-O001.md")
            + "\n## Acceptance criteria\n- OR-AC004: Flips once.\n"
            "\n## Delivered\n- OR-AC009: evidence, not a definition.\n"
            "OR-AC012 by OR-T001.\n",
        )
        _, stdout, _ = self.main("next", "OR-C")
        self.assertEqual(stdout, "OR-C001\n")
        _, stdout, _ = self.main("next", "OR-AC")
        self.assertEqual(stdout, "OR-AC005\n")


class TestFind(base.RecordTest):
    def test_from_inside_the_record(self) -> None:
        os.chdir(os.path.join(self.record, "entries"))
        _, stdout, _ = self.main("next", "OR-O")
        self.assertEqual(stdout, "OR-O002\n")

    def test_from_the_checkout_through_the_meta_branch(self) -> None:
        self.init_meta_branch()
        os.chdir(os.path.join(self.code))
        _, stdout, _ = self.main("next", "OR-O")
        self.assertEqual(stdout, "OR-O002\n")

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
