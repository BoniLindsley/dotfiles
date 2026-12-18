#!/usr/bin/env python3

# responsibility: The command line: `repo-chat COMMAND`.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import argparse
import sys

from typing import List, Union

# Internal modules.
from . import VERSION


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="repo-chat",
        description="Chat between the user and agents"
        " through Git repositories.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--version", action="version", version="repo-chat " + VERSION
    )
    return parser


def main(argv: Union[None, List[str]] = None) -> int:
    """Parse command line arguments."""
    if argv is None:
        argv = sys.argv
    make_parser().parse_args(argv[1:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
