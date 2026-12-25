#!/usr/bin/env python3

# responsibility: The command line: `mailroom COMMAND`.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import argparse
import sys

from typing import Any, Callable, List, Union

# Internal modules.
from . import commands


def add_command(
    subparsers: Any, name: str, run: Callable[..., int], text: str
) -> argparse.ArgumentParser:
    command = subparsers.add_parser(name, help=text, allow_abbrev=False)
    command.set_defaults(run=run)
    return command


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mailroom",
        description="Mail between the planner and projects.",
        epilog="IDs are those of list, a unique start of one,"
        " or a Message-ID.",
        allow_abbrev=False,
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    # Python 3.5 has no such argument to add_subparsers.
    subparsers.required = True
    send = add_command(
        subparsers, "send", commands.run_send, "send standard input"
    )
    send.add_argument("subject", metavar="SUBJECT")
    send.add_argument("address", metavar="ADDRESS")
    send.add_argument("--key", help="send once, however often repeated")
    reply = add_command(
        subparsers, "reply", commands.run_reply, "answer with standard input"
    )
    reply.add_argument("id", metavar="ID")
    reply.add_argument("--key", help="send once, however often repeated")
    add_command(
        subparsers,
        "check",
        commands.run_check,
        "exit with 0 if the inbox holds mail, 1 if not, 2 on errors",
    )
    add_command(subparsers, "list", commands.run_list, "list the inbox")
    read = add_command(
        subparsers, "read", commands.run_read, "print, and mark seen"
    )
    read.add_argument("id", metavar="ID")
    handled = add_command(
        subparsers,
        "handled",
        commands.run_handled,
        "move to the archive folder",
    )
    handled.add_argument("id", metavar="ID")
    status = add_command(
        subparsers, "status", commands.run_status, "show the fate of sent mail"
    )
    status.add_argument("id", metavar="ID", nargs="?", default="")
    init = add_command(
        subparsers,
        "init",
        commands.run_init,
        "on the host: make a mailbox for the current directory,"
        " named after it by default",
    )
    init.add_argument("name", metavar="NAME", nargs="?", default="")
    init.add_argument(
        "--user",
        action="store_true",
        help="make the user's mailbox in the mailroom home instead",
    )
    add_command(
        subparsers,
        "deliver",
        commands.run_deliver,
        "on the host: make one delivery pass",
    )
    return parser


def main(argv: Union[None, List[str]] = None) -> int:
    """Parse command line arguments and call `commands.call`."""
    if argv is None:
        argv = sys.argv
    arguments = make_parser().parse_args(argv[1:])
    arguments.program = "mailroom"
    return commands.call(arguments)


if __name__ == "__main__":
    sys.exit(main())
