"""Recurring Vietnam lunar defaults and explicit date exceptions."""

import datetime as dt

import pytest
from lunar_vn import solar_to_lunar
from pydantic import ValidationError

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.ho_so import dich_vu as profile
from backend.app.sinh_vien.ho_so.dinh_tuyen import Diet
from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning


def flexible(**kw):
    return {"cheDoAn": "CHAY_LINH_HOAT", "ngayAnChay": [], "ngayKhongAnChay": []} | kw


@pytest.mark.parametrize(
    "day,expected",
    [("2024-02-10", True), ("2024-02-24", True), ("2024-02-11", False), ("2025-01-29", True)],
)
def test_default_lunar_days(day, expected):
    assert profile.DichVuHoSo.la_ngay_an_chay(flexible(), day) == expected


def test_negative_override_only_for_that_solar_date():
    p = flexible(ngayKhongAnChay=["2024-02-24"])
    assert not profile.DichVuHoSo.la_ngay_an_chay(p, "2024-02-24")
    assert profile.DichVuHoSo.la_ngay_an_chay(p, "2024-03-24")


def test_extra_nondefault_day():
    assert profile.DichVuHoSo.la_ngay_an_chay(flexible(ngayAnChay=["2024-02-11"]), "2024-02-11")


def test_leap_lunar_month_defaults():
    day = dt.date(2023, 3, 22)
    lunar = solar_to_lunar(day, time_zone=7)
    assert lunar.leap and lunar.day == 1
    assert profile.DichVuHoSo.la_ngay_an_chay(flexible(), day)
    assert profile.DichVuHoSo.la_ngay_an_chay(flexible(), day + dt.timedelta(days=14))


def test_other_diets_unchanged():
    assert not profile.DichVuHoSo.la_ngay_an_chay({"cheDoAn": "AN_MAN"}, "2024-02-10")
    assert profile.DichVuHoSo.la_ngay_an_chay({"cheDoAn": "CHAY_TRUONG"}, "2024-02-11")


def test_empty_explicit_dates_valid_and_overlap_rejected():
    assert Diet(cheDoAn="CHAY_LINH_HOAT").ngayAnChay == []
    with pytest.raises(ValidationError):
        Diet(cheDoAn="CHAY_LINH_HOAT", ngayAnChay=["2024-02-24"], ngayKhongAnChay=["2024-02-24"])


def test_out_of_range_requires_explicit_choice():
    with pytest.raises(auth.AuthError):
        profile.DichVuHoSo.la_ngay_an_chay(flexible(), "2200-01-01")
    assert profile.DichVuHoSo.la_ngay_an_chay(flexible(ngayAnChay=["2200-01-01"]), "2200-01-01")
    assert not profile.DichVuHoSo.la_ngay_an_chay(
        flexible(ngayKhongAnChay=["2200-01-01"]), "2200-01-01"
    )


def test_generator_uses_defaults_without_opening_calendar():
    ctx = {
        "profile": flexible(),
        "templates": {
            1: {"maMon": 1, "cost": 1, "loaiChayMan": "MAN", "meals": ["TRUA"]},
            2: {"maMon": 2, "cost": 2, "loaiChayMan": "CHAY", "meals": ["TRUA"]},
        },
    }
    meal = {"date": "2024-02-24", "loaiBua": "TRUA"}
    assert [v["maMon"] for v in planning.DichVuLapThucDon.mon_hop_le(ctx, meal)] == [2]
    ctx["profile"]["ngayKhongAnChay"] = ["2024-02-24"]
    assert [v["maMon"] for v in planning.DichVuLapThucDon.mon_hop_le(ctx, meal)] == [1, 2]
