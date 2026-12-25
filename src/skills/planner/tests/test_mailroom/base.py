# responsibility: Two projects with mailboxes, and mailroom run in-process.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import contextlib
import io
import os
import shutil
import tempfile
import unittest
import unittest.mock

from typing import List, Tuple

# Internal modules.
import mailroom.__main__

SKILL = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
MAILDIR = (".boni", "mailroom", "maildir")


class Stdin:
    def __init__(self, data: bytes) -> None:
        self.buffer = io.BytesIO(data)


class MailroomTest(unittest.TestCase):
    program = "mailroom"

    def main(self, argv: List[str]) -> int:
        return mailroom.__main__.main(argv)

    def setUp(self) -> None:
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        environment = {"MAILROOM_HOME": self.path("home")}
        patch = unittest.mock.patch.dict(os.environ, environment)
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("MAILROOM_ARCHIVE", None)
        # Commits in tests must not depend on the user's configuration.
        os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
        os.environ["HOME"] = self.root
        for name in ("planner", "flipbot"):
            os.mkdir(self.path(name))
            self.ok(name, "init")

    def path(self, *parts: str) -> str:
        return os.path.join(self.root, *parts)

    def box(self, project: str, *parts: str) -> str:
        return self.path(project, *MAILDIR, *parts)

    def command(
        self, project: str, *arguments: str, body: str = ""
    ) -> Tuple[int, str, str]:
        os.chdir(self.path(project))
        out, err = io.StringIO(), io.StringIO()
        stdin = Stdin(body.encode("utf-8"))
        with unittest.mock.patch("sys.stdin", stdin):
            with contextlib.redirect_stdout(out):
                with contextlib.redirect_stderr(err):
                    try:
                        code = self.main([self.program] + list(arguments))
                    except SystemExit as error:
                        code = int(error.code or 0)
        return code, out.getvalue(), err.getvalue()

    def ok(self, project: str, *arguments: str, body: str = "") -> str:
        code, out, err = self.command(project, *arguments, body=body)
        self.assertEqual((code, err), (0, ""))
        return out

    def bad(self, project: str, *arguments: str, body: str = "") -> str:
        code, _, err = self.command(project, *arguments, body=body)
        self.assertEqual(code, 2, err)
        return err

    def send(
        self, project: str = "planner", to: str = "flipbot", *more: str
    ) -> str:
        arguments = ("send", "Task", to) + more
        return self.ok(project, *arguments, body="Do it.\n").strip()

    def files(self, project: str, *parts: str) -> List[str]:
        return sorted(os.listdir(self.box(project, *parts)))

    def all_mail(self, project: str) -> List[str]:
        names = []
        for folder in ("", ".Archive"):
            for part in ("new", "cur"):
                names += self.files(project, folder, part)
        return names

    def plant(
        self, data: bytes, name: str = "planted", project: str = "flipbot"
    ) -> None:
        path = self.box(project, ".Outbox", "new", name)
        with open(path, "wb") as file:
            file.write(data)

    def message(
        self, headers: str = "", body: str = "Text.\n", to: str = "planner"
    ) -> bytes:
        text = "To: {}@agents.invalid\nMessage-ID: <x@y>\n{}\n{}"
        return text.format(to, headers, body).encode("utf-8")
