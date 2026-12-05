import copy
import datetime as dt
from decimal import Decimal

import pytest

from backend.app.dung_chung.com_kem import com_kem as rice_side
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning
from backend.app.sinh_vien.lap_thuc_don.dinh_tuyen import Meal


def context():
    return dict(
        budget=Decimal(70000),
        profile={"cheDoAn": "AN_MAN", "soNguoiAn": 3},
        profileBasis={"people": 3},
        templates={
            1: dict(
                maMon=1,
                maPhienBan=1,
                tenMon="Fixture",
                loaiChayMan="MAN",
                loaiMon="XAO",
                meals=["TRUA"],
                cost=Decimal(1000),
                leaves=[],
            )
        },
        riceTemplates={
            2: dict(
                maMon=2,
                maPhienBan=2,
                leaves=[
                    dict(
                        maNguyenLieu="rice",
                        soLuongChot=Decimal(250),
                        heSoNguon=Decimal(1),
                        donGiaChot=Decimal(15000),
                        heSoQuyDoiChot=Decimal(1000),
                    )
                ],
            )
        },
    )


@pytest.mark.parametrize(
    "value", ["0", "-1", True, False, "NaN", "Infinity", "", 0.5, "0.0000001", "1000000000000"]
)
def test_invalid_rice_request(value):
    with pytest.raises(auth.AuthError) as e:
        Meal(date="2026-11-09", loaiBua="TRUA", riceTins=value)
    assert e.value.status == 422


def test_no_rice_default_and_precise_string_request():
    assert Meal(date="2026-11-09", loaiBua="TRUA").riceTins is None
    assert Meal(date="2026-11-09", loaiBua="TRUA", riceTins="0.5").riceTins == Decimal(".5")


def test_rice_snapshot_not_scaled_by_group_or_mutating_context():
    ctx = context()
    original = copy.deepcopy(ctx)
    result = rice_side.ComKem.thanh_phan(ctx, dict(riceTins=".5", riceVersion=2))
    assert result["leaves"][0]["soLuongChot"] == 125
    assert result["cost"] == 1875
    assert ctx == original


def test_eating_out_on_another_meal_does_not_change_rice_portion():
    ctx = context()
    ctx["eatOutMeals"] = [{"ngayAn": "2026-11-09", "loaiBua": "TRUA", "chiPhi": 1000}]
    result = rice_side.ComKem.thanh_phan(
        ctx, dict(date="2026-11-09", loaiBua="TOI", riceTins="1", riceVersion=2)
    )
    assert Decimal(result["grams"]) == 250
    assert result["cost"] == 3750


def test_missing_rice_method_does_not_silently_drop_rice():
    with pytest.raises(auth.AuthError) as e:
        rice_side.ComKem.thanh_phan(context(), dict(riceTins="1", riceVersion=999))
    assert e.value.code == "RICE_UNAVAILABLE"


def test_rice_cost_storage_overflow_is_validation_error():
    ctx = context()
    ctx["riceTemplates"][2]["leaves"][0]["donGiaChot"] = Decimal("9999999999999999")
    with pytest.raises(auth.AuthError) as e:
        rice_side.ComKem.thanh_phan(ctx, dict(riceTins="1000", riceVersion=2))
    assert e.value.code == "RICE_COST_RANGE"


def test_daily_budget_and_public_preview_include_rice():
    ctx = context()
    meals = [
        dict(date="2026-11-09", loaiBua="TRUA", count=1, versions=[1], riceTins=".5", riceVersion=2)
    ]
    assert planning.DichVuLapThucDon.chi_phi_theo_ngay(ctx, meals) == {"2026-11-09": Decimal(2875)}
    result = planning.DichVuLapThucDon.du_lieu_xem_truoc(ctx, 1, dt.date(2026, 11, 9), meals)
    assert Decimal(result["tongDuToan"]) == 2875
    assert len(result["meals"][0]["dishes"]) == 1
    ctx["budget"] = Decimal(14000)
    assert not planning.DichVuLapThucDon.trong_ngan_sach_ngay(ctx, meals)


def test_rice_basis_changes_when_quantity_or_price_changes():
    ctx = context()
    meals = [dict(date="2026-11-09", versions=[1], riceTins=".5", riceVersion=2)]
    initial = planning.DichVuLapThucDon.co_so_tinh(ctx, meals)
    meals[0]["riceTins"] = "1"
    assert initial != planning.DichVuLapThucDon.co_so_tinh(ctx, meals)
    meals[0]["riceTins"] = ".5"
    ctx["riceTemplates"][2]["leaves"][0]["donGiaChot"] = Decimal(20000)
    assert initial != planning.DichVuLapThucDon.co_so_tinh(ctx, meals)


def test_rice_in_pantry_reduces_preview_but_eating_out_still_counts():
    ctx = context()
    ctx.update(
        pantryIngredients={"rice"},
        budget=Decimal(13000),
        eatOutTotal=Decimal(1000),
        eatOutMeals=[{"ngayAn": "2026-11-09", "chiPhi": 1000}],
    )
    day = dt.date(2026, 11, 9)
    meals = [
        dict(
            date=day.isoformat(),
            loaiBua="TRUA",
            count=1,
            versions=[1],
            riceTins=".5",
            riceVersion=2,
        )
    ]
    assert planning.DichVuLapThucDon.trong_ngan_sach_ngay(ctx, meals)
    result = planning.DichVuLapThucDon.du_lieu_xem_truoc(ctx, 1, day, meals)
    assert result["tongDuToan"] == "1000"
    assert result["meals"][0]["rice"]["chiPhi"] == "0"
    assert Decimal(result["meals"][0]["rice"]["grams"]) == 125
    ctx["eatOutMeals"][0]["chiPhi"] = 1001
    assert not planning.DichVuLapThucDon.trong_ngan_sach_ngay(ctx, meals)


