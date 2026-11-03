import datetime as dt

import pytest

from backend.app.services.auth import AuthError
from backend.app.services.report_period import period

NOW = dt.datetime(2026, 10, 31, 17, 30, tzinfo=dt.timezone.utc)


def test_default_uses_vietnam_month_and_today():
    p = period(now=NOW)
    assert (p.first, p.last) == (dt.date(2026, 11, 1), dt.date(2026, 11, 1))
    assert p.utc_first == dt.datetime(2026, 10, 31, 17)
    assert p.utc_after_last == dt.datetime(2026, 11, 1, 17)


def test_inclusive_dates_use_exclusive_next_day_utc():
    p = period("2024-02-28", "2024-02-29", now=NOW)
    assert p.utc_first == dt.datetime(2024, 2, 27, 17)
    assert p.utc_after_last == dt.datetime(2024, 2, 29, 17)
    assert p.utc_first <= dt.datetime(2024, 2, 29, 16, 59, 59) < p.utc_after_last
    assert not p.utc_first <= dt.datetime(2024, 2, 29, 17) < p.utc_after_last


@pytest.mark.parametrize(
    "first,last",
    [
        (None, "2026-11-01"),
        ("2026-11-01", None),
        ("2026-11-02", "2026-11-01"),
        ("2026-11-01", "2026-11-02"),
        ("2023-02-29", "2023-03-01"),
        ("2026-1-01", "2026-01-02"),
        ("20260101", "2026-01-02"),
        ("", ""),
        (True, "2026-01-01"),
        (dt.datetime(2026, 1, 1), "2026-01-02"),
    ],
)
def test_invalid_dates_are_not_applied(first, last):
    with pytest.raises(AuthError) as error:
        period(first, last, now=NOW)
    assert error.value.status == 422


def test_no_arbitrary_lookback_limit():
    p = period("0001-01-01", "2026-11-01", now=NOW)
    assert p.first == dt.date.min
    assert p.utc_first == dt.datetime.min


def test_clock_requires_timezone():
    with pytest.raises(ValueError):
        period(now=dt.datetime(2026, 11, 1))
