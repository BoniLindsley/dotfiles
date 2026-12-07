#!/usr/bin/env python3

# Standard libraries.
import datetime
import os
import pathlib

from typing import List, Union

# External dependencies.
import pytest

# Internal modules.
from bonipy35.tmuxtray.notify import (
    create_argument_parser,
    find_notification,
    format_content,
    next_identifier,
    run,
)

_NOW = datetime.datetime(2026, 12, 7, 0, 45, 12)


class _Paths:
    def __init__(self, root: pathlib.Path) -> None:
        self.counter = root / "notification-id"
        self.notifications = root / "notifications"
        self.temporary = root / "tmp"


@pytest.fixture(name="paths")
def fixture_paths(tmp_path: pathlib.Path) -> _Paths:
    return _Paths(tmp_path)


def _notify(  # pylint: disable=too-many-arguments
    paths: _Paths,
    summary: str = "Backup done.",
    body: Union[None, str] = None,
    *,
    app_name: str = "notify-send",
    print_identifier: bool = False,
    replace_identifier: Union[None, int] = None
) -> int:
    return run(
        app_name=app_name,
        body=body,
        counter=paths.counter,
        notifications=paths.notifications,
        now=_NOW,
        print_identifier=print_identifier,
        replace_identifier=replace_identifier,
        summary=summary,
        temporary=paths.temporary,
    )


def _names(directory: pathlib.Path) -> List[str]:
    return sorted(os.listdir(str(directory)))


class TestFindNotification:
    def test_by_identifier(self, tmp_path: pathlib.Path) -> None:
        for name in ["20261207T004512_app_1", "20261207T004512_app_11"]:
            (tmp_path / name).touch()
        assert find_notification(tmp_path, 1) == (
            tmp_path / "20261207T004512_app_1"
        )

    def test_app_name_with_underscore(self, tmp_path: pathlib.Path) -> None:
        (tmp_path / "20261207T004512_my_app_3").touch()
        assert find_notification(tmp_path, 3) == (
            tmp_path / "20261207T004512_my_app_3"
        )

    def test_none_without_identifier(self, tmp_path: pathlib.Path) -> None:
        for name in ["backup_1", "a_b_c", "a_b_²"]:
            (tmp_path / name).touch()
        assert find_notification(tmp_path, 1) is None


class TestNextIdentifier:
    def test_counts_from_one(self, tmp_path: pathlib.Path) -> None:
        counter = tmp_path / "counter"
        assert next_identifier(counter, tmp_path) == 1
        assert next_identifier(counter, tmp_path) == 2
        assert counter.read_text() == "2\n"

    def test_skips_existing_identifiers(self, tmp_path: pathlib.Path) -> None:
        notifications = tmp_path / "notifications"
        notifications.mkdir()
        (notifications / "20261207T004512_app_7").touch()
        assert next_identifier(tmp_path / "counter", notifications) == 8

    def test_counter_ahead_of_notifications(
        self, tmp_path: pathlib.Path
    ) -> None:
        counter = tmp_path / "counter"
        counter.write_text("41\n")
        assert next_identifier(counter, tmp_path) == 42

    def test_counter_is_private(self, tmp_path: pathlib.Path) -> None:
        counter = tmp_path / "counter"
        next_identifier(counter, tmp_path)
        assert counter.stat().st_mode & 0o777 == 0o600


class TestFormatContent:
    def test_summary(self) -> None:
        assert format_content("Done.", None) == "Done.\n"

    def test_summary_and_body(self) -> None:
        assert format_content("Done.", "3 files.") == "Done.\n\n3 files.\n"


