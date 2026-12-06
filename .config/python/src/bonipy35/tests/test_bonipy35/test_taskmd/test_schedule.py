#!/usr/bin/env python3

# Standard libraries.
import datetime
import json
import pathlib

# Internal modules.
from bonipy35.taskmd import model
from bonipy35.taskmd import parser
from bonipy35.taskmd import schedule


def _utc(
    year: int, month: int, day: int, hour: int = 0, minute: int = 0
) -> datetime.datetime:
    return datetime.datetime(
        year, month, day, hour, minute, tzinfo=datetime.timezone.utc
    )


_PLUS_TWO = datetime.timezone(datetime.timedelta(hours=2))


def _parse(text: str) -> model.TaskFile:
    return parser.parse_string(text)


_TOP_LEVEL_EVENT = (
    "# EVENT [2025-09-01T10:00+00:00--2025-09-01T11:00+00:00 RECUR +1w] "
    "Sprint planning :meeting:\n"
    "### CLOCK: [2025-09-01T10:08+00:00]--[2025-09-01T10:52+00:00]\n"
)

_TASK_NESTED_EVENT = (
    "# TODO Implement the parser :core:\n"
    "## EVENT [2025-09-01T10:30+00:00--2025-09-01T12:00+00:00] "
    "Overlapping meeting :meeting:\n"
)


class TestIterEvents:
    def test_top_level_event_has_own_tags(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT)
        matches = list(schedule.iter_events(task_file))
        assert len(matches) == 1
        assert matches[0].tags == ["meeting"]
        assert matches[0].task is None

    def test_task_nested_event_inherits_task_tags(self) -> None:
        task_file = _parse(_TASK_NESTED_EVENT)
        matches = list(schedule.iter_events(task_file))
        assert len(matches) == 1
        assert matches[0].tags == ["core", "meeting"]
        assert matches[0].task is not None
        assert matches[0].task.title == "Implement the parser"

    def test_sub_events_are_included(self) -> None:
        task_file = _parse(
            "# EVENT [2025-09-01T10:00+00:00--2025-09-01T11:00+00:00] "
            "Sprint planning :meeting:\n"
            "## EVENT [2025-09-01T10:00+00:00--2025-09-01T10:15+00:00] "
            "Velocity review :agenda:\n"
        )
        matches = list(schedule.iter_events(task_file))
        assert len(matches) == 2
        assert matches[1].tags == ["meeting", "agenda"]


class TestMatchesEventFilter:
    def test_none_filter_matches_everything(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT)
        match = list(schedule.iter_events(task_file))[0]
        assert schedule.matches_event_filter(match, None)

    def test_tag_filter(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT)
        match = list(schedule.iter_events(task_file))[0]
        assert schedule.matches_event_filter(
            match, schedule.ScheduleFilter(tags=["meeting"])
        )
        assert not schedule.matches_event_filter(
            match, schedule.ScheduleFilter(tags=["nonexistent"])
        )

    def test_status_filter_requires_a_task(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT)
        match = list(schedule.iter_events(task_file))[0]
        assert not schedule.matches_event_filter(
            match, schedule.ScheduleFilter(statuses=[model.Status.TODO])
        )

    def test_status_filter_checks_task_status(self) -> None:
        task_file = _parse(_TASK_NESTED_EVENT)
        match = list(schedule.iter_events(task_file))[0]
        assert schedule.matches_event_filter(
            match, schedule.ScheduleFilter(statuses=[model.Status.TODO])
        )
        assert not schedule.matches_event_filter(
            match, schedule.ScheduleFilter(statuses=[model.Status.DONE])
        )

    def test_no_inherited_tags_uses_own_tags_only(self) -> None:
        task_file = _parse(_TASK_NESTED_EVENT)
        match = list(schedule.iter_events(task_file))[0]
        filter_ = schedule.ScheduleFilter(
            tags=["core"], include_inherited_tags=False
        )
        assert not schedule.matches_event_filter(match, filter_)


