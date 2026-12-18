#!/usr/bin/env python3

# Standard libraries.
import asyncio
import curses
import itertools
import os
import pathlib
import shutil
import sys
import threading

from typing import Any, Awaitable, Callable, List, Union
from unittest.mock import Mock, call

# External dependencies.
import pytest

# Internal modules.
from bonipy35 import asyncio_ext
from bonipy35.curses_ext.input_loop import EventLoop, InputSelector
from bonipy35.fsmonitor import Observer
from bonipy35.mailpeek import tui
from bonipy35.mailpeek.screen import Action, Screen, Style
from bonipy35.mailpeek.store import Store, Summary
from bonipy35.mailpeek.tui import (
    READING,
    App,
    Browser,
    ListApp,
    attributes,
    draw,
    editor_command,
    run,
    run_editor,
    watch,
)

MESSAGE = b"From: Ann <ann@example.com>\nSubject: Hello\n\nBody\n"

linux = pytest.mark.skipif(
    not sys.platform.startswith("linux"), reason="inotify needs Linux"
)


@pytest.fixture(name="maildir")
def fixture_maildir(tmp_path: pathlib.Path) -> pathlib.Path:
    for name in ("cur", "new", "tmp"):
        (tmp_path / name).mkdir()
    return tmp_path


@pytest.fixture(name="window")
def fixture_window(
    monkeypatch: pytest.MonkeyPatch, selectable_stdin: None
) -> Mock:
    del selectable_stdin
    window = Mock()
    window.getmaxyx.return_value = (5, 41)
    monkeypatch.setattr(curses, "doupdate", Mock())
    return window


