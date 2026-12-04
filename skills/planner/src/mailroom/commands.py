# responsibility: The commands, each taking the parsed arguments
# and returning the exit status.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import argparse
import sys

# Internal modules.
from . import common, host


def call(arguments: argparse.Namespace) -> int:
    """Run the command, reporting errors the caller can fix with status 2."""
    try:
        return arguments.run(arguments)
    except (common.MailError, OSError) as error:
        common.write_text(
            "{}: {}\n".format(arguments.program, common.clean(str(error))),
            sys.stderr,
        )
        return 2


def run_init(arguments: argparse.Namespace) -> int:
    common.write_text(host.initialise(arguments.name))
    return 0
