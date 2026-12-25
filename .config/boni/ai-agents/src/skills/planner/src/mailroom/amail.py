#!/usr/bin/env python3

# responsibility: `amail`: the commands of mailroom with options like mailx.
# |- Only -s, -e and -H, and the body on standard input, follow mailx;
#    the rest are long options of its own, so that nobody expects more.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import argparse
import sys

from typing import List, Union

# Internal modules.
from . import commands


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="amail",
        description="Mail between the planner and projects.",
        epilog="A body is read from standard input. IDs are those of -H,"
        " a unique start of one, or a Message-ID.",
        allow_abbrev=False,
    )
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument(
        "-s", dest="subject", metavar="SUBJECT", help="send to ADDRESS"
    )
    action.add_argument(
        "-e",
        dest="exists",
        action="store_true",
        help="exit with 0 if the inbox holds mail, 1 if not, 2 on errors",
    )
    action.add_argument(
        "-H", dest="headers", action="store_true", help="list the inbox"
    )
    action.add_argument("--read", metavar="ID", help="print, and mark seen")
    action.add_argument("--reply", metavar="ID", help="answer a message")
    action.add_argument(
        "--handled", metavar="ID", help="move to the archive folder"
    )
    action.add_argument(
        "--status",
        metavar="ID",
        nargs="?",
        const="",
        help="show the fate of sent mail",
    )
    action.add_argument(
        "--init",
        metavar="NAME",
        nargs="?",
        const="",
        help="on the host: make a mailbox for the current directory,"
        " named after it by default",
    )
    action.add_argument(
        "--deliver",
        action="store_true",
        help="on the host: make one delivery pass",
    )
    parser.add_argument(
        "--key", help="with -s or --reply: send once, however often repeated"
    )
    parser.add_argument("address", metavar="ADDRESS", nargs="*")
    return parser



def forward(arguments: argparse.Namespace) -> argparse.Namespace:
    """Return the arguments of the mailroom command that the options name."""
    command = argparse.Namespace(program="amail", key=arguments.key)
    if arguments.subject is not None:
        command.run = commands.run_send
        command.subject = arguments.subject
        command.address = arguments.address[0]
    elif arguments.reply is not None:
        command.run, command.id = commands.run_reply, arguments.reply
    elif arguments.exists:
        command.run = commands.run_check
    elif arguments.headers:
        command.run = commands.run_list
    elif arguments.read is not None:
        command.run, command.id = commands.run_read, arguments.read
    elif arguments.handled is not None:
        command.run, command.id = commands.run_handled, arguments.handled
    elif arguments.status is not None:
        command.run, command.id = commands.run_status, arguments.status
    elif arguments.init is not None:
        command.run, command.name = commands.run_init, arguments.init
        command.user = False
    else:
        command.run = commands.run_deliver
    return command


def main(argv: Union[None, List[str]] = None) -> int:
    """Parse command line arguments and call `commands.call`."""
    if argv is None:
        argv = sys.argv
    parser = make_parser()
    arguments = parser.parse_args(argv[1:])
    if len(arguments.address) != (1 if arguments.subject is not None else 0):
        parser.error("-s takes one ADDRESS, and nothing else takes any")
    if arguments.key is not None and (
        arguments.subject is None and arguments.reply is None
    ):
        parser.error("--key goes with -s or --reply")
    return commands.call(forward(arguments))


if __name__ == "__main__":
    sys.exit(main())
