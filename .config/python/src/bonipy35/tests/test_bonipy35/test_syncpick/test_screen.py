#!/usr/bin/env python3

# Standard libraries.
import curses
import datetime

from typing import List, Union

# External dependencies.
import pytest

# Internal modules.
from bonipy35.syncpick.compare import Entry, Side, State
from bonipy35.syncpick.screen import Action, Line, Screen, Style
from bonipy35.syncpick.tree import Model

OLD = datetime.datetime(2001, 9, 9, 1, 46, tzinfo=datetime.timezone.utc)
NEW = datetime.datetime(2026, 10, 26, 19, 40, tzinfo=datetime.timezone.utc)


def entry(
    path: str,
    state: State,
    left: Union[None, Side] = Side(size=1, modified=NEW),
    right: Union[None, Side] = Side(size=1, modified=NEW),
) -> Entry:
    return Entry(path=path, state=state, left=left, right=right)


ENTRIES = [
    entry("same/a", State.SAME),
    entry("same/b", State.SAME),
    entry(
        "sub/deep/changed",
        State.DIFFERENT,
        left=Side(size=2048, modified=NEW),
        right=Side(size=3, modified=OLD),
    ),
    entry("sub/deep/new", State.LEFT_ONLY, right=None),
    entry("sub/theirs", State.RIGHT_ONLY, left=None),
    entry("top", State.SAME),
]


@pytest.fixture(name="screen")
def fixture_screen() -> Screen:
    return Screen(Model(ENTRIES), left="a", right="b:c", height=7)


def text(line: Line) -> str:
    return "".join(segment[0] for segment in line)


def names(screen: Screen) -> List[str]:
    """Shown rows without their columns, as drawn."""
    return [line[0][0].rstrip() for line in screen.lines(80)[2:-1] if line]


def press(screen: Screen, *keys: Union[int, str]) -> List[Action]:
    return [
        screen.key(ord(key) if isinstance(key, str) else key) for key in keys
    ]


