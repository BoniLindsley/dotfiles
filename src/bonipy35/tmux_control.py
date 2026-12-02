#!/usr/bin/env python3
"""Talk to tmux in control mode from asyncio.

`ControlClient.start` runs a tmux client with `-C`,
`ControlClient.run` sends a line of commands and returns their output,
and iterating the client with `async for` yields the notices,
the `%` lines tmux sends outside replies.
Only the interface of tmux 2.3 is used.

tmux replies to each command line in order with blocks,
`%begin` then output lines then `%end` or `%error`,
one block per command, except that the first error ends the line:
a command that fails skips the rest of its line,
and a line that does not parse gets one error block.
Blocks with flags 0 answer the command tmux was started with
and are skipped.
The client ends on `%exit` or the end of tmux's output,
since tmux 2.3 prints no `%exit` for `-C`.
"""

# Standard libraries.
import asyncio
import collections
import logging
import typing

from typing import List, Mapping, Sequence, Union

if typing.TYPE_CHECKING:
    # Python 3.5.3 in Debian 9 lacks it.
    from typing import Deque

_logger = logging.getLogger(__name__)

Notice = typing.NamedTuple(
    "Notice",
    [
        # Without the leading `%`, such as "sessions-changed".
        ("name", str),
        # The rest of the line after a space, or empty.
        ("arguments", str),
    ],
)

# Longest line read from tmux, in bytes.
# A longer line ends the client, since its rest cannot be told apart.
LINE_LIMIT = 1024 * 1024


class ClientExited(Exception):
    """The control client ended before tmux replied."""


class CommandError(Exception):
    """tmux reported an error for a command of a line.

    `index` is the position of the failed command in its line,
    and `lines` the error output.
    A line that does not parse fails at index 0.
    """

    def __init__(self, *, index: int, lines: List[str]) -> None:
        super().__init__("\n".join(lines))
        self.index = index
        self.lines = lines


def quote_argument(argument: str) -> str:
    """Quote an argument for tmux 2.3 and later.

    Double quotes, with backslashes before the characters
    that tmux would otherwise interpret in them:
    `$` starts an environment variable, and `~` a home directory
    in tmux 3.
    Raise `ValueError` for line breaks, which end a control mode line.
    """
    if "\n" in argument or "\r" in argument:
        raise ValueError("Line break in argument: {!r}".format(argument))
    escaped = "".join(
        "\\" + character if character in '\\"$~' else character
        for character in argument
    )
    return '"' + escaped + '"'


def format_line(commands: Sequence[Sequence[str]]) -> str:
    """Join commands, each a sequence of arguments, into a command line."""
    if not commands or not all(commands):
        raise ValueError("Empty command line or command.")
    return " ; ".join(
        " ".join(quote_argument(argument) for argument in command)
        for command in commands
    )


class _PendingLine:
    """A command line sent, waiting for its reply blocks."""

    def __init__(self, count: int) -> None:
        self.count = count
        self.outputs = []  # type: List[List[str]]
        self.future = (
            asyncio.get_event_loop().create_future()
        )  # type: asyncio.Future[List[List[str]]]

    def add_block(self, lines: List[str], *, is_error: bool) -> bool:
        """Record a block and return whether the line is complete."""
        if is_error:
            self._resolve_exception(
                CommandError(index=len(self.outputs), lines=lines)
            )
            return True
        self.outputs.append(lines)
        if len(self.outputs) < self.count:
            return False
        if not self.future.done():
            self.future.set_result(self.outputs)
        return True

    def fail(self) -> None:
        self._resolve_exception(ClientExited("tmux control client ended."))

    def _resolve_exception(self, exception: Exception) -> None:
        # Cancelled by its caller: tmux's reply is read and discarded.
        if not self.future.done():
            self.future.set_exception(exception)


