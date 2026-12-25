# responsibility: First use in a standalone directory or registered worktree.

# Standard libraries.
import os
import subprocess
import sys

# Internal modules.
from . import base

RELEASE = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
HELPER = os.path.abspath(os.path.join(RELEASE, "bin", "record"))


class MigrationTest(base.RecordTest):
    def migrate(self, success: bool = True) -> None:
        result = subprocess.run(
            [sys.executable, HELPER, "migrate", self.code],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)

    def old(self, version: str = "8.0.0") -> None:
        self.write("OBJECTIVES.md", base.INDEX.format(version=version))
        os.rename(".boni", ".meta")
        self.record = self.record.replace("/.boni/", "/.meta/")

    def test_standalone_and_repeat(self) -> None:
        self.old()
        self.migrate()
        self.record = os.path.join(self.code, ".boni", "objectives")
        self.assertIn("version 8.2.0.", self.read("OBJECTIVES.md"))
        self.assertFalse(os.path.exists(".meta/objectives"))
        self.migrate()
        self.assertEqual(self.main("check")[0], 0)

    def test_resume_after_move(self) -> None:
        self.write("OBJECTIVES.md", base.INDEX.format(version="8.1.0"))
        self.migrate()
        self.assertEqual(self.main("check")[0], 0)

    def test_refuse_conflicts_and_bad_records(self) -> None:
        self.old()
        os.makedirs(".boni/objectives")
        self.migrate(False)
        os.rmdir(".boni/objectives")
        self.write("entries/OR-T001.md", "broken")
        self.migrate(False)
        self.assertIn("version 8.0.0.", self.read("OBJECTIVES.md"))

    def test_refuse_older_and_links(self) -> None:
        self.old("7.6.0")
        self.migrate(False)
        self.write("OBJECTIVES.md", base.INDEX.format(version="8.1.0"))
        os.symlink(self.root, ".boni")
        self.migrate(False)
        self.assertFalse(
            os.path.exists(os.path.join(self.root, "objectives"))
        )

    def old_worktree(self) -> None:
        self.init_meta_branch()
        os.makedirs(".meta/objectives")
        self.git(
            "worktree", "move",
            ".boni/objectives/main", ".meta/objectives/main",
        )
        os.rmdir(".boni/objectives")
        self.record = self.record.replace("/.boni/", "/.meta/")
        self.write("OBJECTIVES.md", base.INDEX.format(version="8.1.0"))
        self.git("commit", "-qam", "old pin", cwd=self.record)
        with open(".git/info/exclude", "w") as file:
            file.write("/.meta/")

    def test_registered_move_and_reversal(self) -> None:
        self.old_worktree()
        before = self.git("rev-parse", "HEAD", cwd=self.record)
        self.migrate()
        self.record = self.record.replace("/.meta/", "/.boni/")
        self.assertEqual(
            before, self.git("rev-parse", "HEAD", cwd=self.record)
        )
        self.assertEqual(self.main("check")[0], 0)
        self.assertEqual(self.main("log", "after move")[0], 0)
        self.migrate()
        self.assertIn(".boni/objectives/main", self.git("worktree", "list"))
        self.git("check-ignore", "-q", ".boni/objectives/probe")
        self.assertEqual(self.git("status", "--short"), "")
        self.git(
            "worktree", "move",
            ".boni/objectives/main", ".meta/objectives/main",
        )
        self.record = self.record.replace("/.boni/", "/.meta/")
        self.write("OBJECTIVES.md", base.INDEX.format(version="8.1.0"))
        text = self.git("grep", "--untracked", "after move", cwd=self.record)
        self.assertIn("after move", text)

    def test_does_not_move_locked_or_dirty_worktree(self) -> None:
        self.old_worktree()
        self.git("worktree", "lock", ".meta/objectives/main")
        self.migrate(False)
        self.git("worktree", "unlock", ".meta/objectives/main")
        self.write("entries/uncommitted", "keep")
        self.migrate(False)
        self.assertEqual(self.read("entries/uncommitted"), "keep")

    def test_missing_registration_target_stops_creation(self) -> None:
        self.old_worktree()
        os.rename(".meta/objectives/main", "elsewhere")
        self.migrate(False)
        self.assertFalse(os.path.exists(".boni/objectives/main"))

    def test_detached_and_unchecked_out(self) -> None:
        self.old_worktree()
        self.git("switch", "-q", "--detach", cwd=self.record)
        self.migrate(False)
        self.git("worktree", "remove", ".meta/objectives/main")
        self.migrate(False)
        self.assertIn("meta/main/objectives", self.git("branch", "--list"))

    def test_second_branch_requires_selection(self) -> None:
        self.old_worktree()
        self.git("branch", "meta/other/objectives", "meta/main/objectives")
        self.migrate(False)
        self.assertIn("version 8.1.0.", self.read("OBJECTIVES.md"))

    def test_sparse_worktree(self) -> None:
        self.old_worktree()
        worktree = os.path.dirname(self.record)
        # Git 2.30.2 treats --no-cone as a pattern in set.
        self.git("sparse-checkout", "init", "--no-cone", cwd=worktree)
        self.git("sparse-checkout", "set", "/objectives/", cwd=worktree)
        self.migrate()
        self.assertEqual(self.main("check")[0], 0)
        self.assertEqual(
            self.git("sparse-checkout", "list", cwd=".boni/objectives/main"),
            "/objectives/\n",
        )

    def test_empty_project(self) -> None:
        os.rename(".boni", "elsewhere")
        self.migrate()
        self.assertFalse(os.path.exists(".boni"))

    def test_standalone_move_cannot_carry_a_worktree(self) -> None:
        self.old()
        self.init_git()
        self.git("worktree", "add", "-q", "--detach", ".meta/objectives/other")
        self.migrate(False)
        self.assertIn("version 8.0.0.", self.read("OBJECTIVES.md"))
        self.assertTrue(os.path.isfile(".meta/objectives/other/.git"))
