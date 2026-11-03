from decimal import Decimal as D

import pytest

from backend.app.services.shopping import quantity_summary


def leaf(q, unit=1, label="g", price_unit=2, price_label="kg", factor="1000"):
    return dict(
        soLuongChot=D(q),
        maDonViSoLuongChot=unit,
        kyHieuDonViChot=label,
        maDonViTinhGiaChot=price_unit,
        kyHieuDonViTinhGiaChot=price_label,
        heSoQuyDoiChot=D(factor),
    )


def test_same_quantity_unit_priority():
    rows = [leaf("100"), leaf("200", price_unit=3, price_label="túi")]
    assert quantity_summary(rows) == dict(maDonVi=1, donVi="g", soLuong=D("300"))


def test_valid_common_price_unit():
    rows = [leaf("100"), leaf("1", unit=2, label="kg", factor="1")]
    assert quantity_summary(rows) == dict(maDonVi=2, donVi="kg", soLuong=D("1.1"))


@pytest.mark.parametrize(
    "rows",
    [
        [leaf("100"), leaf("1", unit=3, label="quả", price_unit=3, price_label="quả", factor="1")],
        [leaf("100"), leaf("200", label="gam")],
        [leaf("1", factor="3"), leaf("1", unit=3, label="quả", factor="2")],
        [leaf("100"), leaf("1", unit=2, label="kg", price_label="KG", factor="1")],
        [leaf("100"), leaf("200", factor="2000"), leaf("1", unit=2, label="kg", factor="1")],
        [leaf("100"), leaf("1", unit=2, label="kg", factor="2")],
        [leaf("999999999999999.999"), leaf(".001")],
    ],
)
def test_fallback_keeps_sources(rows):
    before = [dict(r) for r in rows]
    assert quantity_summary(rows) is None
    assert rows == before


def test_exact_rational_sum_not_rounded_intermediates():
    rows = [leaf("1", factor="3"), leaf("2", unit=3, label="quả", factor="3")]
    assert quantity_summary(rows)["soLuong"] == D(1)


def test_maximum_quantity_exact():
    assert quantity_summary([leaf("999999999999999.999")])["soLuong"] == D("999999999999999.999")
