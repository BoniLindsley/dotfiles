#!/usr/bin/env python3

# Standard libraries.
import pathlib

# External dependencies.
import pytest

# Internal modules.
from bonipy35 import xdg
from bonipy35.tmuxtray.cli import create_argument_parser, parse_arguments


class TestParseArguments:
    def test_default_directory(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
    ) -> None:
        # The real function is cached, maybe by an earlier test.
        monkeypatch.setattr(xdg, "state_home", lambda: tmp_path)
        argument_parser = create_argument_parser("Test.")
        arguments = parse_arguments(argument_parser, ["test"])
        assert arguments.directory == tmp_path / "tmuxtray" / "icons"

    def test_given_directory(self, tmp_path: pathlib.Path) -> None:
        argument_parser = create_argument_parser("Test.")
        argv = ["test", "-d", str(tmp_path)]
        arguments = parse_arguments(argument_parser, argv)
        assert arguments.directory == tmp_path

    def test_options_added_by_caller(self) -> None:
        argument_parser = create_argument_parser("Test.")
        argument_parser.add_argument("--extra")
        argv = ["test", "-d", "tray", "--extra", "value", "-v"]
        arguments = parse_arguments(argument_parser, argv)
        assert arguments.extra == "value"
        assert arguments.verbosity == 1
