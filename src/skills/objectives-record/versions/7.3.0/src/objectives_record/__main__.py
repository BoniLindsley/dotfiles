#!/usr/bin/env python3

# responsibility: The command line of the helper for an objectives record.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import argparse
import os
import sys

from typing import List, Union

# Internal modules.
from . import checks
from . import commits
from . import layout

USAGE = """\
Helper for an objectives record (objectives-record skill).

  record list           open entries, one line each
  record applies PATH   entries whose applies: covers PATH
  record next PREFIX    next free ID, such as T or AC
  record check          entries, logs or index not in the record's format
  record cite COMMIT    stable ID of a code commit, created if needed
  record commit ID      code commits a stable ID names
  record unrecorded     code commits newer than any the record cites

`record` stands for `python3 <skill>/versions/<version>/bin/record`.
Run from the code checkout or inside the record.
The record is the objectives/ directory holding the current directory,
or else the worktree of the meta/*/objectives branch,
or else .meta/objectives/ without git.
"""


def _list(record: str) -> int:
    rows = []
    for entry in layout.read_entries(record):
        if len(entry.lines) < 5 or entry.status not in layout.OPEN:
            continue
        parent = entry.objective
        rows.append(
            (
                "OTDCA".find(entry.id[:1]) + 1,
                parent,
                entry.id,
                "- %s `[%s]`%s %s"
                % (
                    entry.id,
                    entry.status,
                    " " + parent + ":" if parent else "",
                    entry.summary,
                ),
            )
        )
    for row in sorted(rows):
        print(row[-1])
    return 0


def _applies(record: str, path: str) -> int:
    for entry in layout.read_entries(record):
        for line in entry.lines:
            if not line.startswith("applies: "):
                continue
            for word in layout.split_applies(line[len("applies: ") :]):
                if word == path or (
                    word.endswith("/") and path.startswith(word)
                ):
                    print(entry.name)
                    break
    return 0


def _check(record: str) -> int:
    found = checks.problems(record)
    if not found:
        print("No problems found.")
        return 0
    print("\n".join(found))
    return 1


def run(command: str, arguments: argparse.Namespace, cwd: str) -> int:
    # Resolve before using the record, from where HEAD is the code.
    target = ""
    if command == "cite":
        target = commits.resolve(arguments.commit, cwd)
    record = layout.find(cwd)
    if command == "list":
        return _list(record)
    if command == "applies":
        return _applies(record, arguments.path)
    if command == "next":
        print(layout.next_id(record, arguments.prefix))
        return 0
    if command == "check":
        return _check(record)
    if command == "cite":
        print(commits.cite(record, target))
        return 0
    if command == "commit":
        sys.stdout.write(commits.named_by(record, arguments.stable_id))
        return 0
    if command == "unrecorded":
        for line in commits.unrecorded(record):
            print(line)
        return 0
    raise AssertionError(command)


def main(argv: Union[None, List[str]] = None) -> int:
    if argv is None:
        argv = sys.argv
    parser = argparse.ArgumentParser(
        prog="record",
        description=USAGE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("list")
    subparsers.add_parser("applies").add_argument("path")
    subparsers.add_parser("next").add_argument("prefix")
    subparsers.add_parser("check")
    subparsers.add_parser("cite").add_argument("commit")
    subparsers.add_parser("commit").add_argument("stable_id")
    subparsers.add_parser("unrecorded")
    if len(argv) < 2:
        sys.stderr.write(USAGE)
        return 2
    arguments = parser.parse_args(argv[1:])
    try:
        return run(arguments.command, arguments, os.getcwd())
    except layout.RecordError as error:
        sys.stderr.write("record: %s\n" % error)
        return 1


if __name__ == "__main__":
    sys.exit(main())
