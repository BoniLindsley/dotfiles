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
from .folders import Folder
from .store import Summary

_Row = typing.TypeVar("_Row")


class Action(enum.Enum):
    """What the caller should do after a key."""

    NONE = "none"
    QUIT = "quit"
    OPEN = "open"
    BACK = "back"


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
_BACK = (curses.KEY_LEFT, ord("h"), curses.KEY_BACKSPACE, 127, 8)

# Folder counts, as "12/340", and a space after them.
_COUNTS_WIDTH = len("100000/100000 ")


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


class ListScreen(typing.Generic[_Row]):
    """Rows as a scrollable list, with a title and a status line.

    ``height`` is the number of terminal rows;
    one shows the title and one is the status line.
    Subclasses say how rows are ordered, identified and drawn.
    """

    # Keys shown in the status line.
    keys = ""
    # Status line without rows.
    empty = ""

    def __init__(self, *, title: str = "", height: int = 24) -> None:
        self.title = title
        self.height = height
        self.message = ""
        self.rows = []  # type: List[_Row]
        self.cursor = 0
        self.top = 0

    @property
    def page(self) -> int:
        """Number of rows shown at once."""
        return max(1, self.height - HEADER_ROWS - 1)

    def current(self) -> Union[None, _Row]:
        return self.rows[self.cursor] if self.rows else None

    def cursor_row(self) -> Union[None, int]:
        """Screen row of the cursor, or None without rows."""
        if not self.rows:
            return None
        return self.cursor - self.top + HEADER_ROWS

    def refresh(self, rows: typing.Iterable[_Row]) -> None:
        """Show new rows, keeping the cursor on its row."""
        current = self.current()
        self.rows = self.order(rows)
        if current is not None:
            identities = [self.identify(row) for row in self.rows]
            identity = self.identify(current)
            if identity in identities:
                self.cursor = identities.index(identity)
        self._move(0)

    def order(self, rows: typing.Iterable[_Row]) -> List[_Row]:
        """Rows in the order to show them."""
        raise NotImplementedError  # pragma: no cover

    def identify(self, row: _Row) -> str:
        """What stays the same when a row changes."""
        raise NotImplementedError  # pragma: no cover

    def row_line(self, row: _Row, width: int) -> Segment:
        """A row drawn ``width`` columns wide."""
        raise NotImplementedError  # pragma: no cover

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
        lines.extend([self.row_line(row, width)] for row in shown)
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
            return self.empty
        return "{}/{}  {}".format(self.cursor + 1, len(self.rows), self.keys)


class Screen(ListScreen[Summary]):
    """Message summaries, newest first.

    With ``back``, keys can ask to go back to the folders.
    """

    keys = KEYS
    empty = "No messages.  q quit"

    def __init__(
        self, *, title: str = "", height: int = 24, back: bool = False
    ) -> None:
        super().__init__(title=title, height=height)
        self.back = back
        if back:
            self.keys = "Enter open  h back  q quit"
            self.empty = "No messages.  h back  q quit"

    def key(self, key: int) -> Action:
        if self.back and key in _BACK:
            self.message = ""
            return Action.BACK
        return super().key(key)

    def order(self, rows: typing.Iterable[Summary]) -> List[Summary]:
        return sorted(rows, key=_newest_first, reverse=True)

    def identify(self, row: Summary) -> str:
        return row.key

    def row_line(self, row: Summary, width: int) -> Segment:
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


class FolderScreen(ListScreen[Folder]):
    """Folders with their unread and total messages, in the given order."""

    keys = "unread/total  Enter open  q quit"
    empty = "No folders.  q quit"

    def order(self, rows: typing.Iterable[Folder]) -> List[Folder]:
        return list(rows)

    def identify(self, row: Folder) -> str:
        return row.path

    def row_line(self, row: Folder, width: int) -> Segment:
        counts = "{}/{}".format(row.unread, row.total)
        text = "{:>{}} {}".format(counts, _COUNTS_WIDTH - 1, row.name)
        style = Style.UNSEEN if row.unread else Style.NORMAL
        return fit(text, width), style
