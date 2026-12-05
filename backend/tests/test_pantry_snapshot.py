from fractions import Fraction

from backend.app.sinh_vien.kho_nguyen_lieu.dich_vu import DichVuKhoNguyenLieu


def line(symbol, amount):
    return {"kyHieuDonViChot": symbol, "soLuongChot": amount}


def test_uses_saved_amount_and_resolves_each_unit_before_adding():
    factors = [(1, "g", 1), (2, "kg", 1000)]
    assert DichVuKhoNguyenLieu.luong_dung_da_chot(
        [line("g", 250), line("kg", "0.5")], 2, "kg", factors
    ) == Fraction(3, 4)


def test_keeps_stock_when_conversion_missing_or_ambiguous():
    assert DichVuKhoNguyenLieu.luong_dung_da_chot([line("bo", 1)], 1, "g", [(1, "g", 1)]) is None
    assert (
        DichVuKhoNguyenLieu.luong_dung_da_chot(
            [line("bo", 1)], 1, "g", [(1, "g", 1), (2, "bo", 50), (3, "bo", 100)]
        )
        is None
    )


def test_same_unit_does_not_require_a_conversion():
    assert DichVuKhoNguyenLieu.luong_dung_da_chot([line("g", 250)], 1, "g", []) == 250
