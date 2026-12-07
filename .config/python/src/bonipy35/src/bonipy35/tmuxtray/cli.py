#!/usr/bin/env python3
"""Command line arguments shared by the tmuxtray commands."""

# Standard libraries.
import argparse
import logging
import pathlib

from typing import List

# Internal modules.
from .. import logging_ext, xdg

APP_NAME = "tmuxtray"


def state_home() -> pathlib.Path:
    """Return the state directory of the app, created if missing."""
    return xdg.AppDirectories(app_name=APP_NAME).state_home


def create_argument_parser(description: str) -> argparse.ArgumentParser:
    """Return a parser with the verbosity and tray directory options."""
    argument_parser = argparse.ArgumentParser(description=description)
    logging_ext.add_verbose_flag(argument_parser)
    argument_parser.add_argument(
        "--directory",
        "-d",
        help="Tray directory. Defaults to $XDG_STATE_HOME/tmuxtray/icons.",
        type=pathlib.Path,
    )
    return argument_parser


def parse_arguments(
    argument_parser: argparse.ArgumentParser, argv: List[str]
) -> argparse.Namespace:
    """Set up logging for the package and parse `argv` after its `[0]`.

    The tray directory is filled in with its default when not given,
    a subdirectory leaving the app's state directory to other states.
    """
    # Shared with the other modules of the package.
    logger = logging.getLogger(__package__)
    logging_ext.set_up_logging(logger=logger)
    arguments = argument_parser.parse_args(argv[1:])
    logging_ext.set_logger_verbosity(
        logger=logger, verbosity=arguments.verbosity
    )
    if arguments.directory is None:
        arguments.directory = state_home() / "icons"
    return arguments