@pytest.fixture(name="suspend")
def fixture_suspend(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Curses calls suspending the terminal, recorded instead of made."""
    suspend = Mock()
    for name in ("def_prog_mode", "endwin", "reset_prog_mode"):
        monkeypatch.setattr(curses, name, getattr(suspend, name))
    return suspend


class Keys:
    """Feed keys to ``App.run``, each once it waits for one."""

    def __init__(self) -> None:
        self.queue = asyncio.Queue()  # type: asyncio.Queue[int]
        self.waiting = asyncio.Event()

    async def getch(self) -> int:
        self.waiting.set()
        return await self.queue.get()

    async def press(self, key: Union[int, str]) -> None:
        """Press a key and wait until the app waits for the next one."""
        await self.waiting.wait()
        self.waiting.clear()
        self.queue.put_nowait(ord(key) if isinstance(key, str) else key)
        if key != "q":
            await self.waiting.wait()


class Editor:
    """An editor recording the paths it opens."""

    def __init__(self) -> None:
        self.paths = []  # type: List[str]
        self.status = 0
        self.on_open = lambda path: None  # type: Callable[[str], None]

    async def edit(self, path: str) -> int:
        self.paths.append(path)
        self.on_open(path)
        return self.status


class BlockingStore(Store):
    """A store whose scans wait until released, counting them."""

    def __init__(self, path: str) -> None:
        super().__init__(path)
        self.release = threading.Event()
        self.scans = 0

    def scan(
        self, stopping: Union[None, threading.Event] = None
    ) -> List[Summary]:
        self.scans += 1
        self.release.wait()
        return super().scan(stopping)


class StoppingStore(Store):
    """A store whose scans wait until stopped."""

    def scan(
        self, stopping: Union[None, threading.Event] = None
    ) -> List[Summary]:
        assert stopping is not None
        stopping.wait()
        return super().scan(stopping)


def play(
    window: Mock,
    maildir: pathlib.Path,
    editor: Editor,
    scenario: Callable[[App, Keys], Awaitable[None]],
    maildir_store: Union[None, Store] = None,
) -> App:
    """Run the app with a scenario pressing keys, which must end with q."""

    async def main() -> App:
        app = App(
            view=Screen(title="inbox"),
            window=window,
            maildir=maildir_store or Store(str(maildir)),
            edit=editor.edit,
        )
        keys = Keys()
        running = asyncio.ensure_future(app.run(keys.getch))
        await keys.waiting.wait()
        await scenario(app, keys)
        await running
        return app

    return asyncio_ext.run(main())


async def scanned(app: "ListApp[Any]") -> None:
    await app.scanned.wait()
    app.scanned.clear()


def make_maildir(path: pathlib.Path) -> pathlib.Path:
    for name in ("cur", "new", "tmp"):
        (path / name).mkdir(parents=True)
    return path


def browse(
    window: Mock,
    root: pathlib.Path,
    scenario: Callable[[Browser, Keys], Awaitable[None]],
) -> Browser:
    """Run a browser with a scenario pressing keys, ending with q."""

    async def main() -> Browser:
        with Observer() as observer:
            browser = Browser(
                root=str(root),
                window=window,
                observer=observer,
                make_app=lambda path, title: App(
                    view=Screen(title=title, back=True),
                    window=window,
                    maildir=Store(path),
                    edit=Editor().edit,
                ),
            )
            keys = Keys()
            running = asyncio.ensure_future(browser.run(keys.getch))
            await keys.waiting.wait()
            await scenario(browser, keys)
            await running
            return browser

    return asyncio_ext.run(main())


class TestAttributes:
    def test_styles(self) -> None:
        styles = attributes()
        assert set(styles) == set(Style)
        assert styles[Style.UNSEEN] == curses.A_BOLD


class TestDraw:
    def test_lines(self, window: Mock) -> None:
        view = Screen(title="inbox", height=24)
        draw(window, view, {style: 0 for style in Style})
        # Fitted to the window, leaving the last column free.
        assert view.height == 5
        window.erase.assert_called_once_with()
        calls = window.addstr.call_args_list
        assert calls[0] == call(0, 0, "inbox".ljust(40), 0)
        assert len(calls) == 5
        window.noutrefresh.assert_called_once_with()

    def test_cursor_reversed(
        self, window: Mock, maildir: pathlib.Path
    ) -> None:
        (maildir / "cur" / "a:2,S").write_bytes(MESSAGE)
        view = Screen(title="inbox")
        view.refresh(Store(str(maildir)).scan())
        draw(window, view, {style: 0 for style in Style})
        attributes_by_row = [c[0][0::3] for c in window.addstr.call_args_list]
        assert attributes_by_row == [
            (0, 0),
            (1, curses.A_REVERSE),
            (2, 0),
            (3, 0),
            (4, 0),
        ]

    def test_columns_by_display_width(self, window: Mock) -> None:
        view = Screen(title="inbox")
        view.lines = Mock(  # type: ignore[method-assign]
            return_value=[
                [("\N{CJK UNIFIED IDEOGRAPH-4E2D}", Style.NORMAL)] * 2
            ]
        )
        draw(window, view, {style: 0 for style in Style})
        assert [c[0][1] for c in window.addstr.call_args_list] == [0, 2]


class TestEditorCommand:
    def test_visual_first(self) -> None:
        environ = {"VISUAL": "code --wait", "EDITOR": "nano"}
        assert editor_command(environ) == ["code", "--wait"]

    def test_editor(self) -> None:
        assert editor_command({"VISUAL": "", "EDITOR": "nano"}) == ["nano"]

    def test_default(self) -> None:
        assert editor_command({}) == ["vi"]


class TestRunEditor:
    def test_status(
        self, suspend: Mock, event_loop: asyncio.AbstractEventLoop
    ) -> None:
        command = [
            sys.executable,
            "-c",
            "import sys; sys.exit(int(sys.argv[1]))",
        ]
        status = event_loop.run_until_complete(run_editor(command, "3"))
        assert status == 3
        assert suspend.mock_calls == [
            call.def_prog_mode(),
            call.endwin(),
            call.reset_prog_mode(),
        ]

    def test_missing_editor(
        self,
        suspend: Mock,
        event_loop: asyncio.AbstractEventLoop,
        tmp_path: pathlib.Path,
    ) -> None:
        with pytest.raises(OSError):
            event_loop.run_until_complete(
                run_editor([str(tmp_path / "missing")], "path")
            )
        assert suspend.mock_calls[-1] == call.reset_prog_mode()


class TestApp:
    def test_scans_first(self, window: Mock, maildir: pathlib.Path) -> None:
        (maildir / "new" / "a").write_bytes(MESSAGE)

        async def scenario(app: App, keys: Keys) -> None:
            assert app.view.message == READING
            await scanned(app)
            await keys.press("j")
            assert [row.key for row in app.view.rows] == ["a"]
            assert app.view.message == ""
            await keys.press("q")

        app = play(window, maildir, Editor(), scenario)
        assert app.stopping.is_set()

    def test_scans_again_when_changed(
        self, window: Mock, maildir: pathlib.Path
    ) -> None:
        async def scenario(app: App, keys: Keys) -> None:
            await scanned(app)
            (maildir / "new" / "a").write_bytes(MESSAGE)
            app.changed.set()
            await scanned(app)
            await keys.press("j")
            assert [row.key for row in app.view.rows] == ["a"]
            await keys.press("q")

        play(window, maildir, Editor(), scenario)

    def test_changed_during_scan(
        self, window: Mock, maildir: pathlib.Path
    ) -> None:
        maildir_store = BlockingStore(str(maildir))

        async def scenario(app: App, keys: Keys) -> None:
            await keys.press("j")
            # The first scan waits, so this change comes during it.
            app.changed.set()
            maildir_store.release.set()
            await scanned(app)
            await scanned(app)
            await keys.press("q")

        play(window, maildir, Editor(), scenario, maildir_store)
        assert maildir_store.scans == 2

    def test_quits_during_scan(
        self, window: Mock, maildir: pathlib.Path
    ) -> None:
        async def scenario(app: App, keys: Keys) -> None:
            del app
            await keys.press("q")

        app = play(
            window, maildir, Editor(), scenario, StoppingStore(str(maildir))
        )
        assert not app.scanned.is_set()

    def test_scan_fails(self, window: Mock, maildir: pathlib.Path) -> None:
        (maildir / "new").rmdir()

        async def scenario(app: App, keys: Keys) -> None:
            await scanned(app)
            assert app.view.message.startswith("Cannot read the maildir: ")
            await keys.press("q")

        play(window, maildir, Editor(), scenario)

    def test_opens_message(self, window: Mock, maildir: pathlib.Path) -> None:
        path = maildir / "cur" / "a:2,S"
        path.write_bytes(MESSAGE)
        editor = Editor()

        async def scenario(app: App, keys: Keys) -> None:
            await scanned(app)
            await keys.press("\n")
            assert app.view.message == ""
            await keys.press("q")

        play(window, maildir, editor, scenario)
        assert editor.paths == [str(path)]
        window.clearok.assert_called_once_with(True)

    def test_reports_modified(
        self, window: Mock, maildir: pathlib.Path
    ) -> None:
        (maildir / "cur" / "a:2,S").write_bytes(MESSAGE)
        editor = Editor()
        editor.status = 1

        def modify(path: str) -> None:
            with open(path, "ab") as file:
                file.write(b"More\n")

        editor.on_open = modify

        async def scenario(app: App, keys: Keys) -> None:
            await scanned(app)
            await keys.press("\n")
            assert app.view.message == (
                "The editor exited with 1. The message was modified!"
            )
            await keys.press("q")

        play(window, maildir, editor, scenario)

    def test_reports_moved_while_open(
        self, window: Mock, maildir: pathlib.Path
    ) -> None:
        (maildir / "new" / "a").write_bytes(MESSAGE)
        editor = Editor()
        editor.on_open = lambda path: os.rename(
            path, str(maildir / "cur" / "a:2,S")
        )

        async def scenario(app: App, keys: Keys) -> None:
            await scanned(app)
            await keys.press("\n")
            assert app.view.message == "The message moved while open."
            await keys.press("q")

        play(window, maildir, editor, scenario)

    def test_moved_before_open(
        self, window: Mock, maildir: pathlib.Path
    ) -> None:
        path = maildir / "new" / "a"
        path.write_bytes(MESSAGE)
        editor = Editor()

        async def scenario(app: App, keys: Keys) -> None:
            await scanned(app)
            os.rename(str(path), str(maildir / "cur" / "a:2,S"))
            await keys.press("\n")
            assert app.view.message == "The message moved; try again."
            await scanned(app)
            current = app.view.current()
            assert current is not None and current.subdir == "cur"
            await keys.press("q")

        play(window, maildir, editor, scenario)
        assert not editor.paths

    def test_editor_fails(self, window: Mock, maildir: pathlib.Path) -> None:
        (maildir / "new" / "a").write_bytes(MESSAGE)

        async def fail(path: str) -> int:
            raise FileNotFoundError(2, "No such file", "missing-editor")

        async def scenario(app: App, keys: Keys) -> None:
            app.edit = fail
            await scanned(app)
            await keys.press("\n")
            assert app.view.message.startswith("Cannot run the editor: ")
            await keys.press("q")

        play(window, maildir, Editor(), scenario)


@linux
class TestWatch:
    def test_sets_changed(
        self, maildir: pathlib.Path, event_loop: asyncio.AbstractEventLoop
    ) -> None:
        async def main() -> None:
            changed = asyncio.Event()
            with Observer() as observer:
                observer.schedule(str(maildir / "new"))
                watcher = asyncio.ensure_future(watch(observer, changed))
                (maildir / "new" / "a").write_bytes(MESSAGE)
                await changed.wait()
            # Closing the observer ends the watch.
            await watcher

        event_loop.run_until_complete(main())


@linux
class TestBrowser:
    @pytest.fixture(name="sent")
    def fixture_sent(self, maildir: pathlib.Path) -> pathlib.Path:
        sent = make_maildir(maildir / ".Sent")
        (sent / "cur" / "a:2,S").write_bytes(MESSAGE)
        return sent

    def test_opens_folder_and_goes_back(
        self, window: Mock, maildir: pathlib.Path, sent: pathlib.Path
    ) -> None:
        async def scenario(browser: Browser, keys: Keys) -> None:
            folder_app = browser.folder_app
            await scanned(folder_app)
            await keys.press("j")
            await keys.press("\n")
            app = browser.apps[str(sent)]
            assert app.view.title == str(maildir) + ": Sent"
            await scanned(app)
            await keys.press("j")
            assert [row.key for row in app.view.rows] == ["a"]
            await keys.press("h")
            # Scanned again, with the cursor where it was.
            await scanned(folder_app)
            await keys.press("j")
            current = folder_app.view.current()
            assert current is not None and current.name == "Sent"
            await keys.press("\n")
            assert list(browser.apps) == [str(sent)]
            await keys.press("q")

        browse(window, maildir, scenario)

    def test_quits_from_folders(
        self, window: Mock, maildir: pathlib.Path, sent: pathlib.Path
    ) -> None:
        del sent

        async def scenario(browser: Browser, keys: Keys) -> None:
            await scanned(browser.folder_app)
            await keys.press("q")

        assert not browse(window, maildir, scenario).apps

    def test_folder_removed_before_open(
        self, window: Mock, maildir: pathlib.Path, sent: pathlib.Path
    ) -> None:
        async def scenario(browser: Browser, keys: Keys) -> None:
            folder_app = browser.folder_app
            await scanned(folder_app)
            await keys.press("j")
            shutil.rmtree(str(sent))
            await keys.press("\n")
            assert folder_app.view.message.startswith(
                "Cannot watch the folder: "
            )
            await scanned(folder_app)
            assert [folder.name for folder in folder_app.view.rows] == [
                "Inbox"
            ]
            await keys.press("q")

        browse(window, maildir, scenario)


class TestFolderApp:
    def test_open_ends_run(self, window: Mock, maildir: pathlib.Path) -> None:
        async def main() -> Action:
            with Observer() as observer:
                browser = Browser(
                    root=str(maildir),
                    window=window,
                    observer=observer,
                    make_app=Mock(),
                )
                keys = Keys()
                running = asyncio.ensure_future(
                    browser.folder_app.run(keys.getch)
                )
                await scanned(browser.folder_app)
                await keys.press("h")
                keys.queue.put_nowait(ord("\n"))
                return await running

        assert asyncio_ext.run(main()) is Action.OPEN


@linux
class TestRun:
    def test_quits(self, window: Mock, maildir: pathlib.Path) -> None:
        window.getmaxyx.return_value = (5, 200)
        # Then no key, as when the wait times out.
        window.getch.side_effect = itertools.chain(
            [ord("q")], itertools.repeat(-1)
        )
        asyncio_ext.run(
            run(window, path=str(maildir), environ={}),
            loop_factory=lambda: EventLoop(InputSelector(window=window)),
        )
        assert window.addstr.call_args_list[0][0][2].startswith(str(maildir))

    def test_folders(
        self,
        window: Mock,
        maildir: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        make_maildir(maildir / ".Sent")
        browser = Mock(wraps=Browser)
        monkeypatch.setattr(tui, "Browser", browser)
        window.getmaxyx.return_value = (5, 200)
        window.getch.side_effect = itertools.chain(
            [ord("q")], itertools.repeat(-1)
        )
        asyncio_ext.run(
            run(window, path=str(maildir), environ={}),
            loop_factory=lambda: EventLoop(InputSelector(window=window)),
        )
        assert browser.call_args[1]["root"] == str(maildir)
