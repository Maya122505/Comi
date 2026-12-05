"""Approved daily budget: exact integer allocation and all planning entry points."""

import datetime as dt
from decimal import Decimal
from unittest.mock import Mock

import pytest

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning


def context(budget=700, prices=(40, 120)):
    return {
        "budget": Decimal(budget),
        "profile": {"cheDoAn": "AN_MAN"},
        "profileBasis": {"budget": str(budget)},
        "templates": {
            i: {
                "maMon": i,
                "maPhienBan": i,
                "tenMon": str(i),
                "loaiChayMan": "MAN",
                "loaiMon": ["CANH", "KHO", "XAO", "LUOC_HAP"][i - 1],
                "meals": {"SANG", "TRUA", "TOI"},
                "cost": Decimal(cost),
                "leaves": [],
            }
            for i, cost in enumerate(prices, 1)
        },
    }


def prepare(monkeypatch, ctx):
    monkeypatch.setattr(planning.DichVuLapThucDon, "tao_ngu_canh", lambda *a: ctx)
    monkeypatch.setattr(planning.menus.DichVuThucDon, "khoa_tai_khoan", lambda *a: None)
    monkeypatch.setattr(planning.DichVuLapThucDon, "kiem_tra_ngay_bat_dau", lambda start: start)


@pytest.mark.parametrize(("own_cost", "expected"), [(90, 2), (101, 1)])
def test_preview_prefers_own_recipe_only_if_it_fits_daily_budget(monkeypatch, own_cost, expected):
    ctx = context(prices=(40, own_cost))
    ctx["ownRecipeDishes"] = {2}
    ctx["favoriteDishes"] = {1}
    prepare(monkeypatch, ctx)
    start = dt.date(2026, 11, 9)
    requested = [{"date": start, "loaiBua": "TRUA", "count": 1}]
    result = planning.DichVuLapThucDon(None).xem_truoc(1, start, requested)
    assert result["meals"][0]["dishes"][0]["maMon"] == expected


@pytest.mark.parametrize(
    "weekly,daily",
    [
        (500000, 71428),
        (700000, 100000),
        (6, 0),
        (7, 1),
        (1, 0),
        (9999999999999999, 1428571428571428),
    ],
)
def test_floor_daily(weekly, daily):
    assert planning.DichVuLapThucDon.ngan_sach_ngay(weekly) == daily


@pytest.mark.parametrize(("candidate_cost", "expected"), [(55, 3), (65, 2)])
def test_reuse_lunch_ingredients_only_within_budget(candidate_cost, expected):
    ctx = context(prices=(40, 40, candidate_cost))
    ctx["reusableIngredients"] = {"tofu", "carrot"}
    for vid, ingredient in enumerate(("tofu", "carrot", "tofu"), 1):
        ctx["templates"][vid]["leaves"] = [{"maNguyenLieu": ingredient}]
    meals = [
        {"date": "2026-11-09", "loaiBua": "TRUA", "count": 1, "versions": [1]},
        {"date": "2026-11-09", "loaiBua": "TOI", "count": 1, "versions": [2]},
    ]
    planning.DichVuLapThucDon.uu_tien_nguyen_lieu_bua_trua(
        ctx, meals, [[], [ctx["templates"][3]]], float("inf")
    )
    assert meals[0]["versions"] == [1]
    assert meals[1]["versions"] == [expected]


def test_daily_sum_all_meals_no_transfers():
    ctx = context()
    meals = [{"date": "2026-11-09", "versions": [1, 1]}, {"date": "2026-11-09", "versions": [1]}]
    assert not planning.DichVuLapThucDon.trong_ngan_sach_ngay(ctx, meals)
    assert planning.DichVuLapThucDon.trong_ngan_sach_ngay(
        ctx, [{"date": "2026-11-09", "versions": [1]}, {"date": "2026-11-10", "versions": [1]}]
    )


