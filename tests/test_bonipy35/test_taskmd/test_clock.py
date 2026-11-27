#!/usr/bin/env python3

# Standard libraries.
import datetime
import json
import os
import pathlib
import shutil
import stat
import sys

# External dependencies.
import pytest

# Internal modules.
from bonipy35.taskmd import clock
from bonipy35.taskmd import model
from bonipy35.taskmd import parser

_FIXTURES_DIR = pathlib.Path(__file__).parent / "fixtures"


def _copy_fixture(name: str, tmp_path: pathlib.Path) -> pathlib.Path:
    destination = tmp_path / name
    shutil.copy(_FIXTURES_DIR / name, destination)
    return destination


def _utc(
    year: int, month: int, day: int, hour: int, minute: int
) -> datetime.datetime:
    return datetime.datetime(
        year, month, day, hour, minute, tzinfo=datetime.timezone.utc
    )


# ---------------------------------------------------------------------------
# compute_bounds / find_task_at_line
# ---------------------------------------------------------------------------


class TestFindTaskAtLine:
    def test_finds_top_level_task(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        task = clock.find_task_at_line(task_file, 2)
        assert task is not None
        assert task.title == "Write the parser"

    def test_finds_innermost_nested_task(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("nested.task.md", tmp_path)
        task_file = parser.parse_file(path)
        # Line 9 is inside "Handle edge cases" (a level-3 subtask),
        # which is itself inside "Write the parser" and "Ship v0.1".
        task = clock.find_task_at_line(task_file, 9)
        assert task is not None
        assert task.title == "Handle edge cases"

    def test_finds_parent_when_line_is_in_parents_own_content(
        self,
        tmp_path: pathlib.Path,
    ) -> None:
        path = _copy_fixture("nested.task.md", tmp_path)
        task_file = parser.parse_file(path)
        # Line 5 is "Write the parser"'s own description, before any
        # subtask heading.
        task = clock.find_task_at_line(task_file, 5)
        assert task is not None
        assert task.title == "Write the parser"

    def test_line_at_exact_heading_matches_that_task(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        task = clock.find_task_at_line(task_file, 1)
        assert task is not None
        assert task.title == "Write the parser"

    def test_line_past_end_of_file_returns_none(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        assert clock.find_task_at_line(task_file, 9999) is None

    def test_line_zero_returns_none(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        assert clock.find_task_at_line(task_file, 0) is None

    def test_empty_task_file_returns_none(self) -> None:
        task_file = model.TaskFile(path=None, total_lines=10)
        assert clock.find_task_at_line(task_file, 5) is None

    @pytest.mark.parametrize(
        ("line", "title"),
        [
            (2, "Subtask"),
            (3, "Task"),  # A clock after the subtask belongs to the task.
            (4, "Task"),  # So does its body.
        ],
    )
    def test_any_heading_at_the_tasks_level_ends_a_subtask(
        self, line: int, title: str
    ) -> None:
        task_file = parser.parse_string(
            "# TODO Task\n"
            "## TODO Subtask\n"
            "## CLOCK: [2025-07-06T09:00:00Z]--\n"
            "Clock notes.\n"
        )
        task = clock.find_task_at_line(task_file, line)
        assert task is not None
        assert task.title == title

    def test_skipped_heading_ends_a_task(self) -> None:
        task_file = parser.parse_string(
            "# TODO Task\nBody.\n# Notes\nFree text.\n",
            config=parser.ParseConfig(strict=False),
        )
        assert clock.find_task_at_line(task_file, 2) is not None
        assert clock.find_task_at_line(task_file, 3) is None
        assert clock.find_task_at_line(task_file, 4) is None

    def test_last_tasks_range_is_capped_at_total_lines(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        last_line = task_file.total_lines
        task = clock.find_task_at_line(task_file, last_line)
        assert task is not None
        assert task.title == "Support YAML front-matter"
        assert clock.find_task_at_line(task_file, last_line + 1) is None


# ---------------------------------------------------------------------------
# find_task_by_title
# ---------------------------------------------------------------------------


class TestFindTaskByTitle:
    def test_finds_exact_match(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        task = clock.find_task_by_title(task_file, "Add logging")
        assert task.status == model.Status.DONE

    def test_raises_not_found(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        with pytest.raises(clock.TaskNotFoundError):
            clock.find_task_by_title(task_file, "Nope")

    def test_raises_ambiguous_for_duplicate_titles(self) -> None:
        a = model.Task(
            level=1, status=model.Status.TODO, title="dup", source_line=1
        )
        b = model.Task(
            level=1, status=model.Status.TODO, title="dup", source_line=2
        )
        task_file = model.TaskFile(path=None, tasks=[a, b])
        with pytest.raises(clock.AmbiguousTaskError):
            clock.find_task_by_title(task_file, "dup")


# ---------------------------------------------------------------------------
# task_breadcrumb
# ---------------------------------------------------------------------------


class TestTaskBreadcrumb:
    def test_top_level_task_breadcrumb_is_just_its_title(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        task = next(t for t in task_file.walk() if t.title == "Add logging")
        assert clock.task_breadcrumb(task_file, task) == "Add logging"

    def test_nested_task_breadcrumb_includes_ancestors(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("nested.task.md", tmp_path)
        task_file = parser.parse_file(path)
        task = next(
            t for t in task_file.walk() if t.title == "Handle edge cases"
        )
        assert clock.task_breadcrumb(task_file, task) == (
            "Ship taskmd v0.1 > Write the parser > Handle edge cases"
        )

    def test_event_breadcrumb_includes_enclosing_tasks_and_events(
        self,
    ) -> None:
        task_file = parser.parse_string(_EVENTS)
        event = next(
            e for e in task_file.walk_events() if e.title == "Breakout"
        )
        assert clock.task_breadcrumb(task_file, event) == (
            "Project > Meeting > Breakout"
        )

    def test_task_not_in_tree_falls_back_to_its_own_title(self) -> None:
        task_file = model.TaskFile(path=None, tasks=[])
        orphan = model.Task(level=1, status=model.Status.TODO, title="orphan")
        assert clock.task_breadcrumb(task_file, orphan) == "orphan"


# ---------------------------------------------------------------------------
# resolve_task
# ---------------------------------------------------------------------------


class TestResolveTask:
    def test_raises_if_neither_locator_given(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        with pytest.raises(ValueError):
            clock.resolve_task(task_file, None, None)

    def test_raises_if_both_locators_given(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        with pytest.raises(ValueError):
            clock.resolve_task(task_file, 1, "Add logging")

    def test_resolves_by_title(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        task = clock.resolve_task(task_file, None, "Add logging")
        assert task.title == "Add logging"

    def test_resolves_by_line(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        task = clock.resolve_task(task_file, 1, None)
        assert task.title == "Write the parser"

    def test_raises_task_not_found_for_bad_line(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        with pytest.raises(clock.TaskNotFoundError):
            clock.resolve_task(task_file, 9999, None)


# ---------------------------------------------------------------------------
# LineRewriter
# ---------------------------------------------------------------------------


class TestLineRewriter:
    def test_replace_line(self) -> None:
        rewriter = clock.LineRewriter("a\nb\nc\n")
        rewriter.replace_line(2, "B")
        assert rewriter.render() == "a\nB\nc\n"

    @pytest.mark.parametrize("separator", ["\x0c", " ", "\x85"])
    def test_replace_line_keeps_separators_within_a_line(
        self, separator: str
    ) -> None:
        rewriter = clock.LineRewriter("a" + separator + "b\nc\n")
        rewriter.replace_line(2, "C")
        assert rewriter.render() == "a" + separator + "b\nC\n"

    def test_insert_before(self) -> None:
        rewriter = clock.LineRewriter("a\nb\nc\n")
        rewriter.insert_before(2, ["x", "y"])
        assert rewriter.render() == "a\nx\ny\nb\nc\n"

    def test_insert_at_end_of_file(self) -> None:
        rewriter = clock.LineRewriter("a\nb\n")
        rewriter.insert_before(3, ["c"])
        assert rewriter.render() == "a\nb\nc\n"

    def test_render_empty_file(self) -> None:
        rewriter = clock.LineRewriter("")
        assert rewriter.render() == ""

    def test_write_atomic_creates_no_leftover_tmp_file(
        self, tmp_path: pathlib.Path
    ) -> None:
        target = tmp_path / "f.task.md"
        target.write_text("# TODO x\n")
        rewriter = clock.LineRewriter(target.read_text())
        rewriter.replace_line(1, "# DONE x")
        rewriter.write_atomic(target)
        assert target.read_text() == "# DONE x\n"
        assert not (tmp_path / "f.task.md.tmp").exists()

    def test_write_atomic_preserves_content_outside_edit(
        self, tmp_path: pathlib.Path
    ) -> None:
        target = tmp_path / "f.task.md"
        original = "# TODO a\nsome notes\nmore notes\n# DONE b\n"
        target.write_text(original)
        rewriter = clock.LineRewriter(target.read_text())
        rewriter.replace_line(1, "# DONE a")
        rewriter.write_atomic(target)
        assert target.read_text() == (
            "# DONE a\nsome notes\nmore notes\n# DONE b\n"
        )

    @pytest.mark.skipif(
        sys.platform == "win32", reason="Windows has no permission bits"
    )
    @pytest.mark.parametrize(
        "mode", [0o600, 0o640, 0o755], ids=["0600", "0640", "0755"]
    )
    def test_write_atomic_keeps_the_files_mode(
        self, tmp_path: pathlib.Path, mode: int
    ) -> None:
        target = tmp_path / "f.task.md"
        target.write_text("# TODO x\n")
        target.chmod(mode)
        clock.LineRewriter("# DONE x\n").write_atomic(target)
        assert stat.S_IMODE(target.stat().st_mode) == mode

    def test_write_atomic_writes_through_a_symlink(
        self, tmp_path: pathlib.Path
    ) -> None:
        target = tmp_path / "real" / "f.task.md"
        target.parent.mkdir()
        target.write_text("# TODO x\n")
        link = tmp_path / "link.task.md"
        try:
            os.symlink(str(target), str(link))
        except OSError as error:  # Windows without the privilege.
            pytest.skip("Cannot create a symlink: {0}".format(error))
        clock.LineRewriter("# DONE x\n").write_atomic(link)
        assert link.is_symlink()
        assert target.read_text() == "# DONE x\n"
        assert sorted(os.listdir(str(tmp_path))) == ["link.task.md", "real"]
        assert os.listdir(str(target.parent)) == ["f.task.md"]

    def test_write_atomic_creates_a_missing_file(
        self, tmp_path: pathlib.Path
    ) -> None:
        target = tmp_path / "new.task.md"
        clock.LineRewriter("# TODO x\n").write_atomic(target)
        assert target.read_text() == "# TODO x\n"
        assert os.listdir(str(tmp_path)) == ["new.task.md"]


# ---------------------------------------------------------------------------
# clock_start
# ---------------------------------------------------------------------------


class TestClockStart:
    def test_appends_open_clock_to_task_without_subtasks(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        now = _utc(2025, 7, 6, 14, 30)
        result = clock.clock_start(path, line=1, note="working", now=now)
        assert result.start == now
        assert result.end is None
        assert result.description == "working"

        task_file = parser.parse_file(path)
        task = task_file.tasks[0]
        assert len(task.clocks) == 1
        assert task.clocks[0].is_open()
        assert task.clocks[0].description == "working"

    def test_inserts_before_first_subtask_not_after_it(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("nested.task.md", tmp_path)
        now = _utc(2025, 7, 6, 10, 0)
        clock.clock_start(path, task_title="Write the parser", now=now)

        task_file = parser.parse_file(path)
        write_parser = next(
            t for t in task_file.walk() if t.title == "Write the parser"
        )
        assert len(write_parser.clocks) == 2  # one pre-existing + new
        assert write_parser.tasks[0].title == "Handle edge cases"
        assert task_file.warnings == [] or all(
            "unclosed" in str(w) for w in task_file.warnings
        )

    def test_appends_at_true_end_of_file_for_last_task(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        now = _utc(2025, 7, 6, 10, 0)
        clock.clock_start(
            path, task_title="Support YAML front-matter", now=now
        )
        task_file = parser.parse_file(path)
        last_task = task_file.tasks[-1]
        assert last_task.clocks[0].is_open()

    def test_no_note_gives_empty_description(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        now = _utc(2025, 7, 6, 10, 0)
        clock.clock_start(path, line=1, now=now)
        task_file = parser.parse_file(path)
        assert task_file.tasks[0].clocks[0].description == ""

    def test_clock_heading_depth_is_task_level_plus_one(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("nested.task.md", tmp_path)
        now = _utc(2025, 7, 6, 10, 0)
        clock.clock_start(path, task_title="Add logging", now=now)  # level 2
        text = path.read_text()
        assert "\n### CLOCK: " in text

    def test_strict_mode_rejects_second_open_session(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        with pytest.raises(clock.AlreadyOpenError):
            clock.clock_start(path, task_title="Write the parser")

    def test_lenient_mode_allows_stacking_open_sessions(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        config = parser.ParseConfig(strict=False)
        now = _utc(2025, 7, 6, 10, 0)
        clock.clock_start(
            path,
            config,
            task_title="Write the parser",
            now=now,
        )
        task_file = parser.parse_file(path, config=config)
        write_parser = next(
            t for t in task_file.walk() if t.title == "Write the parser"
        )
        open_count = sum(1 for c in write_parser.clocks if c.is_open())
        assert open_count == 2

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            (  # A skipped heading after the task ends it.
                "# TODO Task\nBody.\n# Notes\nFree text.\n",
                "# TODO Task\nBody.\n"
                "## CLOCK: [2025-07-06T09:00:00+00:00]--\n"
                "# Notes\nFree text.\n",
            ),
            (  # A skipped heading inside the task does not.
                "# TODO Task\n## Notes\nFree text.\n# TODO Other\n",
                "# TODO Task\n## Notes\nFree text.\n"
                "## CLOCK: [2025-07-06T09:00:00+00:00]--\n"
                "# TODO Other\n",
            ),
        ],
        ids=["after-task", "inside-task"],
    )
    def test_lenient_mode_keeps_the_clock_on_the_task(
        self, tmp_path: pathlib.Path, text: str, expected: str
    ) -> None:
        path = tmp_path / "skipped.task.md"
        path.write_text(text, encoding="utf-8")
        config = parser.ParseConfig(strict=False)
        clock.clock_start(path, config, line=1, now=_utc(2025, 7, 6, 9, 0))
        assert path.read_text(encoding="utf-8") == expected
        task_file = parser.parse_file(path, config=config)
        assert len(task_file.tasks[0].clocks) == 1

    def test_uses_default_config_and_now_when_omitted(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        result = clock.clock_start(path, line=1)
        assert result.start.tzinfo is not None

    def test_raises_task_not_found_for_bad_line(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        with pytest.raises(clock.TaskNotFoundError):
            clock.clock_start(path, line=9999)

    def test_raises_task_not_found_for_bad_title(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        with pytest.raises(clock.TaskNotFoundError):
            clock.clock_start(path, task_title="Nope")


# ---------------------------------------------------------------------------
# clock_stop
# ---------------------------------------------------------------------------


_TWO_OPEN = (
    "# TODO Task\n"
    "Body.\n"
    "## CLOCK: [2025-07-06T08:00:00Z]--[2025-07-06T08:30:00Z] Done\n"
    "Closed notes.\n"
    "## CLOCK: [2025-07-06T09:00:00Z]-- First\n"
    "First notes.\n"
    "## CLOCK: [2025-07-06T10:00:00Z]-- Second\n"
    "Second notes.\n"
)


_NESTED = (
    "# TODO Parent\n"
    "## CLOCK: [2025-07-06T09:00:00Z]-- Parent clock\n"
    "## TODO Child\n"
    "Child body.\n"
    "### TODO Grandchild\n"
    "#### CLOCK: [2025-07-06T10:00:00Z]-- Grandchild clock\n"
    "## TODO Sibling\n"
    "# TODO Other\n"
    "## TODO Other child\n"
    "### TODO Deep\n"
    "#### CLOCK: [2025-07-06T11:00:00Z]-- Deep clock\n"
    "#### CLOCK: [2025-07-06T12:00:00Z]-- Deep second clock\n"
)


_EVENTS = (
    "# TODO Project\n"
    "## EVENT [2025-07-06T09:00:00Z--2025-07-06T10:00:00Z] Meeting\n"
    "### CLOCK: [2025-07-06T09:00:00Z]-- Meeting clock\n"
    "Meeting notes.\n"
    "### EVENT [2025-07-06T09:30:00Z--2025-07-06T09:45:00Z] Breakout\n"
    "#### CLOCK: [2025-07-06T09:30:00Z]-- Breakout clock\n"
    "## TODO Follow-up\n"
    "### CLOCK: [2025-07-06T11:00:00Z]-- Follow-up clock\n"
    "### EVENT [2025-07-06T11:00:00Z--2025-07-06T11:30:00Z] Review\n"
    "# EVENT [2025-07-06T12:00:00Z--2025-07-06T13:00:00Z] Standalone\n"
    "## CLOCK: [2025-07-06T12:00:00Z]-- Standalone clock\n"
    "# EVENT [2025-07-06T14:00:00Z--2025-07-06T15:00:00Z] Empty\n"
)


class TestClockStop:
    def test_closes_by_line(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        stop_at = _utc(2025, 7, 6, 12, 0)
        result = clock.clock_stop(path, line=12, at=stop_at, note="closed")
        assert result.end == stop_at
        assert result.description == "closed"

        task_file = parser.parse_file(path)
        write_parser = task_file.tasks[0]
        assert all(not c.is_open() for c in write_parser.clocks)

    def test_closes_the_single_open_session_when_line_omitted(
        self,
        tmp_path: pathlib.Path,
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        clock.clock_start(path, line=1, now=_utc(2025, 7, 6, 9, 0))
        clock.clock_stop(path, at=_utc(2025, 7, 6, 10, 0))
        task_file = parser.parse_file(path)
        assert task_file.tasks[0].clocks[0].end == _utc(2025, 7, 6, 10, 0)

    def test_no_note_keeps_original_description(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        clock.clock_start(
            path,
            line=1,
            note="original",
            now=_utc(2025, 7, 6, 9, 0),
        )
        clock.clock_stop(path, at=_utc(2025, 7, 6, 10, 0))
        task_file = parser.parse_file(path)
        assert task_file.tasks[0].clocks[0].description == "original"

    def test_note_overrides_description(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        clock.clock_start(
            path,
            line=1,
            note="original",
            now=_utc(2025, 7, 6, 9, 0),
        )
        clock.clock_stop(
            path,
            at=_utc(2025, 7, 6, 10, 0),
            note="replaced",
        )
        task_file = parser.parse_file(path)
        assert task_file.tasks[0].clocks[0].description == "replaced"

    def test_work_notes_below_heading_are_preserved(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        original_notes = parser.parse_file(path).tasks[0].clocks[0].work_notes
        clock.clock_stop(path, line=12, at=_utc(2025, 7, 6, 12, 0))
        task_file = parser.parse_file(path)
        assert task_file.tasks[0].clocks[0].work_notes == original_notes

    def test_raises_no_open_session_for_whole_file(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)  # nothing open
        with pytest.raises(clock.NoOpenSessionError):
            clock.clock_stop(path)

    def test_raises_no_open_session_for_specific_closed_task(
        self,
        tmp_path: pathlib.Path,
    ) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        with pytest.raises(clock.NoOpenSessionError):
            # "Add logging" (line 15) has only closed sessions.
            clock.clock_stop(path, line=15)

    def test_raises_task_not_found_for_bad_line(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        with pytest.raises(clock.TaskNotFoundError):
            clock.clock_stop(path, line=9999)

    def test_raises_ambiguous_with_all_open_sessions_listed(
        self,
        tmp_path: pathlib.Path,
    ) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        clock.clock_start(
            path,
            task_title="Add logging",
            now=_utc(2025, 7, 6, 9, 0),
        )
        with pytest.raises(clock.AmbiguousOpenSessionError) as exc_info:
            clock.clock_stop(path)
        titles = {task.title for task, _ in exc_info.value.open_sessions}
        assert titles == {"Write the parser", "Add logging"}

    @pytest.mark.parametrize(
        ("line", "closed_description"),
        [
            (7, "Second"),  # Heading of the second open clock (AC-065).
            (8, "Second"),  # Inside the second open clock's notes.
            (5, "First"),  # Heading of the first open clock.
            (1, "First"),  # Task heading: the first open clock.
            (2, "First"),  # Task body, outside every clock.
        ],
    )
    def test_line_closes_the_clock_enclosing_it(
        self,
        tmp_path: pathlib.Path,
        line: int,
        closed_description: str,
    ) -> None:
        path = tmp_path / "two-open.task.md"
        path.write_text(_TWO_OPEN, encoding="utf-8")
        stop_at = _utc(2025, 7, 6, 11, 0)
        result = clock.clock_stop(
            path, parser.ParseConfig(strict=False), line=line, at=stop_at
        )
        assert result.description == closed_description
        clocks = (
            parser.parse_file(path, config=parser.ParseConfig(strict=False))
            .tasks[0]
            .clocks
        )
        closed = {c.description for c in clocks if c.end == stop_at}
        assert closed == {closed_description}
        assert sum(1 for c in clocks if c.is_open()) == 1

    @pytest.mark.parametrize("line", [3, 4])
    def test_line_in_a_closed_clock_raises(
        self, tmp_path: pathlib.Path, line: int
    ) -> None:
        path = tmp_path / "two-open.task.md"
        path.write_text(_TWO_OPEN, encoding="utf-8")
        original = path.read_bytes()
        with pytest.raises(clock.NoOpenSessionError, match="line 3"):
            clock.clock_stop(
                path, parser.ParseConfig(strict=False), line=line
            )
        assert path.read_bytes() == original

    @pytest.mark.parametrize(
        ("line", "closed_description"),
        [
            (5, "Grandchild clock"),  # The task's own clock.
            (4, "Grandchild clock"),  # Inwards before outwards.
            (3, "Grandchild clock"),  # Inwards from the child heading.
            (7, "Parent clock"),  # Outwards from a task without clocks.
            (8, "Deep clock"),  # Inwards, recursively, first in order.
            (9, "Deep clock"),  # Inwards from a middle task.
        ],
    )
    def test_line_searches_inwards_then_outwards(
        self,
        tmp_path: pathlib.Path,
        line: int,
        closed_description: str,
    ) -> None:
        path = tmp_path / "nested.task.md"
        path.write_text(_NESTED, encoding="utf-8")
        result = clock.clock_stop(path, line=line, at=_utc(2025, 7, 6, 13, 0))
        assert result.description == closed_description

    def test_line_in_a_clock_after_a_subtask_closes_it(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = tmp_path / "after-subtask.task.md"
        path.write_text(
            "# TODO Task\n"
            "## TODO Subtask\n"
            "### CLOCK: [2025-07-06T09:00:00Z]-- Subtask clock\n"
            "## CLOCK: [2025-07-06T10:00:00Z]-- Task clock\n",
            encoding="utf-8",
        )
        result = clock.clock_stop(path, line=4, at=_utc(2025, 7, 6, 11, 0))
        assert result.description == "Task clock"
        task = parser.parse_file(path).tasks[0]
        assert not task.clocks[0].is_open()
        assert task.tasks[0].clocks[0].is_open()

    @pytest.mark.parametrize(
        ("line", "closed_description"),
        [
            (2, "Meeting clock"),  # Event heading: its own clock.
            (3, "Meeting clock"),  # Heading of the event's open clock.
            (4, "Meeting clock"),  # Inside the event clock's notes.
            (5, "Breakout clock"),  # Sub-event heading.
            (6, "Breakout clock"),  # The sub-event's clock.
            (1, "Meeting clock"),  # Inwards from a task into its events.
            (9, "Follow-up clock"),  # Outwards from an event to its task.
            (10, "Standalone clock"),  # Top-level event heading.
            (11, "Standalone clock"),  # Top-level event's clock.
        ],
    )
    def test_line_closes_open_clocks_of_events(
        self,
        tmp_path: pathlib.Path,
        line: int,
        closed_description: str,
    ) -> None:
        path = tmp_path / "events.task.md"
        path.write_text(_EVENTS, encoding="utf-8")
        stop_at = _utc(2025, 7, 6, 16, 0)
        result = clock.clock_stop(path, line=line, at=stop_at)
        assert result.description == closed_description
        task_file = parser.parse_file(path)
        closed = [
            entry.description
            for owner in clock.walk_owners(task_file)
            for entry in owner.clocks
            if not entry.is_open()
        ]
        assert closed == [closed_description]
        assert len(clock.list_open_clocks(task_file)) == 3

    def test_event_clock_keeps_its_heading_depth(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = tmp_path / "events.task.md"
        path.write_text(_EVENTS, encoding="utf-8")
        clock.clock_stop(path, line=6, at=_utc(2025, 7, 6, 16, 0))
        lines = path.read_text(encoding="utf-8").splitlines()
        assert lines[5].startswith("#### CLOCK: ")
        assert lines[5].endswith(" Breakout clock")

    def test_the_single_open_clock_of_an_event_closes_without_line(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = tmp_path / "event.task.md"
        path.write_text(
            "# EVENT [2025-07-06T12:00:00Z--2025-07-06T13:00:00Z] Talk\n"
            "## CLOCK: [2025-07-06T12:00:00Z]-- Listening\n",
            encoding="utf-8",
        )
        stop_at = _utc(2025, 7, 6, 13, 0)
        result = clock.clock_stop(path, at=stop_at)
        assert result.description == "Listening"
        event = parser.parse_file(path).events[0]
        assert event.clocks[0].end == stop_at

    def test_line_in_an_event_with_no_open_clock_around_raises(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = tmp_path / "events.task.md"
        path.write_text(_EVENTS, encoding="utf-8")
        with pytest.raises(clock.NoOpenSessionError, match="event 'Empty'"):
            clock.clock_stop(path, line=12)

    def test_line_with_no_open_clock_around_raises(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = tmp_path / "nested.task.md"
        path.write_text(
            _NESTED + "# TODO Lonely\n## TODO Lonely child\n",
            encoding="utf-8",
        )
        with pytest.raises(clock.NoOpenSessionError, match="Lonely child"):
            clock.clock_stop(path, line=14)

    def test_uses_default_config_and_at_when_omitted(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        clock.clock_start(path, line=1)
        result = clock.clock_stop(path)
        assert result.end is not None
        assert result.end.tzinfo is not None


# ---------------------------------------------------------------------------
# list_open_clocks
# ---------------------------------------------------------------------------


class TestListOpenClocks:
    def test_empty_when_nothing_open(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        assert clock.list_open_clocks(task_file) == []

    def test_finds_open_sessions_in_document_order(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        task_file = parser.parse_file(path)
        open_sessions = clock.list_open_clocks(task_file)
        assert [task.title for task, _ in open_sessions] == [
            "Write the parser",
        ]

    def test_finds_open_sessions_in_nested_tasks(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("nested.task.md", tmp_path)
        clock.clock_start(
            path,
            task_title="Document the CLI",
            now=_utc(2025, 7, 6, 9, 0),
        )
        task_file = parser.parse_file(path)
        open_sessions = clock.list_open_clocks(task_file)
        assert [task.title for task, _ in open_sessions] == [
            "Document the CLI",
        ]

    def test_finds_open_sessions_of_events(self) -> None:
        task_file = parser.parse_string(_EVENTS)
        open_sessions = clock.list_open_clocks(task_file)
        assert [
            (owner.title, entry.description) for owner, entry in open_sessions
        ] == [
            ("Meeting", "Meeting clock"),
            ("Breakout", "Breakout clock"),
            ("Follow-up", "Follow-up clock"),
            ("Standalone", "Standalone clock"),
        ]


# ---------------------------------------------------------------------------
# clock_status
# ---------------------------------------------------------------------------


class TestClockStatus:
    def test_file_wide_open(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        task_file = parser.parse_file(path)
        assert clock.clock_status(task_file) == 0

    def test_file_wide_closed(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        assert clock.clock_status(task_file) == 1

    def test_specific_task_open(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        task_file = parser.parse_file(path)
        assert clock.clock_status(task_file, line=1) == 0

    def test_specific_task_closed(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        task_file = parser.parse_file(path)
        assert clock.clock_status(task_file, line=15) == 1

    def test_specific_line_task_not_found(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        task_file = parser.parse_file(path)
        assert clock.clock_status(task_file, line=9999) == 2

    @pytest.mark.parametrize(
        ("line", "code"),
        [
            (3, 0),  # Inwards: the grandchild's open clock.
            (7, 0),  # Outwards: the parent's open clock.
            (14, 1),  # Nothing open in or around the lonely child.
        ],
    )
    def test_line_uses_the_stop_search(
        self, tmp_path: pathlib.Path, line: int, code: int
    ) -> None:
        path = tmp_path / "nested.task.md"
        path.write_text(
            _NESTED + "# TODO Lonely\n## TODO Lonely child\n",
            encoding="utf-8",
        )
        assert clock.clock_status(parser.parse_file(path), line=line) == code

    def test_file_wide_open_with_only_an_event_clock(self) -> None:
        task_file = parser.parse_string(
            "# EVENT [2025-07-06T12:00:00Z--2025-07-06T13:00:00Z] Talk\n"
            "## CLOCK: [2025-07-06T12:00:00Z]--\n"
        )
        assert clock.clock_status(task_file) == 0

    @pytest.mark.parametrize(
        ("line", "code"),
        [
            (3, 0),  # The event's own open clock.
            (9, 0),  # Outwards from an event to its task.
            (10, 0),  # A top-level event's open clock.
            (12, 1),  # Nothing open in or around the empty event.
        ],
    )
    def test_line_reports_open_clocks_of_events(
        self, line: int, code: int
    ) -> None:
        task_file = parser.parse_string(_EVENTS)
        assert clock.clock_status(task_file, line=line) == code

    def test_line_in_a_closed_clock_is_closed(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = tmp_path / "two-open.task.md"
        path.write_text(_TWO_OPEN, encoding="utf-8")
        task_file = parser.parse_file(
            path, config=parser.ParseConfig(strict=False)
        )
        assert clock.clock_status(task_file, line=4) == 1


# ---------------------------------------------------------------------------
# CLI integration
# ---------------------------------------------------------------------------


class TestCliClock:
    def test_start_and_stop_round_trip(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        exit_code = clock.main(
            ["clock", "start", str(path), "--line", "1", "--note", "cli"],
        )
        assert exit_code == 0
        assert "started clock" in capsys.readouterr().out

        exit_code = clock.main(["clock", "stop", str(path)])
        assert exit_code == 0
        assert "stopped clock" in capsys.readouterr().out

        task_file = parser.parse_file(path)
        assert not task_file.tasks[0].clocks[0].is_open()

    def test_start_by_task_title(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        exit_code = clock.main(
            ["clock", "start", str(path), "--task-title", "Add logging"],
        )
        assert exit_code == 0
        task_file = parser.parse_file(path)
        add_logging = next(
            t for t in task_file.walk() if t.title == "Add logging"
        )
        assert add_logging.clocks[-1].is_open()

    def test_start_already_open_strict_error(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        exit_code = clock.main(
            [
                "clock",
                "start",
                str(path),
                "--task-title",
                "Write the parser",
            ],
        )
        assert exit_code == 1
        assert "already has an open" in capsys.readouterr().err

    def test_stop_ambiguous_lists_sessions_and_exits_2(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        clock.main(
            ["clock", "start", str(path), "--task-title", "Add logging"],
        )
        capsys.readouterr()
        exit_code = clock.main(["clock", "stop", str(path)])
        assert exit_code == 2
        stderr = capsys.readouterr().err
        assert "Write the parser" in stderr
        assert "Add logging" in stderr

    def test_stop_no_open_session_error(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        exit_code = clock.main(["clock", "stop", str(path)])
        assert exit_code == 1
        assert "no open CLOCK" in capsys.readouterr().err

    def test_stop_with_explicit_time(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        clock.main(["clock", "start", str(path), "--line", "1"])
        capsys.readouterr()
        exit_code = clock.main(
            [
                "clock",
                "stop",
                str(path),
                "--time",
                "2025-07-06T18:00:00+00:00",
            ],
        )
        assert exit_code == 0
        task_file = parser.parse_file(path)
        assert task_file.tasks[0].clocks[0].end == _utc(2025, 7, 6, 18, 0)

    def test_stop_invalid_time_argument(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        with pytest.raises(SystemExit) as exc_info:
            clock.main(
                ["clock", "stop", str(path), "--time", "not-a-datetime"],
            )
        assert exc_info.value.code != 0

    def test_stop_time_without_timezone_is_rejected(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        with pytest.raises(SystemExit):
            clock.main(
                [
                    "clock",
                    "stop",
                    str(path),
                    "--time",
                    "2025-07-06T18:00:00",
                ],
            )

    def test_list_open_outputs_json(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        exit_code = clock.main(["clock", "list-open", str(path)])
        assert exit_code == 0

        payload = json.loads(capsys.readouterr().out)
        assert payload[0]["task"] == "Write the parser"
        assert "line" in payload[0]
        assert "start" in payload[0]

    def test_list_open_outputs_event_clocks(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = tmp_path / "events.task.md"
        path.write_text(_EVENTS, encoding="utf-8")
        exit_code = clock.main(["clock", "list-open", str(path)])
        assert exit_code == 0
        payload = json.loads(capsys.readouterr().out)
        assert [(entry["task"], entry["line"]) for entry in payload] == [
            ("Project > Meeting", 3),
            ("Project > Meeting > Breakout", 6),
            ("Project > Follow-up", 8),
            ("Standalone", 11),
        ]

    def test_status_open(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _copy_fixture("clocked.task.md", tmp_path)
        exit_code = clock.main(["clock", "status", str(path), "--line", "1"])
        assert exit_code == 0
        assert capsys.readouterr().out.strip() == "open"

    def test_status_closed(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        exit_code = clock.main(["clock", "status", str(path)])
        assert exit_code == 1
        assert capsys.readouterr().out.strip() == "closed"

    def test_status_task_not_found(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        exit_code = clock.main(
            ["clock", "status", str(path), "--line", "9999"],
        )
        assert exit_code == 2
        assert capsys.readouterr().out.strip() == "task not found"

    def test_lenient_flag_threaded_through(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = tmp_path / "stray.task.md"
        path.write_text("# TODO A\nsome text\n# Notes\nfree text\n")
        exit_code = clock.main(
            ["clock", "start", str(path), "--line", "1", "--lenient"],
        )
        assert exit_code == 0

    def test_clock_with_no_subcommand_errors(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = clock.main(["clock"])
        assert exit_code == 1
        assert "choose a subcommand" in capsys.readouterr().err

    def test_nonexistent_file_start(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        missing = tmp_path / "missing.task.md"
        exit_code = clock.main(
            ["clock", "start", str(missing), "--line", "1"]
        )
        assert exit_code == 1
        assert "No such file" in capsys.readouterr().err

    def test_nonexistent_file_list_open(self, tmp_path: pathlib.Path) -> None:
        missing = tmp_path / "missing.task.md"
        exit_code = clock.main(["clock", "list-open", str(missing)])
        assert exit_code == 1

    def test_nonexistent_file_status(self, tmp_path: pathlib.Path) -> None:
        missing = tmp_path / "missing.task.md"
        exit_code = clock.main(["clock", "status", str(missing)])
        assert exit_code == 1

    def test_list_open_strict_parse_error(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        bad_file = tmp_path / "bad.task.md"
        bad_file.write_text("# todo lowercase status\n")
        exit_code = clock.main(["clock", "list-open", str(bad_file)])
        assert exit_code == 1
        assert "taskmd clock list-open:" in capsys.readouterr().err

    def test_status_strict_parse_error(self, tmp_path: pathlib.Path) -> None:
        bad_file = tmp_path / "bad.task.md"
        bad_file.write_text("# todo lowercase status\n")
        exit_code = clock.main(["clock", "status", str(bad_file)])
        assert exit_code == 1

    def test_task_title_not_found_via_cli(
        self, tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        exit_code = clock.main(
            ["clock", "start", str(path), "--task-title", "Nope"],
        )
        assert exit_code == 1
        assert "no task titled" in capsys.readouterr().err

    def test_line_and_task_title_mutually_exclusive(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        with pytest.raises(SystemExit):
            clock.main(
                [
                    "clock",
                    "start",
                    str(path),
                    "--line",
                    "1",
                    "--task-title",
                    "x",
                ],
            )

    def test_start_requires_a_locator(self, tmp_path: pathlib.Path) -> None:
        path = _copy_fixture("basic.task.md", tmp_path)
        with pytest.raises(SystemExit):
            clock.main(["clock", "start", str(path)])
