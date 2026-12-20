# responsibility: Run git on the repository or file that its arguments name,
# whatever repository the environment names.
# |- A Repository names its repository by path, never searched for;
#    a Worktree by its top, where git looks for it first.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import shlex
import subprocess

from typing import Any, Dict, List, Union

# Internal modules.
from . import common

# What `git rev-parse --local-env-vars` lists, as of git 2.47.
# Set by a hook or another git, these would point git at another repository.
REPOSITORY_VARIABLES = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_PARAMETERS",
    "GIT_DIR",
    "GIT_GRAFT_FILE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_OBJECT_DIRECTORY",
    "GIT_PREFIX",
    "GIT_REPLACE_REF_BASE",
    "GIT_SHALLOW_FILE",
    "GIT_WORK_TREE",
)


def _environment() -> Dict[str, str]:
    return {
        name: value
        for name, value in os.environ.items()
        if name not in REPOSITORY_VARIABLES
    }


def attempt(
    arguments: List[str],
    data: Union[None, bytes] = None,
    environment: Union[None, Dict[str, str]] = None,
) -> "subprocess.CompletedProcess[bytes]":
    """Run git with data as its input, if given,
    and with variables added to its environment,
    returning its result, whatever its status."""
    variables = _environment()
    variables.update(environment or {})
    # subprocess.run refuses stdin beside input, even as None.
    streams = (
        {"stdin": subprocess.DEVNULL} if data is None else {"input": data}
    )  # type: Dict[str, Any]
    return subprocess.run(
        ["git"] + arguments,
        env=variables,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        **streams
    )


def _failure(
    arguments: List[str], result: "subprocess.CompletedProcess[bytes]"
) -> common.ChatError:
    return common.ChatError(
        "git {} failed: {}".format(
            " ".join(shlex.quote(argument) for argument in arguments),
            result.stderr.decode("utf-8", "replace").strip(),
        )
    )


def output(
    arguments: List[str],
    data: Union[None, bytes] = None,
    environment: Union[None, Dict[str, str]] = None,
) -> bytes:
    """Run git as attempt does, returning its output;
    raising ChatError if it fails."""
    result = attempt(arguments, data, environment)
    if result.returncode != 0:
        raise _failure(arguments, result)
    return result.stdout


def run(
    arguments: List[str],
    data: Union[None, bytes] = None,
    environment: Union[None, Dict[str, str]] = None,
) -> str:
    """Run git as output does, returning its output as text."""
    # As paths are decoded, so that values that are paths compare equal.
    return os.fsdecode(output(arguments, data, environment))


def run_or_none(arguments: List[str]) -> Union[None, str]:
    """Run git and return its output, or None if it exits with status 1,
    as for something it does not find; raising ChatError if it fails."""
    result = attempt(arguments)
    if result.returncode == 1:
        return None
    if result.returncode != 0:
        raise _failure(arguments, result)
    return os.fsdecode(result.stdout)


def config_value(path: str, key: str) -> Union[None, str]:
    """Return the value of a key in a config file, or None if it has none.
    The file is read alone, without the files it includes."""
    # Also None for a file that is missing.
    value = run_or_none(["config", "--file", path, "--get", key])
    if value is None:
        return None
    return value[:-1] if value.endswith("\n") else value


class Repository:
    """A repository that git runs on, named by its path."""

    def __init__(self, path: str) -> None:
        self.path = path

    def _arguments(self, arguments: List[str]) -> List[str]:
        # Named, never searched for: a search can find another repository,
        # such as the project's from .meta/repo-chat/agent,
        # and safe.bareRepository=explicit, which some users set,
        # refuses a bare repository found so.
        return ["--git-dir=" + self.path] + arguments

    def attempt(
        self,
        arguments: List[str],
        data: Union[None, bytes] = None,
        environment: Union[None, Dict[str, str]] = None,
    ) -> "subprocess.CompletedProcess[bytes]":
        """Run git on the repository as the function attempt does."""
        return attempt(self._arguments(arguments), data, environment)

    def output(
        self,
        arguments: List[str],
        data: Union[None, bytes] = None,
        environment: Union[None, Dict[str, str]] = None,
    ) -> bytes:
        """Run git on the repository as the function output does."""
        return output(self._arguments(arguments), data, environment)

    def run(
        self,
        arguments: List[str],
        data: Union[None, bytes] = None,
        environment: Union[None, Dict[str, str]] = None,
    ) -> str:
        """Run git on the repository as the function run does."""
        return run(self._arguments(arguments), data, environment)

    def commit(self, ref: str) -> Union[None, str]:
        """Return the commit that ref names, or None if there is none."""
        found = run_or_none(
            self._arguments(["rev-parse", "--verify", "-q", ref + "^{commit}"])
        )
        return None if found is None else found.strip()

    def contains(self, commit: str, other: str) -> bool:
        """Return whether commit is other or builds on it."""
        found = run_or_none(
            self._arguments(["merge-base", "--is-ancestor", other, commit])
        )
        return found is not None

    def merge_base(self, commit: str, other: str) -> Union[None, str]:
        """Return the newest commit that both commit and other hold,
        or None if they hold none in common."""
        found = run_or_none(self._arguments(["merge-base", commit, other]))
        return None if found is None else found.strip()


class Worktree(Repository):
    """A repository that git runs on with its working tree,
    named by the path of the tree's top, which holds its .git."""

    def _arguments(self, arguments: List[str]) -> List[str]:
        # Run from the top, where git finds the .git there before any other.
        return ["-C", self.path] + arguments

    def branch(self) -> Union[None, str]:
        """Return the ref of the branch checked out,
        or None where HEAD is detached."""
        found = run_or_none(self._arguments(["symbolic-ref", "-q", "HEAD"]))
        return None if found is None else found.strip()

    def paths(self, arguments: List[str]) -> List[str]:
        """Return the paths that git lists, run with arguments
        that make it end each with a null character."""
        return self.run(arguments).split("\0")[:-1]

    def staged(self) -> bool:
        """Return whether anything is staged to commit."""
        # --quiet makes it exit with status 1 where anything is.
        found = run_or_none(self._arguments(["diff", "--cached", "--quiet"]))
        return found is None
