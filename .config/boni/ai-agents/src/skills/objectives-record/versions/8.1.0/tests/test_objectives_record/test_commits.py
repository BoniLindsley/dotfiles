# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import re

from typing import List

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

    def test_cite_refuses_the_records_own_commit(self) -> None:
        os.chdir(self.record)
        status, stdout, stderr = self.main("cite", "HEAD")
        self.assertEqual((status, stdout), (1, ""))
        self.assertIn("is on no code branch", stderr)
        self.assertNotIn("stable-id", self.git("show-ref"))

    def subjects(self, stdout: str) -> List[str]:
        return [re.sub(r"^\S+ ", "", line) for line in self.lines(stdout)]

    def test_unrecorded_lists_commits_after_the_newest_cited(self) -> None:
        status, stdout, stderr = self.main("unrecorded")
        self.assertEqual((status, self.subjects(stdout)), (1, ["add: first"]))
        self.assertEqual(
            stderr,
            "No cited commit on main: the record cites no commits yet.\n"
            "1 commit on main; all follow.\n",
        )
        stable_id = self.cite("HEAD")
        self.write(
            "log/2026-12-02.md",
            "# Log: 2026-12-02\n\n- OR-T001 done: %s.\n" % stable_id,
        )
        self.assertEqual(self.main("unrecorded"), (0, "", ""))
        self.commit_code("second")
        status, stdout, _ = self.main("unrecorded")
        self.assertEqual(status, 0)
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
            "# Log: 2026-12-02\n\n- OR-T001 done: %sk.\n" % stable_id,
        )
        status, stdout, _ = self.main("unrecorded")
        self.assertEqual((status, self.subjects(stdout)), (1, ["add: first"]))

    def test_unrecorded_without_notes_lists_the_newest_ten(self) -> None:
        for number in range(11):
            self.commit_code("c%02d" % number)
        self.write(
            "log/2026-12-02.md",
            "# Log: 2026-12-02\n\n- OR-T001 done: commit_kkkkkkkkkkkkkkkk.\n",
        )
        status, stdout, stderr = self.main("unrecorded")
        self.assertEqual(status, 1)
        self.assertEqual(
            self.subjects(stdout), ["add: c%02d" % n for n in range(10, 0, -1)]
        )
        self.assertEqual(
            stderr,
            "No cited commit on main: refs/notes/stable-id is missing;"
            " the record cites 1 commit.\n"
            "12 commits on main; the newest 10 follow.\n",
        )

    def test_unrecorded_with_cited_commits_off_the_trunk(self) -> None:
        self.git("switch", "-q", "-c", "topic")
        self.commit_code("topic")
        stable_id = self.cite("HEAD")
        self.git("switch", "-q", "main")
        self.write(
            "log/2026-12-02.md",
            "# Log: 2026-12-02\n\n- OR-T001 done: %s.\n" % stable_id,
        )
        status, stdout, stderr = self.main("unrecorded")
        self.assertEqual((status, self.subjects(stdout)), (1, ["add: first"]))
        self.assertIn(
            "the record cites 1 commit, and none is on it;", stderr
        )