class TestCollectOccurrences:
    def test_recurring_event_expands_within_window(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT)
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 9, 1), _utc(2025, 9, 15, 23)
        )
        assert len(occurrences) == 3
        assert occurrences[0].is_anchor
        assert not occurrences[1].is_anchor

    def test_filter_excludes_non_matching_events(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT)
        occurrences = schedule.collect_occurrences(
            [task_file],
            _utc(2025, 9, 1),
            _utc(2025, 9, 15),
            schedule.ScheduleFilter(tags=["nonexistent"]),
        )
        assert not occurrences


class TestFormatDivergence:
    def test_no_clocks_returns_none(self) -> None:
        event = model.Event(
            level=1,
            scheduled_start=_utc(2025, 9, 1, 10),
            scheduled_end=_utc(2025, 9, 1, 11),
            title="e",
        )
        assert schedule.format_divergence(event) is None

    def test_late_and_short(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT)
        event = task_file.events[0]
        divergence = schedule.format_divergence(event)
        assert divergence == "[+8m late, -8m short]"

    def test_exact_match_returns_none(self) -> None:
        event = model.Event(
            level=1,
            scheduled_start=_utc(2025, 9, 1, 10),
            scheduled_end=_utc(2025, 9, 1, 11),
            title="e",
            clocks=[
                model.ClockEntry(
                    start=_utc(2025, 9, 1, 10),
                    end=_utc(2025, 9, 1, 11),
                    description="",
                    work_notes="",
                )
            ],
        )
        assert schedule.format_divergence(event) is None


class TestRenderAgenda:
    def test_empty(self) -> None:
        assert schedule.render_agenda_text([]) == "(no events in range)"

    def test_text_groups_by_day_and_marks_recurring(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT)
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 9, 1), _utc(2025, 9, 8, 23)
        )
        text = schedule.render_agenda_text(occurrences)
        assert "Mon 2025-09-01" in text
        assert "Mon 2025-09-08" in text
        assert "(recurring)" in text
        assert "late" not in text

    def test_divergence_shown_for_non_recurring_events(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT.replace(" RECUR +1w]", "]"))
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 9, 1), _utc(2025, 9, 8, 23)
        )
        text = schedule.render_agenda_text(occurrences)
        assert "[+8m late, -8m short]" in text
        payload = json.loads(schedule.render_agenda_json(occurrences))
        assert payload[0]["divergence"] == "[+8m late, -8m short]"

    def test_text_shows_local_times(self) -> None:
        task_file = _parse(
            "# EVENT [2025-03-31T10:00+01:00--2025-03-31T11:00+01:00]"
            " Standup\n"
            "# EVENT [2025-03-31T23:30Z--2025-04-01T00:30Z] Late\n"
        )
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 3, 31), _utc(2025, 4, 1, 23)
        )
        text = schedule.render_agenda_text(
            occurrences, local_timezone=_PLUS_TWO
        )
        assert text.splitlines() == [
            "Mon 2025-03-31",
            "  11:00\u201312:00  Standup",
            "",
            "Tue 2025-04-01",
            "  01:30\u201302:30  Late",
        ]

    def test_local_recurring_event_keeps_its_time_across_dst(
        self,
    ) -> None:
        task_file = parser.parse_string(
            "# EVENT [2025-03-17T10:00--2025-03-17T11:00 RECUR +1w]"
            " Standup\n",
            config=parser.ParseConfig(local_timezone=_PLUS_TWO),
        )
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 3, 17), _utc(2025, 4, 7, 23)
        )
        text = schedule.render_agenda_text(
            occurrences, local_timezone=_PLUS_TWO
        )
        assert [line for line in text.splitlines() if "Standup" in line] == [
            "  10:00\u201311:00  Standup"
        ] + ["  10:00\u201311:00  Standup (recurring)"] * 3

    def test_json_keeps_stored_offsets(self) -> None:
        task_file = _parse(
            "# EVENT [2025-03-31T10:00+01:00--2025-03-31T11:00+01:00] S\n"
        )
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 3, 31), _utc(2025, 3, 31, 23)
        )
        payload = json.loads(schedule.render_agenda_json(occurrences))
        assert payload[0]["start"] == "2025-03-31T10:00:00+01:00"

    def test_json_round_trips(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT)
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 9, 1), _utc(2025, 9, 8)
        )
        payload = json.loads(schedule.render_agenda_json(occurrences))
        assert payload[0]["title"] == "Sprint planning"
        assert payload[0]["recurring"] is False
        assert payload[0]["divergence"] is None


