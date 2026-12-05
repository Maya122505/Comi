import datetime as dt

import pytest
from pydantic import TypeAdapter, ValidationError

from backend.app.khach.xac_thuc.dinh_tuyen import LoginBody
from backend.app.sinh_vien.de_xuat_mon.dinh_tuyen import Submit
from backend.app.sinh_vien.ho_so.dinh_tuyen import Diet
from backend.app.sinh_vien.lap_thuc_don.dinh_tuyen import Generate
from backend.app.validation import BIGINT_MAX, Id, calendar_date_input


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "1", BIGINT_MAX + 1])
def test_body_identifiers_match_sql_bigint_without_coercion(value):
    with pytest.raises(ValidationError):
        TypeAdapter(Id).validate_python(value)


@pytest.mark.parametrize("value", [1, BIGINT_MAX])
def test_body_bigint_boundaries_are_accepted(value):
    assert TypeAdapter(Id).validate_python(value) == value


@pytest.mark.parametrize(
    "value",
    [0, True, 86400, dt.datetime(2026, 11, 5), "2026-11-05T00:00:00Z", "20261105", "2026-02-30"],
)
def test_calendar_date_does_not_accept_epoch_or_datetime(value):
    with pytest.raises(ValueError):
        calendar_date_input(value)


def test_calendar_dates_keep_full_database_domain():
    for value in ("0001-01-01", "9999-12-31", "2024-02-29"):
        assert Diet(cheDoAn="CHAY_LINH_HOAT", ngayAnChay=[value]).ngayAnChay == [
            dt.date.fromisoformat(value)
        ]


def test_generator_rejects_timestamp_start_and_meal_date():
    for start, date in [(0, "2026-11-05"), ("2026-11-05", 0)]:
        with pytest.raises(ValidationError):
            Generate(start=start, meals=[{"date": date, "loaiBua": "TRUA"}])


@pytest.mark.parametrize("field", ["tenMon", "huongDanCheBien"])
def test_recipe_strings_reject_lone_surrogates(field):
    data = dict(
        tenMon="Canh",
        huongDanCheBien="Nấu chín",
        loaiChayMan="CHAY",
        buaAn=["TRUA"],
        dungCu=[1],
        ingredients=[{"maNguyenLieu": "NL1", "maDonVi": 1, "soLuong": "1"}],
    )
    with pytest.raises(ValidationError):
        Submit(**data | {field: "invalid\ud800"})


def test_password_surrogate_rejected_without_hashing_or_database():
    with pytest.raises(ValidationError):
        LoginBody(email="user@example.invalid", password="invalid\ud800")


def test_valid_vietnamese_text_is_preserved():
    data = dict(
        tenMon="Đậu phụ",
        huongDanCheBien="Rửa sạch, nấu chín.",
        loaiChayMan="CHAY",
        buaAn=["TRUA"],
        dungCu=[1],
        ingredients=[{"maNguyenLieu": "NL1", "maDonVi": 1, "soLuong": "1"}],
    )
    assert Submit(**data).tenMon == "Đậu phụ"
