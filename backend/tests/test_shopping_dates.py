import datetime as dt

import pytest

from backend.app.services import shopping
from backend.app.services.auth import AuthError

CLOCK = dt.datetime(2026, 10, 31, 16, 59, 59, tzinfo=dt.timezone.utc)


@pytest.mark.parametrize("day", ["0001-01-01", "2020-02-29", "2026-10-31", "9999-12-31"])
def test_planned_dates_unrestricted(day):
    assert shopping.validate_purchase_date(day, now=CLOCK) == dt.date.fromisoformat(day)


@pytest.mark.parametrize("day", ["0001-01-01", "2020-02-29", "2026-10-31"])
def test_actual_past_and_today_allowed(day):
    assert shopping.validate_purchase_date(day, actual=True, now=CLOCK) == dt.date.fromisoformat(
        day
    )


@pytest.mark.parametrize(
    "day",
    [
        None,
        "",
        "2026-02-29",
        "2026-13-01",
        "20261031",
        "2026-W44-6",
        "2026-10-31T00:00:00",
        123,
        dt.datetime(2026, 10, 31),
    ],
)
def test_invalid_calendar_dates(day):
    with pytest.raises(AuthError) as error:
        shopping.validate_purchase_date(day, now=CLOCK)
    assert error.value.status == 422


def test_vietnam_midnight_boundary():
    with pytest.raises(AuthError) as error:
        shopping.validate_purchase_date("2026-11-01", actual=True, now=CLOCK)
    assert error.value.code == "INVALID_ACTUAL_DATE"
    midnight = CLOCK + dt.timedelta(seconds=1)
    assert shopping.validate_purchase_date("2026-11-01", actual=True, now=midnight) == dt.date(
        2026, 11, 1
    )


def test_clock_offset_does_not_change_result():
    instant = CLOCK.astimezone(dt.timezone(dt.timedelta(hours=-8)))
    assert shopping.validate_purchase_date("2026-10-31", actual=True, now=instant) == dt.date(
        2026, 10, 31
    )
    with pytest.raises(AuthError):
        shopping.validate_purchase_date("2026-11-01", actual=True, now=instant)


def test_backend_actual_rejects_before_database_access():
    with pytest.raises(AuthError) as error:
        shopping.actual(None, 1, 1, 0, "9999-12-31")
    assert error.value.code == "INVALID_ACTUAL_DATE"


def test_planned_date_is_not_part_of_create_contract():
    from pydantic import ValidationError

    from backend.app.routers.shopping import Create

    with pytest.raises(ValidationError):
        Create(maThucDon=1, tenDot="Đợt mua", meals=[1], ngayDuKienMua="2026-11-01")
