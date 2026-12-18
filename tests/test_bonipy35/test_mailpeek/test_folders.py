#!/usr/bin/env python3

# Standard libraries.
import pathlib
import threading

from typing import List
from unittest.mock import Mock

# External dependencies.
import pytest

# Internal modules.
from bonipy35.mailpeek import folders
from bonipy35.mailpeek.folders import (
    INBOX,
    Folder,
    Folders,
    count,
    decode_name,
    folder_name,
    has_subfolders,
    is_folder_name,
    list_folders,
)
from bonipy35.mailpeek.store import Cancelled


def make_maildir(path: pathlib.Path) -> pathlib.Path:
    for name in ("cur", "new", "tmp"):
        (path / name).mkdir(parents=True)
    return path


@pytest.fixture(name="root")
def fixture_root(tmp_path: pathlib.Path) -> pathlib.Path:
    return make_maildir(tmp_path / "Mail")


def names(root: pathlib.Path) -> List[str]:
    return [name for name, _ in list_folders(str(root))]


class TestDecodeName:
    @pytest.mark.parametrize(
        "encoded, expected",
        [
            ("Sent", "Sent"),
            ("&-", "&"),
            ("Tom &- Jerry", "Tom & Jerry"),
            ("Entw&APw-rfe", "Entwürfe"),
            # Two UTF-16 units, one of them using "," for "/".
            ("&ZeVnLIqe-", "日本語"),
            ("&2D3eAA-", "\U0001f600"),
            ("&AOkA,w-", "éÿ"),
        ],
    )
    def test_valid(self, encoded: str, expected: str) -> None:
        assert decode_name(encoded) == expected

    @pytest.mark.parametrize(
        "encoded",
        [
            # No end of the encoded part.
            "Entw&APw",
            # Not base64.
            "&A*w-",
            # An odd number of bytes.
            "&AP-",
            # A lone surrogate.
            "&2D0-",
        ],
    )
    def test_invalid_kept(self, encoded: str) -> None:
        assert decode_name(encoded) == encoded


class TestIsFolderName:
    @pytest.mark.parametrize("name", [".Sent", ".A.B"])
    def test_folder(self, name: str) -> None:
        assert is_folder_name(name)

    @pytest.mark.parametrize("name", [".", "..", "cur", "Sent"])
    def test_not_folder(self, name: str) -> None:
        assert not is_folder_name(name)


class TestFolderName:
    def test_levels(self) -> None:
        assert folder_name(".Archive.2025") == "Archive/2025"

    def test_decoded(self) -> None:
        assert folder_name(".Entw&APw-rfe.Alt") == "Entwürfe/Alt"


class TestListFolders:
    def test_inbox_first_then_by_name(self, root: pathlib.Path) -> None:
        for name in (".sent", ".Archive.2025", ".Archive", ".Drafts"):
            make_maildir(root / name)
        assert names(root) == [
            INBOX,
            "Archive",
            "Archive/2025",
            "Drafts",
            "sent",
        ]
        assert list_folders(str(root))[1] == (
            "Archive",
            str(root / ".Archive"),
        )

    def test_skips_other_directories(self, root: pathlib.Path) -> None:
        (root / ".notmuch").mkdir()
        (root / ".file").write_text("")
        make_maildir(root / "Plain")
        assert names(root) == [INBOX]


class TestHasSubfolders:
    def test_without(self, root: pathlib.Path) -> None:
        assert not has_subfolders(str(root))

    def test_with(self, root: pathlib.Path) -> None:
        make_maildir(root / ".Sent")
        assert has_subfolders(str(root))


class TestCount:
    def test_unread_and_total(self, root: pathlib.Path) -> None:
        for name in ("new/a", "new/b:2,S", "cur/c:2,S", "cur/d:2,F"):
            (root / name).write_text("")
        assert count(str(root)) == (3, 4)

    def test_skips_editor_files_and_directories(
        self, root: pathlib.Path
    ) -> None:
        (root / "cur" / ".a:2,S.swp").write_text("")
        (root / "cur" / "a:2,S~").write_text("")
        (root / "cur" / "directory").mkdir()
        assert count(str(root)) == (0, 0)


class TestFoldersScan:
    def test_counts(self, root: pathlib.Path) -> None:
        sent = make_maildir(root / ".Sent")
        (root / "new" / "a").write_text("")
        (sent / "cur" / "b:2,S").write_text("")
        assert Folders(str(root)).scan() == [
            Folder(name=INBOX, path=str(root), unread=1, total=1),
            Folder(name="Sent", path=str(sent), unread=0, total=1),
        ]

    def test_skips_removed_while_scanning(
        self, root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        sent = make_maildir(root / ".Sent")

        def removed(path: str) -> object:
            if path == str(sent):
                raise FileNotFoundError(path)
            return original(path)

        original = folders.count
        monkeypatch.setattr(folders, "count", removed)
        assert [folder.name for folder in Folders(str(root)).scan()] == [
            INBOX
        ]

    def test_unreadable(
        self, root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            folders, "count", Mock(side_effect=PermissionError())
        )
        with pytest.raises(PermissionError):
            Folders(str(root)).scan()

    def test_missing_root(self, tmp_path: pathlib.Path) -> None:
        with pytest.raises(FileNotFoundError):
            Folders(str(tmp_path / "missing")).scan()

    def test_cancelled(self, root: pathlib.Path) -> None:
        stopping = threading.Event()
        stopping.set()
        with pytest.raises(Cancelled):
            Folders(str(root)).scan(stopping)

    def test_not_cancelled(self, root: pathlib.Path) -> None:
        assert len(Folders(str(root)).scan(threading.Event())) == 1
