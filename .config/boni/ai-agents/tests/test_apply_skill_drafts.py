# responsibility: Install only from the intended project into a scratch copy.

# Standard libraries.
import os
import subprocess
import tempfile
import unittest

from pathlib import Path

INSTALL = Path(__file__).resolve().parents[1] / "bin/apply-skill-drafts.bash"


class DraftsTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.project = root / "nested project"
        self.project.mkdir()
        self.target = root / "target" / "sample" / "SKILL.md"
        self.target.parent.mkdir(parents=True)
        self.target.write_text("installed")
        self.draft(root, ".meta", "parent")
        self.draft(root, ".boni", "other parent")

    def draft(self, project: Path, state: str, content: str) -> Path:
        source = project / state / "drafts" / "skills"
        (source / "sample").mkdir(parents=True)
        (source / "sample" / "SKILL.md").write_text(content)
        return source

    def install(self, *args: str, success: bool = True) -> None:
        result = subprocess.run(
            ["bash", str(INSTALL)] + list(args),
            cwd=str(self.project),
            env=dict(
                os.environ, AGENTS_SKILLS_DIR=str(self.target.parents[1])
            ),
            input=b"1\n1\n",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)

    def test_never_search_upwards(self) -> None:
        self.install("--all", success=False)
        subprocess.check_call(["git", "init", "-q", str(self.project)])
        self.install(success=False)
        self.assertEqual(self.target.read_text(), "installed")

    def test_ambiguous_until_explicit(self) -> None:
        old = self.draft(self.project, ".meta", "old")
        self.install("--all", success=False)
        self.draft(self.project, ".boni", "new")
        self.install("--all", success=False)
        self.install(success=False)
        self.assertEqual(self.target.read_text(), "installed")
        self.install("--all", str(old))
        self.assertEqual(self.target.read_text(), "old")

    def test_unrelated_state_and_both_modes(self) -> None:
        (self.project / ".meta" / "objectives").mkdir(parents=True)
        source = self.draft(self.project, ".boni", "new")
        self.install()
        self.assertEqual(self.target.read_text(), "new")
        (source / "sample" / "SKILL.md").write_text("newer")
        self.install("--all")
        self.assertEqual(self.target.read_text(), "newer")
