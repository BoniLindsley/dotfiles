#!/usr/bin/env python3

# Standard libraries.
import datetime

from typing import List

# External dependencies.
import pytest

# Internal modules.
from bonipy35.taskmd import errors
from bonipy35.taskmd import recur


def _dt(
    year: int, month: int, day: int, hour: int = 0, minute: int = 0
) -> datetime.datetime:
    return datetime.datetime(
        year, month, day, hour, minute, tzinfo=datetime.timezone.utc
    )


class TestParseRule:
    def test_daily(self) -> None:
        rule = recur.parse_rule("+1d")
        assert rule.prefix == "+"
        assert rule.interval == 1
        assert rule.unit == "d"
        assert rule.weekdays == []
        assert rule.until is None
        assert rule.raw == "+1d"

    def test_fixed_cadence_weekly_with_weekdays(self) -> None:
        rule = recur.parse_rule("++1w MON,WED")
        assert rule.prefix == "++"
        assert rule.unit == "w"
        assert rule.weekdays == ["MON", "WED"]

    def test_catch_up_prefix(self) -> None:
        rule = recur.parse_rule(".+1d")
        assert rule.prefix == ".+"

    def test_nth_weekday_of_month(self) -> None:
        rule = recur.parse_rule("++1m 2MON")
        assert rule.unit == "m"
        assert rule.weekdays == ["2MON"]

    def test_last_weekday_of_month_with_until(self) -> None:
        rule = recur.parse_rule("+1m -1FRI @2026-12-31")
        assert rule.weekdays == ["-1FRI"]
        assert rule.until == datetime.date(2026, 12, 31)

    def test_annual(self) -> None:
        rule = recur.parse_rule("++1y")
        assert rule.unit == "y"

    def test_multi_digit_interval(self) -> None:
        rule = recur.parse_rule("+12d")
        assert rule.interval == 12

    def test_bare_weekday_valid_for_weekly(self) -> None:
        rule = recur.parse_rule("+2w FRI")
        assert rule.weekdays == ["FRI"]

    def test_malformed_rule_raises(self) -> None:
        with pytest.raises(errors.RecurParseError):
            recur.parse_rule("bogus")

    def test_zero_interval_raises(self) -> None:
        with pytest.raises(errors.RecurParseError):
            recur.parse_rule("+0d")

    def test_comma_list_requires_weekly_unit(self) -> None:
        with pytest.raises(errors.RecurParseError):
            recur.parse_rule("+1m MON,WED")

    def test_nth_weekday_requires_monthly_unit(self) -> None:
        with pytest.raises(errors.RecurParseError):
            recur.parse_rule("+1w 2MON")

    def test_bare_weekday_requires_weekly_unit(self) -> None:
        with pytest.raises(errors.RecurParseError):
            recur.parse_rule("+1m MON")

    def test_invalid_weekday_name_raises(self) -> None:
        with pytest.raises(errors.RecurParseError):
            recur.parse_rule("+1w XYZ")

    def test_invalid_comma_weekday_name_raises(self) -> None:
        with pytest.raises(errors.RecurParseError):
            recur.parse_rule("+1w MON,XYZ")

    def test_error_includes_line_number(self) -> None:
        with pytest.raises(errors.RecurParseError) as excinfo:
            recur.parse_rule("bogus", line_number=7)
        assert excinfo.value.line_number == 7


