#!/usr/bin/env python3

# Standard libraries.
import os
import pathlib
import signal
import threading

# External dependencies.
import pytest

# Internal modules.
from bonipy35.tmuxtray.notifier import DEFAULT_ICON
from bonipy35.tmuxtray.run import find_socket, lock, lock_path, run

from ..conftest import TmuxServer


@pytest.fixture(name="directory")
def fixture_directory(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / "tray"
    path.mkdir()
    return path


class TestFindSocket:
    def test_current_server(self) -> None:
        environ = {"TMUX": "/run/a,12,0", "TMUX_TMPDIR": "/run/b"}
        assert find_socket(environ) == pathlib.Path("/run/a")

    def test_default_server(self) -> None:
        name = "tmux-{}".format(os.getuid())
        assert find_socket({}) == pathlib.Path("/tmp", name, "default")

    def test_default_server_in_directory(self) -> None:
        name = "tmux-{}".format(os.getuid())
        expected = pathlib.Path("/run/b", name, "default")
        assert find_socket({"TMUX_TMPDIR": "/run/b"}) == expected


class TestLockPath:
    def test_in_runtime_directory(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
    ) -> None:
        monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
        path = lock_path(pathlib.Path("/a/socket"))
        assert path.parent == tmp_path
        assert path != lock_path(pathlib.Path("/b/socket"))

    def test_same_for_linked_socket(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
    ) -> None:
        monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
        link = tmp_path / "link"
        link.symlink_to("socket")
        assert lock_path(link) == lock_path(tmp_path / "socket")

    @pytest.mark.parametrize("value", [None, "relative"])
    def test_beside_socket_without_runtime_directory(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: pathlib.Path,
        value: "None | str",
    ) -> None:
        monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
        if value is not None:
            monkeypatch.setenv("XDG_RUNTIME_DIR", value)
        assert lock_path(tmp_path / "socket").parent == tmp_path


class TestLock:
    def test_held_once(self, tmp_path: pathlib.Path) -> None:
        path = tmp_path / "missing" / "lock"
        with lock(path) as first:
            assert first
            with lock(path) as second:
                assert not second
        with lock(path) as third:
            assert third


class TestRun:
    def test_second_daemon_ends(
        self,
        directory: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: pathlib.Path,
    ) -> None:
        monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
        socket = tmp_path / "socket"
        with lock(lock_path(socket)):
            assert (
                run(
                    directory=directory,
                    notification_icon=DEFAULT_ICON,
                    notifications=tmp_path / "notifications",
                    socket=socket,
                )
                == 0
            )
        assert not socket.exists()

    @pytest.mark.integration
    def test_stops_on_signal(
        self,
        directory: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: pathlib.Path,
        tmux_server: TmuxServer,
    ) -> None:
        monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
        tmux_server.run("new-session", "-d", "-s", "main", "exec cat")
        (directory / "1_A.bonipy.tray").touch()
        # The option is set only after the signal handlers are.
        tmux_server.run(
            "set-hook",
            "-g",
            "after-set-option",
            "wait-for -S tray",
        )

        def terminate() -> None:
            tmux_server.run("wait-for", "tray")
            os.kill(os.getpid(), signal.SIGTERM)

        thread = threading.Thread(target=terminate)
        thread.start()
        try:
            assert (
                run(
                    directory=directory,
                    notification_icon=DEFAULT_ICON,
                    notifications=tmp_path / "notifications",
                    socket=tmux_server.socket_path,
                )
                == 0
            )
        finally:
            thread.join()
        sessions = tmux_server.run("list-sessions", "-F", "#{session_name}")
        assert sessions.stdout == "main\n"
