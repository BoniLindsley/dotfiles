#!/usr/bin/env python3
"""List the messages of a maildir in a terminal, and open them in an editor.

Messages open in the editor as the files of the maildir,
which mailpeek never changes itself.
Nothing stops the editor from changing them,
but a change is reported when the editor exits.
"""

# Standard libraries.
import argparse
import asyncio
import curses
import functools
import os
import shlex
import sys
import threading
import typing

from typing import Awaitable, Callable, Dict, List, Mapping, Tuple, Union

# Internal modules.
from .. import fsmonitor
from ..curses_ext import input_loop
from . import screen
from . import store

Edit = Callable[[str], Awaitable[int]]
"""Opens a path in an editor, returning its exit status once it exits."""

READING = "Reading messages..."

_Identity = Tuple[int, int, int]

_Row = typing.TypeVar("_Row")


def attributes() -> Dict[screen.Style, int]:
    """Curses attributes by style."""
    return {
        screen.Style.NORMAL: curses.A_NORMAL,
        screen.Style.HEADER: curses.A_BOLD,
        screen.Style.UNSEEN: curses.A_BOLD,
    }


def draw(
    window: "curses.window",
    view: "screen.ListScreen[typing.Any]",
    styles: Dict[screen.Style, int],
) -> None:
    """Draw the screen, fitting it to the window first."""
    height, width = window.getmaxyx()
    view.resize(height)
    window.erase()
    cursor = view.cursor_row()
    # Leave the final column free to avoid the bottom-right error.
    for row, line in enumerate(view.lines(max(0, width - 1))[:height]):
        extra = curses.A_REVERSE if row == cursor else 0
        column = 0
        for text, style in line:
            window.addstr(row, column, text, styles[style] | extra)
            column += screen.text_width(text)
    window.noutrefresh()
    curses.doupdate()


def editor_command(environ: Mapping[str, str]) -> List[str]:
    """The editor to run, from ``VISUAL``, ``EDITOR`` or else ``vi``."""
    return shlex.split(environ.get("VISUAL") or environ.get("EDITOR") or "vi")


async def run_editor(command: List[str], path: str) -> int:
    """Run ``command`` with ``path`` in the terminal, suspending curses."""
    curses.def_prog_mode()
    curses.endwin()
    try:
        process = await asyncio.create_subprocess_exec(*command, path)
        return await process.wait()
    finally:
        curses.reset_prog_mode()


def _identity(path: str) -> Union[None, _Identity]:
    """What changes when a file is written, or None if it is missing."""
    try:
        stat = os.stat(path)
    except FileNotFoundError:
        return None
    return stat.st_ino, stat.st_size, stat.st_mtime_ns


class ListApp(typing.Generic[_Row]):
    """Show the rows of ``view``, from ``scan``, again when ``changed``.

    Scans run in an executor thread.
    `act` handles what keys ask for.
    """

    def __init__(
        self,
        *,
        view: screen.ListScreen[_Row],
        window: "curses.window",
        scan: Callable[[threading.Event], List[_Row]],
        styles: Union[None, Dict[screen.Style, int]] = None
    ) -> None:
        self.view = view
        self.window = window
        self.scan = scan
        self.styles = styles or {style: 0 for style in screen.Style}
        # Set to scan again, such as when the maildir changed.
        self.changed = asyncio.Event()
        # Set when a scan ends, such as for waiting until the list is current.
        self.scanned = asyncio.Event()
        self.stopping = threading.Event()
        self._scanning = None  # type: Union[None, asyncio.Future[List[_Row]]]

    def draw(self) -> None:
        draw(self.window, self.view, self.styles)

    async def run(self, getch: Callable[[], Awaitable[int]]) -> screen.Action:
        """Scan, then handle keys and changes until `act` ends the run.

        Return the action that ended it.
        """
        self.view.message = READING
        self.changed.set()
        key = None  # type: Union[None, asyncio.Future[int]]
        try:
            while True:
                if self._scanning is None and self.changed.is_set():
                    self.changed.clear()
                    self._scanning = asyncio.ensure_future(self._scan())
                if key is None:
                    key = asyncio.ensure_future(getch())
                self.draw()
                await self._wait(key)
                if key.done():
                    action = self.view.key(key.result())
                    key = None
                    if await self.act(action):
                        return action
        finally:
            # A scan stops between rows, so quitting need not wait.
            self.stopping.set()
            for future in (key, self._scanning):
                if future is not None:
                    future.cancel()

    async def act(self, action: screen.Action) -> bool:
        """Do what a key asked for, returning whether to end the run."""
        return action is screen.Action.QUIT

    async def _wait(self, key: "asyncio.Future[int]") -> None:
        """Wait for a key, the end of a scan, or a change without a scan.

        Changes during a scan wait until it ends.
        """
        scan = self._scanning
        if scan is None:
            change = asyncio.ensure_future(self.changed.wait())
            waits = [key, change]  # type: List[asyncio.Future[typing.Any]]
            try:
                await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
            finally:
                change.cancel()
            return
        waits = [key, scan]
        await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
        if scan.done():
            self._scanning = None
            self._scanned(scan)

    async def _scan(self) -> List[_Row]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.scan, self.stopping)

    def _scanned(self, scan: "asyncio.Future[List[_Row]]") -> None:
        self.scanned.set()
        try:
            self.view.refresh(scan.result())
        except OSError as error:
            self.view.message = "Cannot read the maildir: {}".format(error)
            return
        if self.view.message == READING:
            self.view.message = ""


