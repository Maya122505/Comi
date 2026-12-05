from collections import Counter
from decimal import Decimal

import pytest

from backend.app.dung_chung.chon_mon import loai_mon as dish_types


def pool():
    return [
        {"maMon": i, "maPhienBan": i, "loaiMon": kind, "cost": Decimal(price)}
        for i, kind, price in [
            (1, "XAO", 1),
            (2, "XAO", 2),
            (3, "CANH", 3),
            (4, "KHO", 4),
            (5, None, 1),
        ]
    ]


def choose(wanted, count=2, budget=100):
    return dish_types.BoChonLoaiMon.chon(
        pool(), {"count": count, "types": wanted}, Decimal(budget), Counter(), lambda: None
    )


def test_auto_distinct_categories():
    chosen = choose(None)
    assert len({v["loaiMon"] for v in chosen}) == 2
    assert not any((v["loaiMon"] is None for v in chosen))


def test_exact_slots_even_when_auto_precedes_required():
    assert [v["loaiMon"] for v in choose(["CANH", "KHO"])] == ["CANH", "KHO"]
    assert [v["loaiMon"] for v in choose([None, "XAO"])] == ["CANH", "XAO"]


@pytest.mark.parametrize("wanted", [["CANH", "CANH"], ["KHO", "LUOC_HAP"], ["BAD", None], ["CANH"]])
def test_never_relax_required_type(wanted):
    assert choose(wanted) is None


def test_budget_does_not_change_type():
    assert choose(["CANH", "KHO"], budget=6) is None
    assert sum((v["cost"] for v in choose(["CANH", "KHO"], budget=7))) == 7


def test_unknown_category_only_single_auto():
    p = [pool()[-1]]
    assert dish_types.BoChonLoaiMon.chon(p, {"count": 1}, Decimal(10), Counter(), lambda: None)
    assert (
        dish_types.BoChonLoaiMon.chon(p, {"count": 2}, Decimal(10), Counter(), lambda: None) is None
    )
    assert (
        dish_types.BoChonLoaiMon.chon(
            p, {"count": 1, "types": ["CANH"]}, Decimal(10), Counter(), lambda: None
        )
        is None
    )


def test_history_slot_validation():
    templates = {v["maPhienBan"]: v for v in pool()}
    assert dish_types.BoChonLoaiMon.khop_yeu_cau(
        templates, {"count": 2, "versions": [3, 4], "types": ["CANH", "KHO"]}
    )
    assert not dish_types.BoChonLoaiMon.khop_yeu_cau(templates, {"count": 2, "versions": [1, 2]})
    assert not dish_types.BoChonLoaiMon.khop_yeu_cau(
        templates, {"count": 2, "versions": [4, 3], "types": ["CANH", "KHO"]}
    )
