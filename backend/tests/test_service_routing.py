"""HTTP -> quyền truy cập -> service instance; kết nối giả, không truy cập SQL thật."""

from contextlib import nullcontext
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from backend.app.dung_chung.xac_thuc.dich_vu import ADMIN, COOKIE, STUDENT, AuthError, DichVuXacThuc
from backend.app.main import create_app
from backend.app.quan_tri_vien.duyet_de_xuat.dich_vu import DichVuDuyetDeXuat
from backend.app.quan_tri_vien.quan_ly_mon_an.dich_vu import DichVuMonAn
from backend.app.quan_tri_vien.quan_ly_nguyen_lieu.dich_vu import DichVuNguyenLieu
from backend.app.sinh_vien.de_xuat_mon.dich_vu import DichVuDeXuatMon
from backend.app.sinh_vien.di_cho.dich_vu import DichVuDiCho
from backend.app.sinh_vien.kho_mon_an.dich_vu import DichVuKhoMonAn
from backend.app.sinh_vien.thong_ke.dich_vu import DichVuThongKe
from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon

CA_DOC = [
    ("/api/shopping/week", STUDENT, DichVuDiCho, "theo_tuan"),
    ("/api/shopping/batches/1", STUDENT, DichVuDiCho, "lay_chi_tiet"),
    ("/api/proposals", STUDENT, DichVuDeXuatMon, "lich_su"),
    ("/api/proposals/options", STUDENT, DichVuDeXuatMon, "danh_muc_lua_chon"),
    ("/api/catalog/dishes/1", STUDENT, DichVuKhoMonAn, "lay_chi_tiet"),
    ("/api/statistics/week", STUDENT, DichVuThongKe, "theo_tuan"),
    ("/api/statistics/month?month=2026-12", STUDENT, DichVuThongKe, "theo_thang"),
    ("/api/admin/proposals", ADMIN, DichVuDuyetDeXuat, "cho_duyet"),
    ("/api/admin/proposals?countOnly=true", ADMIN, DichVuDuyetDeXuat, "dem_cho_duyet"),
    ("/api/admin/proposals/1", ADMIN, DichVuDuyetDeXuat, "lay_chi_tiet"),
    ("/api/admin/options", ADMIN, DichVuDeXuatMon, "danh_muc_lua_chon"),
    ("/api/admin/dishes", ADMIN, DichVuMonAn, "lay_danh_sach"),
    ("/api/admin/dishes/1", ADMIN, DichVuMonAn, "lay_chi_tiet"),
    ("/api/admin/ingredients/meta", ADMIN, DichVuNguyenLieu, "lay_danh_muc"),
    ("/api/admin/ingredients", ADMIN, DichVuNguyenLieu, "lay_danh_sach"),
    ("/api/admin/ingredients/NL1", ADMIN, DichVuNguyenLieu, "lay_chi_tiet"),
    ("/api/admin/ingredients/NL1/impact", ADMIN, DichVuNguyenLieu, "kiem_tra_anh_huong"),
]


@pytest.fixture
def phien_gia(monkeypatch):
    ket_noi = object()
    trang_thai = {"vai_tro": STUDENT, "cac_lan_goi": []}
    engine = Mock()
    engine.begin.side_effect = lambda: nullcontext(ket_noi)
    app = create_app()
    app.state.db_engine = engine

    def tim_phien(self, ma_phien, *_args):
        assert self.ket_noi is ket_noi
        if not ma_phien:
            raise AuthError(401, "SESSION_REQUIRED", "Vui lòng đăng nhập.")
        return {"maTaiKhoan": 123, "vaiTro": trang_thai["vai_tro"]}

    monkeypatch.setattr(DichVuXacThuc, "tim_phien", tim_phien)
    monkeypatch.setattr(DichVuThucDon, "khoa_tai_khoan", lambda *args: None)
    with TestClient(app) as client:
        client.cookies.set(COOKIE, "fixture")
        yield client, ket_noi, trang_thai


@pytest.mark.parametrize("duong_dan,vai_tro,lop,method", CA_DOC)
def test_route_uses_own_connection_and_enforces_role(
    phien_gia, monkeypatch, duong_dan, vai_tro, lop, method
):
    client, ket_noi, trang_thai = phien_gia
    trang_thai["vai_tro"] = vai_tro

    def xu_ly(self, *args, **kwargs):
        assert self.ket_noi is ket_noi
        trang_thai["cac_lan_goi"].append((args, kwargs))
        return {"ok": True}

    monkeypatch.setattr(lop, method, xu_ly)
    response = client.get(duong_dan)
    assert response.status_code == 200, response.text
    assert response.json() == {"ok": True}
    assert response.headers["Cache-Control"] == "no-store"
    assert len(trang_thai["cac_lan_goi"]) == 1

    trang_thai["vai_tro"] = ADMIN if vai_tro == STUDENT else STUDENT
    assert client.get(duong_dan).status_code == 403
    assert len(trang_thai["cac_lan_goi"]) == 1


def test_mutation_requires_csrf_then_passes_account_and_values(phien_gia, monkeypatch):
    client, ket_noi, trang_thai = phien_gia

    def luu(self, *args):
        assert self.ket_noi is ket_noi
        trang_thai["cac_lan_goi"].append(args)
        return {"ok": True}

    monkeypatch.setattr(DichVuDiCho, "cap_nhat_trang_thai_mua", luu)
    duong_dan = "/api/shopping/batches/7/ingredients/NL1"
    noi_dung = {"daMua": True, "daCoSan": False}
    assert client.put(duong_dan, json=noi_dung).status_code == 403
    assert not trang_thai["cac_lan_goi"]
    response = client.put(
        duong_dan,
        json=noi_dung,
        headers={"X-CSRF-Token": DichVuXacThuc.ma_csrf("fixture")},
    )
    assert response.status_code == 200, response.text
    assert trang_thai["cac_lan_goi"] == [(123, 7, "NL1", True, False)]
