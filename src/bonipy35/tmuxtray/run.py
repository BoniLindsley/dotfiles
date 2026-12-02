#!/usr/bin/env python3
"""Run the tray daemon of a tmux server, at most one at a time."""

# Standard libraries.
import argparse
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
from . import daemon
from .. import asyncio_ext, logging_ext, os_ext, xdg

_logger = logging.getLogger(__name__)

APP_NAME = "tmuxtray"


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
        APP_NAME, hashlib.sha256(os.fsencode(real_path)).hexdigest()[:16]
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
    tmux: Sequence[str]
) -> None:
    stop = asyncio.Event()
    loop = asyncio.get_event_loop()
    for number in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(number, stop.set)
    await daemon.async_run(
        directory=directory, environ=environ, stop=stop, tmux=tmux
    )


def run(*, directory: pathlib.Path, socket: pathlib.Path) -> int:
    """Run the daemon, unless the server of a socket already has one."""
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
        asyncio_ext.run(
            _run_until_signal(directory=directory, environ=environ, tmux=tmux)
        )
    return 0


def main(argv: Union[None, List[str]] = None) -> int:
    """Parse command line arguments and call `run`."""
    if argv is None:
        argv = sys.argv

    # Shared with the other modules of the package.
    logger = logging.getLogger(__package__)
    logging_ext.set_up_logging(logger=logger)

    argument_parser = argparse.ArgumentParser(
        description="Show tray icons in tmux's status line."
    )
    logging_ext.add_verbose_flag(argument_parser)
    argument_parser.add_argument(
        "--directory",
        "-d",
        help="Tray directory. Defaults to $XDG_STATE_HOME/tmuxtray.",
        type=pathlib.Path,
    )
    argument_parser.add_argument(
        "--socket",
        "-S",
        help="Socket of the tmux server. Defaults to the current server's.",
        type=pathlib.Path,
    )
    arguments = argument_parser.parse_args(argv[1:])

    logging_ext.set_logger_verbosity(
        logger=logger, verbosity=arguments.verbosity
    )

    directory = arguments.directory
    if directory is None:
        directory = xdg.AppDirectories(app_name=APP_NAME).state_home
    socket = arguments.socket
    if socket is None:
        socket = find_socket(os.environ)
    return run(directory=directory, socket=socket)


if __name__ == "__main__":
    sys.exit(main())