class TestFindConflicts:
    def test_overlapping_events_reported(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT + _TASK_NESTED_EVENT)
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 9, 1), _utc(2025, 9, 1, 23)
        )
        conflicts = schedule.find_conflicts(occurrences)
        assert len(conflicts) == 1
        assert conflicts[0].overlap == datetime.timedelta(minutes=30)

    def test_render_text_and_json(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT + _TASK_NESTED_EVENT)
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 9, 1), _utc(2025, 9, 1, 23)
        )
        conflicts = schedule.find_conflicts(occurrences)
        assert "overlaps" in schedule.render_conflicts_text(conflicts)
        payload = json.loads(schedule.render_conflicts_json(conflicts))
        assert len(payload) == 1

    def test_render_text_in_local_time(self) -> None:
        task_file = _parse(
            "# EVENT [2025-03-31T10:00+01:00--2025-03-31T11:00+01:00] A\n"
            "# EVENT [2025-03-31T10:30+01:00--2025-03-31T11:30+01:00] B\n"
        )
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 3, 31), _utc(2025, 3, 31, 23)
        )
        text = schedule.render_conflicts_text(
            schedule.find_conflicts(occurrences), local_timezone=_PLUS_TWO
        )
        assert text == (
            "A (2025-03-31T11:00+02:00--2025-03-31T12:00+02:00)"
            " overlaps B (2025-03-31T11:30+02:00--2025-03-31T12:30+02:00)"
            " by 30m"
        )

    def test_no_conflicts(self) -> None:
        assert schedule.render_conflicts_text([]) == "(no conflicts in range)"

    def test_nested_events_do_not_conflict_with_ancestors(self) -> None:
        task_file = _parse(
            "# EVENT [2025-09-01T09:00Z--2025-09-01T12:00Z] Workshop\n"
            "## EVENT [2025-09-01T09:00Z--2025-09-01T10:00Z] Session\n"
            "### EVENT [2025-09-01T09:00Z--2025-09-01T09:30Z] Talk\n"
        )
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 9, 1), _utc(2025, 9, 1, 23)
        )
        assert not schedule.find_conflicts(occurrences)

    def test_nested_event_does_not_conflict_with_recurring_parent(
        self,
    ) -> None:
        task_file = _parse(
            "# EVENT [2025-09-01T09:00Z--2025-09-01T12:00Z RECUR +1d]"
            " Workshop\n"
            "## EVENT [2025-09-02T09:00Z--2025-09-02T10:00Z] Session\n"
        )
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 9, 1), _utc(2025, 9, 3)
        )
        assert not schedule.find_conflicts(occurrences)

    def test_sibling_nested_events_conflict(self) -> None:
        task_file = _parse(
            "# EVENT [2025-09-01T09:00Z--2025-09-01T12:00Z] Workshop\n"
            "## EVENT [2025-09-01T09:00Z--2025-09-01T10:00Z] Session 1\n"
            "## EVENT [2025-09-01T09:30Z--2025-09-01T10:30Z] Session 2\n"
        )
        occurrences = schedule.collect_occurrences(
            [task_file], _utc(2025, 9, 1), _utc(2025, 9, 1, 23)
        )
        conflicts = schedule.find_conflicts(occurrences)
        assert [
            (conflict.first.event.title, conflict.second.event.title)
            for conflict in conflicts
        ] == [("Session 1", "Session 2")]