class TestExpand:
    def test_no_weekdays_daily(self) -> None:
        rule = recur.parse_rule("+1d")
        anchor = _dt(2025, 1, 1, 10)
        result = recur.expand(
            rule, anchor, _dt(2025, 1, 1, 0), _dt(2025, 1, 4, 23)
        )
        assert result == [
            _dt(2025, 1, 1, 10),
            _dt(2025, 1, 2, 10),
            _dt(2025, 1, 3, 10),
            _dt(2025, 1, 4, 10),
        ]

    def test_weekly_with_weekday_list(self) -> None:
        # 2025-09-01 is a Monday.
        rule = recur.parse_rule("+1w MON,WED")
        anchor = _dt(2025, 9, 1, 10)
        result = recur.expand(rule, anchor, _dt(2025, 9, 1), _dt(2025, 9, 14))
        assert result == [
            _dt(2025, 9, 1, 10),
            _dt(2025, 9, 3, 10),
            _dt(2025, 9, 8, 10),
            _dt(2025, 9, 10, 10),
        ]

    def test_monthly_nth_weekday(self) -> None:
        rule = recur.parse_rule("++1m 2MON")
        anchor = _dt(2025, 9, 8, 10)  # second Monday of September 2025.
        result = recur.expand(
            rule, anchor, _dt(2025, 9, 1), _dt(2025, 11, 30)
        )
        assert result == [
            _dt(2025, 9, 8, 10),
            _dt(2025, 10, 13, 10),
            _dt(2025, 11, 10, 10),
        ]

    def test_monthly_last_friday_with_until(self) -> None:
        rule = recur.parse_rule("+1m -1FRI @2025-11-01")
        anchor = _dt(2025, 9, 26, 10)  # last Friday of September 2025.
        result = recur.expand(
            rule, anchor, _dt(2025, 9, 1), _dt(2025, 12, 31)
        )
        assert result == [
            _dt(2025, 9, 26, 10),
            _dt(2025, 10, 31, 10),
        ]

    def test_monthly_without_weekday_uses_day_of_month(self) -> None:
        rule = recur.parse_rule("++1m")
        anchor = _dt(2025, 1, 15, 9)
        result = recur.expand(rule, anchor, _dt(2025, 1, 1), _dt(2025, 3, 31))
        assert result == [
            _dt(2025, 1, 15, 9),
            _dt(2025, 2, 15, 9),
            _dt(2025, 3, 15, 9),
        ]

    def test_yearly(self) -> None:
        rule = recur.parse_rule("++1y")
        anchor = _dt(2024, 6, 9, 9)
        result = recur.expand(
            rule, anchor, _dt(2024, 1, 1), _dt(2026, 12, 31)
        )
        assert result == [
            _dt(2024, 6, 9, 9),
            _dt(2025, 6, 9, 9),
            _dt(2026, 6, 9, 9),
        ]

    def test_window_excludes_out_of_range_occurrences(self) -> None:
        rule = recur.parse_rule("+1d")
        anchor = _dt(2025, 1, 10, 10)
        result = recur.expand(rule, anchor, _dt(2025, 1, 1), _dt(2025, 1, 5))
        assert not result


class TestFirstOccurrence:
    def test_at_or_after_start(self) -> None:
        rule = recur.parse_rule("+1w MON,WED")
        anchor = _dt(2025, 9, 1, 10)  # A Monday.
        assert recur.first_occurrence(rule, anchor, _dt(2025, 9, 3, 10)) == (
            _dt(2025, 9, 3, 10)
        )
        assert recur.first_occurrence(
            rule, anchor, _dt(2025, 9, 3, 10, 1)
        ) == _dt(2025, 9, 8, 10)

    def test_not_before_anchor(self) -> None:
        rule = recur.parse_rule("+1d")
        anchor = _dt(2025, 9, 1, 10)
        assert recur.first_occurrence(rule, anchor, _dt(2025, 1, 1)) == (
            anchor
        )

    def test_ignores_until(self) -> None:
        rule = recur.parse_rule("+1d @2025-09-01")
        anchor = _dt(2025, 9, 1, 10)
        assert recur.first_occurrence(rule, anchor, _dt(2025, 9, 2)) == (
            _dt(2025, 9, 2, 10)
        )

    def test_none_within_horizon(self) -> None:
        # Every fourth February from 2025 has no 29th, so no fifth Monday.
        rule = recur.parse_rule("+48m 5MON")
        anchor = _dt(2025, 2, 3, 10)
        assert (
            recur.first_occurrence(
                rule, anchor, _dt(2025, 3, 1), horizon_days=3000
            )
            is None
        )


