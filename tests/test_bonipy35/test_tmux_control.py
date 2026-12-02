#!/usr/bin/env python3

# Standard libraries.
import asyncio
import socket

from typing import Any, Awaitable, Iterator, List, Tuple, TypeVar

# External dependencies.
import pytest

# Internal modules.
from bonipy35.tmux_control import (
    ClientExited,
    CommandError,
    ControlClient,
    Notice,
    format_line,
    quote_argument,
)

from .conftest import TmuxServer

_T = TypeVar("_T")


class FakeTmux:
    """The tmux end of a socket pair connected to a `ControlClient`."""

    def __init__(
        self,
        *,
        loop: asyncio.AbstractEventLoop,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter
    ) -> None:
        self.loop = loop
        self.reader = reader
        self.writer = writer

    def send(self, *lines: str) -> None:
        self.writer.write("".join(line + "\n" for line in lines).encode())

    def reply(self, *lines: str, number: int = 1, flags: int = 1) -> None:
        self.send(
            "%begin 100 {} {}".format(number, flags),
            *lines,
            "%end 100 {} {}".format(number, flags)
        )

    def fail(self, *lines: str, number: int = 1) -> None:
        self.send(
            "%begin 100 {} 1".format(number),
            *lines,
            "%error 100 {} 1".format(number)
        )

    async def received(self) -> str:
        return (await self.reader.readline()).decode()

    def run(self, awaitable: Awaitable[_T]) -> _T:
        return self.loop.run_until_complete(
            asyncio.wait_for(awaitable, timeout=5)
        )

    def start(self, awaitable: Awaitable[_T]) -> "asyncio.Future[_T]":
        future = asyncio.ensure_future(awaitable)
        # Let it write its command.
        self.run(asyncio.sleep(0.01))
        return future


def _connect(
    loop: asyncio.AbstractEventLoop, *, limit: int = 2**16
) -> Iterator[Tuple[ControlClient, FakeTmux]]:
    ours, theirs = socket.socketpair()
    reader, writer = loop.run_until_complete(
        asyncio.open_connection(sock=ours, limit=limit)
    )
    tmux_reader, tmux_writer = loop.run_until_complete(
        asyncio.open_connection(sock=theirs)
    )
    client = ControlClient(reader, writer)
    fake = FakeTmux(loop=loop, reader=tmux_reader, writer=tmux_writer)
    try:
        yield client, fake
    finally:
        writer.close()
        tmux_writer.close()
        fake.run(asyncio.sleep(0))


@pytest.fixture(name="connection")
def fixture_connection(
    event_loop: asyncio.AbstractEventLoop,
) -> Iterator[Tuple[ControlClient, FakeTmux]]:
    yield from _connect(event_loop)


@pytest.fixture(name="client")
def fixture_client(
    connection: Tuple[ControlClient, FakeTmux],
) -> ControlClient:
    return connection[0]


@pytest.fixture(name="fake")
def fixture_fake(connection: Tuple[ControlClient, FakeTmux]) -> FakeTmux:
    return connection[1]


def _notices(fake: FakeTmux, client: ControlClient) -> List[Notice]:
    async def collect() -> List[Notice]:
        return [notice async for notice in client]

    return fake.run(collect())


class TestQuoteArgument:
    def test_wraps_in_double_quotes(self) -> None:
        assert quote_argument("a b;c#{d}'") == '"a b;c#{d}\'"'

    def test_escapes_interpreted_characters(self) -> None:
        assert quote_argument('\\"$~') == '"\\\\\\"\\$\\~"'

    def test_empty_argument_is_kept(self) -> None:
        assert quote_argument("") == '""'

    @pytest.mark.parametrize("argument", ["a\nb", "a\rb"])
    def test_rejects_line_breaks(self, argument: str) -> None:
        with pytest.raises(ValueError):
            quote_argument(argument)


class TestFormatLine:
    def test_joins_commands_with_semicolons(self) -> None:
        assert format_line([["a", "b"], ["c"]]) == '"a" "b" ; "c"'

    @pytest.mark.parametrize("commands", [[], [["a"], []]])
    def test_rejects_empty_commands(self, commands: List[List[str]]) -> None:
        with pytest.raises(ValueError):
            format_line(commands)


