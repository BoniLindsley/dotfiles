#!/usr/bin/env python3

# Standard libraries.
import asyncio
import logging
import os
import pathlib
import shutil

from typing import Awaitable, Callable, Iterator

# External dependencies.
import pytest

# Internal modules.
from bonipy35 import fsmonitor
from bonipy35.tmuxtray.notifier import DEFAULT_ICON, Notifier


@pytest.fixture(name="notifications")
def fixture_notifications(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / "notifications"
    path.mkdir()
    return path


@pytest.fixture(name="tray")
def fixture_tray(tmp_path: pathlib.Path) -> pathlib.Path:
    path = tmp_path / "tray"
    path.mkdir()
    return path


@pytest.fixture(name="link")
def fixture_link(tray: pathlib.Path) -> pathlib.Path:
    return tray / DEFAULT_ICON


@pytest.fixture(name="observer")
def fixture_observer() -> Iterator[fsmonitor.Observer]:
    with fsmonitor.Observer() as observer:
        yield observer


@pytest.fixture(name="notifier")
def fixture_notifier(
    link: pathlib.Path,
    notifications: pathlib.Path,
    observer: fsmonitor.Observer,
) -> Notifier:
    return Notifier(directory=notifications, link=link, observer=observer)


def _wait(
    loop: asyncio.AbstractEventLoop, awaitable: Awaitable[None]
) -> None:
    loop.run_until_complete(asyncio.wait_for(awaitable, timeout=10))


async def _until(predicate: Callable[[], bool]) -> None:
    while not predicate():
        await asyncio.sleep(0.02)


async def _cancel(task: "asyncio.Future[None]") -> None:
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


class TestNotifier:
    def test_links_while_directory_has_entries(
        self,
        event_loop: asyncio.AbstractEventLoop,
        link: pathlib.Path,
        notifications: pathlib.Path,
        notifier: Notifier,
    ) -> None:
        async def check() -> None:
            running = asyncio.ensure_future(notifier.run())
            await asyncio.sleep(0.05)
            assert not os.path.lexists(str(link))
            (notifications / "a").touch()
            await _until(link.is_symlink)
            (notifications / "b").touch()
            (notifications / "a").unlink()
            await asyncio.sleep(0.05)
            assert link.is_symlink()
            (notifications / "b").unlink()
            await _until(lambda: not os.path.lexists(str(link)))
            await _cancel(running)

        _wait(event_loop, check())

    def test_link_is_relative(
        self,
        event_loop: asyncio.AbstractEventLoop,
        link: pathlib.Path,
        notifications: pathlib.Path,
        notifier: Notifier,
    ) -> None:
        (notifications / "a").touch()

        async def check() -> None:
            running = asyncio.ensure_future(notifier.run())
            await _until(link.is_symlink)
            assert os.readlink(str(link)) == os.path.join(
                os.pardir, "notifications"
            )
            assert (link / "a").exists()
            await _cancel(running)

        _wait(event_loop, check())

    def test_link_resolves_links_to_directories(
        self,
        event_loop: asyncio.AbstractEventLoop,
        notifications: pathlib.Path,
        observer: fsmonitor.Observer,
        tmp_path: pathlib.Path,
        tray: pathlib.Path,
    ) -> None:
        (notifications / "a").touch()
        linked_tray = tmp_path / "elsewhere" / "tray"
        linked_tray.parent.mkdir()
        linked_tray.symlink_to(tray)
        link = linked_tray / DEFAULT_ICON
        notifier = Notifier(
            directory=notifications, link=link, observer=observer
        )

        async def check() -> None:
            running = asyncio.ensure_future(notifier.run())
            await _until(link.is_symlink)
            assert (link / "a").exists()
            await _cancel(running)

        _wait(event_loop, check())

    def test_removes_link_when_cancelled(
        self,
        event_loop: asyncio.AbstractEventLoop,
        link: pathlib.Path,
        notifications: pathlib.Path,
        notifier: Notifier,
    ) -> None:
        (notifications / "a").touch()

        async def check() -> None:
            running = asyncio.ensure_future(notifier.run())
            await _until(link.is_symlink)
            await _cancel(running)

        _wait(event_loop, check())
        assert not os.path.lexists(str(link))
        assert (notifications / "a").exists()

    def test_removes_stale_link_on_start(
        self,
        event_loop: asyncio.AbstractEventLoop,
        link: pathlib.Path,
        notifier: Notifier,
    ) -> None:
        link.symlink_to(os.path.join(os.pardir, "notifications"))

        async def check() -> None:
            running = asyncio.ensure_future(notifier.run())
            await _until(lambda: not os.path.lexists(str(link)))
            await _cancel(running)

        _wait(event_loop, check())

    def test_ends_when_directory_is_removed(
        self,
        event_loop: asyncio.AbstractEventLoop,
        link: pathlib.Path,
        notifications: pathlib.Path,
        notifier: Notifier,
    ) -> None:
        (notifications / "a").touch()

        async def check() -> None:
            running = asyncio.ensure_future(notifier.run())
            await _until(link.is_symlink)
            # The entry's event is read after the directory is gone.
            shutil.rmtree(str(notifications))
            await running

        _wait(event_loop, check())
        assert not os.path.lexists(str(link))

    @pytest.mark.parametrize("kind", ["file", "other_link"])
    def test_keeps_other_entries(  # pylint: disable=too-many-arguments,too-many-positional-arguments
        self,
        caplog: pytest.LogCaptureFixture,
        event_loop: asyncio.AbstractEventLoop,
        kind: str,
        link: pathlib.Path,
        notifications: pathlib.Path,
        notifier: Notifier,
    ) -> None:
        if kind == "file":
            link.write_text("mine")
        else:
            link.symlink_to("elsewhere")
        (notifications / "a").touch()

        async def check() -> None:
            running = asyncio.ensure_future(notifier.run())
            await asyncio.sleep(0.05)
            (notifications / "b").touch()
            await asyncio.sleep(0.05)
            await _cancel(running)

        with caplog.at_level(logging.WARNING):
            _wait(event_loop, check())
        assert caplog.text.count("Not replacing") == 1
        if kind == "file":
            assert link.read_text() == "mine"
        else:
            assert os.readlink(str(link)) == "elsewhere"

    def test_warns_again_after_linking(
        self,
        caplog: pytest.LogCaptureFixture,
        event_loop: asyncio.AbstractEventLoop,
        link: pathlib.Path,
        notifications: pathlib.Path,
        notifier: Notifier,
    ) -> None:
        link.write_text("mine")
        (notifications / "a").touch()

        async def check() -> None:
            running = asyncio.ensure_future(notifier.run())
            await asyncio.sleep(0.05)
            link.unlink()
            (notifications / "b").touch()
            await _until(link.is_symlink)
            (notifications / "a").unlink()
            (notifications / "b").unlink()
            await _until(lambda: not os.path.lexists(str(link)))
            link.write_text("mine")
            (notifications / "c").touch()
            await asyncio.sleep(0.05)
            await _cancel(running)

        with caplog.at_level(logging.WARNING):
            _wait(event_loop, check())
        assert caplog.text.count("Not replacing") == 2
