import datetime as dt
from types import SimpleNamespace

import pytest

from backend.app.dung_chung.xac_thuc import dich_vu as auth


class Connection:
    def execute(self, statement):
        self.statement = statement
        return self

    def mappings(self):
        return self

    def one_or_none(self):
        return {
            "maTaiKhoan": 1,
            "hoTen": "Test",
            "email": "test@example.invalid",
            "vaiTro": auth.STUDENT,
        }


class LoginConnection:
    def execute(self, statement):
        self.statement = statement
        return self

    def mappings(self):
        return self

    def one_or_none(self):
        return {
            "maTaiKhoan": 2,
            "hoTen": "Người dùng mới",
            "email": "new@example.invalid",
            "vaiTro": auth.STUDENT,
            "trangThai": auth.ACTIVE,
            "soLanDangNhapSai": 0,
            "khoaDangNhapDen": None,
            "matKhauHash": auth.DichVuXacThuc.bam_mat_khau("password"),
        }


class LoginEngine:
    def begin(self):
        return self

    def __enter__(self):
        return LoginConnection()

    def __exit__(self, *_args):
        return False


NOW = dt.datetime(2026, 11, 5, 12)


def test_stateless_tokens_are_independent_and_expire_absolutely():
    a, b = (auth.DichVuXacThuc.cap_ma_phien(1, NOW), auth.DichVuXacThuc.cap_ma_phien(1, NOW))
    assert a != b
    row = auth.DichVuXacThuc(Connection()).tim_phien(a, NOW)
    assert row["thoiDiemHetHan"] == NOW + dt.timedelta(hours=24)
    assert (
        auth.DichVuXacThuc(Connection()).tim_phien(a, NOW + dt.timedelta(hours=23))["maTaiKhoan"]
        == 1
    )
    with pytest.raises(auth.AuthError):
        auth.DichVuXacThuc(Connection()).tim_phien(a, NOW + dt.timedelta(hours=24))


@pytest.mark.parametrize("token", ["", "a" * 64, "é.invalid", "garbage.token", "a.b.c"])
def test_invalid_tokens_do_not_reach_database(token):
    with pytest.raises(auth.AuthError) as e:
        auth.DichVuXacThuc(None).tim_phien(token, NOW)
    assert e.value.status == 401


def test_modified_claims_fail_signature():
    token = auth.DichVuXacThuc.cap_ma_phien(1, NOW)
    with pytest.raises(auth.AuthError):
        auth.DichVuXacThuc(None).tim_phien("x" + token[1:], NOW)


def test_logout_has_no_server_revocation_store():
    assert auth.DichVuXacThuc.dang_xuat(None, "signed-cookie") is None


def test_explicit_login_switches_account_when_cookie_email_differs(monkeypatch):
    sessions = iter(
        [
            {
                "maTaiKhoan": 1,
                "hoTen": "Tài khoản cũ",
                "email": "old@example.invalid",
                "vaiTro": auth.STUDENT,
                "thoiDiemHetHan": NOW + dt.timedelta(hours=24),
            },
            {
                "maTaiKhoan": 2,
                "hoTen": "Người dùng mới",
                "email": "new@example.invalid",
                "vaiTro": auth.STUDENT,
                "thoiDiemHetHan": NOW + dt.timedelta(hours=24),
            },
        ]
    )
    monkeypatch.setattr(auth.DichVuXacThuc, "gio_utc", staticmethod(lambda: NOW))
    monkeypatch.setattr(auth.DichVuXacThuc, "tim_phien", lambda *_args: next(sessions))

    session, token = auth.DichVuXacThuc.dang_nhap(
        LoginEngine(), "new@example.invalid", "password", "old-token"
    )

    assert session["email"] == "new@example.invalid"
    assert token


def test_non_ascii_csrf_is_denied_without_database_access():
    from backend.app.khach.xac_thuc.dinh_tuyen import logout

    request = SimpleNamespace(
        cookies={auth.COOKIE: "a" * 64},
        headers={"x-csrf-token": "é"},
        base_url="http://testserver/",
    )
    with pytest.raises(auth.AuthError) as e:
        logout(request)
    assert e.value.status == 403
