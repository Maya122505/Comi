"""Same-origin session API; role is never accepted from registration input."""

import hmac
import re

from fastapi import APIRouter, Request, Response
from pydantic import Field, SecretStr, field_validator, model_validator

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.dung_chung.xac_thuc.firestore_repository import DuplicateEmailError
from backend.app.dung_chung.xac_thuc.phien import (
    kiem_tra_cung_nguon,
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.validation import RequestBody

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class LoginBody(RequestBody):
    __module__ = "backend.app.routers.auth"
    email: str = Field(min_length=3, max_length=255)
    password: SecretStr

    @field_validator("email")
    @classmethod
    def email_format(cls, value):
        value = value.strip()
        if not value.isascii() or not re.fullmatch("[^\\s@]+@[^\\s@]+\\.[^\\s@]+", value):
            raise ValueError("Email không đúng định dạng")
        return value

    @field_validator("password")
    @classmethod
    def password_size(cls, value):
        if not 1 <= len(value.get_secret_value()) <= 128:
            raise ValueError("Password required and at most128 characters")
        return value


class RegisterBody(LoginBody):
    __module__ = "backend.app.routers.auth"
    hoTen: str = Field(min_length=1, max_length=200)
    confirmPassword: SecretStr

    @field_validator("hoTen")
    @classmethod
    def name_not_blank(cls, value):
        value = value.strip()
        if not value or len(value.encode("utf-16-le")) // 2 > 200:
            raise ValueError("Họ tên bắt buộc, tối đa200 UTF16 units")
        return value

    @model_validator(mode="after")
    def passwords_match(self):
        if not 8 <= len(self.password.get_secret_value()) <= 128:
            raise ValueError("Mật khẩu phải có từ 8 đến 128 ký tự.")
        if self.password.get_secret_value() != self.confirmPassword.get_secret_value():
            raise ValueError("Mật khẩu xác nhận chưa trùng khớp.")
        return self


@router.post("/register", status_code=201)
def register(body: RegisterBody, request: Request, response: Response):
    kiem_tra_cung_nguon(request)
    if request.app.state.settings.storage_backend == "firestore":
        now = auth.DichVuXacThuc.gio_utc()
        account = {
            "hoTen": body.hoTen.strip(),
            "email": auth.DichVuXacThuc.chuan_hoa_email(body.email),
            "matKhauHash": auth.DichVuXacThuc.bam_mat_khau(body.password.get_secret_value()),
            "vaiTro": auth.STUDENT,
            "trangThai": auth.ACTIVE,
            "soLanDangNhapSai": 0,
            "khoaDangNhapDen": None,
            "ngayTao": now,
        }
        repository = lay_firestore(request)
        try:
            account_id = repository.register(account)
        except DuplicateEmailError:
            raise auth.AuthError(
                409, "EMAIL_IN_USE", "Email đã được sử dụng để đăng ký tài khoản."
            ) from None
        token = auth.DichVuXacThuc.cap_ma_phien(account_id, now)
        session_result = repository.session_response(token, now)
    else:
        engine = lay_bo_ket_noi(request)
        created = auth.DichVuXacThuc.dang_ky(
            engine, body.hoTen, body.email, body.password.get_secret_value()
        )
        account_id = created["maTaiKhoan"]
        now = auth.DichVuXacThuc.gio_utc()
        token = auth.DichVuXacThuc.cap_ma_phien(account_id, now)
        with engine.connect() as cn:
            session = auth.DichVuXacThuc(cn).tim_phien(token, now)
        session_result = auth.DichVuXacThuc.du_lieu_phien(engine, session, token)
    response.set_cookie(
        auth.COOKIE,
        token,
        httponly=True,
        secure=request.app.state.settings.app_env == "production",
        samesite="strict",
        max_age=86400,
        path="/api",
    )
    response.headers["Cache-Control"] = "no-store"
    return {
        **session_result,
        "maTaiKhoan": account_id,
        "message": "Đăng ký tài khoản thành công.",
    }


@router.post("/login")
def login(body: LoginBody, request: Request, response: Response):
    kiem_tra_cung_nguon(request)
    old = request.cookies.get(auth.COOKIE)
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session, new = repository.authenticate(body.email, body.password.get_secret_value(), old)
    else:
        engine = lay_bo_ket_noi(request)
        session, new = auth.DichVuXacThuc.dang_nhap(
            engine, body.email, body.password.get_secret_value(), old
        )
    token = new or old
    result = (
        repository.session_response(token)
        if request.app.state.settings.storage_backend == "firestore"
        else auth.DichVuXacThuc.du_lieu_phien(engine, session, token)
    )
    if new:
        response.set_cookie(
            auth.COOKIE,
            new,
            httponly=True,
            secure=request.app.state.settings.app_env == "production",
            samesite="strict",
            max_age=86400,
            path="/api",
        )
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/me")
def me(request: Request, response: Response):
    raw = request.cookies.get(auth.COOKIE)
    if request.app.state.settings.storage_backend == "firestore":
        result = lay_firestore(request).session_response(raw)
        response.headers["Cache-Control"] = "no-store"
        return result
    engine = lay_bo_ket_noi(request)
    with engine.connect() as cn:
        session = auth.DichVuXacThuc(cn).tim_phien(raw)
    response.headers["Cache-Control"] = "no-store"
    return auth.DichVuXacThuc.du_lieu_phien(engine, session, raw)


@router.post("/logout", status_code=204)
def logout(request: Request):
    kiem_tra_cung_nguon(request)
    raw = request.cookies.get(auth.COOKIE)
    # Expired/revoked sessions can still be signed out safely. Repeating logout is idempotent.
    if raw:
        try:
            expected = auth.DichVuXacThuc.ma_csrf(raw)
        except UnicodeEncodeError:
            expected = "invalid"
        supplied = request.headers.get("x-csrf-token", "")
        if not supplied or not supplied.isascii() or (not hmac.compare_digest(supplied, expected)):
            raise auth.AuthError(
                403, "CSRF_REJECTED", "Yêu cầu không hợp lệ. Vui lòng tải lại trang."
            )
        if request.app.state.settings.storage_backend != "firestore":
            auth.DichVuXacThuc.dang_xuat(lay_bo_ket_noi(request), raw)
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    response.delete_cookie(
        auth.COOKIE,
        path="/api",
        httponly=True,
        secure=request.app.state.settings.app_env == "production",
        samesite="strict",
    )
    return response


class ChangePasswordBody(RequestBody):
    currentPassword: SecretStr
    newPassword: SecretStr
    confirmPassword: SecretStr

    @model_validator(mode="after")
    def validate_passwords(self):
        cur = self.currentPassword.get_secret_value()
        new = self.newPassword.get_secret_value()
        if not 1 <= len(cur) <= 128:
            raise ValueError("Vui lòng nhập mật khẩu hiện tại.")
        if not 8 <= len(new) <= 128:
            raise ValueError("Mật khẩu mới phải có từ 8 đến 128 ký tự.")
        if new != self.confirmPassword.get_secret_value():
            raise ValueError("Xác nhận mật khẩu mới không khớp.")
        return self


class AdminResetPasswordBody(RequestBody):
    email: str = Field(min_length=3, max_length=255)

    @field_validator("email")
    @classmethod
    def email_format(cls, value):
        value = value.strip()
        if not value.isascii() or not re.fullmatch("[^\\s@]+@[^\\s@]+\\.[^\\s@]+", value):
            raise ValueError("Email không đúng định dạng.")
        return value


@router.put("/password")
def change_password(body: ChangePasswordBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, role=None, repository=repository)
        result = repository.change_password(
            session["maTaiKhoan"],
            body.currentPassword.get_secret_value(),
            body.newPassword.get_secret_value(),
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=True, role=None)
        ket_qua = auth.DichVuXacThuc(ket_noi).doi_mat_khau(
            phien["maTaiKhoan"],
            body.currentPassword.get_secret_value(),
            body.newPassword.get_secret_value(),
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/admin/reset-password")
def admin_reset_password(body: AdminResetPasswordBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, write=True, role=auth.ADMIN, repository=repository)
        result = repository.reset_student_password(body.email)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, write=True, role=auth.ADMIN)
        ket_qua = auth.DichVuXacThuc(ket_noi).cap_lai_mat_khau_tam(body.email)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua
