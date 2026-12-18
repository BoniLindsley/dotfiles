#!/usr/bin/env python3

# Standard libraries.
import os
import pathlib
import threading

from typing import List
from unittest.mock import Mock

# External dependencies.
import pytest

# Internal modules.
from bonipy35.mailpeek import store
from bonipy35.mailpeek.store import (
    Cancelled,
    Store,
    Summary,
    is_maildir,
    is_message_name,
    read_summary,
    split_name,
)

MESSAGE = (
    b"From: Ann Example <ann@example.com>\n"
    b"Subject: Hello\n"
    b"Date: Thu, 17 Dec 2026 10:00:00 +0000\n"
    b"\n"
    b"Body\n"
)

# 2026-12-17T10:00:00Z.
DATE = 1797501600.0


@pytest.fixture(name="maildir")
def fixture_maildir(tmp_path: pathlib.Path) -> pathlib.Path:
    for name in ("cur", "new", "tmp"):
        (tmp_path / name).mkdir()
    return tmp_path


def write(path: pathlib.Path, content: bytes = MESSAGE) -> pathlib.Path:
    path.write_bytes(content)
    return path


def keys(summaries: List[Summary]) -> List[str]:
    return sorted(summary.key for summary in summaries)


def only(summaries: List[Summary]) -> Summary:
    assert len(summaries) == 1
    return summaries[0]


class TestIsMaildir:
    def test_with_new_and_cur(self, maildir: pathlib.Path) -> None:
        assert is_maildir(str(maildir))

    def test_without_cur(self, maildir: pathlib.Path) -> None:
        (maildir / "cur").rmdir()
        assert not is_maildir(str(maildir))


class TestSplitName:
    def test_with_flags(self) -> None:
        assert split_name("1.2.host:2,FS") == ("1.2.host", "FS")

    def test_without_info(self) -> None:
        assert split_name("1.2.host") == ("1.2.host", "")


class TestIsMessageName:
    @pytest.mark.parametrize("name", ["1.2.host", "1.2.host:2,S"])
    def test_message(self, name: str) -> None:
        assert is_message_name(name)

    @pytest.mark.parametrize("name", [".1.2.host:2,S.swp", "1.2.host:2,S~"])
    def test_editor_files(self, name: str) -> None:
        assert not is_message_name(name)


class TestReadSummary:
    def read(self, path: pathlib.Path) -> Summary:
        return read_summary(str(path), key="k", subdir="cur", flags="S")

    def test_headers(self, tmp_path: pathlib.Path) -> None:
        path = write(tmp_path / "m")
        assert self.read(path) == Summary(
            path=str(path),
            key="k",
            subdir="cur",
            flags="S",
            date=DATE,
            sender="Ann Example",
            subject="Hello",
        )

    def test_encoded_words(self, tmp_path: pathlib.Path) -> None:
        path = write(
            tmp_path / "m",
            b"From: =?utf-8?b?w4lsw6g=?= <e@example.com>\n"
            b"Subject: =?utf-8?q?caf=C3=A9?= and\n more\n\n",
        )
        summary = self.read(path)
        assert summary.sender == "\u00c9l\u00e8"
        assert summary.subject == "caf\u00e9 and more"

    def test_address_without_name(self, tmp_path: pathlib.Path) -> None:
        path = write(tmp_path / "m", b"From: bob@example.com\n\n")
        assert self.read(path).sender == "bob@example.com"

    def test_missing_headers(self, tmp_path: pathlib.Path) -> None:
        summary = self.read(write(tmp_path / "m", b"\nBody only\n"))
        assert (summary.date, summary.sender, summary.subject) == (
            None,
            "",
            "",
        )

    def test_invalid_date(self, tmp_path: pathlib.Path) -> None:
        path = write(tmp_path / "m", b"Date: garbage\n\n")
        assert self.read(path).date is None

    def test_malformed_bytes(self, tmp_path: pathlib.Path) -> None:
        path = write(tmp_path / "m", b"Subject: caf\xff\n\n")
        assert self.read(path).subject == "caf\N{REPLACEMENT CHARACTER}"

    def test_unknown_charset(self, tmp_path: pathlib.Path) -> None:
        path = write(tmp_path / "m", b"Subject: =?x-unknown?q?a=FF?=\n\n")
        # Kept encoded rather than guessed.
        assert self.read(path).subject == "=?x-unknown?q?a=FF?="

    def test_control_characters(self, tmp_path: pathlib.Path) -> None:
        path = write(tmp_path / "m", b"Subject: =?utf-8?q?a=09b=0Dc?=\n\n")
        assert self.read(path).subject == "a b c"