class TestSummarize:
    def test_group_by_tag(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT)
        groups = schedule.summarize(
            [task_file],
            _utc(2025, 9, 1),
            _utc(2025, 9, 15, 23),
            group_by="tag",
        ).groups
        assert groups["meeting"].count == 3
        assert groups["meeting"].actual == datetime.timedelta(minutes=44)

    def test_group_by_task(self) -> None:
        task_file = _parse(_TASK_NESTED_EVENT)
        groups = schedule.summarize(
            [task_file],
            _utc(2025, 9, 1),
            _utc(2025, 9, 2),
            group_by="task",
        ).groups
        assert "Implement the parser" in groups

    def test_group_by_day_and_week(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT)
        by_day = schedule.summarize(
            [task_file],
            _utc(2025, 9, 1),
            _utc(2025, 9, 15),
            group_by="day",
        ).groups
        assert "2025-09-01" in by_day
        by_week = schedule.summarize(
            [task_file],
            _utc(2025, 9, 1),
            _utc(2025, 9, 15),
            group_by="week",
        ).groups
        assert any("-W" in key for key in by_week)

    def test_untagged_events_grouped_together(self) -> None:
        task_file = _parse(
            "# EVENT [2025-09-01T10:00+00:00--2025-09-01T11:00+00:00] "
            "No tags\n"
        )
        groups = schedule.summarize(
            [task_file], _utc(2025, 9, 1), _utc(2025, 9, 2)
        ).groups
        assert "(untagged)" in groups

    def test_render_text_and_json(self) -> None:
        task_file = _parse(_TOP_LEVEL_EVENT)
        summary = schedule.summarize(
            [task_file], _utc(2025, 9, 1), _utc(2025, 9, 15)
        )
        text = schedule.render_summary_text(summary)
        assert "Total:" in text
        payload = json.loads(schedule.render_summary_json(summary))
        assert "meeting" in payload

    def test_recurring_clock_counts_outside_the_anchor(self) -> None:
        task_file = _parse(
            "# EVENT [2025-01-01T09:00Z--2025-01-01T10:00Z RECUR +1d] Standup\n"
            "## CLOCK: [2025-01-05T09:00Z]--[2025-01-05T10:00Z]\n"
        )
        summary = schedule.summarize(
            [task_file],
            _utc(2025, 1, 5),
            _utc(2025, 1, 5, 23),
            group_by="day",
        )
        row = summary.groups["2025-01-05"]
        assert (row.count, row.scheduled, row.actual) == (
            1,
            datetime.timedelta(hours=1),
            datetime.timedelta(hours=1),
        )

    def test_clocks_are_clipped_to_the_window(self) -> None:
        task_file = _parse(
            "# EVENT [2025-01-05T09:00Z--2025-01-05T10:00Z] E\n"
            "## CLOCK: [2025-01-04T23:00Z]--[2025-01-05T01:00Z]\n"
            "## CLOCK: [2025-01-05T23:30Z]--[2025-01-06T00:30Z]\n"
            "## CLOCK: [2025-01-07T09:00Z]--[2025-01-07T10:00Z]\n"
            "## CLOCK: [2025-01-05T12:00Z]--\n"
        )
        summary = schedule.summarize(
            [task_file],
            _utc(2025, 1, 5),
            datetime.datetime.combine(
                datetime.date(2025, 1, 5), datetime.time.max
            ).replace(tzinfo=datetime.timezone.utc),
        )
        assert summary.total.actual == datetime.timedelta(minutes=90)

    def test_clocks_are_split_at_midnight_in_local_time(self) -> None:
        task_file = _parse(
            "# EVENT [2025-01-05T07:00Z--2025-01-05T08:00Z] E\n"
            "## CLOCK: [2025-01-05T21:00Z]--[2025-01-06T23:00Z]\n"
        )
        groups = schedule.summarize(
            [task_file],
            _utc(2025, 1, 1),
            _utc(2025, 1, 31),
            group_by="day",
            local_timezone=_PLUS_TWO,
        ).groups
        assert [
            (key, groups[key].count, groups[key].actual)
            for key in sorted(groups)
        ] == [
            ("2025-01-05", 1, datetime.timedelta(hours=1)),
            ("2025-01-06", 0, datetime.timedelta(hours=24)),
            ("2025-01-07", 0, datetime.timedelta(hours=1)),
        ]

    def test_occurrences_group_by_local_day(self) -> None:
        task_file = _parse(
            "# EVENT [2025-01-05T23:00Z--2025-01-05T23:30Z] Late\n"
        )
        groups = schedule.summarize(
            [task_file],
            _utc(2025, 1, 1),
            _utc(2025, 1, 31),
            group_by="day",
            local_timezone=_PLUS_TWO,
        ).groups
        assert sorted(groups) == ["2025-01-06"]

    def test_render_empty(self) -> None:
        assert (
            schedule.render_summary_text(schedule.Summary())
            == "(no events in range)"
        )

    def test_total_counts_a_multi_tag_occurrence_once(self) -> None:
        task_file = _parse(
            "# EVENT [2025-09-01T10:00+00:00--2025-09-01T11:00+00:00] "
            "Sync :a:b:\n"
            "### CLOCK: [2025-09-01T10:00+00:00]--[2025-09-01T10:30+00:00]\n"
        )
        summary = schedule.summarize(
            [task_file], _utc(2025, 9, 1), _utc(2025, 9, 2), group_by="tag"
        )
        assert sorted(summary.groups) == ["a", "b"]
        assert [
            (row.count, row.scheduled, row.actual)
            for row in [
                summary.groups["a"],
                summary.groups["b"],
                summary.total,
            ]
        ] == [
            (1, datetime.timedelta(hours=1), datetime.timedelta(minutes=30))
        ] * 3
        total_line = schedule.render_summary_text(summary).splitlines()[-1]
        assert total_line.split() == [
            "Total:",
            "1",
            "events",
            "1h",
            "00m",
            "scheduled",
            "30m",
            "actual",
            "-30m",
            "total",
        ]


