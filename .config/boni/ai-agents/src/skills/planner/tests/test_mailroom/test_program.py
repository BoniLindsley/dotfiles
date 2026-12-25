# responsibility: Running bin/mailroom as a program.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import subprocess
import sys

# Internal modules.
from . import base

PROGRAM = os.path.join(base.SKILL, "bin", "mailroom")


class ProgramTest(base.MailroomTest):
    def test_runs_in_an_ascii_locale(self) -> None:
        environment = dict(os.environ, LC_ALL="C", PYTHONCOERCECLOCALE="0")
        environment["PYTHONUTF8"] = "0"

        def call(project: str, *arguments: str, body: str = "") -> str:
            return subprocess.check_output(
                [sys.executable, "-B", PROGRAM] + list(arguments),
                input=body.encode("utf-8"),
                cwd=self.path(project),
                env=environment,
            ).decode("utf-8")

        text = "\u4e16\n"
        base = call("planner", "send", "x", "flipbot", body=text).strip()
        call("planner", "deliver")
        self.assertIn(text, call("flipbot", "read", base))
