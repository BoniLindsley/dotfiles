#!/usr/bin/env python3

# Standard libraries.
import asyncio
import logging
import os
import pathlib
import sys

from typing import Iterator, List, Tuple

# External dependencies.
import pytest

# Internal modules.
from bonipy35.fsmonitor import (
    FileSystemEvent,
    Observer,
    async_run,
    format_event,
    log_events,
)

pytestmark = pytest.mark.skipif(
    not sys.platform.startswith("linux"), reason="inotify needs Linux"
)

# Event type, source, whether a directory, and destination,
# with paths relative to the temporary directory.
_Event = Tuple[str, str, bool, str]


@pytest.fixture(name="observer")
def fixture_observer(
    event_loop: asyncio.AbstractEventLoop,
) -> Iterator[Observer]:
    del event_loop
    with Observer() as observer:
        yield observer


@pytest.fixture(name="marker_parent")
def fixture_marker_parent(
    observer: Observer, tmp_path: pathlib.Path
) -> pathlib.Path:
    """Watch a directory for markers that end each check."""
    marker_parent = tmp_path / "markers"
    marker_parent.mkdir()
    observer.schedule(str(marker_parent))
    return marker_parent


def read_events(
    loop: asyncio.AbstractEventLoop,
    observer: Observer,
    *,
    marker_parent: pathlib.Path,
    root: pathlib.Path
) -> List[_Event]:
    """Return events up to a marker created after earlier changes."""
    marker = marker_parent / "marker"
    marker.mkdir()

    async def collect() -> List[FileSystemEvent]:
        events = []
        async for event in observer:
            if event.src_path == str(marker):
                break
            events.append(event)
        marker.rmdir()
        async for event in observer:
            if event.src_path == str(marker):
                break
        return events

    def relative(path: str) -> str:
        return os.path.relpath(path, str(root)) if path else ""

    events = loop.run_until_complete(asyncio.wait_for(collect(), timeout=5))
    return [
        (
            event.event_type,
            relative(event.src_path),
            event.is_directory,
            relative(event.dest_path),
        )
        for event in events
    ]


