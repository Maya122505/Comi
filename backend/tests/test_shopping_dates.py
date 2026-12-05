import datetime as dt

import pytest

from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.sinh_vien.di_cho import dich_vu as shopping

CLOCK = dt.datetime(2026, 10, 31, 16, 59, 59, tzinfo=dt.timezone.utc)


@pytest.mark.parametrize("day", ["0001-01-01", "2020-02-29", "2026-10-31", "9999-12-31"])
def test_planned_dates_unrestricted(day):
    assert shopping.DichVuDiCho.kiem_tra_ngay_mua(
        day, thoi_diem_hien_tai=CLOCK
    ) == dt.date.fromisoformat(day)


@pytest.mark.parametrize("day", ["0001-01-01", "2020-02-29", "2026-10-31"])
def test_actual_past_and_today_allowed(day):
    assert shopping.DichVuDiCho.kiem_tra_ngay_mua(
        day, thuc_te=True, thoi_diem_hien_tai=CLOCK
    ) == dt.date.fromisoformat(day)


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
        shopping.DichVuDiCho.kiem_tra_ngay_mua(day, thoi_diem_hien_tai=CLOCK)
    assert error.value.status == 422


def test_vietnam_midnight_boundary():
    with pytest.raises(AuthError) as error:
        shopping.DichVuDiCho.kiem_tra_ngay_mua("2026-11-01", thuc_te=True, thoi_diem_hien_tai=CLOCK)
    assert error.value.code == "INVALID_ACTUAL_DATE"
    midnight = CLOCK + dt.timedelta(seconds=1)
    assert shopping.DichVuDiCho.kiem_tra_ngay_mua(
        "2026-11-01", thuc_te=True, thoi_diem_hien_tai=midnight
    ) == dt.date(2026, 11, 1)


def test_clock_offset_does_not_change_result():
    instant = CLOCK.astimezone(dt.timezone(dt.timedelta(hours=-8)))
    assert shopping.DichVuDiCho.kiem_tra_ngay_mua(
        "2026-10-31", thuc_te=True, thoi_diem_hien_tai=instant
    ) == dt.date(2026, 10, 31)
    with pytest.raises(AuthError):
        shopping.DichVuDiCho.kiem_tra_ngay_mua(
            "2026-11-01", thuc_te=True, thoi_diem_hien_tai=instant
        )


def test_backend_actual_rejects_before_database_access():
    with pytest.raises(AuthError) as error:
        shopping.DichVuDiCho(None).ghi_thuc_chi(1, 1, 0, "9999-12-31")
    assert error.value.code == "INVALID_ACTUAL_DATE"


def test_planned_date_is_not_part_of_create_contract():
    from pydantic import ValidationError

    from backend.app.sinh_vien.di_cho.dinh_tuyen import Create

    with pytest.raises(ValidationError):
        Create(maThucDon=1, tenDot="Đợt mua", meals=[1], ngayDuKienMua="2026-11-01")
