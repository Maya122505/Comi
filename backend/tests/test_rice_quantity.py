from decimal import Decimal

import pytest

from backend.app.dung_chung.com_kem.dinh_luong import DinhLuongCom
from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc


@pytest.mark.parametrize(("tins", "grams"), [("0.5", "125"), ("1", "250"), ("1.5", "375")])
def test_group_amount_is_not_multiplied(tins, grams):
    assert DinhLuongCom.so_gam_cho_bua(tins) == Decimal(grams)


@pytest.mark.parametrize(
    "value", [True, False, 0, -1, "NaN", "Infinity", "", None, 0.5, "0.0000001", "1000000000000"]
)
def test_invalid_or_unrepresentable_amount(value):
    with pytest.raises(ValueError):
        DinhLuongCom.so_gam_cho_bua(value)


def test_cost_uses_existing_line_rounding():
    # Synthetic price used only in this unit test, not a catalog price.
    assert (
        QuyTacCongThuc.tinh_tien_dong_da_chot(
            DinhLuongCom.so_gam_cho_bua("0.5"), Decimal("20000"), Decimal("1000")
        )
        == 2500
    )
