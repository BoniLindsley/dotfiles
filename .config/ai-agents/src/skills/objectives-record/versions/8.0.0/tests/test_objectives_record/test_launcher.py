# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import subprocess
import sys

# Internal modules.
from . import base

RECORD = os.path.join(
    os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ),
    "bin",
    "record",
)


class TestLauncher(base.RecordTest):
    def test_ignores_a_module_planted_in_the_project(self) -> None:
        os.makedirs(os.path.join(self.code, "objectives_record"))
        with open(
            os.path.join(self.code, "objectives_record", "__main__.py"), "w"
        ) as file:
            file.write("raise SystemExit('planted')\n")
        completed = subprocess.run(
            [sys.executable, RECORD, "check"],
            cwd=self.code,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            check=False,
        )
        self.assertEqual(
            (completed.returncode, completed.stdout, completed.stderr),
            (0, "No problems found.\n", ""),
        )