class ControlClient:
    """Send commands to tmux and read its notices.

    Only one task may iterate notices at a time.
    Notices queue without limit until iterated,
    so a client whose notices are not wanted should still read them.
    """

    def __init__(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        *,
        process: "Union[None, asyncio.subprocess.Process]" = None
    ) -> None:
        self._writer = writer
        self._process = process
        self._pending = collections.deque()  # type: Deque[_PendingLine]
        self._notices = collections.deque()  # type: Deque[Notice]
        self._notice_waiter = None  # type: Union[None, asyncio.Future[None]]
        self._exited = False
        # The text after `%exit`, if tmux sent it.
        self.exit_reason = None  # type: Union[None, str]
        self._reading = asyncio.ensure_future(self._read(reader))
        self._logging_errors = None  # type: Union[None, asyncio.Future[None]]
        if process is not None and process.stderr is not None:
            self._logging_errors = asyncio.ensure_future(
                _log_errors(process.stderr)
            )

    @classmethod
    async def start(
        cls,
        argv: Sequence[str],
        *,
        env: Union[None, Mapping[str, str]] = None
    ) -> "typing.Self":
        """Run tmux with `argv`, which must include `-C`.

        Its standard error is logged as warnings,
        since tmux 2.3 writes there why it exits.
        """
        process = await asyncio.create_subprocess_exec(
            *argv,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
            limit=LINE_LIMIT
        )
        assert process.stdin is not None
        assert process.stdout is not None
        return cls(process.stdout, process.stdin, process=process)

    async def __aenter__(self) -> "typing.Self":
        return self

    async def __aexit__(self, *args: typing.Any) -> None:
        await self.close()

    def __aiter__(self) -> "typing.Self":
        return self

    async def __anext__(self) -> Notice:
        while not self._notices:
            if self._exited:
                raise StopAsyncIteration
            if self._notice_waiter is not None:
                raise RuntimeError("Another task is awaiting notices.")
            waiter = asyncio.get_event_loop().create_future()
            self._notice_waiter = waiter
            try:
                await waiter
            finally:
                self._notice_waiter = None
        return self._notices.popleft()

    @property
    def exited(self) -> bool:
        return self._exited

    async def command(self, *arguments: str) -> List[str]:
        """Send one command and return its output lines."""
        return (await self.run(arguments))[0]

    async def run(self, *commands: Sequence[str]) -> List[List[str]]:
        """Send commands as one line and return the output of each.

        Raise `CommandError` for the first command that fails,
        and `ClientExited` if the client ends before tmux replies.
        Cancelling leaves the commands sent.
        """
        line = format_line(commands)
        await self._writer.drain()
        if self._exited:
            raise ClientExited("tmux control client ended.")
        pending = _PendingLine(len(commands))
        # Appended and written without awaiting in between,
        # so the order of pending lines is the order tmux reads them.
        self._pending.append(pending)
        self._writer.write(line.encode("utf-8") + b"\n")
        return await pending.future

    async def close(self) -> None:
        """Close tmux's input, which detaches it, and wait for it to end."""
        self._writer.write_eof()
        await self._reading
        self._writer.close()
        if self._logging_errors is not None:
            await self._logging_errors
        if self._process is not None:
            await self._process.wait()

    async def _read(self, reader: asyncio.StreamReader) -> None:
        try:
            await self._read_lines(reader)
        except ValueError:
            _logger.error("Line from tmux too long: client ended.")
        finally:
            self._exited = True
            while self._pending:
                self._pending.popleft().fail()
            self._wake_notice_waiter()

    async def _read_lines(self, reader: asyncio.StreamReader) -> None:
        # The `%begin` arguments of the block being read, and its lines.
        block = None  # type: Union[None, str]
        lines = []  # type: List[str]
        while True:
            data = await reader.readline()
            if not data.endswith(b"\n"):
                return
            line = data[:-1].decode("utf-8", "surrogateescape")
            if block is not None:
                name, _, arguments = line.partition(" ")
                if name in ("%end", "%error") and arguments == block:
                    self._end_block(block, lines, is_error=name == "%error")
                    block = None
                    lines = []
                else:
                    lines.append(line)
                continue
            if not line.startswith("%"):
                _logger.warning("Unexpected line from tmux: %s", line)
                continue
            name, _, arguments = line[1:].partition(" ")
            if name == "begin":
                block = arguments
            elif name == "exit":
                self.exit_reason = arguments
                return
            else:
                self._notices.append(Notice(name=name, arguments=arguments))
                self._wake_notice_waiter()

    def _end_block(
        self, block: str, lines: List[str], *, is_error: bool
    ) -> None:
        # Time, command number and flags.
        if block.split(" ")[2:] == ["0"]:
            if is_error:
                _logger.warning(
                    "Start-up command failed: %s", "\n".join(lines)
                )
            return
        if not self._pending:
            _logger.warning("Reply without a command: %s", "\n".join(lines))
            return
        if self._pending[0].add_block(lines, is_error=is_error):
            self._pending.popleft()

    def _wake_notice_waiter(self) -> None:
        waiter = self._notice_waiter
        if waiter is not None and not waiter.done():
            waiter.set_result(None)


async def _log_errors(stream: asyncio.StreamReader) -> None:
    while True:
        data = await stream.readline()
        if not data:
            return
        _logger.warning(
            "tmux: %s", data.rstrip(b"\n").decode("utf-8", "replace")
        )
