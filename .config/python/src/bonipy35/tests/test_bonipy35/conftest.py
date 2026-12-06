#!/usr/bin/env python3

# Standard libraries.
import asyncio
import logging
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile

from typing import Dict, Iterator, List

# External dependencies.
import pytest

_logger = logging.getLogger(__name__)

TMUX = shutil.which("tmux")


@pytest.fixture(name="event_loop")
def fixture_event_loop() -> Iterator[asyncio.AbstractEventLoop]:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        yield loop
    finally:
        loop.close()
        asyncio.set_event_loop(None)


@pytest.fixture(name="selectable_stdin")
def fixture_selectable_stdin() -> Iterator[None]:
    """Put a socket on descriptor 0 for loops waiting on standard input.

    Under pytest it may be /dev/null, which epoll rejects.
    Windows loops wait on the console instead.
    """
    if sys.platform == "win32":
        yield
        return
    reader, writer = socket.socketpair()
    saved = os.dup(0)
    os.dup2(reader.fileno(), 0)
    try:
        yield
    finally:
        os.dup2(saved, 0)
        os.close(saved)
        reader.close()
        writer.close()


class TmuxServer:
    """A tmux server on its own socket, for tests marked integration.

    The server starts with the first command that creates a session.
    It reads no configuration file,
    and its commands run without `TMUX` and `TMUX_PANE`
    so that they never reach the server of a tmux running the tests.
    """

    def __init__(
        self, *, executable: pathlib.Path, socket_path: pathlib.Path
    ) -> None:
        self.executable = executable
        self.socket_path = socket_path
        self.environ: Dict[str, str] = {
            key: value
            for key, value in os.environ.items()
            if key not in ("TMUX", "TMUX_PANE")
        }

    def argv(self, *arguments: str) -> List[str]:
        return [
            str(self.executable),
            "-f",
            "/dev/null",
            "-S",
            str(self.socket_path),
            *arguments,
        ]

    def run(self, *arguments: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run(
            self.argv(*arguments),
            capture_output=True,
            check=True,
            env=self.environ,
            text=True,
            timeout=10,
        )


@pytest.fixture(name="tmux_server")
def fixture_tmux_server() -> Iterator[TmuxServer]:
    """Give a tmux server on its own socket, skipping without tmux.

    The socket is in a new directory under the system's temporary one,
    not in `tmp_path`, whose long names can exceed
    the 108 bytes of a Unix socket path.
    The server is killed afterwards, if it was started.
    """
    if TMUX is None:
        pytest.skip("Executable not found: tmux")
    with tempfile.TemporaryDirectory(prefix="tmux-") as directory:
        server = TmuxServer(
            executable=pathlib.Path(TMUX),
            socket_path=pathlib.Path(directory) / "socket",
        )
        try:
            yield server
        finally:
            subprocess.run(
                server.argv("kill-server"),
                check=False,
                env=server.environ,
                stderr=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                timeout=10,
            )


@pytest.fixture(name="is_generating_reference")
def fixture_is_generating_reference(reference_path: pathlib.Path) -> bool:
    exists = reference_path.exists()
    if not exists:
        _logger.warning(
            "Missing reference will be generated: %s", reference_path
        )
    return not exists


@pytest.fixture(name="reference_path")
def fixture_reference_path(request: pytest.FixtureRequest) -> pathlib.Path:
    node = request.node
    module_directory = node.path or pathlib.Path()

    module_name = module_directory.stem
    prefix = "test_"
    if module_name.startswith(prefix):
        module_name = module_name[len(prefix) :]
    module_name = "reference_" + module_name

    subdirectory_name = ".".join(node.nodeid.split("::")[1:])
    reference_path = module_directory.parent / module_name / subdirectory_name
    return reference_path


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    param_name = "input_path"
    if param_name in metafunc.fixturenames:
        node = metafunc.definition
        module_directory = node.path or pathlib.Path()

        module_name = module_directory.stem
        prefix = "test_"
        if module_name.startswith(prefix):
            module_name = module_name[len(prefix) :]
        module_name = "input_" + module_name

        subdirectory_name = ".".join(node.nodeid.split("::")[1:])
        input_directory = (
            module_directory.parent / module_name / subdirectory_name
        )
        assert input_directory.is_dir()

        def ids(path: pathlib.Path) -> str:
            return path.name

        metafunc.parametrize(
            param_name, sorted(input_directory.iterdir()), ids=ids
        )
