# responsibility: Cite code commits by stable IDs kept in git notes.
# |- Stable IDs are notes in refs/notes/stable-id,
# |- kept through rebases by notes.rewriteRef.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import re
import subprocess

from typing import List, Tuple

# Internal modules.
from . import layout

NOTES_REF = "refs/notes/stable-id"

_STABLE_ID_LINE = re.compile(r"^commit_[k-z]{16}$")


def git(arguments: List[str], cwd: str) -> "subprocess.CompletedProcess[str]":
    try:
        return subprocess.run(
            ["git"] + arguments,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            check=False,
        )
    except FileNotFoundError:
        return subprocess.CompletedProcess(
            ["git"] + arguments, 127, "", "git: command not found"
        )


def output(arguments: List[str], cwd: str) -> str:
    completed = git(arguments, cwd)
    if completed.returncode != 0:
        raise layout.RecordError(
            completed.stderr.strip()
            or "git %s failed" % " ".join(arguments)
        )
    return completed.stdout


def resolve(commit: str, cwd: str) -> str:
    return output(
        ["rev-parse", "--verify", commit + "^{commit}"], cwd
    ).strip()


def has_rewrite_ref(cwd: str) -> bool:
    configured = git(["config", "--get-all", "notes.rewriteRef"], cwd)
    return NOTES_REF in configured.stdout.split("\n")


def has_notes(cwd: str) -> bool:
    return git(["show-ref", "-q", "--verify", NOTES_REF], cwd).returncode == 0


def _new_stable_id() -> str:
    # Letters k to z, so that an ID never reads as a hash or a word.
    return "commit_" + os.urandom(8).hex().translate(
        str.maketrans("0123456789abcdef", "klmnopqrstuvwxyz")
    )


def on_code_branch(record: str, commit: str) -> bool:
    """Whether a branch other than meta/* contains the commit."""
    branches = output(
        [
            "for-each-ref",
            "--contains",
            commit,
            "--format=%(refname:short)",
            "refs/heads/",
        ],
        record,
    )
    return any(
        branch and not branch.startswith("meta/")
        for branch in branches.split("\n")
    )


def cite(record: str, commit: str) -> str:
    """The stable ID of a commit, given one if it has none.

    Only code commits are cited:
    inside the record, HEAD is the record's own commit,
    which no code branch has, so `check` would report its ID.
    """
    if not on_code_branch(record, commit):
        raise layout.RecordError(
            "%s is on no code branch: cite a code commit,"
            " from the code checkout or by its hash;"
            " inside the record, HEAD is the record's own commit"
            % commit[:12]
        )
    if not has_rewrite_ref(record):
        output(["config", "--add", "notes.rewriteRef", NOTES_REF], record)
    notes = git(["notes", "--ref=stable-id", "show", commit], record)
    for line in notes.stdout.split("\n") if notes.returncode == 0 else []:
        if _STABLE_ID_LINE.match(line):
            return line
    stable_id = _new_stable_id()
    output(
        ["notes", "--ref=stable-id", "append", "-m", stable_id, commit],
        record,
    )
    return stable_id


def named_by(record: str, stable_id: str) -> str:
    """The code commits whose notes hold the stable ID, one line each."""
    return output(
        [
            "log",
            "--exclude=meta/*",
            "--branches",
            "--notes=stable-id",
            "-F",
            "--grep=" + stable_id,
            "--format=%h %s",
        ],
        record,
    )


def known_ids(record: str) -> str:
    """The notes of every code commit, or nothing outside git."""
    return git(
        [
            "log",
            "--exclude=meta/*",
            "--branches",
            "--notes=stable-id",
            "--format=%N",
        ],
        record,
    ).stdout


def count(number: int) -> str:
    return "1 commit" if number == 1 else "%d commits" % number


def unrecorded(record: str) -> Tuple[str, List[str], str]:
    """Commits on the trunk newer than the newest the record cites.

    Returns the trunk, its commits newest first, and, where no cited commit
    is on the trunk, so that the list is the whole history,
    why none was found; else an empty reason.
    """
    branch = output(["symbolic-ref", "--short", "HEAD"], record).strip()
    if branch.startswith("meta/"):
        branch = branch[len("meta/") :]
    if branch.endswith("/objectives"):
        branch = branch[: -len("/objectives")]
    cited = {match for _, _, match in layout.search(record, layout.COMMIT_ID)}
    notes = "--notes=stable-id" if has_notes(record) else "--no-notes"
    log = output(["log", notes, "--format=C %h %s%n%N", branch], record)
    commits = []
    for line in log.split("\n"):
        if line.startswith("C "):
            commits.append(line[len("C ") :])
        elif line in cited:
            # Only the newest commits, above the cited one, are listed.
            return branch, commits[:-1], ""
    if not cited:
        reason = "the record cites no commits yet"
    elif not has_notes(record):
        reason = "%s is missing; the record cites %s" % (
            NOTES_REF,
            count(len(cited)),
        )
    else:
        reason = (
            "the record cites %s, and none is on it;"
            " record check lists those no code branch has"
            % count(len(cited))
        )
    return branch, commits, reason
