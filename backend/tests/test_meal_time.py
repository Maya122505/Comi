from collections import Counter
from decimal import Decimal

import pytest
from pydantic import ValidationError

from backend.app.dung_chung.chon_mon import thoi_gian as meal_time
from backend.app.dung_chung.com_kem import com_kem as rice_side
from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning
from backend.app.sinh_vien.lap_thuc_don.dinh_tuyen import Meal


def recipe(identity, kind, cost):
    return {"maMon": identity, "maPhienBan": identity, "loaiMon": kind, "cost": Decimal(cost)}


def test_reads_complete_recipe_metadata_only():
    assert (
        meal_time.ThoiGianNau.so_phut_cong_thuc(
            "Kho. [CHUẨN BỊ: 10 phút | NẤU: 15 phút | ĐỘ KHÓ: Dễ]"
        )
        == 25
    )
    assert meal_time.ThoiGianNau.so_phut_cong_thuc("[NẤU: 15 phút]") is None
    assert meal_time.ThoiGianNau.so_phut_cong_thuc("Nấu trong 15 phút.") is None


def test_selects_cheapest_combination_under_meal_limit():
    pool = [recipe(1, "KHO", 1), recipe(2, "KHO", 5), recipe(3, "CANH", 2), recipe(4, "CANH", 1)]
    meal = {"count": 2, "types": ["KHO", "CANH"]}
    args = (pool, meal, Decimal(7), Counter(), lambda: None, {1: 15, 2: 13, 3: 12})
    assert meal_time.ThoiGianNau.chon(*args, 25) == [pool[1], pool[2]]
    assert meal_time.ThoiGianNau.chon(*args, 24) is None
    assert meal_time.ThoiGianNau.chon(*args, None) == [pool[0], pool[3]]


def test_rice_consumes_time_only_when_served(monkeypatch):
    monkeypatch.setattr(rice_side.ComKem, "chi_phi", lambda ctx, meal: Decimal(0))
    main, staple = (recipe(1, "KHO", 1), recipe(2, "MON_TINH_BOT", 2))
    ctx = {"templates": {1: main, 2: staple}, "recipeMinutes": {1: 17, 2: 23, 3: 10}}
    meal = {"count": 1, "riceTins": "1", "riceVersion": 3, "maxMinutes": 25}
    assert rice_side.ComKem.chon(
        ctx, [main, staple], meal, Decimal(5), Counter(), lambda: None
    ) == [staple]
    assert planning.DichVuLapThucDon.trong_gioi_han_thoi_gian(ctx, meal | {"versions": [2]})
    assert not planning.DichVuLapThucDon.trong_gioi_han_thoi_gian(ctx, meal | {"versions": [1]})
    assert not planning.DichVuLapThucDon.trong_gioi_han_thoi_gian(
        ctx | {"recipeMinutes": {1: 17}}, meal | {"versions": [1]}
    )


@pytest.mark.parametrize("value", [0, -1, 1.5, "20", True])
def test_optional_limit_rejects_non_positive_or_non_integer(value):
    with pytest.raises(ValidationError):
        Meal(date="2026-11-27", loaiBua="TRUA", maxMinutes=value)


def test_optional_limit_accepts_positive_integer_or_blank():
    assert Meal(date="2026-11-27", loaiBua="TRUA", maxMinutes=20).maxMinutes == 20
    assert Meal(date="2026-11-27", loaiBua="TRUA").maxMinutes is None
