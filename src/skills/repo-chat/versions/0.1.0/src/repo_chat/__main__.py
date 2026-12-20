#!/usr/bin/env python3

# responsibility: The command line: `repo-chat COMMAND`.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import argparse
import sys

from typing import Any, Callable, List, Union

# Internal modules.
from . import VERSION, commands


def add_command(
    subparsers: Any, name: str, run: Callable[..., int], text: str
) -> argparse.ArgumentParser:
    command = subparsers.add_parser(name, help=text, allow_abbrev=False)
    command.set_defaults(run=run)
    return command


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
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    # Python 3.5 has no such argument to add_subparsers.
    subparsers.required = True
    init = add_command(
        subparsers,
        "init",
        commands.run_init,
        "on the host: set up the chat of the project"
        " whose root, the top of its git checkout,"
        " is the current directory, or repair it",
    )
    init.add_argument(
        "name",
        metavar="NAME",
        nargs="?",
        default="",
        help="the name of the user's repository, NAME.repo-chat.git, of"
        " lower case letters, digits and hyphens: by default the name in use,"
        " else the directory's",
    )
    add_command(
        subparsers,
        "deliver",
        commands.run_deliver,
        "on the host: take the agent's bundles into the user's repository,"
        " fast-forwarding the sessions' branches,"
        " and say what is left to the user",
    )
    sync = add_command(
        subparsers,
        "sync",
        commands.run_sync,
        "for the user, on the host: in a clone of the user's repository,"
        " take in the agent's bundles and fetch;"
        " switch to the session that PART picks, or from main"
        " to the one with the agent's newest message, refusing"
        " with changes not committed; on a session's branch,"
        " chat/SESSION, commit what is staged as 'user: reply',"
        " then rebase on what is new on the branch, setting aside"
        " and restoring edits not staged, or else push it;"
        " on another branch, only take in; in the project's root,"
        " what deliver does; with --wait, wait after",
    )
    sync.add_argument(
        "part",
        metavar="PART",
        nargs="?",
        default="",
        help="part of a session's name, such as its slug:"
        " the session named so, else the one alone whose name holds it",
    )
    sync.add_argument(
        "--wait",
        action="store_true",
        help="in a clone, where the sync took in nothing new,"
        " wait, locking nothing and with no time limit,"
        " for the agent's next message in any session,"
        " then take it in as another sync would; Ctrl-C stops",
    )
    new = add_command(
        subparsers,
        "new",
        commands.run_new,
        "start a session, on a branch chat/SESSION of the agent's repository"
        " from the user's main, and print its name, SESSION:"
        " SLUG, a hyphen and today's date in UTC",
    )
    new.add_argument(
        "slug",
        metavar="SLUG",
        help="what the session is about, in up to 63 lower case letters,"
        " digits and hyphens, starting with a letter or digit",
    )
    send = add_command(
        subparsers,
        "send",
        commands.run_send,
        "send the message in FILE: append it to the session's chat.md"
        " under '## Agent', ending it with an empty '## User',"
        " with any documents beside it,"
        " commit it all at once, and leave the session's bundle"
        " for delivery to the user; then remove FILE and the DOC files",
    )
    send.add_argument(
        "session", metavar="SESSION", help="the session's name, as new prints"
    )
    send.add_argument(
        "file",
        metavar="FILE",
        help="the message, in UTF-8 Markdown, starting with a line"
        " that sums it up, with headings at level 3 or below:"
        " it says which documents to look at, and why",
    )
    send.add_argument(
        "documents",
        metavar="DOC",
        nargs="*",
        help="a document, in UTF-8 Markdown, a question each, named"
        " by its file's name: up to 63 lower case letters, digits"
        " and hyphens, starting with a letter or digit, then .md;"
        " made as written where the session lacks it,"
        " else added at its end under '## Agent'",
    )
    send.add_argument(
        "--remove",
        metavar="NAME",
        action="append",
        default=[],
        help="remove the session's document NAME, as settled,"
        " FILE saying where it went; given before SESSION"
        " or after the DOC files, as often as needed",
    )
    read = add_command(
        subparsers,
        "read",
        commands.run_read,
        "print what the user has written in the session"
        " since the agent last read it, else the last reply again,"
        " and mark it read, never waiting: file by file,"
        " each change after '@@' and the nearest line above it, indented,"
        " with lines removed marked '-' and lines added '+';"
        " then the agent's messages that do not build on the reply,"
        " which can no longer be delivered, as they are dropped",
    )
    read.add_argument(
        "session", metavar="SESSION", help="the session's name, as new prints"
    )
    wait = add_command(
        subparsers,
        "wait",
        commands.run_wait,
        "wait, with no time limit, until the user has pushed to the session"
        " what the agent has not read, or the agent's branch of it moves,"
        " by a send or a read; then say which, for the agent to read"
        " the reply or not: run in the background after each send",
    )
    wait.add_argument(
        "session", metavar="SESSION", help="the session's name, as new prints"
    )
    copy = add_command(
        subparsers,
        "copy",
        commands.run_copy,
        "write files of the session, and whole directories,"
        " as the agent last read them, from the user's repository,"
        " under DIR with their paths kept, overwriting nothing;"
        " for files read shows by name only, and to keep a document"
        " as answered",
    )
    copy.add_argument(
        "session", metavar="SESSION", help="the session's name, as new prints"
    )
    copy.add_argument(
        "paths",
        metavar="PATH",
        nargs="+",
        help="a file or directory in the session, from its top,"
        " as read names it after '==='",
    )
    copy.add_argument(
        "target",
        metavar="DIR",
        help="where to write them, made if missing,"
        " such as an objectives record's data/<ID>/",
    )
    return parser


def main(argv: Union[None, List[str]] = None) -> int:
    """Parse command line arguments and call `commands.call`."""
    if argv is None:
        argv = sys.argv
    arguments = make_parser().parse_args(argv[1:])
    arguments.program = "repo-chat"
    return commands.call(arguments)


if __name__ == "__main__":
    sys.exit(main())
