#!/usr/bin/env python3
"""Print the tray directory, for other tools to open."""

# Standard libraries.
import os
import pathlib
import sys

from typing import List, Union

# Internal modules.
from . import cli
from .. import xdg


def run(*, directory: pathlib.Path) -> int:
    """Create the directory if missing and print its absolute path."""
    xdg.ensure_directory_exists(directory)
    print(os.path.abspath(str(directory)))
    return 0


def main(argv: Union[None, List[str]] = None) -> int:
    """Parse command line arguments and call `run`."""
    if argv is None:
        argv = sys.argv

    argument_parser = cli.create_argument_parser("Print the tray directory.")
    arguments = cli.parse_arguments(argument_parser, argv)
    return run(directory=arguments.directory)


if __name__ == "__main__":
    sys.exit(main())
