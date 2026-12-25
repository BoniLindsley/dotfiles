# responsibility: Crashing at any step of delivery or handling loses nothing.

# Need Python 3.5 support.
# pylint: disable=consider-using-f-string

# Standard libraries.
import contextlib
import os
import shutil

from typing import Any, Callable, Iterator

# Internal modules.
from . import base

CRASHED = 77


class CrashTest(base.MailroomTest):
    """Stop a process at each change it makes, as if it were killed."""

    CALLS = ("link", "rename", "unlink", "write", "fsync", "ftruncate")

    def crash(
        self, step: int, after: bool, function: Callable[[], Any]
    ) -> bool:
        """Run in a child, and return whether it reached the step."""
        child = os.fork()
        if child == 0:
            # os._exit runs no cleanup, like a kill.
            code = 99
            try:
                for name in self.CALLS:
                    self._count(name, step, after)
                function()
                code = 0
            finally:
                os._exit(code)
        status = os.waitpid(child, 0)[1]
        self.assertTrue(os.WIFEXITED(status))
        code = os.WEXITSTATUS(status)
        self.assertIn(code, (0, CRASHED))
        return code == CRASHED

    count = 0

    def _count(self, name: str, step: int, after: bool) -> None:
        real = getattr(os, name)

        def call(*arguments: Any, **options: Any) -> Any:
            self.count += 1
            mine = self.count
            if mine == step and not after:
                # A write may have been cut off.
                if name == "write":
                    real(arguments[0], arguments[1][: len(arguments[1]) // 2])
                os._exit(CRASHED)
            result = real(*arguments, **options)
            if mine == step:
                os._exit(CRASHED)
            return result

        setattr(os, name, call)

    @contextlib.contextmanager
    def fresh(self) -> Iterator[None]:
        saved = self.path("saved")
        os.mkdir(saved)
        names = ("home", "planner", "flipbot")
        for name in names:
            shutil.copytree(
                self.path(name), os.path.join(saved, name), symlinks=True
            )
        try:
            yield
        finally:
            os.chdir(self.root)
            for name in names:
                shutil.rmtree(self.path(name))
                os.rename(os.path.join(saved, name), self.path(name))
            os.rmdir(saved)

    def each_crash(
        self,
        function: Callable[[], Any],
        check: Callable[[], None],
    ) -> int:
        crashes = 0
        for after in (False, True):
            for step in range(1, 1000):
                crashed = False
                with self.subTest(step=step, after=after), self.fresh():
                    crashed = self.crash(step, after, function)
                    check()
                if not crashed:
                    break
                crashes += 1
        return crashes

    def deliver(self) -> None:
        self.ok("planner", "deliver")

    def check_delivered(self) -> None:
        self.deliver()
        (name,) = self.all_mail("flipbot")
        with open(self.box("flipbot", "new", name)) as file:
            self.assertTrue(file.read().endswith("\n\nDo it.\n"))
        self.assertEqual(self.files("planner", ".Outbox", "new"), [])
        self.assertEqual(len(self.files("planner", ".Sent", "cur")), 1)
        self.assertEqual(self.files("planner", "new"), [])
        self.deliver()
        self.assertEqual(len(self.all_mail("flipbot")), 1)

    def test_delivery(self) -> None:
        self.send()
        crashes = self.each_crash(self.deliver, self.check_delivered)
        # Otherwise nothing was tested.
        self.assertGreater(crashes, 10)

    def test_delivery_when_reader_is_quick(self) -> None:
        base = self.send()

        def check() -> None:
            if base in self.files("flipbot", "new"):
                self.ok("flipbot", "read", base)
                self.ok("flipbot", "handled", base)
            self.deliver()
            self.assertEqual(len(self.all_mail("flipbot")), 1)
            self.assertEqual(len(self.files("planner", ".Sent", "cur")), 1)

        self.assertGreater(self.each_crash(self.deliver, check), 10)

    def test_refusal(self) -> None:
        self.send("planner", "nobody")

        def check() -> None:
            self.deliver()
            self.assertEqual(len(self.files("planner", "new")), 1)
            self.assertEqual(len(self.files("planner", ".Refused", "cur")), 1)
            self.assertEqual(self.files("planner", ".Outbox", "new"), [])

        self.assertGreater(self.each_crash(self.deliver, check), 5)

    def test_sending_with_key(self) -> None:
        def send() -> None:
            self.send("planner", "flipbot", "--key", "k")

        def check() -> None:
            send()
            self.check_delivered()

        self.assertGreater(self.each_crash(send, check), 5)

    def test_handling(self) -> None:
        base = self.send()
        self.deliver()

        def handle() -> None:
            self.ok("flipbot", "list")
            self.ok("flipbot", "read", base)
            self.ok("flipbot", "handled", base)

        def check() -> None:
            handle()
            self.assertEqual(self.all_mail("flipbot"), [base + ":2,S"])

        self.assertGreater(self.each_crash(handle, check), 5)
