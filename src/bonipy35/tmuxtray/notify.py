#!/usr/bin/env python3
"""Add a notification for the tray, with options like `notify-send`.

A notification is a file named `YYYYmmddTHHMMSS_APP_ID`
holding its summary, then a blank line and its body if given.
IDs come from a counter, so that a script holding one
never replaces another notification.
"""

# Standard libraries.
import argparse
import datetime
import fcntl
import os
import pathlib
import sys
import tempfile

from typing import List, Union

# Internal modules.
from . import cli
from .. import xdg

DEFAULT_APP_NAME = "notify-send"


def find_notification(
    notifications: pathlib.Path, identifier: int
) -> Union[None, pathlib.Path]:
    """Return the notification with the ID, or `None` if there is none."""
    for name in sorted(os.listdir(str(notifications))):
        if _parse_identifier(name) == identifier:
            return notifications / name
    return None


def _parse_identifier(name: str) -> Union[None, int]:
    """Return the ID in a notification's name, or `None` if it has none."""
    parts = name.split("_")
    if len(parts) < 3 or not parts[-1].isdecimal():
        return None
    return int(parts[-1])


def _largest_identifier(notifications: pathlib.Path) -> int:
    identifiers = [
        _parse_identifier(name) for name in os.listdir(str(notifications))
    ]
    return max(
        (identifier for identifier in identifiers if identifier is not None),
        default=0,
    )


def next_identifier(
    counter: pathlib.Path, notifications: pathlib.Path
) -> int:
    """Return an ID after every one given out, and store it in `counter`.

    The counter is locked, so that concurrent calls get different IDs.
    IDs of existing notifications are skipped,
    so that a lost counter reuses none of them.
    """
    descriptor = os.open(str(counter), os.O_RDWR | os.O_CREAT, 0o600)
    with open(descriptor, "r+", encoding="utf-8") as file:
        # Released when the file is closed.
        fcntl.flock(file.fileno(), fcntl.LOCK_EX)
        text = file.read().strip()
        identifier = (
            max(int(text or "0"), _largest_identifier(notifications)) + 1
        )
        file.seek(0)
        file.truncate()
        file.write("{}\n".format(identifier))
    return identifier


def format_content(summary: str, body: Union[None, str]) -> str:
    """Return the text of a notification."""
    if body is None:
        return summary + "\n"
    return "{}\n\n{}\n".format(summary, body)


def _write(path: pathlib.Path, content: str, temporary: pathlib.Path) -> None:
    """Write `path` through a file in `temporary`,
    so that no partial notification shows."""
    descriptor, temporary_path = tempfile.mkstemp(dir=str(temporary))
    try:
        with open(descriptor, "w", encoding="utf-8") as file:
            file.write(content)
        os.replace(temporary_path, str(path))
    except BaseException:
        os.unlink(temporary_path)
        raise


def run(  # pylint: disable=too-many-arguments
    *,
    app_name: str,
    body: Union[None, str],
    counter: pathlib.Path,
    notifications: pathlib.Path,
    now: Union[None, datetime.datetime] = None,
    print_identifier: bool,
    replace_identifier: Union[None, int],
    summary: str,
    temporary: pathlib.Path
) -> int:
    """Add a notification, or replace the one with `replace_identifier`.

    A replaced notification keeps its name.
    Without one of that ID, a new notification gets a new ID.
    Errors are reported, and leave no temporary file.
    """
    if now is None:
        now = datetime.datetime.now()
    try:
        xdg.ensure_directory_exists(notifications)
        xdg.ensure_directory_exists(temporary)
        identifier = replace_identifier
        path = None
        if identifier is not None:
            path = find_notification(notifications, identifier)
        if identifier is None or path is None:
            identifier = next_identifier(counter, notifications)
            path = notifications / "{}_{}_{}".format(
                now.strftime("%Y%m%dT%H%M%S"),
                app_name.replace(os.sep, "-"),
                identifier,
            )
        _write(path, format_content(summary, body), temporary)
    except (OSError, ValueError) as error:
        print("tmuxtray notify: {}".format(error), file=sys.stderr)
        return 1
    if print_identifier:
        print(identifier)
    return 0


def create_argument_parser() -> argparse.ArgumentParser:
    """Return a parser for the options of `notify-send` that apply.

    Help is only `--help`, since `notify-send` has `-h` for hints.
    """
    argument_parser = argparse.ArgumentParser(
        add_help=False, description="Add a notification for the tray."
    )
    argument_parser.add_argument(
        "--help", action="help", help="Show this help and exit."
    )
    argument_parser.add_argument("summary", metavar="SUMMARY")
    argument_parser.add_argument("body", metavar="BODY", nargs="?")
    argument_parser.add_argument(
        "--app-name",
        "-a",
        default=DEFAULT_APP_NAME,
        help="Name of the application, in the notification's name.",
    )
    argument_parser.add_argument(
        "--print-id",
        "-p",
        action="store_true",
        dest="print_identifier",
        help="Print the notification's ID.",
    )
    argument_parser.add_argument(
        "--replace-id",
        "-r",
        dest="replace_identifier",
        help="ID of the notification to replace.",
        metavar="ID",
        type=int,
    )
    argument_parser.add_argument(
        "--notifications",
        help=(
            "Directory of the notifications."
            " Defaults to $XDG_STATE_HOME/tmuxtray/notifications."
        ),
        type=pathlib.Path,
    )
    return argument_parser


def main(argv: Union[None, List[str]] = None) -> int:
    """Parse command line arguments and call `run`."""
    if argv is None:
        argv = sys.argv

    arguments = create_argument_parser().parse_args(argv[1:])
    state_home = cli.state_home()
    notifications = arguments.notifications
    if notifications is None:
        notifications = state_home / "notifications"
    return run(
        app_name=arguments.app_name,
        body=arguments.body,
        counter=state_home / "notification-id",
        notifications=notifications,
        print_identifier=arguments.print_identifier,
        replace_identifier=arguments.replace_identifier,
        summary=arguments.summary,
        temporary=state_home / "tmp",
    )


if __name__ == "__main__":
    sys.exit(main())