class TestRun:
    def test_adds_notification(self, paths: _Paths) -> None:
        assert _notify(paths, "Backup done.", "3 files.") == 0
        assert _names(paths.notifications) == [
            "20261207T004512_notify-send_1"
        ]
        path = paths.notifications / "20261207T004512_notify-send_1"
        assert path.read_text() == "Backup done.\n\n3 files.\n"

    def test_app_name(self, paths: _Paths) -> None:
        _notify(paths, app_name="backup")
        _notify(paths, app_name="a/b")
        assert _names(paths.notifications) == [
            "20261207T004512_a-b_2",
            "20261207T004512_backup_1",
        ]

    def test_same_second_different_names(self, paths: _Paths) -> None:
        _notify(paths)
        _notify(paths)
        assert _names(paths.notifications) == [
            "20261207T004512_notify-send_1",
            "20261207T004512_notify-send_2",
        ]

    def test_prints_identifier(
        self, capsys: pytest.CaptureFixture[str], paths: _Paths
    ) -> None:
        _notify(paths)
        capsys.readouterr()
        _notify(paths, print_identifier=True)
        assert capsys.readouterr().out == "2\n"

    def test_prints_nothing_by_default(
        self, capsys: pytest.CaptureFixture[str], paths: _Paths
    ) -> None:
        _notify(paths)
        assert capsys.readouterr().out == ""

    def test_replaces_keeping_name(
        self, capsys: pytest.CaptureFixture[str], paths: _Paths
    ) -> None:
        _notify(paths, "Backup at 10%.")
        _notify(paths, "Other.")
        run(
            app_name="other",
            body=None,
            counter=paths.counter,
            notifications=paths.notifications,
            now=_NOW + datetime.timedelta(minutes=1),
            print_identifier=True,
            replace_identifier=1,
            summary="Backup at 50%.",
            temporary=paths.temporary,
        )
        assert capsys.readouterr().out == "1\n"
        assert _names(paths.notifications) == [
            "20261207T004512_notify-send_1",
            "20261207T004512_notify-send_2",
        ]
        path = paths.notifications / "20261207T004512_notify-send_1"
        assert path.read_text() == "Backup at 50%.\n"

    def test_replacing_missing_adds_new(
        self, capsys: pytest.CaptureFixture[str], paths: _Paths
    ) -> None:
        _notify(paths)
        (paths.notifications / "20261207T004512_notify-send_1").unlink()
        _notify(paths, print_identifier=True, replace_identifier=1)
        assert capsys.readouterr().out == "2\n"
        assert _names(paths.notifications) == [
            "20261207T004512_notify-send_2"
        ]

    def test_leaves_no_temporary_file(self, paths: _Paths) -> None:
        _notify(paths)
        assert _names(paths.temporary) == []

    def test_reports_error_without_temporary_file(
        self, capsys: pytest.CaptureFixture[str], paths: _Paths
    ) -> None:
        paths.notifications.mkdir()
        paths.notifications.chmod(0o500)
        try:
            assert _notify(paths) == 1
        finally:
            paths.notifications.chmod(0o700)
        assert capsys.readouterr().err.startswith("tmuxtray notify: ")
        assert _names(paths.notifications) == []
        assert _names(paths.temporary) == []

    def test_reports_invalid_counter(
        self, capsys: pytest.CaptureFixture[str], paths: _Paths
    ) -> None:
        paths.counter.write_text("x\n")
        assert _notify(paths) == 1
        assert capsys.readouterr().err.startswith("tmuxtray notify: ")
        assert _names(paths.notifications) == []

    def test_uses_current_time(self, paths: _Paths) -> None:
        run(
            app_name="app",
            body=None,
            counter=paths.counter,
            notifications=paths.notifications,
            print_identifier=False,
            replace_identifier=None,
            summary="Done.",
            temporary=paths.temporary,
        )
        (name,) = _names(paths.notifications)
        assert name.endswith("_app_1")
        datetime.datetime.strptime(name[:15], "%Y%m%dT%H%M%S")


class TestCreateArgumentParser:
    def test_defaults(self) -> None:
        arguments = create_argument_parser().parse_args(["Done."])
        assert arguments.summary == "Done."
        assert arguments.body is None
        assert arguments.app_name == "notify-send"
        assert arguments.print_identifier is False
        assert arguments.replace_identifier is None
        assert arguments.notifications is None

    def test_notify_send_options(self) -> None:
        argv = ["-a", "backup", "-p", "-r", "3", "Done.", "3 files."]
        arguments = create_argument_parser().parse_args(argv)
        assert arguments.app_name == "backup"
        assert arguments.print_identifier is True
        assert arguments.replace_identifier == 3
        assert arguments.body == "3 files."

    @pytest.mark.parametrize(
        "option", ["-u", "-t", "-i", "-c", "-e", "-h", "-w", "-A"]
    )
    def test_refuses_other_notify_send_options(
        self, capsys: pytest.CaptureFixture[str], option: str
    ) -> None:
        with pytest.raises(SystemExit) as raised:
            create_argument_parser().parse_args([option, "x", "Done."])
        assert raised.value.code == 2
        capsys.readouterr()
