#!/usr/bin/env python3

# Standard libraries.
import curses
import time

from typing import Any, Iterator, List, Union

# External dependencies.
import pytest

# Internal modules.
from bonipy35.mailpeek.folders import Folder
from bonipy35.mailpeek.screen import (
    Action,
    FolderScreen,
    Line,
    ListScreen,
    Screen,
    Style,
    char_width,
    fit,
    format_date,
    marks,
    text_width,
)
from bonipy35.mailpeek.store import Summary

# 2026-12-17T10:00:00Z.
DATE = 1797501600.0

WIDE = "\N{CJK UNIFIED IDEOGRAPH-4E2D}"
COMBINING = "\N{COMBINING ACUTE ACCENT}"


def summary(
    key: str,
    *,
    date: Union[None, float] = DATE,
    flags: str = "S",
    sender: str = "Ann",
    subject: str = "Hello"
) -> Summary:
    return Summary(
        path="/maildir/cur/" + key,
        key=key,
        subdir="cur",
        flags=flags,
        date=date,
        sender=sender,
        subject=subject,
    )


def numbered(count: int) -> List[Summary]:
    """Summaries "0", "1" and so on, older as the number grows."""
    return [
        summary(str(number), date=DATE - number) for number in range(count)
    ]


@pytest.fixture(name="utc", autouse=True)
def fixture_utc(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def text(line: Line) -> str:
    return "".join(segment[0] for segment in line)


def press(screen: "ListScreen[Any]", *keys: Union[int, str]) -> List[Action]:
    return [
        screen.key(ord(key) if isinstance(key, str) else key) for key in keys
    ]


def shown(screen: Screen) -> List[str]:
    """Keys of the shown rows."""
    return [
        row.key for row in screen.rows[screen.top : screen.top + screen.page]
    ]


class TestCharWidth:
    def test_narrow(self) -> None:
        assert char_width("a") == 1

    def test_wide(self) -> None:
        assert char_width(WIDE) == 2

    def test_combining(self) -> None:
        assert char_width(COMBINING) == 0


class TestTextWidth:
    def test_mixed(self) -> None:
        assert text_width("a" + WIDE + "e" + COMBINING) == 4


class TestFit:
    def test_pads(self) -> None:
        assert fit("ab", 4) == "ab  "

    def test_exact(self) -> None:
        assert fit("abcd", 4) == "abcd"

    def test_cuts(self) -> None:
        assert fit("abcde", 4) == "abc~"

    def test_cuts_wide_without_splitting(self) -> None:
        assert fit(WIDE * 3, 4) == WIDE + "~ "

    def test_no_width(self) -> None:
        assert fit("abc", 0) == ""


class TestMarks:
    @pytest.mark.parametrize(
        "flags, expected",
        [
            ("", "N  "),
            ("S", "   "),
            ("FS", " F "),
            ("FRS", " FR"),
            ("R", "N R"),
        ],
    )
    def test_flags(self, flags: str, expected: str) -> None:
        assert marks(flags) == expected


class TestFormatDate:
    def test_local_time(self) -> None:
        assert format_date(DATE) == "2026-12-17 10:00"

    def test_without_date(self) -> None:
        assert format_date(None) == " " * 16


class TestScreenRefresh:
    def test_newest_first_without_dates_last(self) -> None:
        screen = Screen()
        screen.refresh(
            [
                summary("old", date=DATE - 1),
                summary("undated", date=None),
                summary("new", date=DATE),
            ]
        )
        assert [row.key for row in screen.rows] == ["new", "old", "undated"]

    def test_keeps_cursor_on_message(self) -> None:
        screen = Screen()
        screen.refresh(numbered(3))
        press(screen, "j")
        screen.refresh([summary("newer", date=DATE + 1)] + numbered(3))
        current = screen.current()
        assert current is not None and current.key == "1"

    def test_cursor_stays_when_message_removed(self) -> None:
        screen = Screen()
        screen.refresh(numbered(3))
        press(screen, "G")
        screen.refresh(numbered(2))
        assert screen.cursor == 1

    def test_empty(self) -> None:
        screen = Screen()
        screen.refresh(numbered(3))
        screen.refresh([])
        assert (screen.cursor, screen.current(), screen.cursor_row()) == (
            0,
            None,
            None,
        )


class TestScreenKey:
    @pytest.fixture(name="screen")
    def fixture_screen(self) -> Screen:
        # A page of three rows.
        screen = Screen(height=5)
        screen.refresh(numbered(10))
        return screen

    def test_down_and_up(self, screen: Screen) -> None:
        press(screen, "j", curses.KEY_DOWN, "k")
        assert screen.cursor == 1

    def test_scrolls(self, screen: Screen) -> None:
        press(screen, *["j"] * 4)
        assert shown(screen) == ["2", "3", "4"]
        assert screen.cursor_row() == 3
        press(screen, *["k"] * 3)
        assert shown(screen) == ["1", "2", "3"]

    def test_pages(self, screen: Screen) -> None:
        press(screen, curses.KEY_NPAGE)
        assert screen.cursor == 3
        press(screen, curses.KEY_PPAGE)
        assert screen.cursor == 0

    @pytest.mark.parametrize(
        "last, first", [("G", "g"), (curses.KEY_END, curses.KEY_HOME)]
    )
    def test_last_and_first(
        self, screen: Screen, last: Union[int, str], first: Union[int, str]
    ) -> None:
        press(screen, last)
        assert (screen.cursor, shown(screen)) == (9, ["7", "8", "9"])
        press(screen, first)
        assert screen.cursor == 0

    @pytest.mark.parametrize("key", [curses.KEY_ENTER, "\n", "\r"])
    def test_open(self, screen: Screen, key: Union[int, str]) -> None:
        assert press(screen, key) == [Action.OPEN]

    def test_open_without_messages(self) -> None:
        assert press(Screen(), "\n") == [Action.NONE]

    def test_quit(self, screen: Screen) -> None:
        assert press(screen, "q") == [Action.QUIT]

    def test_other_key_clears_message(self, screen: Screen) -> None:
        screen.message = "Hi"
        assert press(screen, "x") == [Action.NONE]
        assert screen.message == ""

    def test_moves_without_messages(self) -> None:
        screen = Screen()
        press(screen, "j")
        assert screen.cursor == 0


class TestScreenBack:
    @pytest.mark.parametrize(
        "key", [curses.KEY_LEFT, "h", curses.KEY_BACKSPACE, 127, 8]
    )
    def test_back(self, key: Union[int, str]) -> None:
        screen = Screen(back=True)
        screen.message = "Hi"
        assert press(screen, key) == [Action.BACK]
        assert screen.message == ""

    def test_not_without_folders(self) -> None:
        assert press(Screen(), "h") == [Action.NONE]

    def test_status(self) -> None:
        screen = Screen(height=3, back=True)
        assert text(screen.lines(40)[-1]) == fit(
            "No messages.  h back  q quit", 40
        )
        screen.refresh([summary("a")])
        assert text(screen.lines(40)[-1]) == fit(
            "1/1  Enter open  h back  q quit", 40
        )


class TestScreenResize:
    def test_keeps_cursor_shown(self) -> None:
        screen = Screen(height=12)
        screen.refresh(numbered(10))
        press(screen, "G")
        screen.resize(5)
        assert shown(screen) == ["7", "8", "9"]

    def test_fills_page_when_taller(self) -> None:
        screen = Screen(height=5)
        screen.refresh(numbered(10))
        press(screen, "G")
        screen.resize(8)
        assert shown(screen) == ["4", "5", "6", "7", "8", "9"]


class TestScreenLines:
    def test_layout(self) -> None:
        screen = Screen(title="~/Mail/inbox", height=5)
        screen.refresh(
            [
                summary("a", sender="Ann Example", subject="Hello"),
                summary("b", date=DATE - 60, flags="", subject="Unseen"),
            ]
        )
        lines = screen.lines(60)
        assert [text(line) for line in lines] == [
            fit("~/Mail/inbox", 60),
            fit("    2026-12-17 10:00 Ann Example   Hello", 60),
            fit("N   2026-12-17 09:59 Ann           Unseen", 60),
            " " * 60,
            fit("1/2  Enter open  q quit", 60),
        ]
        assert [line[0][1] for line in lines] == [
            Style.HEADER,
            Style.NORMAL,
            Style.UNSEEN,
            Style.NORMAL,
            Style.NORMAL,
        ]

    def test_narrow_leaves_out_dates(self) -> None:
        screen = Screen(height=3)
        screen.refresh([summary("a", sender="Ann Example", subject="Hello")])
        assert (
            text(screen.lines(30)[1])
            == "    Ann Exa~ Hello             "[:30]
        )

    def test_cuts_long_subject(self) -> None:
        screen = Screen(height=3)
        screen.refresh([summary("a", subject="x" * 80)])
        row = text(screen.lines(50)[1])
        assert len(row) == 50 and row.endswith("x~")

    def test_message_in_status(self) -> None:
        screen = Screen(height=3)
        screen.message = "Changed."
        assert text(screen.lines(20)[-1]) == fit("Changed.", 20)

    def test_status_without_messages(self) -> None:
        screen = Screen(height=3)
        assert text(screen.lines(30)[-1]) == fit("No messages.  q quit", 30)


def folder(name: str, *, unread: int = 0, total: int = 0) -> Folder:
    return Folder(
        name=name, path="/Mail/." + name, unread=unread, total=total
    )


class TestFolderScreen:
    def test_layout(self) -> None:
        screen = FolderScreen(title="~/Mail", height=5)
        screen.refresh(
            [
                folder("Inbox", unread=12, total=340),
                folder("Sent", total=5),
            ]
        )
        lines = screen.lines(40)
        assert [text(line) for line in lines] == [
            fit("~/Mail", 40),
            fit("       12/340 Inbox", 40),
            fit("          0/5 Sent", 40),
            " " * 40,
            fit("1/2  unread/total  Enter open  q quit", 40),
        ]
        assert [line[0][1] for line in lines[1:3]] == [
            Style.UNSEEN,
            Style.NORMAL,
        ]

    def test_keeps_order_and_cursor(self) -> None:
        screen = FolderScreen()
        screen.refresh([folder("b"), folder("a")])
        press(screen, "j")
        screen.refresh([folder("c"), folder("b"), folder("a")])
        assert [row.name for row in screen.rows] == ["c", "b", "a"]
        current = screen.current()
        assert current is not None and current.name == "a"

    def test_open_and_quit(self) -> None:
        screen = FolderScreen()
        screen.refresh([folder("a")])
        assert press(screen, "\n", "h", "q") == [
            Action.OPEN,
            Action.NONE,
            Action.QUIT,
        ]

    def test_status_without_folders(self) -> None:
        screen = FolderScreen(height=3)
        assert text(screen.lines(30)[-1]) == fit("No folders.  q quit", 30)
