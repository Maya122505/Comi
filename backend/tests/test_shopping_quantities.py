from decimal import Decimal as D

from backend.app.sinh_vien.di_cho.dich_vu import DichVuDiCho


def leaf(q, label="g"):
    return dict(soLuongChot=D(q), kyHieuDonViChot=label)


def test_same_final_unit_is_summed_exactly():
    assert DichVuDiCho.tong_hop_so_luong([leaf(".001"), leaf(".002")]) == dict(
        donVi="g", soLuong="0.003"
    )


def test_different_units_remain_separate():
    rows = [leaf("100"), leaf("1", "quả")]
    before = [dict(r) for r in rows]
    assert DichVuDiCho.tong_hop_so_luong(rows) is None
    assert rows == before


def test_empty_summary():
    assert DichVuDiCho.tong_hop_so_luong([]) is None


def test_amount_overflow_does_not_invent_a_summary():
    assert DichVuDiCho.tong_hop_so_luong([leaf("999999999999999.999"), leaf(".001")]) is None