class TestScreen:
    class TestKey:
        def test_moves(self, screen: Screen) -> None:
            assert screen.page == 4
            press(screen, curses.KEY_DOWN, "j")
            assert screen.cursor == 2
            press(screen, curses.KEY_UP, "k", "k")
            assert screen.cursor == 0

        def test_scrolls(self, screen: Screen) -> None:
            # same/, sub/, deep/, changed, new, theirs, top.
            press(screen, curses.KEY_NPAGE)
            assert (screen.cursor, screen.top) == (4, 1)
            press(screen, curses.KEY_END)
            assert (screen.cursor, screen.top) == (6, 3)
            press(screen, curses.KEY_PPAGE)
            assert (screen.cursor, screen.top) == (2, 2)
            press(screen, curses.KEY_HOME)
            assert (screen.cursor, screen.top) == (0, 0)

        def test_expands_and_collapses(self, screen: Screen) -> None:
            press(screen, curses.KEY_RIGHT)
            assert names(screen)[:3] == [
                "[ ]       v same/",
                "[ ] same      a",
                "[ ] same      b",
            ]
            press(screen, curses.KEY_LEFT)
            assert names(screen)[:2] == [
                "[ ]       > same/",
                "[ ]       v sub/",
            ]
            # Expanding twice leaves it expanded.
            press(screen, "\n", curses.KEY_ENTER)
            assert names(screen)[1] == "[ ] same      a"

        def test_left_goes_to_parent(self, screen: Screen) -> None:
            press(screen, curses.KEY_DOWN, curses.KEY_DOWN, curses.KEY_DOWN)
            assert names(screen)[3].endswith("changed")
            press(screen, curses.KEY_LEFT)
            assert screen.cursor == 2
            press(screen, curses.KEY_LEFT)
            assert names(screen)[2] == "[ ]         > deep/"
            press(screen, curses.KEY_LEFT)
            assert screen.cursor == 1
            press(screen, curses.KEY_END, curses.KEY_LEFT)
            # Top-level rows have no parent row.
            assert names(screen)[-1].endswith("top")

        def test_expand_ignores_files(self, screen: Screen) -> None:
            press(screen, curses.KEY_END, curses.KEY_RIGHT)
            assert screen.cursor == 6

        def test_picks_and_moves_down(self, screen: Screen) -> None:
            press(screen, curses.KEY_DOWN, " ")
            assert screen.cursor == 2
            assert names(screen)[1] == "[x]       v sub/"
            assert names(screen)[2] == "[x]         v deep/"
            press(screen, " ")
            assert names(screen)[1] == "[-]       v sub/"

        def test_hides_identical(self, screen: Screen) -> None:
            press(screen, curses.KEY_END, "=")
            assert screen.message == "Identical files hidden."
            # The cursor stays on the last row, now "theirs".
            assert (screen.cursor, len(screen.rows)) == (4, 5)
            assert names(screen)[-1] == "[ ] right     theirs"
            press(screen, "=")
            assert screen.message == "Identical files shown."

        def test_clears_message(self, screen: Screen) -> None:
            screen.message = "Hello"
            press(screen, curses.KEY_DOWN)
            assert screen.message == ""

        def test_help(self, screen: Screen) -> None:
            assert press(screen, "?") == [Action.NONE]
            lines = screen.lines(80)
            assert len(lines) == screen.height
            assert lines[0] == [("Keys", Style.HEADER)]
            assert text(lines[-1]) == "Any key closes help."
            # Any key closes help without acting, even while busy.
            screen.busy = True
            assert press(screen, "q", "?") == [Action.NONE] * 2
            assert screen.help
            assert press(screen, curses.KEY_DOWN) == [Action.NONE]
            assert (screen.help, screen.cursor) == (False, 0)
            screen.busy = False
            assert text(screen.lines(80)[-1]) == "1/7  ? help"

        def test_help_fits(self, screen: Screen) -> None:
            press(screen, "?")
            screen.resize(30)
            lines = screen.lines(80)
            assert len(lines) == 30
            assert lines[-2] == []

        def test_actions(self, screen: Screen) -> None:
            assert press(screen, "q", "r", 27, "x") == [
                Action.QUIT,
                Action.COMPARE,
                Action.NONE,
                Action.NONE,
            ]

        def test_copies_picked(self, screen: Screen) -> None:
            assert press(screen, ">") == [Action.NONE]
            assert screen.message == "No picked files on the left."
            press(screen, curses.KEY_END, " ")
            assert press(screen, ">", "<") == [
                Action.COPY_LEFT_TO_RIGHT,
                Action.COPY_RIGHT_TO_LEFT,
            ]
            screen.model.picked = {"sub/theirs"}
            assert press(screen, ">", "<") == [
                Action.NONE,
                Action.COPY_RIGHT_TO_LEFT,
            ]

        def test_busy(self, screen: Screen) -> None:
            screen.busy = True
            press(screen, curses.KEY_END)
            assert (
                press(screen, "x", " ", "=", "r", ">", "<")
                == [Action.NONE] * 6
            )
            assert screen.message == "Busy; Esc stops copying."
            assert not screen.model.picked
            assert press(screen, 27, "q", curses.KEY_HOME) == [
                Action.STOP,
                Action.QUIT,
                Action.NONE,
            ]
            assert screen.cursor == 0

    class TestUpdate:
        def test_keeps_row(self, screen: Screen) -> None:
            press(screen, curses.KEY_DOWN, curses.KEY_DOWN)
            screen.refresh(ENTRIES[2:])
            assert names(screen)[screen.cursor - screen.top].endswith("deep/")

        def test_resize(self, screen: Screen) -> None:
            press(screen, curses.KEY_END)
            screen.resize(5)
            assert (screen.page, screen.top) == (2, 5)
            screen.resize(21)
            assert (screen.page, screen.top) == (18, 0)

        def test_clamps_removed_row(self, screen: Screen) -> None:
            press(screen, curses.KEY_END)
            screen.refresh(ENTRIES[:2])
            assert (screen.cursor, screen.top) == (0, 0)

        def test_empty(self, screen: Screen) -> None:
            screen.refresh([])
            assert screen.current() is None
            assert (
                press(screen, curses.KEY_DOWN, " ", curses.KEY_LEFT)
                == [Action.NONE] * 3
            )
            assert screen.lines(40)[-1][0][0].startswith("No files shown.")

    class TestLines:
        @pytest.fixture(name="screen")
        def fixture_screen(self, screen: Screen) -> Screen:
            screen.height = 10
            return screen

        def test_layout(self, screen: Screen) -> None:
            lines = screen.lines(30)
            assert len(lines) == 10
            assert lines[0] == [("a  <->  b:c", Style.HEADER)]
            assert lines[1] == [
                ("    State Name    Left   Right", Style.HEADER)
            ]
            assert text(lines[-1]) == "1/7  ? help"
            screen.message = "Too long to fit in thirty columns."
            assert len(text(screen.lines(30)[-1])) == 30
            screen.message = "Hello"
            assert text(screen.lines(30)[-1]) == "Hello"

        def test_wide_heading(self, screen: Screen) -> None:
            heading = text(screen.lines(80)[1])
            assert heading.split() == [
                "State",
                "Name",
                "Left",
                "modified",
                "Right",
                "modified",
            ]
            # Names start after the state; sizes end below their side.
            row = text(screen.lines(80)[5])
            assert heading.index("Name") == row.index("diff") + 6
            assert heading.index("Left") + 4 == row.index("2.0K") + 4
            assert heading.index("modified") == row.index("2026")
            assert heading.index("Right") + 5 == row.index("3 2001") + 1

        @pytest.mark.parametrize(
            "state, shown",
            [
                (State.SAME, "same"),
                (State.DIFFERENT, "diff"),
                (State.LEFT_ONLY, "left"),
                (State.RIGHT_ONLY, "right"),
                (State.ERROR, "error"),
            ],
        )
        def test_states(self, state: State, shown: str) -> None:
            screen = Screen(Model([entry("f", state)]))
            assert screen.lines(80)[2][0][0].startswith(
                "[ ] {:5}   f".format(shown)
            )

        def test_pick_summary(self, screen: Screen) -> None:
            screen.model.picked = {"sub/deep/new"}
            assert text(screen.lines(80)[-1]).startswith(
                "1/7  > 1  < 0  ? help"
            )
            # Files on both sides count both ways and would be overwritten.
            screen.model.picked = {
                "sub/deep/changed",
                "sub/deep/new",
                "sub/theirs",
            }
            assert text(screen.lines(120)[-1]).startswith(
                "1/7  > 2 (overwrites 1)  < 2 (overwrites 1)  ? help"
            )
            # Hidden files are not copied, so they are not counted.
            screen.model.toggle_state(State.SAME)
            screen.update()
            screen.model.picked = {"top"}
            assert text(screen.lines(80)[-1]).startswith("1/5  ? help")

        def test_pads_short_pages(self) -> None:
            screen = Screen(Model(ENTRIES[:1]), height=6)
            assert screen.lines(30)[3:5] == [[], []]

        def test_directory(self, screen: Screen) -> None:
            line = screen.lines(80)[3]
            assert line[0][1] is Style.DIRECTORY
            assert line[1] == (" 1 diff, 1 left, 1 right", Style.MUTED)

        def test_wide_file(self, screen: Screen) -> None:
            line = screen.lines(80)[5]
            assert text(line).startswith("[ ] diff        changed")
            assert line[1:] == [
                ("    2.0K", Style.NORMAL),
                (" 2026-10-26 19:40", Style.NEWER),
                ("       3", Style.NORMAL),
                (" 2001-09-09 01:46", Style.NORMAL),
            ]

        def test_same_values(self, screen: Screen) -> None:
            press(screen, curses.KEY_END)
            line = screen.lines(80)[8]
            assert line[0][0].strip() == "[ ] same    top"
            assert line[3:] == [
                ("       1", Style.MUTED),
                (" 2026-10-26 19:40", Style.MUTED),
            ]

        def test_narrow_file(self, screen: Screen) -> None:
            # Too narrow for times, so only sizes follow the name.
            line = screen.lines(40)[6]
            assert text(line).startswith("[ ] left        new")
            assert [segment[0] for segment in line[1:]] == [
                "       1",
                "       -",
            ]

        def test_cuts_long_names(self, screen: Screen) -> None:
            assert screen.lines(32)[2][0][0] == "[ ]       > sam~"

        def test_results(self, screen: Screen) -> None:
            screen.results = {
                "sub/deep/changed": None,
                "sub/deep/new": "denied",
            }
            lines = screen.lines(80)
            assert lines[5][-1] == (" copied", Style.GOOD)
            assert lines[6][-1] == (" failed: denied", Style.BAD)

        @pytest.mark.parametrize(
            "size, shown",
            [
                (-1, "?"),
                (1023, "1023"),
                (1536, "1.5K"),
                (5 * 1024**2, "5.0M"),
                (2048 * 1024**4, "2048.0T"),
            ],
        )
        def test_sizes(self, size: int, shown: str) -> None:
            screen = Screen(
                Model([entry("f", State.LEFT_ONLY, Side(size, NEW), None)])
            )
            assert screen.lines(80)[2][1][0].strip() == shown