class TestStoreScan:
    def test_new_and_cur(self, maildir: pathlib.Path) -> None:
        write(maildir / "new" / "a")
        write(maildir / "cur" / "b:2,FS")
        write(maildir / "tmp" / "c")
        summaries = sorted(Store(str(maildir)).scan(), key=lambda s: s.key)
        assert [(s.key, s.subdir, s.flags) for s in summaries] == [
            ("a", "new", ""),
            ("b", "cur", "FS"),
        ]
        assert summaries[1].path == str(maildir / "cur" / "b:2,FS")

    def test_skips_editor_files_and_directories(
        self, maildir: pathlib.Path
    ) -> None:
        write(maildir / "cur" / ".a:2,S.swp")
        write(maildir / "cur" / "a:2,S~")
        (maildir / "cur" / "directory").mkdir()
        assert not Store(str(maildir)).scan()

    def test_reuses_renamed(
        self, maildir: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        maildir_store = Store(str(maildir))
        path = write(maildir / "new" / "a")
        maildir_store.scan()
        renamed = maildir / "cur" / "a:2,S"
        os.rename(str(path), str(renamed))
        monkeypatch.setattr(
            store, "read_summary", Mock(side_effect=AssertionError)
        )
        summary = only(maildir_store.scan())
        assert (summary.path, summary.subdir, summary.flags) == (
            str(renamed),
            "cur",
            "S",
        )
        assert summary.subject == "Hello"

    def test_rereads_rewritten(self, maildir: pathlib.Path) -> None:
        maildir_store = Store(str(maildir))
        path = write(maildir / "cur" / "a:2,S")
        maildir_store.scan()
        write(path, MESSAGE.replace(b"Hello", b"Changed!"))
        summary = only(maildir_store.scan())
        assert summary.subject == "Changed!"

    def test_forgets_removed(self, maildir: pathlib.Path) -> None:
        maildir_store = Store(str(maildir))
        path = write(maildir / "cur" / "a:2,S")
        maildir_store.scan()
        path.unlink()
        assert not maildir_store.scan()
        # Written again with the same identity, it is still read.
        write(path, MESSAGE.replace(b"Hello", b"Again"))
        summary = only(maildir_store.scan())
        assert summary.subject == "Again"

    def test_skips_removed_while_scanning(
        self, maildir: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        write(maildir / "cur" / "a:2,S")
        write(maildir / "cur" / "b:2,S")

        def removed(path: str, **kwargs: str) -> Summary:
            if path.endswith("a:2,S"):
                raise FileNotFoundError(path)
            return original(path, **kwargs)

        original = store.read_summary

        monkeypatch.setattr(store, "read_summary", removed)
        assert keys(Store(str(maildir)).scan()) == ["b"]

    def test_missing_subdir(self, maildir: pathlib.Path) -> None:
        (maildir / "new").rmdir()
        with pytest.raises(FileNotFoundError):
            Store(str(maildir)).scan()

    def test_cancelled(self, maildir: pathlib.Path) -> None:
        write(maildir / "cur" / "a:2,S")
        stopping = threading.Event()
        stopping.set()
        with pytest.raises(Cancelled):
            Store(str(maildir)).scan(stopping)

    def test_not_cancelled(self, maildir: pathlib.Path) -> None:
        write(maildir / "cur" / "a:2,S")
        assert keys(Store(str(maildir)).scan(threading.Event())) == ["a"]
