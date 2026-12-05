import io
from unittest.mock import MagicMock, Mock

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.hinh_anh import dinh_tuyen as images
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.main import create_app
from backend.app.sinh_vien.de_xuat_mon.dinh_tuyen import Submit


def test_legacy_and_structured_recipe_fields():
    legacy = "[MÔ TẢ: A]\n[CHUẨN BỊ: 0 phút | NẤU: 15 phút | ĐỘ KHÓ: Dễ]\nNấu.\n[MẸO: B]"
    result = NoiDungCongThuc.cac_truong({"huongDanCheBien": legacy})
    assert result["huongDanCheBien"] == "Nấu."
    assert result["moTaNgan"] == "A"
    assert result["meoNau"] == "B"
    assert NoiDungCongThuc.so_phut(result) == 15
    assert NoiDungCongThuc.cac_truong(result) == result
    assert (
        NoiDungCongThuc.cac_truong(
            {"huongDanCheBien": "Giữ [CHUẨN BỊ: khoảng 10 phút] nguyên văn."}
        )["huongDanCheBien"]
        == "Giữ [CHUẨN BỊ: khoảng 10 phút] nguyên văn."
    )


def test_new_fields_override_legacy_and_empty_clears_text():
    result = NoiDungCongThuc.cac_truong({"huongDanCheBien": "[MÔ TẢ: Old] Nấu", "moTaNgan": ""})
    assert result["moTaNgan"] == ""
    assert result["huongDanCheBien"] == "Nấu"
    assert (
        NoiDungCongThuc.so_phut({"huongDanCheBien": "Nấu", "thoiGianChuanBi": 5, "thoiGianNau": 10})
        == 15
    )


def test_image_survives_app_recreation(tmp_path, monkeypatch):
    monkeypatch.setenv("COMI_UPLOAD_DIR", str(tmp_path))
    data = io.BytesIO()
    Image.new("RGB", (20, 10), (100, 50, 25)).save(data, format="PNG")
    stored = images.store_image(data.getvalue())
    assert stored == images.store_image(data.getvalue())
    assert len(list(tmp_path.iterdir())) == 1
    with TestClient(create_app()) as client:
        response = client.get(stored["url"])
        assert response.status_code == 200
        assert response.content == data.getvalue()
        assert response.headers["content-type"] == "image/png"
        assert client.get("/uploads/invalid.png").status_code == 404


def test_image_upload_checks_auth_and_stores_binary(tmp_path, monkeypatch):
    monkeypatch.setenv("COMI_UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(images, "lay_bo_ket_noi", lambda request: MagicMock())
    with TestClient(create_app()) as client:
        assert client.post("/api/images", content=b"image").status_code == 401
        session = Mock()
        monkeypatch.setattr(images, "lay_phien", session)
        data = io.BytesIO()
        Image.new("RGB", (10, 10)).save(data, format="JPEG")
        response = client.post(
            "/api/images", content=data.getvalue(), headers={"Content-Type": "image/jpeg"}
        )
        assert response.status_code == 201
        session.assert_called_once()
        assert session.call_args.args[2] is True
        assert client.get(response.json()["url"]).content == data.getvalue()


@pytest.mark.parametrize("data", [b"<script>bad</script>", b"", b"x" * (5 * 1024 * 1024 + 1)])
def test_invalid_images_are_not_stored(data, tmp_path, monkeypatch):
    monkeypatch.setenv("COMI_UPLOAD_DIR", str(tmp_path))
    with pytest.raises(AuthError):
        images.store_image(data)
    assert not list(tmp_path.iterdir())


def test_separate_time_fields_are_strict():
    payload = dict(
        tenMon="Test",
        huongDanCheBien="Nấu",
        loaiChayMan="CHAY",
        buaAn=["TRUA"],
        dungCu=[1],
        ingredients=[dict(maNguyenLieu="NL1", maDonVi=1, soLuong="1")],
    )
    assert Submit(**payload, thoiGianNau=0).thoiGianNau == 0
    for invalid in (-1, True, "10", 1.5):
        with pytest.raises(ValueError):
            Submit(**payload, thoiGianNau=invalid)
