# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import re

# Internal modules.
from . import base


class TestCommits(base.RecordTest):
    def setUp(self) -> None:
        super().setUp()
        self.init_meta_branch()

    def cite(self, commit: str) -> str:
        status, stdout, _ = self.main("cite", commit)
        self.assertEqual(status, 0)
        return stdout.strip()

    def test_cite_keeps_the_id(self) -> None:
        stable_id = self.cite("HEAD")
        self.assertRegex(stable_id, r"^commit_[k-z]{16}$")
        self.assertEqual(self.cite("main"), stable_id)
        self.assertIn(
            "refs/notes/stable-id",
            self.git("config", "--get-all", "notes.rewriteRef"),
        )

    def test_cite_resolves_in_the_code_checkout(self) -> None:
        first = self.git("rev-parse", "HEAD").strip()
        self.commit_code("second")
        stable_id = self.cite("HEAD")
        self.assertNotEqual(stable_id, self.cite(first))
        _, stdout, _ = self.main("commit", stable_id)
        self.assertRegex(stdout, r"^[0-9a-f]+ add: second\n$")

    def test_unrecorded_lists_commits_after_the_newest_cited(self) -> None:
        _, stdout, _ = self.main("unrecorded")
        self.assertEqual(
            [re.sub(r"^\S+ ", "", line) for line in self.lines(stdout)],
            ["add: first"],
        )
        stable_id = self.cite("HEAD")
        self.write(
            "log/2026-12-02.md",
            "# Log: 2026-12-02\n\n- T-001 done: %s.\n" % stable_id,
        )
        _, stdout, _ = self.main("unrecorded")
        self.assertEqual(stdout, "")
        self.commit_code("second")
        _, stdout, _ = self.main("unrecorded")
        self.assertEqual(
            [re.sub(r"^\S+ ", "", line) for line in self.lines(stdout)],
            ["add: second"],
        )
        status, stdout, _ = self.main("check")
        self.assertEqual((status, stdout), (0, "No problems found.\n"))

    def test_unrecorded_ignores_a_longer_word(self) -> None:
        stable_id = self.cite("HEAD")
        self.write(
            "log/2026-12-02.md",
            "# Log: 2026-12-02\n\n- T-001 done: %sk.\n" % stable_id,
        )
        _, stdout, _ = self.main("unrecorded")
        self.assertEqual(
            [re.sub(r"^\S+ ", "", line) for line in self.lines(stdout)],
            ["add: first"],
        )