def test_account_eatout_does_not_change_other_cooked_meals(monkeypatch):
    ctx = context(prices=(300,))
    ctx["profile"]["soNguoiAn"] = 3
    ctx["templates"][1]["leaves"] = [
        {
            "maNguyenLieu": "ingredient",
            "soLuongChot": Decimal(3),
            "heSoNguon": Decimal(1),
            "donGiaChot": Decimal(100),
            "heSoQuyDoiChot": Decimal(1),
            "thanhTienChot": Decimal(300),
        }
    ]
    ctx["eatOutMeals"] = [{"ngayAn": "2026-11-09", "loaiBua": "TRUA", "chiPhi": 500}]
    meal = {"date": "2026-11-09", "loaiBua": "TOI", "count": 1, "versions": [1]}
    monkeypatch.setattr(planning.rice_side.ComKem, "chi_phi", lambda *_: Decimal(0))
    assert ctx["templates"][1]["cost"] == 300
    assert planning.DichVuLapThucDon.chi_phi_theo_ngay(ctx, [meal]) == {"2026-11-09": Decimal(300)}
    preview = planning.DichVuLapThucDon.du_lieu_xem_truoc(ctx, 1, dt.date(2026, 11, 9), [meal])
    assert preview["meals"][0]["dishes"][0]["chiPhi"] == "300"


def test_preview_falls_back_when_unique_week_breaks_daily_cap(monkeypatch):
    ctx = context()
    prepare(monkeypatch, ctx)
    requested = [
        {"date": dt.date(2026, 11, 9), "loaiBua": "SANG", "count": 1},
        {"date": dt.date(2026, 11, 10), "loaiBua": "SANG", "count": 1},
    ]
    result = planning.DichVuLapThucDon(None).xem_truoc(1, dt.date(2026, 11, 9), requested)
    assert result["nganSachNgay"] == "100"
    assert result["duToanTheoNgay"] == {"2026-11-09": "40", "2026-11-10": "40"}


def test_daily_infeasible_even_when_week_suffices(monkeypatch):
    ctx = context(prices=(60, 70))
    prepare(monkeypatch, ctx)
    with pytest.raises(auth.AuthError) as error:
        planning.DichVuLapThucDon(None).xem_truoc(
            1, dt.date(2026, 11, 9), [{"date": dt.date(2026, 11, 9), "loaiBua": "SANG", "count": 2}]
        )
    assert error.value.code == "DAILY_BUDGET_EXCEEDED"
    assert "09/11/2026" in error.value.message
    assert "130đ" in error.value.message
    assert "100đ/ngày" in error.value.message
    assert "30đ" in error.value.message
    assert "cơm kèm" in error.value.message


def test_reserve_future_meals_in_same_day(monkeypatch):
    ctx = context(prices=(40, 70, 20, 30))
    prepare(monkeypatch, ctx)
    ctx["templates"][1]["meals"] = {"SANG"}
    ctx["templates"][2]["meals"] = {"TRUA"}
    ctx["templates"][3]["meals"] = {"TRUA"}
    ctx["templates"][4]["meals"] = {"TOI"}
    result = planning.DichVuLapThucDon(None).xem_truoc(
        1,
        dt.date(2026, 11, 9),
        [
            {"date": dt.date(2026, 11, 9), "loaiBua": kind, "count": 1}
            for kind in ["SANG", "TRUA", "TOI"]
        ],
    )
    assert result["duToanTheoNgay"] == {"2026-11-09": "90"}


def test_swap_filters_daily_over_budget(monkeypatch):
    ctx = context(prices=(40, 70, 90))
    meals = [
        {"date": "2026-11-09", "loaiBua": "SANG", "count": 1, "versions": [1]},
        {"date": "2026-11-09", "loaiBua": "TRUA", "count": 1, "versions": [1]},
    ]
    monkeypatch.setattr(
        planning.DichVuLapThucDon,
        "kiem_tra_ban_chon",
        lambda *a: (ctx, dt.date(2026, 11, 9), meals),
    )
    assert planning.DichVuLapThucDon(None).mon_thay_the(1, "proof", 0, 0)[3] == []
    with pytest.raises(auth.AuthError):
        planning.DichVuLapThucDon(None).doi_mon(1, "proof", 0, 0, 2)


