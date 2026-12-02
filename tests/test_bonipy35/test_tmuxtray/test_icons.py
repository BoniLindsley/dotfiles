#!/usr/bin/env python3

# Standard libraries.
import os
import pathlib

from typing import Union

# External dependencies.
import pytest

# Internal modules.
from bonipy35.tmuxtray.icons import parse_icon, render, render_directory


class TestParseIcon:
    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("050-appname_B5.bonipy.tray", "B5"),
            ("050_app_B5.bonipy.tray", "app_B5"),
            ("_N.bonipy.tray", "N"),
            ("1_two words.bonipy.tray", "two words"),
            ("1_♫.bonipy.tray", "♫"),
            ("1_#[fg=red]R#[default].bonipy.tray", "#[fg=red]R#[default]"),
        ],
    )
    def test_returns_icon(self, name: str, expected: str) -> None:
        assert parse_icon(name) == expected

    @pytest.mark.parametrize(
        "name",
        [
            "",
            "1_N",
            "1_N.bonipy.tray.tmp",
            "1-N.bonipy.tray",
            "1_.bonipy.tray",
            ".bonipy.tray",
            ".1_N.bonipy.tray",
            "1_N;.bonipy.tray",
            '1_".bonipy.tray',
            "1_\\.bonipy.tray",
            "1$_N.bonipy.tray",
            "1_N\n.bonipy.tray",
            "1_\t.bonipy.tray",
            "1_\udcff.bonipy.tray",
        ],
    )
    def test_ignores_name(self, name: str) -> None:
        icon = parse_icon(name)  # type: Union[None, str]
        assert icon is None


class TestRender:
    def test_empty(self) -> None:
        assert render([]) == ""

    def test_orders_by_name_and_skips_ignored(self) -> None:
        names = ["2_A.bonipy.tray", "notes", "1_B.bonipy.tray"]
        assert render(names) == "B A"


class TestRenderDirectory:
    def test_reads_files_directories_and_links(
        self, tmp_path: pathlib.Path
    ) -> None:
        (tmp_path / "1_F.bonipy.tray").touch()
        (tmp_path / "2_D.bonipy.tray").mkdir()
        (tmp_path / "3_L.bonipy.tray").symlink_to("missing")
        (tmp_path / "other").touch()
        assert render_directory(tmp_path) == "F D L"

    def test_ignores_undecodable_name(self, tmp_path: pathlib.Path) -> None:
        path = os.fsencode(str(tmp_path)) + b"/1_\xff.bonipy.tray"
        with open(path, "wb"):
            pass
        assert render_directory(tmp_path) == ""

    def test_missing(self, tmp_path: pathlib.Path) -> None:
        with pytest.raises(FileNotFoundError):
            render_directory(tmp_path / "missing")
