# responsibility: Move an 8.x record on first use, keeping Git registration.
# |- The old pin stays readable after a move until the final atomic write.

# Standard libraries.
import os
import re
import stat
import subprocess
import tempfile

# Internal modules.
from . import checks, commits, layout

OLD = ".meta/objectives"
NEW = ".boni/objectives"
INDEX = "OBJECTIVES.md"


def _exclude(project: str) -> None:
    if commits.output(["ls-files", "--", OLD, NEW], project):
        raise layout.RecordError("tracked objectives state in code checkout")
    common = commits.output(["rev-parse", "--git-common-dir"], project)
    path = os.path.join(project, common.rstrip("\n"), "info", "exclude")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.islink(path):
        raise layout.RecordError("refusing linked " + path)
    with open(path, "a+b") as file:
        file.seek(0)
        rules = file.read()
        if b"/.boni/objectives/" not in rules.splitlines():
            if rules and not rules.endswith(b"\n"):
                file.write(b"\n")
            file.write(b"/.boni/objectives/\n")
    commits.output(["check-ignore", "-v", "--", NEW + "/probe"], project)
    commits.output(["check-ignore", "-q", "--", NEW + "/probe"], project)


def _check(record: str, version: str) -> None:
    entries = os.path.join(record, "entries")
    if not os.path.isdir(entries) or os.path.islink(entries):
        raise layout.RecordError("missing or linked entries in " + record)
    problems = checks.problems(record, version)
    if problems:
        raise layout.RecordError("\n".join(problems))


def _pin(index: str, version: str) -> None:
    with open(index, "rb") as file:
        data = file.read()
        mode = stat.S_IMODE(os.fstat(file.fileno()).st_mode)
    prefix = b"Follows the objectives-record skill, version "
    old = prefix + version.encode() + b"."
    new = prefix + layout.VERSION.encode() + b"."
    updated, count = re.subn(
        b"^" + re.escape(old) + b"$", new, data, flags=re.MULTILINE
    )
    if count != 1:
        raise layout.RecordError("ambiguous version in " + index)
    with tempfile.NamedTemporaryFile(
        dir=os.path.dirname(index), delete=False
    ) as file:
        try:
            file.write(updated)
            os.fchmod(file.fileno(), mode)
            file.flush()
            os.replace(file.name, index)
        except OSError:
            os.unlink(file.name)
            raise


def _migrate(project: str) -> None:
    # Use the same root guard and branch inventory as read-only discovery.
    skill = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "../../../..")
    )
    query = os.path.join(skill, "version.sh")
    rows = subprocess.check_output(
        ["bash", query, project], universal_newlines=True
    ).splitlines()
    project = os.path.realpath(project)
    old = os.path.join(project, OLD)
    new = os.path.join(project, NEW)
    for path in (old, new):
        if os.path.realpath(path) != path:
            raise layout.RecordError("linked objectives path: " + path)
    present = [
        path
        for path in (old, new)
        if os.path.lexists(path) and os.listdir(path)
    ]
    if len(rows) > 1 or len(present) > 1:
        raise layout.RecordError("multiple records or competing locations")
    if not rows:
        if present:
            raise layout.RecordError("no readable index in " + present[0])
        return
    version, index = rows[0].split("\t", 1)
    if not os.path.isabs(index):
        raise layout.RecordError("check out the record first: " + index)
    if version not in ("8.0.0", "8.1.0", layout.VERSION):
        raise layout.RecordError("explicit conversion required: " + version)
    if os.path.realpath(index) != index or not present:
        raise layout.RecordError("unexpected record location: " + index)
    source = present[0]
    record = os.path.dirname(index)
    if os.path.commonpath([source, record]) != source:
        raise layout.RecordError("record outside this checkout: " + index)
    if version == layout.VERSION:
        if source != new:
            raise layout.RecordError("current version in old location")
        return

    _check(record, version)
    if record == source:
        # A standalone rename must never carry a worktree behind Git's back.
        if os.path.lexists(os.path.join(source, ".git")):
            raise layout.RecordError("unexpected Git checkout: " + source)
        if os.path.lexists(new) and source == old:
            raise layout.RecordError("destination exists: " + new)
        if os.path.lexists(os.path.join(project, ".git")):
            listing = commits.output(
                ["worktree", "list", "--porcelain"], project
            )
            if any(
                line.startswith("worktree " + source + os.sep)
                for line in listing.splitlines()
            ):
                raise layout.RecordError("nested worktree in " + source)
            _exclude(project)
        if source == old:
            os.makedirs(os.path.dirname(new), exist_ok=True)
            os.rename(old, new)
        record = new
    else:
        worktree = os.path.dirname(record)
        trunk = os.path.relpath(worktree, source)
        branch = "meta/" + trunk + "/objectives"
        head = commits.output(["symbolic-ref", "--short", "HEAD"], worktree)
        if os.path.basename(record) != "objectives" or head.strip() != branch:
            raise layout.RecordError("unexpected worktree: " + worktree)
        if commits.output(["status", "--porcelain"], worktree):
            raise layout.RecordError("save outstanding edits in " + worktree)
        destination = os.path.join(new, trunk)
        if os.path.realpath(destination) != destination:
            raise layout.RecordError("linked destination: " + destination)
        if source == old and os.path.lexists(destination):
            raise layout.RecordError("destination exists: " + destination)
        _exclude(project)
        if source == old:
            os.makedirs(os.path.dirname(destination), exist_ok=True)
            commits.output(
                ["worktree", "move", worktree, destination], project
            )
        record = os.path.join(destination, "objectives")
    if layout.find(project) != record:
        raise layout.RecordError("cannot rediscover moved record: " + record)
    _check(record, version)
    _pin(os.path.join(record, INDEX), version)
    print("Migrated {} to {} in {}".format(version, layout.VERSION, record))


def run(root: str) -> int:
    try:
        _migrate(root)
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        raise layout.RecordError(str(error))
    return 0