class TestControlClientCommand:
    def test_returns_output_skipping_start_up_block(
        self, client: ControlClient, fake: FakeTmux
    ) -> None:
        fake.reply("ignored", number=0, flags=0)
        future = fake.start(client.command("display-message", "-p", "x"))
        assert fake.run(fake.received()) == '"display-message" "-p" "x"\n'
        fake.reply("x", "%not-a-notice", "%end 1 2 3")
        assert fake.run(future) == ["x", "%not-a-notice", "%end 1 2 3"]

    def test_raises_command_error(
        self, client: ControlClient, fake: FakeTmux
    ) -> None:
        future = fake.start(client.command("nosuch"))
        fake.fail("unknown command: nosuch")
        with pytest.raises(CommandError) as raised:
            fake.run(future)
        assert raised.value.index == 0
        assert raised.value.lines == ["unknown command: nosuch"]
        assert str(raised.value) == "unknown command: nosuch"

    def test_cancelled_reply_is_discarded(
        self, client: ControlClient, fake: FakeTmux
    ) -> None:
        cancelled = fake.start(client.command("a"))
        cancelled.cancel()
        second = fake.start(client.command("b"))
        fake.reply("a", number=1)
        fake.reply("b", number=2)
        assert fake.run(second) == ["b"]
        assert cancelled.cancelled()

    def test_cancelled_failure_is_discarded(
        self, client: ControlClient, fake: FakeTmux
    ) -> None:
        cancelled = fake.start(client.command("a"))
        cancelled.cancel()
        second = fake.start(client.command("b"))
        fake.fail("a", number=1)
        fake.reply("b", number=2)
        assert fake.run(second) == ["b"]


class TestControlClientRun:
    def test_returns_output_of_each_command(
        self, client: ControlClient, fake: FakeTmux
    ) -> None:
        future = fake.start(client.run(["a"], ["b"]))
        assert fake.run(fake.received()) == '"a" ; "b"\n'
        fake.reply("1", number=1)
        fake.send("%sessions-changed")
        fake.reply(number=2)
        assert fake.run(future) == [["1"], []]

    def test_error_ends_the_line(
        self, client: ControlClient, fake: FakeTmux
    ) -> None:
        failed = fake.start(client.run(["a"], ["b"], ["c"]))
        later = fake.start(client.command("d"))
        fake.reply("1", number=1)
        fake.fail("bad b", number=2)
        fake.reply("4", number=3)
        with pytest.raises(CommandError) as raised:
            fake.run(failed)
        assert raised.value.index == 1
        assert raised.value.lines == ["bad b"]
        assert fake.run(later) == ["4"]

    def test_raises_after_exit(
        self, client: ControlClient, fake: FakeTmux
    ) -> None:
        fake.send("%exit")
        fake.run(asyncio.sleep(0.01))
        assert client.exited
        with pytest.raises(ClientExited):
            fake.run(client.command("a"))


