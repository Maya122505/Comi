"""Single global serving count; quantity scaling precedes money rounding."""

import time
from decimal import Decimal
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from backend.app.sinh_vien.ho_so.dinh_tuyen import Budget
from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning


def context_for(
    monkeypatch, people, quantity=Decimal("2"), source_unit=None, conversion=None, pantry=()
):
    p = {
        "complete": True,
        "soNguoiAn": people,
        "nganSachTuan": "1500000",
        "cheDoAn": "AN_MAN",
        "ngayAnChay": [],
        "ngayKhongAnChay": [],
        "dungCu": [{"maDungCu": 1}],
        "diUng": [],
        "khongMuonAn": [],
    }
    catalog = {
        "MonAn": [{"maMon": 1, "trangThai": "CONG_KHAI"}],
        "PhienBanMon": [
            {
                "maPhienBan": 1,
                "maMon": 1,
                "trangThaiPhienBan": "HIEU_LUC",
                "loaiChayMan": "CHAY",
                "tenMon": "Test",
            }
        ],
        "DonVi": [{"maDonVi": 1, "kyHieu": "g"}],
        "NhomNguyenLieu": [{"maNhom": 1, "tenNhom": "Ngũ cốc"}],
        "NguyenLieu": [
            {
                "maNguyenLieu": "NL1",
                "maNhom": 1,
                "trangThai": "DANG_SU_DUNG",
                "giaThamChieu": Decimal(".25"),
                "maDonViChuan": 1,
                "maDonViTinhGia": 1,
                "tenNguyenLieu": "Gạo",
            }
        ],
        "NguyenLieuDonVi": [{"maNguyenLieu": "NL1", "maDonVi": 1, "heSoQuyDoi": Decimal(1)}],
        "CongThucNguyenLieu": [
            {"maPhienBan": 1, "maNguyenLieu": "NL1", "soLuong": quantity, "maDonVi": 1}
        ],
        "MonDungCu": [{"maPhienBan": 1, "maDungCu": 1, "tenDungCuChot": "Bếp"}],
        "BuaPhuHop": [{"maPhienBan": 1, "loaiBua": "TRUA"}],
    }
    if source_unit is not None:
        catalog["DonVi"].append({"maDonVi": 2, "kyHieu": source_unit})
        catalog["CongThucNguyenLieu"][0]["maDonVi"] = 2
        if conversion is not None:
            catalog["NguyenLieuDonVi"].append(
                {"maNguyenLieu": "NL1", "maDonVi": 2, "heSoQuyDoi": Decimal(conversion)}
            )
    monkeypatch.setattr(planning.ho_so.DichVuHoSo, "lay_hien_tai", lambda *a: p)
    monkeypatch.setattr(planning.DichVuLapThucDon, "doc_cac_dong", lambda cn, name: catalog[name])
    connection = Mock()

    def query_result(statement):
        # Route fixture data by the selected table, not by query execution order.
        table_name = next(iter(statement.selected_columns)).table.name
        values = {"DungCu": [], "TuLanhSinhVien": pantry, "MonYeuThich": []}
        result = Mock()
        result.scalars.return_value = values[table_name]
        return result

    connection.execute.side_effect = query_result
    return planning.DichVuLapThucDon(connection).tao_ngu_canh(1, time.monotonic() + 8)


def test_pantry_reduces_estimate_and_invalidates_old_basis(monkeypatch):
    without_pantry = context_for(monkeypatch, 3)
    with_pantry = context_for(monkeypatch, 3, pantry=["NL1"])
    meals = [{"date": "2026-11-30", "versions": [1], "multiplier": 2}]
    assert planning.DichVuLapThucDon.chi_phi_theo_ngay(without_pantry, meals) == {"2026-11-30": 4}
    assert planning.DichVuLapThucDon.chi_phi_theo_ngay(with_pantry, meals) == {"2026-11-30": 0}
    assert with_pantry["templates"][1]["leaves"][0]["soLuongChot"] == 6
    assert planning.DichVuLapThucDon.co_so_tinh(
        without_pantry, meals
    ) != planning.DichVuLapThucDon.co_so_tinh(with_pantry, meals)


def test_scale_before_rounding_and_do_not_multiply_budget(monkeypatch):
    one = context_for(monkeypatch, 1)
    three = context_for(monkeypatch, 3)
    assert one["templates"][1]["leaves"][0]["soLuongChot"] == 2
    assert three["templates"][1]["leaves"][0]["soLuongChot"] == 6
    assert one["templates"][1]["cost"] == 1
    assert three["templates"][1]["cost"] == 2
    assert three["templates"][1]["cost"] != one["templates"][1]["cost"] * 3
    assert three["budget"] == one["budget"] == Decimal("1500000")
    assert one["profileBasis"] != three["profileBasis"]


def test_quantity_overflow_never_silently_rounds(monkeypatch):
    assert context_for(monkeypatch, 3, Decimal("400000000000000"))["templates"] == {}


@pytest.mark.parametrize("value", [0, -1, 1.5, True, "3", None, 2147483648])
def test_invalid_supplied_count(value):
    with pytest.raises(ValidationError):
        Budget(nganSachTuan="500000", soNguoiAn=value)


def test_legacy_request_and_positive_count():
    assert Budget(nganSachTuan="500000").soNguoiAn is None
    assert Budget(nganSachTuan="1500000", soNguoiAn=3).soNguoiAn == 3


@pytest.mark.parametrize("unit", ["quả", "miếng", "muỗng canh", "ml"])
def test_preserve_source_units_for_group_snapshot(monkeypatch, unit):
    # Conversion is synthetic fixture data, not a real-world conversion claim.
    ctx = context_for(monkeypatch, 3, Decimal("0.5"), unit, "60")
    leaf = ctx["templates"][1]["leaves"][0]
    assert leaf["soLuongChot"] == Decimal("1.5")
    assert leaf["kyHieuDonViChot"] == unit
    assert leaf["maDonViSoLuongChot"] == 2
    # 1.5*60*.25=22.5, HALF_UP
    assert leaf["thanhTienChot"] == 23


def test_no_guess_when_source_conversion_missing(monkeypatch):
    assert context_for(monkeypatch, 1, Decimal("0.5"), "quả", None)["templates"] == {}


def test_no_rounding_intermediate_mass_for_cost(monkeypatch):
    ctx = context_for(monkeypatch, 1, Decimal("0.5"), "ml", "0.915")
    assert ctx["templates"][1]["leaves"][0]["soLuongChot"] == Decimal("0.5")