class App(ListApp[store.Summary]):
    """Show the messages of ``maildir``, opening them with ``edit``.

    Keys are read only while no editor runs,
    so that the editor gets them.
    """

    def __init__(
        self,
        *,
        view: screen.Screen,
        window: "curses.window",
        maildir: store.Store,
        edit: Edit,
        styles: Union[None, Dict[screen.Style, int]] = None
    ) -> None:
        super().__init__(
            view=view, window=window, scan=maildir.scan, styles=styles
        )
        self.maildir = maildir
        self.edit = edit

    async def act(self, action: screen.Action) -> bool:
        if action is screen.Action.OPEN:
            await self.open()
        return await super().act(action)

    async def open(self) -> None:
        """Open the message at the cursor in the editor."""
        current = self.view.current()
        assert current is not None
        path = current.path
        before = _identity(path)
        if before is None:
            self.view.message = "The message moved; try again."
            self.changed.set()
            return
        try:
            status = await self.edit(path)
        except OSError as error:
            self.view.message = "Cannot run the editor: {}".format(error)
            return
        after = _identity(path)
        messages = []
        if status != 0:
            messages.append("The editor exited with {}.".format(status))
        if after is None:
            messages.append("The message moved while open.")
        elif after != before:
            messages.append("The message was modified!")
        self.view.message = " ".join(messages)
        # The terminal shows the editor until all of it is drawn again.
        self.window.clearok(True)


async def watch(observer: fsmonitor.Observer, changed: asyncio.Event) -> None:
    """Set ``changed`` on every event of ``observer``."""
    async for _ in observer:
        changed.set()


async def run(
    window: "curses.window", *, path: str, environ: Mapping[str, str]
) -> None:
    """Run the app in ``window``, on an ``input_loop.EventLoop``."""
    window_input = input_loop.WindowInput(window)
    app = App(
        view=screen.Screen(title=path),
        window=window,
        maildir=store.Store(path),
        edit=functools.partial(run_editor, editor_command(environ)),
        styles=attributes(),
    )
    with fsmonitor.Observer() as observer:
        for subdir in store.SUBDIRS:
            observer.schedule(os.path.join(path, subdir))
        watcher = asyncio.ensure_future(watch(observer, app.changed))
        try:
            await app.run(window_input.getch)
        finally:
            watcher.cancel()


def main(argv: Union[None, List[str]] = None) -> int:
    """List the messages of a maildir and open them in an editor."""
    parser = argparse.ArgumentParser(
        prog="mailpeek",
        description=typing.cast(str, main.__doc__),
    )
    parser.add_argument(
        "maildir", help="directory with cur, new and tmp subdirectories"
    )
    arguments = parser.parse_args((sys.argv if argv is None else argv)[1:])
    path = arguments.maildir
    if not store.is_maildir(path):
        print("Not a maildir: {}".format(path), file=sys.stderr)
        return 1
    # Ncurses waits this long after Escape for the rest of a key sequence.
    os.environ.setdefault("ESCDELAY", "25")
    input_loop.run(functools.partial(run, path=path, environ=os.environ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
