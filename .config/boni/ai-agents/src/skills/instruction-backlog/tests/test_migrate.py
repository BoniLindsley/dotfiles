# responsibility: Check backlog discovery and the first-use move together.

# Standard libraries.
import os
import subprocess
import tempfile
import unittest

from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]


class MigrationTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "a project"
        self.root.mkdir()
        self.old = self.root / ".meta" / "instruction-backlog"
        self.new = self.root / ".boni" / "instruction-backlog"

    def query(self, *args: str, success: bool = True) -> str:
        result = subprocess.run(
            ["bash", str(SKILL / "version.sh")] + list(args)
            + [str(self.root)],
            stderr=subprocess.PIPE,
            stdout=subprocess.PIPE,
            universal_newlines=True,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout.strip()

    def prepare(self, version: str = "3.1.0") -> None:
        entry = self.old / "I-001"
        entry.mkdir(parents=True)
        self.old.with_suffix(".md").touch()
        (self.old / "version").write_text(version + "\n")
        (entry / "decisions.md").write_text("status: active\n")
        (entry / "description.md").write_text("keep this\n")
        (entry / "instructions.md").write_text("correction\n")

    def test_discover_move_load_and_repeat(self) -> None:
        self.assertEqual(self.query("--migrate"), "")
        self.assertFalse(self.new.parent.exists())
        self.prepare()
        self.assertEqual(self.query(), "3.1.0")
        self.assertTrue(self.old.exists())
        self.assertEqual(self.query("--migrate"), "3.3.0")
        self.assertEqual(self.query("--migrate"), "3.3.0")
        self.assertEqual(self.query(), "3.3.0")
        self.assertFalse(self.old.exists())
        self.assertFalse(self.old.with_suffix(".md").exists())
        self.assertTrue(self.new.with_suffix(".md").exists())
        output = subprocess.check_output(
            ["bash", str(SKILL / "versions/3.3.0/load.sh"), str(self.root)]
        )
        self.assertIn(b"keep this", output)

    def test_split_move_stops_then_resumes_after_repair(self) -> None:
        self.prepare("3.2.0")
        self.new.parent.mkdir()
        self.old.rename(self.new)
        self.query("--migrate", success=False)
        self.assertEqual((self.new / "version").read_text(), "3.2.0\n")
        self.old.with_suffix(".md").rename(self.new.with_suffix(".md"))
        self.assertEqual(self.query("--migrate"), "3.3.0")

    def test_conflicting_or_missing_parts(self) -> None:
        self.prepare()
        self.new.mkdir(parents=True)
        self.query("--migrate", success=False)
        self.new.rmdir()
        self.old.with_suffix(".md").unlink()
        self.query("--migrate", success=False)
        self.assertTrue(self.old.exists())

    def test_legacy_requires_user(self) -> None:
        self.old.parent.mkdir()
        self.old.with_suffix(".md").write_text("# Backlog\n")
        self.assertEqual(self.query(), "2.1.0")
        self.query("--migrate", success=False)
        self.assertFalse(self.new.exists())

    def test_bad_entry_and_link_leave_state_intact(self) -> None:
        self.prepare()
        self.new.parent.symlink_to(self.old.parent)
        self.query("--migrate", success=False)
        self.new.parent.unlink()
        (self.old / "I-001" / "decisions.md").write_text("bad\n")
        self.query("--migrate", success=False)
        self.assertTrue(self.old.exists())

    def test_git_exclusions_and_tracked_refusal(self) -> None:
        def git(*args: str) -> bytes:
            return subprocess.check_output(
                ["git"] + list(args), cwd=str(self.root)
            )

        git("init", "-q")
        self.prepare("3.0.0")
        git("add", "-f", ".meta")
        self.query("--migrate", success=False)
        git("rm", "--cached", "-qr", ".meta")
        self.assertEqual(self.query("--migrate"), "3.3.0")
        (self.new.parent / "visible").touch()
        self.assertEqual(
            git("status", "--short", "-uall"), b"?? .boni/visible\n"
        )

    def test_empty_marker_is_not_a_legacy_backlog(self) -> None:
        self.old.parent.mkdir()
        self.old.with_suffix(".md").touch()
        self.query(success=False)
        self.query("--migrate", success=False)
        self.assertFalse(self.new.exists())

    def test_guard_both_record_roots(self) -> None:
        project = self.root
        for state in (".meta", ".boni"):
            self.root = project / state / "objectives"
            self.root.mkdir(parents=True)
            self.query("--migrate", success=False)

    def test_missing_active_instructions_preserves_old_version(self) -> None:
        self.prepare()
        (self.old / "I-001" / "instructions.md").unlink()
        self.query("--migrate", success=False)
        self.assertEqual(self.query(), "3.1.0")
        self.assertFalse(self.new.exists())