class TestCli:
    def test_show_end_to_end(self, tmp_path: pathlib.Path) -> None:
        path = tmp_path / "notes.task.md"
        path.write_text(_TOP_LEVEL_EVENT, encoding="utf-8")
        exit_code = schedule.main(
            [
                "cli",
                "show",
                str(path),
                "--from",
                "2025-09-01",
                "--to",
                "2025-09-15",
            ]
        )
        assert exit_code == 0

    def test_conflicts_end_to_end_exit_code(
        self, tmp_path: pathlib.Path
    ) -> None:
        path = tmp_path / "notes.task.md"
        path.write_text(
            _TOP_LEVEL_EVENT + _TASK_NESTED_EVENT, encoding="utf-8"
        )
        exit_code = schedule.main(
            [
                "cli",
                "conflicts",
                str(path),
                "--from",
                "2025-09-01",
                "--to",
                "2025-09-02",
            ]
        )
        assert exit_code == 2

    def test_summary_end_to_end(self, tmp_path: pathlib.Path) -> None:
        path = tmp_path / "notes.task.md"
        path.write_text(_TOP_LEVEL_EVENT, encoding="utf-8")
        exit_code = schedule.main(
            [
                "cli",
                "summary",
                str(path),
                "--from",
                "2025-09-01",
                "--to",
                "2025-09-15",
                "--format",
                "json",
            ]
        )
        assert exit_code == 0

    def test_no_subcommand(self) -> None:
        assert schedule.main(["cli"]) == 1

    def test_missing_input(self) -> None:
        assert schedule.main(["cli", "show"]) == 1

    def test_missing_file(self, tmp_path: pathlib.Path) -> None:
        missing = tmp_path / "missing.task.md"
        assert schedule.main(["cli", "show", str(missing)]) == 1
