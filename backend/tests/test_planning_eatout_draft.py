import datetime as dt
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning

START = dt.date(2026, 11, 30)
MEAL = {"date": START.isoformat(), "loaiBua": "TRUA", "multiplier": 2}
EATOUT = {"ngayAn": START.isoformat(), "loaiBua": "SANG", "chiPhi": 12000, "ghiChu": None}


def test_reads_existing_and_overlays_only_draft_rows():
    cn = Mock()
    cn.execute.return_value = [
        SimpleNamespace(ngayAn=START, loaiBua="SANG", chiPhi=10000, ghiChu="Cũ")
    ]
    effective, existing = planning.DichVuLapThucDon(cn).nhap_an_ngoai(1, START, [MEAL], [EATOUT])
    assert effective == [EATOUT]
    assert existing[0]["chiPhi"] == 10000
    assert cn.execute.call_count == 1
    assert cn.execute.call_args.args[0].is_select


def test_rejects_cooking_for_the_meal_the_user_eats_out():
    cn = Mock()
    cn.execute.return_value = []
    meal = {"date": START.isoformat(), "loaiBua": "TRUA", "multiplier": 1}
    entry = EATOUT | {"loaiBua": "TRUA"}
    with pytest.raises(auth.AuthError) as error:
        planning.DichVuLapThucDon(cn).nhap_an_ngoai(1, START, [meal], [entry])
    assert error.value.code == "MEAL_MODE_CONFLICT"


@pytest.mark.parametrize(
    ("entries", "code"),
    [
        ([EATOUT, EATOUT], "INVALID_EATOUT_DRAFT"),
        ([EATOUT | {"ngayAn": "2026-12-07"}], "INVALID_EATOUT_DRAFT"),
        ([EATOUT | {"loaiBua": "TRUA"}], "MEAL_MODE_CONFLICT"),
        ([EATOUT | {"loaiBua": "TOI"}], "MEAL_MODE_CONFLICT"),
    ],
)
def test_rejects_invalid_eatout_draft(entries, code):
    cn = Mock()
    cn.execute.return_value = []
    with pytest.raises(auth.AuthError) as error:
        planning.DichVuLapThucDon(cn).nhap_an_ngoai(1, START, [MEAL], entries)
    assert error.value.code == code


def test_rejects_cooking_in_a_reused_slot_before_query():
    cn = Mock()
    other = MEAL | {"loaiBua": "TOI", "multiplier": 1}
    with pytest.raises(auth.AuthError, match="MEAL_MODE_CONFLICT"):
        planning.DichVuLapThucDon(cn).nhap_an_ngoai(1, START, [MEAL, other], [])
    cn.execute.assert_not_called()
