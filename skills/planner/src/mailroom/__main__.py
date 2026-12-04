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
        allow_abbrev=False,
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    # Python 3.5 has no such argument to add_subparsers.
    subparsers.required = True
    init = add_command(
        subparsers,
        "init",
        commands.run_init,
        "on the host: make a mailbox for the current directory,"
        " named after it by default",
    )
    init.add_argument("name", metavar="NAME", nargs="?", default="")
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