class TestControlClientExit:
    def test_end_of_output_fails_pending_commands(
        self, client: ControlClient, fake: FakeTmux
    ) -> None:
        # tmux 2.3 prints no `%exit` for `-C`.
        future = fake.start(client.command("a"))
        fake.send("%begin 100 1 1", "partial")
        fake.writer.write(b"no line feed")
        fake.writer.write_eof()
        with pytest.raises(ClientExited):
            fake.run(future)
        assert client.exited
        assert client.exit_reason is None

    def test_exit_records_reason_and_ends_notices(
        self, client: ControlClient, fake: FakeTmux
    ) -> None:
        fake.send("%sessions-changed", "%exit server exited")
        assert _notices(fake, client) == [
            Notice(name="sessions-changed", arguments="")
        ]
        assert client.exit_reason == "server exited"

    def test_too_long_line_ends_client(
        self,
        event_loop: asyncio.AbstractEventLoop,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        for client, fake in _connect(event_loop, limit=16):
            fake.send("%output %1 " + "x" * 32)
            assert _notices(fake, client) == []
        assert "too long" in caplog.text


class TestControlClientAnext:
    def test_yields_notices_as_they_arrive(
        self, client: ControlClient, fake: FakeTmux
    ) -> None:
        notice = fake.start(anext(client))
        fake.send("%output %1 hello world")
        assert fake.run(notice) == Notice(
            name="output", arguments="%1 hello world"
        )

    def test_one_task_at_a_time(
        self, client: ControlClient, fake: FakeTmux
    ) -> None:
        first = fake.start(anext(client))
        with pytest.raises(RuntimeError):
            fake.run(anext(client))
        first.cancel()
        fake.run(asyncio.sleep(0))
        assert first.cancelled()


class TestControlClientWarnings:
    def run_lines(
        self, fake: FakeTmux, client: ControlClient, *lines: str
    ) -> None:
        fake.send(*lines, "%exit")
        assert _notices(fake, client) == []

    def test_unexpected_line(
        self,
        client: ControlClient,
        fake: FakeTmux,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        self.run_lines(fake, client, "stray")
        assert "Unexpected line from tmux: stray" in caplog.text

    def test_reply_without_command(
        self,
        client: ControlClient,
        fake: FakeTmux,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        self.run_lines(fake, client, "%begin 1 2 1", "x", "%end 1 2 1")
        assert "Reply without a command: x" in caplog.text

    def test_start_up_failure(
        self,
        client: ControlClient,
        fake: FakeTmux,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        self.run_lines(fake, client, "%begin 1 2 0", "bad", "%error 1 2 0")
        assert "Start-up command failed: bad" in caplog.text


class TestControlClientClose:
    def test_closes_input_and_waits_for_end(
        self, client: ControlClient, fake: FakeTmux
    ) -> None:
        async def close() -> None:
            async with client:
                pass

        closing = fake.start(close())
        assert fake.run(fake.received()) == ""
        assert not closing.done()
        fake.send("%exit")
        fake.run(closing)
        assert client.exited


def _start(server: TmuxServer, *arguments: str) -> Any:
    return ControlClient.start(
        server.argv("-C", *arguments), env=server.environ
    )


def _start_tray(server: TmuxServer) -> Any:
    return _start(server, "new-session", "-A", "-s", "_tray", "exec cat")


@pytest.mark.integration
class TestControlClientWithTmux:
    def test_sends_commands_and_pairs_replies(
        self, event_loop: asyncio.AbstractEventLoop, tmux_server: TmuxServer
    ) -> None:
        value = "a\"b $HOME \\c ~ ; #{x} 'd'"

        async def check() -> None:
            async with await _start_tray(tmux_server) as client:
                outputs = await client.run(
                    ["set-option", "-g", "@value", value],
                    ["show-option", "-gv", "@value"],
                )
                assert outputs == [[], [value]]
                with pytest.raises(CommandError) as raised:
                    await client.run(
                        ["display-message", "-p", "a"],
                        ["kill-session", "-t", "nosuch"],
                        ["display-message", "-p", "c"],
                    )
                assert raised.value.index == 1
                assert await client.command(
                    "display-message", "-p", "#{session_name}"
                ) == ["_tray"]
            assert client.exited

        event_loop.run_until_complete(asyncio.wait_for(check(), timeout=10))

    def test_reads_notices(
        self, event_loop: asyncio.AbstractEventLoop, tmux_server: TmuxServer
    ) -> None:
        async def check() -> List[Notice]:
            async with await _start_tray(tmux_server) as client:
                await client.command("new-session", "-d", "-s", "other")
                notices = []
                async for notice in client:
                    notices.append(notice)
                    if notice.name == "sessions-changed":
                        return notices
            raise AssertionError("No sessions-changed notice.")

        notices = event_loop.run_until_complete(
            asyncio.wait_for(check(), timeout=10)
        )
        assert Notice(name="sessions-changed", arguments="") in notices

    def test_logs_why_tmux_exits(
        self,
        event_loop: asyncio.AbstractEventLoop,
        tmux_server: TmuxServer,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        async def check() -> None:
            async with await _start(tmux_server, "nosuchcommand") as client:
                with pytest.raises(ClientExited):
                    await client.command("display-message", "-p", "x")

        event_loop.run_until_complete(asyncio.wait_for(check(), timeout=10))
        # Without a server, tmux exits before parsing the command.
        assert (
            "tmux: error connecting to {}".format(tmux_server.socket_path)
            in caplog.text
        )