class TestUnrollForClock:
    # 2025-09-01 is a Monday; the clock starts near the fourth occurrence.
    @pytest.mark.parametrize(
        "raw,occurrences,anchor",
        [
            (
                "+1w",
                [_dt(2025, 9, day, 10) for day in (1, 8, 15, 22)],
                _dt(2025, 9, 29, 10),
            ),
            ("++1w", [_dt(2025, 9, 22, 10)], _dt(2025, 9, 29, 10)),
            # Nearer the 29th than the 15th.
            ("++2w", [_dt(2025, 9, 29, 10)], _dt(2025, 10, 13, 10)),
            ("++1w MON,WED", [_dt(2025, 9, 22, 10)], _dt(2025, 9, 24, 10)),
            (
                "+1w @2025-09-08",
                [_dt(2025, 9, day, 10) for day in (1, 8)],
                _dt(2025, 9, 15, 10),
            ),
        ],
    )
    def test_prefix(
        self,
        raw: str,
        occurrences: List[datetime.datetime],
        anchor: datetime.datetime,
    ) -> None:
        unrolling = recur.unroll_for_clock(
            recur.parse_rule(raw), _dt(2025, 9, 1, 10), _dt(2025, 9, 23, 9)
        )
        assert unrolling.occurrences == occurrences
        assert unrolling.anchor == anchor

    @pytest.mark.parametrize(
        "clock_start,occurrence",
        [
            (_dt(2025, 9, 1, 22), _dt(2025, 9, 1, 10)),
            (_dt(2025, 9, 1, 22, 1), _dt(2025, 9, 2, 10)),
            (_dt(2025, 8, 1), _dt(2025, 9, 1, 10)),
        ],
    )
    def test_nearest_occurrence_earlier_on_tie(
        self, clock_start: datetime.datetime, occurrence: datetime.datetime
    ) -> None:
        unrolling = recur.unroll_for_clock(
            recur.parse_rule("++1d"), _dt(2025, 9, 1, 10), clock_start
        )
        assert unrolling.occurrences == [occurrence]

    @pytest.mark.parametrize(
        "raw,anchor,clock_start,new_anchor",
        [
            (
                ".+2d",
                _dt(2025, 9, 1, 10),
                _dt(2025, 9, 3, 18),
                _dt(2025, 9, 5, 10),
            ),
            # Restarts a week after the clock, skipping that Monday.
            (
                ".+1w MON,WED",
                _dt(2025, 9, 1, 10),
                _dt(2025, 9, 3, 11),
                _dt(2025, 9, 10, 10),
            ),
            (
                ".+1m",
                _dt(2025, 1, 15, 9),
                _dt(2025, 1, 20, 9),
                _dt(2025, 2, 20, 9),
            ),
            # February lacks the 31st, so its date is skipped, not shifted.
            (
                ".+1m",
                _dt(2025, 1, 31, 9),
                _dt(2025, 1, 31, 9),
                _dt(2025, 3, 31, 9),
            ),
            (
                ".+1y",
                _dt(2024, 2, 29, 9),
                _dt(2024, 2, 29, 9),
                _dt(2028, 2, 29, 9),
            ),
            (
                ".+1y",
                _dt(2024, 6, 9, 9),
                _dt(2024, 6, 9, 9),
                _dt(2025, 6, 9, 9),
            ),
        ],
    )
    def test_dot_plus_restarts_from_clock(
        self,
        raw: str,
        anchor: datetime.datetime,
        clock_start: datetime.datetime,
        new_anchor: datetime.datetime,
    ) -> None:
        unrolling = recur.unroll_for_clock(
            recur.parse_rule(raw), anchor, clock_start
        )
        assert len(unrolling.occurrences) == 1
        assert unrolling.anchor == new_anchor

    def test_anchor_moves_past_until(self) -> None:
        unrolling = recur.unroll_for_clock(
            recur.parse_rule("+1d @2025-09-02"),
            _dt(2025, 9, 1, 10),
            _dt(2025, 9, 10),
        )
        assert unrolling.occurrences == [
            _dt(2025, 9, 1, 10),
            _dt(2025, 9, 2, 10),
        ]
        assert unrolling.anchor == _dt(2025, 9, 3, 10)

    def test_nothing_left_after_until(self) -> None:
        anchor = _dt(2025, 9, 3, 10)
        unrolling = recur.unroll_for_clock(
            recur.parse_rule("+1d @2025-09-02"), anchor, _dt(2025, 9, 10)
        )
        assert not unrolling.occurrences
        assert unrolling.anchor == anchor

    def test_no_later_occurrence_within_horizon(self) -> None:
        unrolling = recur.unroll_for_clock(
            recur.parse_rule("++48m 1MON"),
            _dt(2025, 2, 3, 10),
            _dt(2025, 2, 4),
            horizon_days=30,
        )
        assert unrolling.occurrences == [_dt(2025, 2, 3, 10)]
        assert unrolling.anchor is None


class TestUnrollUntil:
    @pytest.mark.parametrize("raw", ["+1w", "++1w", ".+1w"])
    def test_every_prefix_unrolls_through_the_date(self, raw: str) -> None:
        unrolling = recur.unroll_until(
            recur.parse_rule(raw), _dt(2025, 9, 1, 10), _dt(2025, 9, 15, 10)
        )
        assert unrolling.occurrences == [
            _dt(2025, 9, 1, 10),
            _dt(2025, 9, 8, 10),
            _dt(2025, 9, 15, 10),
        ]
        assert unrolling.anchor == _dt(2025, 9, 22, 10)

    def test_date_before_anchor_unrolls_nothing(self) -> None:
        anchor = _dt(2025, 9, 1, 10)
        unrolling = recur.unroll_until(
            recur.parse_rule("+1w"), anchor, _dt(2025, 8, 1)
        )
        assert not unrolling.occurrences
        assert unrolling.anchor == anchor