class TestObserverSchedule:
    def test_returns_absolute_watch(
        self,
        observer: Observer,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.chdir(tmp_path)
        watch = observer.schedule(".", recursive=True)
        assert watch.path == str(tmp_path)
        assert watch.recursive
        assert repr(watch) == "Watch(path={!r}, recursive=True)".format(
            str(tmp_path)
        )

    def test_missing_directory_raises(
        self, observer: Observer, tmp_path: pathlib.Path
    ) -> None:
        with pytest.raises(FileNotFoundError):
            observer.schedule(str(tmp_path / "missing"))

    def test_file_raises(
        self, observer: Observer, tmp_path: pathlib.Path
    ) -> None:
        path = tmp_path / "file"
        path.touch()
        with pytest.raises(NotADirectoryError):
            observer.schedule(str(path))

    def test_watched_directory_raises(
        self, observer: Observer, tmp_path: pathlib.Path
    ) -> None:
        observer.schedule(str(tmp_path))
        with pytest.raises(ValueError):
            observer.schedule(str(tmp_path))

    def test_watched_subdirectory_raises_and_rolls_back(
        self, observer: Observer, tmp_path: pathlib.Path
    ) -> None:
        (tmp_path / "parent" / "child").mkdir(parents=True)
        child = observer.schedule(str(tmp_path / "parent" / "child"))
        with pytest.raises(ValueError):
            observer.schedule(str(tmp_path / "parent"), recursive=True)
        observer.unschedule(child)
        observer.schedule(str(tmp_path / "parent"), recursive=True)


class TestObserverUnschedule:
    def test_drops_queued_events(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        watched = tmp_path / "watched"
        watched.mkdir()
        watch = observer.schedule(str(watched))
        (watched / "file").touch()
        observer.unschedule(watch)
        assert (
            read_events(
                event_loop,
                observer,
                marker_parent=marker_parent,
                root=tmp_path,
            )
            == []
        )

    def test_ignores_directories_removed_by_kernel(
        self, observer: Observer, tmp_path: pathlib.Path
    ) -> None:
        (tmp_path / "sub").mkdir()
        watch = observer.schedule(str(tmp_path), recursive=True)
        (tmp_path / "sub").rmdir()
        observer.unschedule(watch)


class TestObserverClose:
    def test_ends_waiting_iteration(
        self, event_loop: asyncio.AbstractEventLoop, observer: Observer
    ) -> None:
        async def check() -> None:
            task = asyncio.ensure_future(anext(observer))
            await asyncio.sleep(0)
            observer.close()
            with pytest.raises(StopAsyncIteration):
                await task

        event_loop.run_until_complete(asyncio.wait_for(check(), timeout=5))

    def test_is_idempotent(self, observer: Observer) -> None:
        observer.close()
        observer.close()


class TestObserverAnext:
    def test_files(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        root = tmp_path / "root"
        root.mkdir()
        observer.schedule(str(root))
        (root / "file").write_bytes(b"data")
        (root / "file").rename(root / "moved")
        (root / "moved").unlink()
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=root
        ) == [
            ("created", "file", False, ""),
            ("modified", "file", False, ""),
            ("moved", "file", False, "moved"),
            ("deleted", "moved", False, ""),
        ]

    def test_root_attributes(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        root = tmp_path / "root"
        (root / "sub").mkdir(parents=True)
        observer.schedule(str(root), recursive=True)
        root.chmod(0o700)
        (root / "sub").chmod(0o700)
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=root
        ) == [
            ("modified", ".", True, ""),
            ("modified", "sub", True, ""),
        ]

    def test_root_deleted(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        root = tmp_path / "root"
        root.mkdir()
        observer.schedule(str(root))
        root.rmdir()
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=root
        ) == [("deleted", ".", True, "")]

    def test_root_moved_stops_watch(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        root = tmp_path / "root"
        root.mkdir()
        observer.schedule(str(root))
        root.rename(tmp_path / "moved")
        (tmp_path / "moved" / "file").touch()
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=root
        ) == [("deleted", ".", True, "")]

    def test_non_recursive_skips_subdirectories(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        root = tmp_path / "root"
        root.mkdir()
        observer.schedule(str(root))
        (root / "sub").mkdir()
        (root / "sub").rename(root / "moved")
        (root / "moved" / "file").touch()
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=root
        ) == [
            ("created", "sub", True, ""),
            ("moved", "sub", True, "moved"),
        ]

    def test_recursive_reports_new_contents(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        root = tmp_path / "root"
        root.mkdir()
        observer.schedule(str(root), recursive=True)
        (root / "sub" / "child").mkdir(parents=True)
        (root / "sub" / "file").touch()
        events = read_events(
            event_loop, observer, marker_parent=marker_parent, root=root
        )
        # Contents are reported in directory order.
        assert events[0] == ("created", "sub", True, "")
        assert sorted(events[1:]) == [
            ("created", "sub/child", True, ""),
            ("created", "sub/file", False, ""),
        ]
        (root / "sub" / "child" / "new").touch()
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=root
        ) == [("created", "sub/child/new", False, "")]

    def test_recursive_skips_vanished_directory(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        root = tmp_path / "root"
        root.mkdir()
        observer.schedule(str(root), recursive=True)
        (root / "sub").mkdir()
        (root / "sub").rmdir()
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=root
        ) == [
            ("created", "sub", True, ""),
            ("deleted", "sub", True, ""),
        ]

    @pytest.mark.skipif(
        hasattr(os, "geteuid") and os.geteuid() == 0,
        reason="root reads any directory",
    )
    def test_recursive_raises_unreadable_directory(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        tmp_path: pathlib.Path,
    ) -> None:
        observer.schedule(str(tmp_path), recursive=True)
        locked = tmp_path / "locked"
        locked.mkdir(mode=0)
        try:
            with pytest.raises(PermissionError):
                event_loop.run_until_complete(
                    asyncio.wait_for(anext(observer), timeout=5)
                )
            # Events read with the error stay queued.
            event = event_loop.run_until_complete(
                asyncio.wait_for(anext(observer), timeout=5)
            )
        finally:
            locked.chmod(0o700)
        assert event == FileSystemEvent(
            event_type="created",
            src_path=str(locked),
            is_directory=True,
            dest_path="",
        )

    def test_recursive_move_renames_watches(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        root = tmp_path / "root"
        (root / "sub" / "child").mkdir(parents=True)
        observer.schedule(str(root), recursive=True)
        (root / "sub").rename(root / "moved")
        (root / "moved" / "child" / "file").touch()
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=root
        ) == [
            ("moved", "sub", True, "moved"),
            ("created", "moved/child/file", False, ""),
        ]

    def test_move_out_is_deleted_after_delay(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        tmp_path: pathlib.Path,
    ) -> None:
        # Moving a watched directory would flush the move
        # with an event of its own watch.
        root = tmp_path / "root"
        root.mkdir()
        (root / "file").touch()
        observer.schedule(str(root))
        (root / "file").rename(tmp_path / "outside")
        event = event_loop.run_until_complete(
            asyncio.wait_for(anext(observer), timeout=5)
        )
        assert event == FileSystemEvent(
            event_type="deleted",
            src_path=str(root / "file"),
            is_directory=False,
            dest_path="",
        )

    def test_move_out_stops_watching(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        root = tmp_path / "root"
        (root / "sub").mkdir(parents=True)
        observer.schedule(str(root), recursive=True)
        (root / "sub").rename(tmp_path / "outside")
        (tmp_path / "outside" / "file").touch()
        (root / "file").touch()
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=root
        ) == [
            ("deleted", "sub", True, ""),
            ("created", "file", False, ""),
        ]

    def test_move_in_reports_contents(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        root = tmp_path / "root"
        root.mkdir()
        (tmp_path / "outside" / "child").mkdir(parents=True)
        (tmp_path / "file").touch()
        observer.schedule(str(root), recursive=True)
        (tmp_path / "file").rename(root / "file")
        (tmp_path / "outside").rename(root / "sub")
        (root / "sub" / "child" / "file").touch()
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=root
        ) == [
            ("created", "file", False, ""),
            ("created", "sub", True, ""),
            ("created", "sub/child", True, ""),
            ("created", "sub/child/file", False, ""),
        ]

    def test_move_between_watches_transfers_watches(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        (tmp_path / "first" / "sub").mkdir(parents=True)
        (tmp_path / "second").mkdir()
        observer.schedule(str(tmp_path / "first"), recursive=True)
        observer.schedule(str(tmp_path / "second"), recursive=True)
        (tmp_path / "first" / "sub").rename(tmp_path / "second" / "sub")
        (tmp_path / "second" / "sub" / "file").touch()
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=tmp_path
        ) == [
            ("moved", "first/sub", True, "second/sub"),
            ("created", "second/sub/file", False, ""),
        ]

    def test_move_to_non_recursive_stops_watching(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        (tmp_path / "first" / "sub").mkdir(parents=True)
        (tmp_path / "second").mkdir()
        observer.schedule(str(tmp_path / "first"), recursive=True)
        observer.schedule(str(tmp_path / "second"))
        (tmp_path / "first" / "sub").rename(tmp_path / "second" / "sub")
        (tmp_path / "second" / "sub" / "file").touch()
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=tmp_path
        ) == [("moved", "first/sub", True, "second/sub")]

    def test_move_to_recursive_starts_watching(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        (tmp_path / "first" / "sub").mkdir(parents=True)
        (tmp_path / "second").mkdir()
        observer.schedule(str(tmp_path / "first"))
        observer.schedule(str(tmp_path / "second"), recursive=True)
        (tmp_path / "first" / "sub").rename(tmp_path / "second" / "sub")
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=tmp_path
        ) == [("moved", "first/sub", True, "second/sub")]
        (tmp_path / "second" / "sub" / "file").touch()
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=tmp_path
        ) == [("created", "second/sub/file", False, "")]

    def test_move_in_skips_watched_directories(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        marker_parent: pathlib.Path,
        tmp_path: pathlib.Path,
    ) -> None:
        (tmp_path / "outside" / "watched").mkdir(parents=True)
        (tmp_path / "outside" / "other").mkdir()
        (tmp_path / "root").mkdir()
        observer.schedule(str(tmp_path / "outside" / "watched"))
        observer.schedule(str(tmp_path / "outside" / "other"))
        observer.schedule(str(tmp_path / "root"), recursive=True)
        (tmp_path / "outside" / "watched").rename(tmp_path / "root" / "moved")
        (tmp_path / "outside").rename(tmp_path / "root" / "sub")
        assert read_events(
            event_loop, observer, marker_parent=marker_parent, root=tmp_path
        ) == [
            ("created", "root/moved", True, ""),
            ("deleted", "outside/watched", True, ""),
            ("created", "root/sub", True, ""),
            ("created", "root/sub/other", True, ""),
        ]

    def test_overflow(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        tmp_path: pathlib.Path,
    ) -> None:
        limit = int(
            pathlib.Path("/proc/sys/fs/inotify/max_queued_events").read_text(
                encoding="ascii"
            )
        )
        observer.schedule(str(tmp_path))
        for index in range(limit + 1):
            (tmp_path / str(index)).touch()

        async def find_overflow() -> FileSystemEvent:
            async for event in observer:
                if event.event_type == "overflow":
                    return event
            raise AssertionError("No overflow")  # pragma: no cover

        event = event_loop.run_until_complete(
            asyncio.wait_for(find_overflow(), timeout=30)
        )
        assert event == FileSystemEvent(
            event_type="overflow",
            src_path="",
            is_directory=False,
            dest_path="",
        )

    def test_second_consumer_raises(
        self, event_loop: asyncio.AbstractEventLoop, observer: Observer
    ) -> None:
        async def check() -> None:
            task = asyncio.ensure_future(anext(observer))
            await asyncio.sleep(0)
            with pytest.raises(RuntimeError):
                await anext(observer)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

        event_loop.run_until_complete(asyncio.wait_for(check(), timeout=5))


class TestFormatEvent:
    @pytest.mark.parametrize(
        "event_type,is_directory,expected",
        [
            ("created", False, "Created file: /a"),
            ("deleted", True, "Deleted directory: /a"),
            ("modified", False, "Modified file: /a"),
            ("moved", True, "Moved directory: from /a to /b"),
            ("overflow", False, "Events lost: rescan watched directories"),
        ],
    )
    def test_describes_event(
        self, event_type: str, is_directory: bool, expected: str
    ) -> None:
        event = FileSystemEvent(
            event_type=event_type,
            src_path="/a",
            is_directory=is_directory,
            dest_path="/b" if event_type == "moved" else "",
        )
        assert format_event(event) == expected


class TestLogEvents:
    def test_logs_until_closed(
        self,
        event_loop: asyncio.AbstractEventLoop,
        observer: Observer,
        tmp_path: pathlib.Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        caplog.set_level(logging.INFO, logger="bonipy35.fsmonitor")
        observer.schedule(str(tmp_path))
        (tmp_path / "file").mkdir()

        async def check() -> None:
            task = asyncio.ensure_future(log_events(observer))
            while not caplog.messages:
                await asyncio.sleep(0)
            observer.close()
            await task

        event_loop.run_until_complete(asyncio.wait_for(check(), timeout=5))
        assert caplog.messages == [
            "Created directory: {}".format(tmp_path / "file")
        ]


class TestAsyncRun:
    def test_logs_until_cancelled(
        self,
        event_loop: asyncio.AbstractEventLoop,
        tmp_path: pathlib.Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        caplog.set_level(logging.INFO, logger="bonipy35.fsmonitor")
        (tmp_path / "sub").mkdir()

        async def check() -> None:
            task = asyncio.ensure_future(
                async_run([str(tmp_path)], recursive=True)
            )
            await asyncio.sleep(0)
            (tmp_path / "sub" / "file").mkdir()
            while not caplog.messages:
                await asyncio.sleep(0)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

        event_loop.run_until_complete(asyncio.wait_for(check(), timeout=5))
        assert caplog.messages == [
            "Created directory: {}".format(tmp_path / "sub" / "file")
        ]
