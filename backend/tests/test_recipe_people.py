from decimal import Decimal

import pytest
from pydantic import ValidationError

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.de_xuat_mon import dich_vu as proposals
from backend.app.sinh_vien.de_xuat_mon.dinh_tuyen import Quote


def test_whole_recipe_normalized_without_mutation():
    original = [
        {"soLuong": Decimal("0.5"), "maDonVi": 725},
        {"soLuong": Decimal("1"), "tenDonViDeXuat": "bó", "giaUocTinh": Decimal("7000")},
    ]
    rows = proposals.DichVuDeXuatMon.thanh_phan_mot_nguoi(original, 2)
    assert [r["soLuong"] for r in rows] == [Decimal(".25"), Decimal(".5")]
    assert original[0]["soLuong"] == Decimal(".5")
    assert rows[1]["giaUocTinh"] == Decimal("7000")


@pytest.mark.parametrize("people", [0, -1, True, 1.5, "2", 9223372036854775808])
def test_invalid_people(people):
    with pytest.raises(auth.AuthError):
        proposals.DichVuDeXuatMon.thanh_phan_mot_nguoi([{"soLuong": Decimal("1")}], people)


@pytest.mark.parametrize("quantity,people", [("1", 3), (".001", 2)])
def test_no_silent_rounding_or_zero(quantity, people):
    with pytest.raises(auth.AuthError) as e:
        proposals.DichVuDeXuatMon.thanh_phan_mot_nguoi([{"soLuong": Decimal(quantity)}], people)
    assert e.value.code == "RECIPE_QUANTITY_PRECISION"


def test_default_one_person_and_exact_three():
    assert (
        proposals.DichVuDeXuatMon.thanh_phan_mot_nguoi([{"soLuong": Decimal("1")}])[0]["soLuong"]
        == 1
    )
    assert proposals.DichVuDeXuatMon.thanh_phan_mot_nguoi([{"soLuong": Decimal("1.5")}], 3)[0][
        "soLuong"
    ] == Decimal(".5")


@pytest.mark.parametrize("people", [0, -1, True, 1.5, "2"])
def test_api_rejects_people(people):
    with pytest.raises(ValidationError):
        Quote.model_validate(
            {
                "soNguoiCongThuc": people,
                "ingredients": [{"soLuong": "1", "maNguyenLieu": "NL1", "maDonVi": 7}],
            }
        )


def test_whole_recipe_quote_uses_original_quantities(monkeypatch):
    calls = []

    def prepare(cn, rows):
        calls.append(rows[0]["soLuong"])
        return (
            [],
            {
                "complete": True,
                "tongDuKien": str(rows[0]["soLuong"] * Decimal("1000")),
                "message": None,
            },
        )

    monkeypatch.setattr(proposals.DichVuDeXuatMon, "chuan_bi_thanh_phan", prepare)
    q = proposals.DichVuDeXuatMon(None).bao_gia_cong_thuc([{"soLuong": Decimal(".5")}], 2)
    assert q["tongDuKien"] == "250.00"
    assert q["tongCaCongThuc"] == "500.0"
    assert calls == [Decimal(".25"), Decimal(".5")]
