#!/usr/bin/env python3
"""Screen state of the message list, driven by key codes.

Drawing and opening messages are left to the caller,
so that this can be tested without a terminal.
"""

# Standard libraries.
import curses
import enum
import time
import typing
import unicodedata

from typing import Dict, List, Tuple, Union

# Internal modules.
from .store import Summary


class Action(enum.Enum):
    """What the caller should do after a key."""

    NONE = "none"
    QUIT = "quit"
    OPEN = "open"


class Style(enum.Enum):
    """How to draw a segment; the caller maps these to attributes."""

    NORMAL = "normal"
    HEADER = "header"
    UNSEEN = "unseen"


Segment = Tuple[str, Style]
Line = List[Segment]

# Rows above the page: the maildir path.
HEADER_ROWS = 1

KEYS = "Enter open  q quit"

_DATE_FORMAT = "%Y-%m-%d %H:%M"
_DATE_WIDTH = len("2026-12-31 23:59")
# Width of the flag marks, such as "NF ", and a space after them.
_MARKS_WIDTH = 4
_SENDER_WIDTH = 20
# Narrower senders and subjects than this leave out the dates.
_MIN_TEXT_WIDTH = 20

_DOWN = (curses.KEY_DOWN, ord("j"))
_UP = (curses.KEY_UP, ord("k"))
_FIRST = (curses.KEY_HOME, ord("g"))
_LAST = (curses.KEY_END, ord("G"))
_OPEN = (curses.KEY_ENTER, ord("\n"), ord("\r"))


def char_width(char: str) -> int:
    """Terminal columns taken by a character."""
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("F", "W") else 1


def text_width(text: str) -> int:
    return sum(char_width(char) for char in text)


def fit(text: str, width: int) -> str:
    """``text`` cut and padded to ``width`` columns, marking a cut with ~."""
    if width <= 0:
        return ""
    used = text_width(text)
    if used <= width:
        return text + " " * (width - used)
    # The text is wider than ``width``, so it ends before the loop does.
    # Leave a column for the cut mark.
    kept = used = 0
    while used + char_width(text[kept]) <= width - 1:
        used += char_width(text[kept])
        kept += 1
    return text[:kept] + "~" + " " * (width - 1 - used)


def marks(flags: str) -> str:
    """Flag marks: N for unseen, F for flagged and R for replied."""
    return (
        (" " if "S" in flags else "N")
        + ("F" if "F" in flags else " ")
        + ("R" if "R" in flags else " ")
    )


def format_date(date: Union[None, float]) -> str:
    """A message date in local time, blank without one."""
    if date is None:
        return " " * _DATE_WIDTH
    return time.strftime(_DATE_FORMAT, time.localtime(date))


def _newest_first(summary: Summary) -> Tuple[bool, float, str]:
    # Messages without dates sort last.
    return summary.date is not None, summary.date or 0.0, summary.key


class Screen:
    """Message summaries as a scrollable list, newest first.

    ``height`` is the number of terminal rows;
    one names the maildir and one is the status line.
    """

    def __init__(self, *, title: str = "", height: int = 24) -> None:
        self.title = title
        self.height = height
        self.message = ""
        self.rows = []  # type: List[Summary]
        self.cursor = 0
        self.top = 0

    @property
    def page(self) -> int:
        """Number of rows shown at once."""
        return max(1, self.height - HEADER_ROWS - 1)

    def current(self) -> Union[None, Summary]:
        return self.rows[self.cursor] if self.rows else None

    def cursor_row(self) -> Union[None, int]:
        """Screen row of the cursor, or None without messages."""
        if not self.rows:
            return None
        return self.cursor - self.top + HEADER_ROWS

    def refresh(self, summaries: typing.Iterable[Summary]) -> None:
        """Show new summaries, keeping the cursor on its message."""
        current = self.current()
        self.rows = sorted(summaries, key=_newest_first, reverse=True)
        if current is not None:
            keys = [summary.key for summary in self.rows]
            if current.key in keys:
                self.cursor = keys.index(current.key)
        self._move(0)

    def resize(self, height: int) -> None:
        """Fit the page to a new number of terminal rows."""
        self.height = height
        self._move(0)

    def key(self, key: int) -> Action:
        """Handle a key code, returning what the caller should do.

        A message lasts until the next key.
        """
        self.message = ""
        offset = self._offsets().get(key)
        if offset is not None:
            self._move(offset)
        elif key in _OPEN:
            if self.rows:
                return Action.OPEN
        elif key == ord("q"):
            return Action.QUIT
        return Action.NONE

    def _offsets(self) -> Dict[int, int]:
        """Cursor movement by key."""
        offsets = {
            curses.KEY_NPAGE: self.page,
            curses.KEY_PPAGE: -self.page,
        }
        offsets.update((key, 1) for key in _DOWN)
        offsets.update((key, -1) for key in _UP)
        offsets.update((key, -len(self.rows)) for key in _FIRST)
        offsets.update((key, len(self.rows)) for key in _LAST)
        return offsets

    def _move(self, offset: int) -> None:
        if not self.rows:
            self.cursor = self.top = 0
            return
        self.cursor = min(max(self.cursor + offset, 0), len(self.rows) - 1)
        if self.cursor < self.top:
            self.top = self.cursor
        elif self.cursor >= self.top + self.page:
            self.top = self.cursor - self.page + 1
        # Fill the page when rows were removed below it.
        self.top = max(0, min(self.top, len(self.rows) - self.page))

    def lines(self, width: int) -> List[Line]:
        """Lines to draw, each ``width`` columns wide."""
        lines = [[(fit(self.title, width), Style.HEADER)]]  # type: List[Line]
        shown = self.rows[self.top : self.top + self.page]
        lines.extend([self._row_line(row, width)] for row in shown)
        lines.extend(
            [(fit("", width), Style.NORMAL)]
            for _ in range(self.page - len(shown))
        )
        lines.append([(fit(self._status(), width), Style.NORMAL)])
        return lines

    def _status(self) -> str:
        if self.message:
            return self.message
        if not self.rows:
            return "No messages.  q quit"
        return "{}/{}  {}".format(self.cursor + 1, len(self.rows), KEYS)

    @staticmethod
    def _row_line(row: Summary, width: int) -> Segment:
        text_columns = width - _MARKS_WIDTH - _DATE_WIDTH - 1
        dated = text_columns >= _MIN_TEXT_WIDTH
        if not dated:
            text_columns = width - _MARKS_WIDTH
        sender_width = min(_SENDER_WIDTH, text_columns // 3)
        text = "{} {}{} {}".format(
            marks(row.flags),
            format_date(row.date) + " " if dated else "",
            fit(row.sender, sender_width),
            row.subject,
        )
        style = Style.NORMAL if "S" in row.flags else Style.UNSEEN
        return fit(text, width), style
