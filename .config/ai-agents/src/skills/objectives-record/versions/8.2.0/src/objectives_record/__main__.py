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
from . import edits
from . import layout
from . import migration
from . import status

# Commits unrecorded lists when no cited commit is on the trunk.
UNANCHORED_LIMIT = 10

USAGE = """\
Helper for an objectives record (objectives-record skill).

  record migrate ROOT   move a compatible record and update its version
  record list           open entries, one line each
  record applies PATH   entries whose applies: covers PATH
  record next PREFIX    next free ID, such as OR-T or OR-AC
  record check          entries, logs or index not in the record's format
  record cite COMMIT    stable ID of a code commit, created if needed
  record commit ID      code commits a stable ID names
  record unrecorded     code commits newer than any the record cites;
                        with none on the trunk, why, and the newest 10
  record status DIR     open work of the record in DIR, its objectives/,
                        as JSON for scripts; runs no git, follows no
                        symlinks; exit 3 broken, 4 another version,
                        5 not a record, unreadable or past the limits,
                        1 the host's own errors

Routine events, each logged in today's log, then checked:

  record set ID STATUS TEXT [--summary SUMMARY] [--decision -]
      set an entry's status, with its completed:, cancelled: or asked: date,
      and log "ID STATUS: TEXT"; --summary rewrites the summary,
      as a decided decision's states the answer;
      --decision - reads from stdin a decision's text from ## Decision on,
      such as its ## Consequences, put first in the body, above ## Question
  record new PREFIX SUMMARY [--status S] [--objective OR-On] [--depends D]
             [--size XS|S|M|L] [--applies A] [--source S]
             [--body -] [--log TEXT]
      add an entry with the next free ID, by default the type's first status;
      a task joins its objective's ## Tasks;
      --body - reads the body from stdin, else the type's headings are written
  record log TEXT
      log one line, naming the full IDs it concerns

Only migrate edits OBJECTIVES.md. No command commits.

`record` stands for `python3 <skill>/versions/<version>/bin/record`.
Run from the code checkout or inside the record.
The record is the objectives/ directory holding the current directory,
or else the worktree of the meta/*/objectives branch,
or else .boni/objectives/ without git.
"""


def _list(record: str) -> int:
    rows = []
    for entry in layout.read_entries(record):
        if len(entry.lines) < 5 or entry.status not in layout.OPEN:
            continue
        parent = entry.objective
        rows.append(
            (
                "OTDCA".find(entry.type) + 1 if entry.type else 0,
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


def _unrecorded(record: str) -> int:
    branch, found, reason = commits.unrecorded(record)
    if reason and found:
        # The whole history says nothing about the record:
        # say why, on stderr, and keep stdout to commit lines.
        sys.stderr.write(
            "No cited commit on %s: %s.\n%s on %s; %s.\n"
            % (
                branch,
                reason,
                commits.count(len(found)),
                branch,
                "the newest %d follow" % UNANCHORED_LIMIT
                if len(found) > UNANCHORED_LIMIT
                else "all follow",
            )
        )
        found = found[:UNANCHORED_LIMIT]
    for line in found:
        print(line)
    return 1 if reason and found else 0


def _edited(record: str, paths: List[str]) -> int:
    print("Wrote %s." % ", ".join(paths))
    return _check(record)


def run(command: str, arguments: argparse.Namespace, cwd: str) -> int:
    if command == "migrate":
        return migration.run(arguments.root)
    if command == "status":
        # Given its record, so that it never looks for one, nor runs git.
        sys.stdout.write(status.run(arguments.dir))
        return 0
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
        return _unrecorded(record)
    if command == "log":
        return _edited(record, [edits.log(record, arguments.text)])
    if command == "set":
        path = edits.set_status(
            record,
            arguments.id,
            arguments.status,
            arguments.text,
            summary=arguments.summary,
            decision=(
                sys.stdin.read() if arguments.decision == "-" else None
            ),
        )
        return _edited(record, [path, edits.log_path()])
    if command == "new":
        body = sys.stdin.read() if arguments.body == "-" else None
        entry_id = edits.new_entry(
            record,
            arguments.prefix,
            arguments.summary,
            status=arguments.status,
            objective=arguments.objective,
            applies=arguments.applies,
            body=body,
            text=arguments.log,
            depends=arguments.depends,
            size=arguments.size,
            source=arguments.source,
        )
        print(entry_id)
        paths = [os.path.join("entries", entry_id + ".md")]
        if arguments.objective:
            paths.append(os.path.join("entries", arguments.objective + ".md"))
        return _edited(record, paths + [edits.log_path()])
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
    subparsers.add_parser("migrate").add_argument("root")
    subparsers.add_parser("list")
    subparsers.add_parser("applies").add_argument("path")
    subparsers.add_parser("next").add_argument("prefix")
    subparsers.add_parser("check")
    subparsers.add_parser("cite").add_argument("commit")
    subparsers.add_parser("commit").add_argument("stable_id")
    subparsers.add_parser("unrecorded")
    subparsers.add_parser("status").add_argument("dir")
    subparsers.add_parser("log").add_argument("text")
    set_parser = subparsers.add_parser("set")
    set_parser.add_argument("id")
    set_parser.add_argument("status")
    set_parser.add_argument("text")
    set_parser.add_argument("--summary")
    set_parser.add_argument("--decision", choices=("-",))
    new_parser = subparsers.add_parser("new")
    new_parser.add_argument("prefix")
    new_parser.add_argument("summary")
    new_parser.add_argument("--objective")
    new_parser.add_argument("--status")
    new_parser.add_argument("--applies")
    new_parser.add_argument("--body", choices=("-",))
    new_parser.add_argument("--log")
    new_parser.add_argument("--depends")
    new_parser.add_argument("--size")
    new_parser.add_argument("--source")
    if len(argv) < 2:
        sys.stderr.write(USAGE)
        return 2
    arguments = parser.parse_args(argv[1:])
    try:
        return run(arguments.command, arguments, os.getcwd())
    except layout.RecordError as error:
        sys.stderr.write(
            "record: %s\n" % layout.shown(str(error), breaks=True)
        )
        return error.exit_status


if __name__ == "__main__":
    sys.exit(main())
