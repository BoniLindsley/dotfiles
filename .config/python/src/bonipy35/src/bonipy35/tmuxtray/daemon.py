#!/usr/bin/env python3
"""Show the icons of a tray directory in tmux's status line.

The daemon sets the user option `@tray` through a control mode client,
and puts `STATUS_PREFIX` before the global `status-right` on start
unless it already mentions `@tray`.
It wakes only for changes of the directory and for output from tmux.
A notifier in the same loop shows an icon while there are notifications.
"""

# Standard libraries.
import asyncio
import logging
import os
import pathlib
import typing

from typing import List, Mapping, Sequence, Union

# Internal modules.
from . import icons, notifier
from .. import fsmonitor, tmux_control

_logger = logging.getLogger(__name__)

# The hidden session the control client attaches to,
# so that its size and panes do not affect other sessions.
SESSION = "_tray"

# Shows the icons and a space, or nothing when there are none,
# so that `status-right` looks unchanged without icons.
STATUS_PREFIX = "#{?@tray,#{@tray} ,}"


def _show_commands(text: str) -> List[List[str]]:
    return [
        ["set-option", "-g", "@tray", text],
        # tmux 2.3 does not redraw for user options,
        # but does for others, even when unchanged.
        ["set-option", "-ga", "status-right", ""],
    ]


async def _clear_without_client(
    *, environ: Mapping[str, str], tmux: Sequence[str]
) -> None:
    """Clear the tray with a command line, as after `SESSION` is killed."""
    argv = list(tmux)
    for command in _show_commands(""):
        if len(argv) > len(tmux):
            argv.append(";")
        argv.extend(command)
    process = await asyncio.create_subprocess_exec(
        *argv,
        env=environ,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL
    )
    # Fails when the server has exited, with no status line left.
    if await process.wait():
        _logger.info("Not cleared, tmux exited with %s", process.returncode)


class Tray:
    """Keep `@tray` of a tmux server showing a directory's icons."""

    def __init__(
        self,
        *,
        client: tmux_control.ControlClient,
        directory: pathlib.Path,
        observer: fsmonitor.Observer
    ) -> None:
        self._client = client
        self._directory = directory
        self._observer = observer
        # Set by events, so that a burst of them is handled once.
        self._changed = asyncio.Event()
        # Text last sent to tmux, or `None` before the first.
        self._text = None  # type: Union[None, str]

    async def run(self, stop: asyncio.Event) -> None:
        """Update the tray until `stop` is set, then clear it.

        Also ends when the directory is removed, when tmux exits,
        and when the other sessions are closed.
        """
        self._observer.schedule(str(self._directory))
        self._changed.set()
        tasks = [
            asyncio.ensure_future(self._watch()),
            asyncio.ensure_future(self._update()),
            asyncio.ensure_future(self._read_notices()),
            asyncio.ensure_future(stop.wait()),
        ]  # type: List[asyncio.Future[typing.Any]]
        try:
            done, _ = await asyncio.wait(
                tasks, return_when=asyncio.FIRST_COMPLETED
            )
            for task in done:
                # Raise its exception.
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await self._clear()

    async def _watch(self) -> None:
        directory = os.path.abspath(str(self._directory))
        async for event in self._observer:
            if event.event_type == "deleted" and event.src_path == directory:
                _logger.info("Directory removed: %s", directory)
                return
            self._changed.set()

    async def _update(self) -> None:
        try:
            await self._prepend_status()
            while True:
                await self._changed.wait()
                self._changed.clear()
                try:
                    text = icons.render_directory(self._directory)
                except FileNotFoundError:
                    # Removed before its event was read,
                    # or a link, whose removal has no event.
                    return
                await self._show(text)
        except (ConnectionError, tmux_control.ClientExited):
            return

    async def _prepend_status(self) -> None:
        lines = await self._client.command(
            "show-options", "-gv", "status-right"
        )
        status = "\n".join(lines)
        if "@tray" in status:
            return
        # tmux 2.3 splits commands at an argument's trailing `;`,
        # and a control mode command cannot hold a line break.
        if ";" in status or len(lines) != 1:
            _logger.warning(
                "Not adding the tray to status-right"
                " with `;` or a line break: %r",
                status,
            )
            return
        await self._client.command(
            "set-option", "-g", "status-right", STATUS_PREFIX + status
        )

    @property
    def is_cleared(self) -> bool:
        """Whether the client cleared the tray last."""
        return self._text == ""

    async def _show(self, text: str) -> None:
        if text == self._text:
            return
        await self._client.run(*_show_commands(text))
        self._text = text

    async def _read_notices(self) -> None:
        # tmux.conf may start the daemon before the first session,
        # so being alone counts only after there was another session.
        had_others = await self._has_other_sessions()
        async for notice in self._client:
            if notice.name != "sessions-changed":
                continue
            has_others = await self._has_other_sessions()
            if had_others and not has_others:
                return
            had_others = has_others

    async def _has_other_sessions(self) -> bool:
        try:
            names = await self._client.command(
                "list-sessions", "-F", "#{session_name}"
            )
        except (ConnectionError, tmux_control.ClientExited):
            # Iterating notices ends as well.
            return False
        return any(name != SESSION for name in names)

    async def _clear(self) -> None:
        # Its session would otherwise keep the server running.
        # An update cancelled while waiting for its reply was still sent.
        self._text = None
        try:
            await self._show("")
            await self._client.command("kill-session", "-t", SESSION)
        except (ConnectionError, tmux_control.ClientExited):
            # Closing the session may end the client before it replies.
            pass


def _log_failure(notifying: "asyncio.Future[None]") -> None:
    """Log why the notifier failed, leaving the tray running."""
    if not notifying.cancelled() and notifying.exception() is not None:
        _logger.error("Notifications stopped", exc_info=notifying.exception())


async def async_run(  # pylint: disable=too-many-arguments
    *,
    directory: pathlib.Path,
    environ: Mapping[str, str],
    notification_link: pathlib.Path,
    notifications: pathlib.Path,
    stop: asyncio.Event,
    tmux: Sequence[str]
) -> None:
    """Run the tray with `tmux`, the start of a tmux command line.

    The notifier keeps `notification_link` to `notifications`
    while the tray runs.
    """
    argv = list(tmux) + ["-C", "new-session", "-A", "-s", SESSION]
    # Not a shell, which may print or exit.
    argv.append("exec cat")
    # One watch each, neither recursive.
    with fsmonitor.Observer() as observer, fsmonitor.Observer() as notices:
        async with await tmux_control.ControlClient.start(
            argv, env=environ
        ) as client:
            tray = Tray(client=client, directory=directory, observer=observer)
            notifying = asyncio.ensure_future(
                notifier.Notifier(
                    directory=notifications,
                    link=notification_link,
                    observer=notices,
                ).run()
            )
            notifying.add_done_callback(_log_failure)
            try:
                await tray.run(stop)
            finally:
                notifying.cancel()
                await asyncio.gather(notifying, return_exceptions=True)
                if not tray.is_cleared:
                    await _clear_without_client(environ=environ, tmux=tmux)
