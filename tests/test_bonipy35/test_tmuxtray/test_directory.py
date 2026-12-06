#!/usr/bin/env python3

# Standard libraries.
import pathlib

# External dependencies.
import pytest

# Internal modules.
from bonipy35.tmuxtray.directory import run


class TestRun:
    def test_prints_existing_directory(
        self, capsys: pytest.CaptureFixture[str], tmp_path: pathlib.Path
    ) -> None:
        assert run(directory=tmp_path) == 0
        assert capsys.readouterr().out == str(tmp_path) + "\n"

    def test_creates_missing_directory(
        self, capsys: pytest.CaptureFixture[str], tmp_path: pathlib.Path
    ) -> None:
        directory = tmp_path / "tray dir"
        run(directory=directory)
        assert directory.is_dir()
        assert capsys.readouterr().out == str(directory) + "\n"

    def test_prints_absolute_path(
        self,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: pathlib.Path,
    ) -> None:
        monkeypatch.chdir(tmp_path)
        run(directory=pathlib.Path("tray"))
        assert capsys.readouterr().out == str(tmp_path / "tray") + "\n"
