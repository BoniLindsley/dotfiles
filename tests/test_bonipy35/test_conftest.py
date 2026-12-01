#!/usr/bin/env python3

# Standard libraries.
import pathlib
import subprocess

# External dependencies.
import pytest

# Internal modules.
from .conftest import TmuxServer


@pytest.mark.integration
class TestFixtureTmuxServer:
    def test_runs_commands_on_its_own_socket(
        self, tmux_server: TmuxServer
    ) -> None:
        tmux_server.run("new-session", "-d", "-s", "probe")
        socket_path = tmux_server.run(
            "display-message", "-p", "-t", "probe", "#{socket_path}"
        ).stdout
        assert socket_path == str(tmux_server.socket_path) + "\n"
        assert tmux_server.socket_path.is_socket()

    def test_starts_without_a_server(self, tmux_server: TmuxServer) -> None:
        with pytest.raises(subprocess.CalledProcessError):
            tmux_server.run("list-sessions")


class TestTmuxServer:
    def test_leaves_out_the_calling_tmux(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
    ) -> None:
        monkeypatch.setenv("TMUX", "/nonexistent,1,0")
        monkeypatch.setenv("TMUX_PANE", "%0")
        monkeypatch.setenv("TERM", "dumb")
        server = TmuxServer(
            executable=pathlib.Path("tmux"), socket_path=tmp_path / "socket"
        )
        assert "TMUX" not in server.environ
        assert "TMUX_PANE" not in server.environ
        assert server.environ["TERM"] == "dumb"
