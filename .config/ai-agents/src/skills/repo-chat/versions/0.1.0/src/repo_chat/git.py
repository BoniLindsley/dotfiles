# responsibility: Run git on the repository or file that its arguments name,
# whatever repository the environment names.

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
