# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import shutil
import tempfile
import unittest.mock

from typing import List

# Internal modules.
import objectives_record.snapshot

from . import base


class TestSnapshot(base.RecordTest):
    def setUp(self) -> None:
        super().setUp()
        self.target = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.target)
        self.outside = os.path.join(self.root, "outside.md")
        with open(self.outside, "w") as file:
            file.write("secret\n")

    def take(self, record: str = "") -> List[str]:
        objectives_record.snapshot.take(record or self.record, self.target)
        found = []
        for root, directories, files in os.walk(self.target):
            directories.sort()
            for name in sorted(files):
                found.append(
                    os.path.relpath(os.path.join(root, name), self.target)
                )
        return found

    def refused(self, record: str = "") -> str:
        with self.assertRaises(
            objectives_record.snapshot.Unreadable
        ) as raised:
            self.take(record)
        self.assertEqual(raised.exception.exit_status, 5)
        return str(raised.exception)

    def test_copies_index_entries_and_log(self) -> None:
        self.write("data/OR-T002/photo.md", "not read\n")
        self.write("log/old/2026-11-01.md", "# Log: 2026-11-01\n")
        self.assertEqual(
            self.take(self.record + "/"),
            [
                "OBJECTIVES.md",
                "entries/OR-O001.md",
                "entries/OR-T001.md",
                "entries/OR-T002.md",
                "log/2026-12-01.md",
                "log/old/2026-11-01.md",
            ],
        )
        with open(os.path.join(self.target, "entries", "OR-T002.md")) as file:
            self.assertEqual(file.read(), self.read("entries/OR-T002.md"))

    def test_log_is_optional(self) -> None:
        shutil.rmtree(os.path.join(self.record, "log"))
        self.assertEqual(len(self.take()), 4)

    def test_refuses_a_symlinked_entry(self) -> None:
        os.symlink(
            self.outside, os.path.join(self.record, "entries", "OR-T003.md")
        )
        self.assertEqual(
            self.refused(),
            "entries/OR-T003.md: a symlink, or not what a record has",
        )

    def test_refuses_a_symlinked_index(self) -> None:
        index = os.path.join(self.record, "OBJECTIVES.md")
        os.rename(index, self.outside)
        os.symlink(self.outside, index)
        self.assertEqual(
            self.refused(),
            "OBJECTIVES.md: a symlink, or not what a record has",
        )

    def test_refuses_a_symlinked_directory(self) -> None:
        log = os.path.join(self.record, "log")
        os.rename(log, os.path.join(self.root, "log"))
        os.symlink(os.path.join(self.root, "log"), log)
        self.assertEqual(
            self.refused(), "log: a symlink, or not what a record has"
        )

    def test_refuses_a_symlinked_record(self) -> None:
        link = os.path.join(self.root, "link")
        os.symlink(self.record, link)
        self.assertIn("a symlink", self.refused(link + "/"))

    def test_refuses_a_fifo(self) -> None:
        os.mkfifo(os.path.join(self.record, "log", "pipe.md"))
        self.assertEqual(self.refused(), "log/pipe.md: not a regular file")

    def test_refuses_a_large_file(self) -> None:
        limit = len(self.read("OBJECTIVES.md"))
        self.write("log/2026-12-02.md", "x" * (limit + 1))
        with unittest.mock.patch.object(
            objectives_record.snapshot, "FILE_LIMIT", limit
        ):
            self.assertEqual(
                self.refused(), "log/2026-12-02.md: over %d bytes" % limit
            )
            self.write("log/2026-12-02.md", "x" * limit)
            shutil.rmtree(self.target)
            os.mkdir(self.target)
            self.assertIn("log/2026-12-02.md", self.take())

    def test_refuses_too_many_files(self) -> None:
        with unittest.mock.patch.object(
            objectives_record.snapshot, "FILES_LIMIT", 4
        ):
            self.assertEqual(self.refused(), "over 4 files to read")

    def test_refuses_deep_directories(self) -> None:
        self.write("log/a/b/c.md", "")
        with unittest.mock.patch.object(
            objectives_record.snapshot, "DEPTH_LIMIT", 1
        ):
            self.assertEqual(self.refused(), "log/a/b: over 1 levels deep")

    def test_refuses_a_directory_not_a_record(self) -> None:
        os.remove(os.path.join(self.record, "OBJECTIVES.md"))
        self.assertEqual(
            self.refused(),
            "%s: not a record's objectives/ directory" % self.record,
        )
