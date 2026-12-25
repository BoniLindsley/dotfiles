# responsibility: The commands, each taking the parsed arguments
# and returning the exit status.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import argparse
import sys

# Internal modules.
from . import agent, common, delivery, host, messages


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
    if arguments.user:
        if arguments.name:
            raise common.MailError("init --user takes no NAME")
        common.write_text(host.initialise_user())
    else:
        common.write_text(host.initialise(arguments.name))
    return 0


def run_check(_arguments: argparse.Namespace) -> int:
    _, mailbox = agent.open_own_mailbox()
    with mailbox:
        return 0 if agent.entries(mailbox, "") else 1


def run_list(_arguments: argparse.Namespace) -> int:
    _, mailbox = agent.open_own_mailbox()
    with mailbox:
        common.write_text(agent.list_inbox(mailbox))
    return 0


def run_read(arguments: argparse.Namespace) -> int:
    _, mailbox = agent.open_own_mailbox()
    with mailbox:
        common.write_text(agent.read_mail(mailbox, arguments.id))
    return 0


def run_handled(arguments: argparse.Namespace) -> int:
    _, mailbox = agent.open_own_mailbox()
    with mailbox:
        agent.mark_handled(mailbox, arguments.id)
    return 0


def run_status(arguments: argparse.Namespace) -> int:
    _, mailbox = agent.open_own_mailbox()
    with mailbox:
        common.write_text(agent.status(mailbox, arguments.id))
    return 0


def read_body() -> str:
    # One byte more than allowed, to notice longer ones.
    return messages.normalise_body(sys.stdin.buffer.read(common.MAX_BODY + 1))


def run_send(arguments: argparse.Namespace) -> int:
    project, mailbox = agent.open_own_mailbox()
    with mailbox:
        base = agent.send(
            project,
            mailbox,
            arguments.address,
            arguments.subject,
            read_body(),
            arguments.key,
        )
    common.write_text(base + "\n")
    return 0


def run_reply(arguments: argparse.Namespace) -> int:
    project, mailbox = agent.open_own_mailbox()
    with mailbox:
        base = agent.reply(
            project, mailbox, arguments.id, read_body(), arguments.key
        )
    common.write_text(base + "\n")
    return 0


def run_deliver(arguments: argparse.Namespace) -> int:
    courier = delivery.deliver()
    for line in courier.reports:
        common.write_text(line + "\n")
    for line in courier.failures:
        common.write_text(
            "{}: {}\n".format(arguments.program, line), sys.stderr
        )
    return 1 if courier.failures else 0
