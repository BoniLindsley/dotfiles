#!/usr/bin/env python3

# Standard libraries.
import asyncio
import os
import pathlib
import subprocess

import logging

from typing import Awaitable, Callable, Iterator, List, Sequence

# External dependencies.
import pytest

# Internal modules.
from bonipy35 import fsmonitor, tmux_control
from bonipy35.tmuxtray.daemon import STATUS_PREFIX, Tray, async_run
from bonipy35.tmuxtray.notifier import DEFAULT_ICON

from ..conftest import TmuxServer

_DEFAULT_STATUS = '"#{=21:pane_title}" %H:%M %d-%b-%y'


class FakeClient(tmux_control.ControlClient):
    """Record commands, replying to them unless `error` is set."""

    def __init__(self) -> None:
        # pylint: disable=super-init-not-called
        self.sessions = ["_tray", "main"]
        self.status = _DEFAULT_STATUS
        self.error = None  # type: None | Exception
        self.lines = []  # type: List[List[Sequence[str]]]
        self.shown = asyncio.Event()
        self.queue = asyncio.Queue()  # type: asyncio.Queue[None | str]

    async def __anext__(self) -> tmux_control.Notice:
        name = await self.queue.get()
        if name is None:
            raise StopAsyncIteration
        return tmux_control.Notice(name=name, arguments="")

    async def run(self, *commands: Sequence[str]) -> List[List[str]]:
        await asyncio.sleep(0)
        if self.error is not None:
            raise self.error
        self.lines.append(list(commands))
        if commands[0][0] == "list-sessions":
            return [list(self.sessions)]
        if commands[0][0] == "show-options":
            return [self.status.split("\n")]
        if list(commands[0][:3]) == ["set-option", "-g", "status-right"]:
            self.status = commands[0][3]
        if list(commands[0][:3]) == ["set-option", "-g", "@tray"]:
            self.shown.set()
        return [[] for _ in commands]

    @property
    def texts(self) -> List[str]:
        return [
            line[0][3]
            for line in self.lines
            if list(line[0][:3]) == ["set-option", "-g", "@tray"]
        ]

    @property
    def status_changes(self) -> int:
        return sum(
            list(line[0][:3]) == ["set-option", "-g", "status-right"]
            for line in self.lines
        )

    @property
    def killed(self) -> bool:
        return ["kill-session", "-t", "_tray"] in [
            list(command) for line in self.lines for command in line
        ]

    async def next_text(self) -> str:
        await self.shown.wait()
        self.shown.clear()
        return self.texts[-1]


@pytest.fixture(name="client")
def fixture_client(event_loop: asyncio.AbstractEventLoop) -> FakeClient:
    assert event_loop is asyncio.get_event_loop()
    return FakeClient()