def auto_context(monkeypatch, budget=70000, rice=True):
    ctx = context()
    ctx["budget"] = Decimal(budget)
    ctx["templates"][3] = ctx["templates"][1] | {
        "maMon": 3,
        "maPhienBan": 3,
        "loaiMon": "MON_TINH_BOT",
        "cost": Decimal(1500),
    }
    ctx["templates"][4] = ctx["templates"][1] | {
        "maMon": 4,
        "maPhienBan": 4,
        "loaiMon": "MON_NUOC",
        "cost": Decimal(1600),
    }
    if not rice:
        ctx["riceTemplates"] = {}
    monkeypatch.setattr(planning.DichVuLapThucDon, "tao_ngu_canh", lambda *a: ctx)
    monkeypatch.setattr(planning.DichVuLapThucDon, "kiem_tra_ngay_bat_dau", lambda d: d)
    monkeypatch.setattr(planning.menus.DichVuThucDon, "khoa_tai_khoan", lambda *a: None)
    monkeypatch.setattr(rice_side.ComKem, "danh_sach_ma", lambda: [{"maMon": 2}])
    return ctx


@pytest.mark.parametrize("kind", ["MON_TINH_BOT", "MON_NUOC"])
def test_staple_suppresses_rice_without_rice_tools(monkeypatch, kind):
    auto_context(monkeypatch, rice=False)
    result = planning.DichVuLapThucDon(None).xem_truoc(
        1,
        dt.date(2026, 11, 9),
        [dict(date=dt.date(2026, 11, 9), loaiBua="TRUA", count=1, types=[kind], riceTins="1")],
    )
    assert result["meals"][0]["rice"] is None
    assert result["meals"][0]["riceSkippedForStaple"]
    assert Decimal(result["tongDuToan"]) == Decimal(result["meals"][0]["dishes"][0]["chiPhi"])


def test_staple_not_rejected_by_unnecessary_rice_reservation(monkeypatch):
    auto_context(monkeypatch, budget=14000)
    result = planning.DichVuLapThucDon(None).xem_truoc(
        1,
        dt.date(2026, 11, 9),
        [dict(date=dt.date(2026, 11, 9), loaiBua="TRUA", count=1, riceTins="1")],
    )
    assert result["meals"][0]["rice"] is None
    assert Decimal(result["tongDuToan"]) <= 2000


def test_nonstaple_keeps_requested_rice(monkeypatch):
    auto_context(monkeypatch)
    result = planning.DichVuLapThucDon(None).xem_truoc(
        1,
        dt.date(2026, 11, 9),
        [dict(date=dt.date(2026, 11, 9), loaiBua="TRUA", count=1, types=["XAO"], riceTins="1")],
    )
    assert Decimal(result["meals"][0]["rice"]["grams"]) == 250
    assert Decimal(result["tongDuToan"]) == 4750


def test_mixed_meal_with_one_staple_does_not_add_rice(monkeypatch):
    auto_context(monkeypatch)
    result = planning.DichVuLapThucDon(None).xem_truoc(
        1,
        dt.date(2026, 11, 9),
        [
            dict(
                date=dt.date(2026, 11, 9),
                loaiBua="TRUA",
                count=2,
                types=["XAO", "MON_TINH_BOT"],
                riceTins="1",
            )
        ],
    )
    assert len(result["meals"][0]["dishes"]) == 2
    assert result["meals"][0]["rice"] is None


def test_swap_staple_removes_rice_and_swap_back_restores_preference(monkeypatch):
    ctx = auto_context(monkeypatch)
    start = dt.date(2026, 11, 9)
    original = planning.DichVuLapThucDon.du_lieu_xem_truoc(
        ctx,
        1,
        start,
        [
            dict(
                date=start.isoformat(),
                loaiBua="TRUA",
                count=1,
                versions=[1],
                riceTins="1",
                riceVersion=2,
            )
        ],
    )
    swapped = planning.DichVuLapThucDon(None).doi_mon(1, original["proof"], 0, 0, 3)
    assert swapped["meals"][0]["rice"] is None
    assert Decimal(swapped["tongDuToan"]) == 1500
    restored = planning.DichVuLapThucDon(None).doi_mon(1, swapped["proof"], 0, 0, 1)
    assert Decimal(restored["tongDuToan"]) == 4750
    assert Decimal(restored["meals"][0]["rice"]["grams"]) == 250


def test_explicit_rice_off_stays_off_after_swap(monkeypatch):
    ctx = auto_context(monkeypatch)
    start = dt.date(2026, 11, 9)
    original = planning.DichVuLapThucDon.du_lieu_xem_truoc(
        ctx,
        1,
        start,
        [dict(date=start.isoformat(), loaiBua="TRUA", count=1, versions=[3], riceTins=None)],
    )
    swapped = planning.DichVuLapThucDon(None).doi_mon(1, original["proof"], 0, 0, 1)
    assert swapped["meals"][0]["rice"] is None
    assert not swapped["meals"][0]["riceSkippedForStaple"]


def test_swap_back_nonstaple_rechecks_rice_daily_budget(monkeypatch):
    ctx = auto_context(monkeypatch, budget=14000)
    start = dt.date(2026, 11, 9)
    original = planning.DichVuLapThucDon.du_lieu_xem_truoc(
        ctx,
        1,
        start,
        [
            dict(
                date=start.isoformat(),
                loaiBua="TRUA",
                count=1,
                versions=[3],
                riceTins="1",
                riceVersion=2,
            )
        ],
    )
    choices = planning.DichVuLapThucDon(None).mon_thay_the(1, original["proof"], 0, 0)[3]
    assert 1 not in {v["maPhienBan"] for v in choices}
