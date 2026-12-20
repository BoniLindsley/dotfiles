# responsibility: The commands, each taking the parsed arguments
# and returning the exit status.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import argparse
import os
import sys

# Internal modules.
from . import agent, common, deliver, host, sync


def call(arguments: argparse.Namespace) -> int:
    """Run the command, reporting errors the caller can fix with status 2."""
    try:
        return arguments.run(arguments)
    except (common.ChatError, OSError) as error:
        common.write_text(
            "{}: {}\n".format(
                arguments.program, common.clean(str(error), keep="\n")
            ),
            sys.stderr,
        )
        return 2


def run_init(arguments: argparse.Namespace) -> int:
    for line in host.initialise(os.getcwd(), arguments.name):
        common.write_text(line + "\n")
    return 0


def run_deliver(arguments: argparse.Namespace) -> int:
    for line in deliver.deliver_bundles(os.getcwd()):
        common.write_text(line + "\n")
    return 0


def run_sync(arguments: argparse.Namespace) -> int:
    try:
        for line in sync.sync(os.getcwd(), arguments.part, arguments.wait):
            common.write_text(line + "\n")
    except KeyboardInterrupt:
        # Stopped as asked, as while waiting: nothing to report.
        return 130
    return 0


def run_new(arguments: argparse.Namespace) -> int:
    common.write_text(agent.new(os.getcwd(), arguments.slug) + "\n")
    return 0


def run_read(arguments: argparse.Namespace) -> int:
    common.write_text(agent.read(os.getcwd(), arguments.session) + "\n")
    return 0


def run_wait(arguments: argparse.Namespace) -> int:
    try:
        text = agent.wait(os.getcwd(), arguments.session)
    except KeyboardInterrupt:
        # Stopped as asked: nothing to report.
        return 130
    common.write_text(text + "\n")
    return 0


def run_copy(arguments: argparse.Namespace) -> int:
    common.write_text(
        agent.copy(
            os.getcwd(), arguments.session, arguments.paths, arguments.target
        )
        + "\n"
    )
    return 0


def run_send(arguments: argparse.Namespace) -> int:
    common.write_text(
        agent.send(
            os.getcwd(),
            arguments.session,
            arguments.file,
            arguments.documents,
            arguments.remove,
        )
        + "\n"
    )
    return 0