def test_signed_preview_over_daily_cap_cannot_confirm(monkeypatch):
    ctx = context()
    prepare(monkeypatch, ctx)
    meals = [{"date": "2026-11-09", "loaiBua": "SANG", "count": 1, "versions": [2]}]
    proof = planning.DichVuLapThucDon.ma_hoa(
        {
            "account": 1,
            "start": "2026-11-09",
            "meals": meals,
            "basis": planning.DichVuLapThucDon.co_so_tinh(ctx, meals),
        }
    )
    cn = Mock()
    with pytest.raises(auth.AuthError):
        planning.DichVuLapThucDon(cn).xac_nhan(1, proof)
    cn.execute.assert_not_called()


def test_daily_boundary_is_accepted(monkeypatch):
    ctx = context(prices=(100,))
    prepare(monkeypatch, ctx)
    result = planning.DichVuLapThucDon(None).xem_truoc(
        1, dt.date(2026, 11, 9), [{"date": dt.date(2026, 11, 9), "loaiBua": "TOI", "count": 1}]
    )
    assert result["duToanTheoNgay"] == {"2026-11-09": "100"}


def test_eatout_spends_only_the_budget_of_its_date(monkeypatch):
    ctx = {"templates": {1: {"cost": Decimal(80000)}}}
    ctx["budget"] = Decimal(660000)
    ctx["eatOutTotal"] = Decimal(40000)
    ctx["eatOutMeals"] = [{"ngayAn": "2026-11-09", "chiPhi": 40000}]
    monkeypatch.setattr(planning.rice_side.ComKem, "chi_phi", lambda *_: Decimal(0))
    meal = {"date": "2026-11-09", "versions": [1]}
    assert planning.DichVuLapThucDon.gioi_han_tong_ngay(ctx) == 100000
    assert planning.DichVuLapThucDon.ngan_sach_ngay_con_lai(ctx, "2026-11-09") == 60000
    assert not planning.DichVuLapThucDon.trong_ngan_sach_ngay(ctx, [meal])
    assert planning.DichVuLapThucDon.trong_ngan_sach_ngay(ctx, [meal | {"date": "2026-11-10"}])


def test_daily_cap_applies_even_on_a_day_with_only_eatout():
    ctx = {
        "budget": Decimal(599999),
        "eatOutTotal": Decimal(100001),
        "eatOutMeals": [{"ngayAn": "2026-11-09", "chiPhi": 100001}],
    }
    assert not planning.DichVuLapThucDon.trong_ngan_sach_ngay(ctx, [])


def test_preview_reserves_eatout_on_its_date_only(monkeypatch):
    start = dt.date(2026, 11, 9)
    next_day = start + dt.timedelta(days=1)
    entries = [{"ngayAn": start.isoformat(), "loaiBua": "SANG", "chiPhi": 50, "ghiChu": None}]
    prepare(monkeypatch, context(prices=(70,)))
    monkeypatch.setattr(planning.DichVuLapThucDon, "nhap_an_ngoai", lambda *_: (entries, []))
    meal = {"date": start, "loaiBua": "TOI", "count": 1}
    with pytest.raises(auth.AuthError, match="DAILY_BUDGET_EXCEEDED"):
        planning.DichVuLapThucDon(None).xem_truoc(1, start, [meal], eat_out_meals=entries)
    prepare(monkeypatch, context(prices=(70,)))
    preview = planning.DichVuLapThucDon(None).xem_truoc(
        1, start, [meal | {"date": next_day}], eat_out_meals=entries
    )
    assert preview["nganSach"] == "650"
    assert preview["nganSachNgay"] == "100"
    assert preview["duToanTheoNgay"] == {next_day.isoformat(): "70"}