@pytest.fixture(name="directory")
def fixture_directory(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / "tray"
    path.mkdir()
    return path


@pytest.fixture(name="notifications")
def fixture_notifications(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / "notifications"
    path.mkdir()
    return path


@pytest.fixture(name="observer")
def fixture_observer() -> Iterator[fsmonitor.Observer]:
    with fsmonitor.Observer() as observer:
        yield observer


@pytest.fixture(name="stop")
def fixture_stop(event_loop: asyncio.AbstractEventLoop) -> asyncio.Event:
    assert event_loop is asyncio.get_event_loop()
    return asyncio.Event()


@pytest.fixture(name="tray")
def fixture_tray(
    client: FakeClient,
    directory: pathlib.Path,
    observer: fsmonitor.Observer,
) -> Tray:
    return Tray(client=client, directory=directory, observer=observer)


def _wait(
    loop: asyncio.AbstractEventLoop, awaitable: Awaitable[None]
) -> None:
    loop.run_until_complete(asyncio.wait_for(awaitable, timeout=10))


class TestTray:
    def test_follows_directory(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        directory: pathlib.Path,
        stop: asyncio.Event,
        tray: Tray,
    ) -> None:
        (directory / "2_B.bonipy.tray").touch()

        async def check() -> None:
            running = asyncio.ensure_future(tray.run(stop))
            assert await client.next_text() == "B"
            (directory / "1_A.bonipy.tray").touch()
            assert await client.next_text() == "A B"
            (directory / "1_A.bonipy.tray").rename(
                directory / "3_C.bonipy.tray"
            )
            assert await client.next_text() == "B C"
            (directory / "2_B.bonipy.tray").unlink()
            assert await client.next_text() == "C"
            stop.set()
            await running

        _wait(event_loop, check())
        assert client.texts[-1] == ""
        assert client.killed

    def test_redraws_with_each_change(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        stop: asyncio.Event,
        tray: Tray,
    ) -> None:
        stop.set()
        _wait(event_loop, tray.run(stop))
        assert [
            ["set-option", "-g", "@tray", ""],
            ["set-option", "-ga", "status-right", ""],
        ] in client.lines

    def test_sends_bursts_once_and_changes_only(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        directory: pathlib.Path,
        stop: asyncio.Event,
        tray: Tray,
    ) -> None:
        async def check() -> None:
            running = asyncio.ensure_future(tray.run(stop))
            assert await client.next_text() == ""
            (directory / "ignored").touch()
            await asyncio.sleep(0.05)
            for name in "ABC":
                (directory / "1_{}.bonipy.tray".format(name)).touch()
            assert await client.next_text() == "A B C"
            stop.set()
            await running

        _wait(event_loop, check())
        assert client.texts == ["", "A B C", ""]

    def test_ends_when_directory_is_removed(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        directory: pathlib.Path,
        stop: asyncio.Event,
        tray: Tray,
    ) -> None:
        async def check() -> None:
            running = asyncio.ensure_future(tray.run(stop))
            await client.next_text()
            directory.rmdir()
            await running

        _wait(event_loop, check())
        assert client.texts[-1] == ""
        assert client.killed

    def test_ends_when_directory_is_moved(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        directory: pathlib.Path,
        stop: asyncio.Event,
        tray: Tray,
    ) -> None:
        async def check() -> None:
            running = asyncio.ensure_future(tray.run(stop))
            await client.next_text()
            directory.rename(directory.parent / "moved")
            await running

        _wait(event_loop, check())
        assert client.killed

    def test_ends_when_link_to_directory_is_removed(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        directory: pathlib.Path,
        observer: fsmonitor.Observer,
        stop: asyncio.Event,
    ) -> None:
        link = directory.parent / "link"
        link.symlink_to(directory)
        tray = Tray(client=client, directory=link, observer=observer)

        async def check() -> None:
            running = asyncio.ensure_future(tray.run(stop))
            await client.next_text()
            # Removing the link gives no event.
            link.unlink()
            (directory / "1_A.bonipy.tray").touch()
            await running

        _wait(event_loop, check())
        assert client.texts == ["", ""]
        assert client.killed

    def test_ends_when_other_sessions_close(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        stop: asyncio.Event,
        tray: Tray,
    ) -> None:
        async def check() -> None:
            running = asyncio.ensure_future(tray.run(stop))
            await client.next_text()
            client.sessions = ["_tray", "other"]
            client.queue.put_nowait("sessions-changed")
            client.queue.put_nowait("output")
            await asyncio.sleep(0.05)
            assert not running.done()
            client.sessions = ["_tray"]
            client.queue.put_nowait("sessions-changed")
            await running

        _wait(event_loop, check())
        assert client.killed

    def test_waits_for_first_session(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        stop: asyncio.Event,
        tray: Tray,
    ) -> None:
        client.sessions = ["_tray"]

        async def check() -> None:
            running = asyncio.ensure_future(tray.run(stop))
            await client.next_text()
            client.queue.put_nowait("sessions-changed")
            await asyncio.sleep(0.05)
            assert not running.done()
            stop.set()
            await running

        _wait(event_loop, check())

    def test_prepends_tray_to_status_once(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        directory: pathlib.Path,
        stop: asyncio.Event,
        tray: Tray,
    ) -> None:
        stop.set()
        _wait(event_loop, tray.run(stop))
        assert client.status == STATUS_PREFIX + _DEFAULT_STATUS
        with fsmonitor.Observer() as observer:
            again = Tray(
                client=client, directory=directory, observer=observer
            )
            _wait(event_loop, again.run(stop))
        assert client.status == STATUS_PREFIX + _DEFAULT_STATUS
        assert client.status_changes == 1

    def test_keeps_status_showing_tray(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        stop: asyncio.Event,
        tray: Tray,
    ) -> None:
        client.status = "#{@tray} %H:%M"
        stop.set()
        _wait(event_loop, tray.run(stop))
        assert client.status == "#{@tray} %H:%M"
        assert client.status_changes == 0

    @pytest.mark.parametrize("status", ["a;b", "a\nb"])
    def test_keeps_status_it_cannot_send(
        self,
        caplog: pytest.LogCaptureFixture,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        tray: Tray,
        status: str,
    ) -> None:
        client.status = status
        stop = asyncio.Event()
        stop.set()
        with caplog.at_level(logging.WARNING):
            _wait(event_loop, tray.run(stop))
        assert client.status == status
        assert client.status_changes == 0
        assert "Not adding the tray to status-right" in caplog.text
        # The tray is still kept in `@tray`.
        assert client.texts == ["", ""]

    def test_ends_with_notices(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        stop: asyncio.Event,
        tray: Tray,
    ) -> None:
        client.queue.put_nowait(None)
        _wait(event_loop, tray.run(stop))

    @pytest.mark.parametrize(
        "error", [BrokenPipeError(), tmux_control.ClientExited()]
    )
    def test_ends_with_client(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        stop: asyncio.Event,
        tray: Tray,
        error: Exception,
    ) -> None:
        client.error = error
        _wait(event_loop, tray.run(stop))
        assert not client.lines

    def test_raises_command_error(
        self,
        event_loop: asyncio.AbstractEventLoop,
        client: FakeClient,
        stop: asyncio.Event,
        tray: Tray,
    ) -> None:
        client.error = tmux_control.CommandError(index=0, lines=["bad"])
        with pytest.raises(tmux_control.CommandError):
            _wait(event_loop, tray.run(stop))


async def _until(predicate: Callable[[], bool]) -> None:
    while not predicate():
        await asyncio.sleep(0.02)


@pytest.mark.integration
class TestAsyncRun:
    def test_shows_tray_until_other_sessions_close(
        self,
        event_loop: asyncio.AbstractEventLoop,
        directory: pathlib.Path,
        notifications: pathlib.Path,
        stop: asyncio.Event,
        tmux_server: TmuxServer,
    ) -> None:
        tmux_server.run("new-session", "-d", "-s", "main", "exec cat")
        status = tmux_server.run("show-options", "-gv", "status-right").stdout

        def shows(text: str) -> Callable[[], bool]:
            return lambda: (
                tmux_server.run("show-options", "-gqv", "@tray").stdout
                == text + "\n"
            )

        async def check() -> None:
            running = asyncio.ensure_future(
                async_run(
                    directory=directory,
                    environ=tmux_server.environ,
                    notification_link=directory / DEFAULT_ICON,
                    notifications=notifications,
                    stop=stop,
                    tmux=tmux_server.argv(),
                )
            )
            (directory / "2_~#[bold]B.bonipy.tray").touch()
            await _until(shows("~#[bold]B"))
            (directory / "1_A.bonipy.tray").mkdir()
            await _until(shows("A ~#[bold]B"))
            (directory / "1_A.bonipy.tray").rename(
                directory / "3_C.bonipy.tray"
            )
            await _until(shows("~#[bold]B C"))
            (directory / "2_~#[bold]B.bonipy.tray").unlink()
            await _until(shows("C"))
            assert (
                tmux_server.run("show-options", "-gv", "status-right").stdout
                == STATUS_PREFIX + status
            )
            tmux_server.run("kill-session", "-t", "main")
            await running

        _wait(event_loop, check())
        # Its last session is closed, so the server exits.
        with pytest.raises(subprocess.CalledProcessError):
            tmux_server.run("list-sessions")

    def test_clears_tray_when_stopped(
        self,
        event_loop: asyncio.AbstractEventLoop,
        directory: pathlib.Path,
        notifications: pathlib.Path,
        stop: asyncio.Event,
        tmux_server: TmuxServer,
    ) -> None:
        tmux_server.run("new-session", "-d", "-s", "main", "exec cat")
        (directory / "1_A.bonipy.tray").touch()

        def is_shown() -> bool:
            output = tmux_server.run("show-options", "-gqv", "@tray").stdout
            return output == "A\n"

        async def check() -> None:
            running = asyncio.ensure_future(
                async_run(
                    directory=directory,
                    environ=tmux_server.environ,
                    notification_link=directory / DEFAULT_ICON,
                    notifications=notifications,
                    stop=stop,
                    tmux=tmux_server.argv(),
                )
            )
            await _until(is_shown)
            stop.set()
            await running

        _wait(event_loop, check())
        assert tmux_server.run("show", "-gqv", "@tray").stdout.strip() == ""
        sessions = tmux_server.run("list-sessions", "-F", "#{session_name}")
        assert sessions.stdout == "main\n"

    def test_clears_tray_when_its_session_is_killed(
        self,
        event_loop: asyncio.AbstractEventLoop,
        directory: pathlib.Path,
        notifications: pathlib.Path,
        stop: asyncio.Event,
        tmux_server: TmuxServer,
    ) -> None:
        tmux_server.run("new-session", "-d", "-s", "main", "exec cat")
        (directory / "1_A.bonipy.tray").touch()

        def is_shown() -> bool:
            output = tmux_server.run("show-options", "-gqv", "@tray").stdout
            return output == "A\n"

        async def check() -> None:
            running = asyncio.ensure_future(
                async_run(
                    directory=directory,
                    environ=tmux_server.environ,
                    notification_link=directory / DEFAULT_ICON,
                    notifications=notifications,
                    stop=stop,
                    tmux=tmux_server.argv(),
                )
            )
            await _until(is_shown)
            tmux_server.run("kill-session", "-t", "_tray")
            await running

        _wait(event_loop, check())
        assert tmux_server.run("show", "-gqv", "@tray").stdout.strip() == ""
        sessions = tmux_server.run("list-sessions", "-F", "#{session_name}")
        assert sessions.stdout == "main\n"

    def test_ends_when_server_is_killed(
        self,
        event_loop: asyncio.AbstractEventLoop,
        directory: pathlib.Path,
        notifications: pathlib.Path,
        stop: asyncio.Event,
        tmux_server: TmuxServer,
    ) -> None:
        tmux_server.run("new-session", "-d", "-s", "main", "exec cat")
        (directory / "1_A.bonipy.tray").touch()

        def is_shown() -> bool:
            output = tmux_server.run("show-options", "-gqv", "@tray").stdout
            return output == "A\n"

        async def check() -> None:
            running = asyncio.ensure_future(
                async_run(
                    directory=directory,
                    environ=tmux_server.environ,
                    notification_link=directory / DEFAULT_ICON,
                    notifications=notifications,
                    stop=stop,
                    tmux=tmux_server.argv(),
                )
            )
            await _until(is_shown)
            tmux_server.run("kill-server")
            await running

        _wait(event_loop, check())
        # Clearing without a server does not start one.
        with pytest.raises(subprocess.CalledProcessError):
            tmux_server.run("list-sessions")

    def test_shows_notifications_until_stopped(
        self,
        event_loop: asyncio.AbstractEventLoop,
        directory: pathlib.Path,
        notifications: pathlib.Path,
        stop: asyncio.Event,
        tmux_server: TmuxServer,
    ) -> None:
        tmux_server.run("new-session", "-d", "-s", "main", "exec cat")
        (directory / "1_A.bonipy.tray").touch()
        link = directory / DEFAULT_ICON

        def shows(text: str) -> Callable[[], bool]:
            return lambda: (
                tmux_server.run("show-options", "-gqv", "@tray").stdout
                == text + "\n"
            )

        async def check() -> None:
            running = asyncio.ensure_future(
                async_run(
                    directory=directory,
                    environ=tmux_server.environ,
                    notification_link=link,
                    notifications=notifications,
                    stop=stop,
                    tmux=tmux_server.argv(),
                )
            )
            await _until(shows("A"))
            (notifications / "message").touch()
            await _until(shows("A N"))
            assert (link / "message").exists()
            (notifications / "message").unlink()
            await _until(shows("A"))
            (notifications / "message").touch()
            await _until(shows("A N"))
            stop.set()
            await running

        _wait(event_loop, check())
        assert not os.path.lexists(str(link))
        assert (notifications / "message").exists()

    def test_keeps_tray_when_notifications_fail(  # pylint: disable=too-many-arguments,too-many-positional-arguments
        self,
        caplog: pytest.LogCaptureFixture,
        event_loop: asyncio.AbstractEventLoop,
        directory: pathlib.Path,
        stop: asyncio.Event,
        tmp_path: pathlib.Path,
        tmux_server: TmuxServer,
    ) -> None:
        tmux_server.run("new-session", "-d", "-s", "main", "exec cat")
        notifications = tmp_path / "not-a-directory"
        notifications.touch()

        def shows(text: str) -> Callable[[], bool]:
            return lambda: (
                tmux_server.run("show-options", "-gqv", "@tray").stdout
                == text + "\n"
            )

        async def check() -> None:
            running = asyncio.ensure_future(
                async_run(
                    directory=directory,
                    environ=tmux_server.environ,
                    notification_link=directory / DEFAULT_ICON,
                    notifications=notifications,
                    stop=stop,
                    tmux=tmux_server.argv(),
                )
            )
            await _until(lambda: "Notifications stopped" in caplog.text)
            (directory / "1_A.bonipy.tray").touch()
            await _until(shows("A"))
            stop.set()
            await running

        with caplog.at_level(logging.ERROR):
            _wait(event_loop, check())
