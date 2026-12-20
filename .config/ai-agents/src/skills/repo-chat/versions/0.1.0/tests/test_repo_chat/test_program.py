# responsibility: Running this version's bin/repo-chat as a program.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import os
import subprocess
import sys
import unittest

VERSION_DIR = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
)
PROGRAM = os.path.join(VERSION_DIR, "bin", "repo-chat")


class ProgramTest(unittest.TestCase):
    def test_version_is_the_directory_name(self) -> None:
        output = subprocess.check_output(
            [sys.executable, "-B", PROGRAM, "--version"],
            universal_newlines=True,
        )
        self.assertEqual(
            output.split(), ["repo-chat", os.path.basename(VERSION_DIR)]
        )

    def test_runs_from_any_directory(self) -> None:
        # The working directory is a project's, which may hold anything,
        # such as a planted repo_chat package.
        planted = os.path.join(VERSION_DIR, "tests", "planted")
        output = subprocess.check_output(
            [sys.executable, "-B", PROGRAM, "--version"],
            cwd=planted,
            universal_newlines=True,
        )
        self.assertNotIn("planted", output)


if __name__ == "__main__":
    unittest.main()
