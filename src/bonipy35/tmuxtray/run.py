#!/usr/bin/env python3
"""Run the tray daemon of a tmux server, at most one at a time."""

# Standard libraries.
import asyncio
import contextlib
import fcntl
import hashlib
import logging
import os
import pathlib
import signal
import sys

from typing import Iterator, List, Mapping, Sequence, Union

# Internal modules.
from . import cli, daemon, notifier
from .. import asyncio_ext, os_ext, xdg

_logger = logging.getLogger(__name__)


def find_socket(environ: Mapping[str, str]) -> pathlib.Path:
    """Return the tmux server socket that a tmux client would use.

    tmux 2.3 has no format for it.
    """
    # Socket, server process and session.
    path = environ.get("TMUX", "").split(",")[0]
    if path:
        return pathlib.Path(path)
    return (
        pathlib.Path(environ.get("TMUX_TMPDIR") or "/tmp")
        / "tmux-{}".format(os.getuid())
        / "default"
    )


def lock_path(socket: pathlib.Path) -> pathlib.Path:
    """Return the path to lock for the daemon of a server socket."""
    real_path = os.path.realpath(str(socket))
    name = "{}-{}.lock".format(
        cli.APP_NAME, hashlib.sha256(os.fsencode(real_path)).hexdigest()[:16]
    )
    directory = os_ext.get_environ_path("XDG_RUNTIME_DIR")
    if directory is None or not directory.is_absolute():
        # Private to the user for tmux's default sockets.
        directory = pathlib.Path(real_path).parent
    return directory / name


@contextlib.contextmanager
def lock(path: pathlib.Path) -> Iterator[bool]:
    """Hold a lock file and yield whether it was free.

    The file is kept, since a removed one may be locked by others.
    """
    xdg.ensure_directory_exists(path.parent)
    with path.open("w") as file:
        try:
            fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True


async def _run_until_signal(
    *,
    directory: pathlib.Path,
    environ: Mapping[str, str],
    notification_icon: str,
    notifications: pathlib.Path,
    tmux: Sequence[str]
) -> None:
    stop = asyncio.Event()
    loop = asyncio.get_event_loop()
    for number in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(number, stop.set)
    await daemon.async_run(
        directory=directory,
        environ=environ,
        notification_link=directory / notification_icon,
        notifications=notifications,
        stop=stop,
        tmux=tmux,
    )


def run(
    *,
    directory: pathlib.Path,
    notification_icon: str,
    notifications: pathlib.Path,
    socket: pathlib.Path
) -> int:
    """Run the daemon, unless the server of a socket already has one.

    It shows `notification_icon`, a name in `directory`,
    while `notifications` has entries.
    """
    tmux = ["tmux", "-S", str(socket)]
    # The socket is given, and tmux refuses to nest clients.
    environ = {
        key: value
        for key, value in os.environ.items()
        if key not in ("TMUX", "TMUX_PANE")
    }
    with lock(lock_path(socket)) as is_locked:
        if not is_locked:
            _logger.info("Already running for %s", socket)
            return 0
        xdg.ensure_directory_exists(directory)
        xdg.ensure_directory_exists(notifications)
        asyncio_ext.run(
            _run_until_signal(
                directory=directory,
                environ=environ,
                notification_icon=notification_icon,
                notifications=notifications,
                tmux=tmux,
            )
        )
    return 0


def main(argv: Union[None, List[str]] = None) -> int:
    """Parse command line arguments and call `run`."""
    if argv is None:
        argv = sys.argv

    argument_parser = cli.create_argument_parser(
        "Show tray icons in tmux's status line."
    )
    argument_parser.add_argument(
        "--socket",
        "-S",
        help="Socket of the tmux server. Defaults to the current server's.",
        type=pathlib.Path,
    )
    argument_parser.add_argument(
        "--notifications",
        help=(
            "Directory whose entries are notifications."
            " Defaults to $XDG_STATE_HOME/tmuxtray/notifications."
        ),
        type=pathlib.Path,
    )
    argument_parser.add_argument(
        "--notification-icon",
        default=notifier.DEFAULT_ICON,
        help=(
            "Name of the icon linking to the notifications"
            " while there are any. Defaults to %(default)s."
        ),
    )
    arguments = cli.parse_arguments(argument_parser, argv)
    if os.sep in arguments.notification_icon:
        argument_parser.error("--notification-icon must be a name")

    notifications = arguments.notifications
    if notifications is None:
        notifications = cli.state_home() / "notifications"
    socket = arguments.socket
    if socket is None:
        socket = find_socket(os.environ)
    return run(
        directory=arguments.directory,
        notification_icon=arguments.notification_icon,
        notifications=notifications,
        socket=socket,
    )


if __name__ == "__main__":
    sys.exit(main())
