"""Đọc phiên, kiểm tra vai trò/CSRF và lấy kết nối dùng chung cho các chức năng."""

import hmac

from backend.app.database import build_engine
from backend.app.development_db import development_engine
from backend.app.dung_chung.firebase import get_firestore_client
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.dung_chung.xac_thuc.firestore_repository import FirestoreAccountRepository
from backend.app.sinh_vien.ho_so import dich_vu as profile


def lay_bo_ket_noi(request):
    if request.app.state.settings.storage_backend == "firestore":
        raise auth.AuthError(
            503,
            "FIRESTORE_ROUTE_NOT_READY",
            "Chức năng này chưa được chuyển sang Firestore.",
        )
    engine = getattr(request.app.state, "db_engine", None)
    if engine is None:
        settings = request.app.state.settings
        if settings.app_env == "development" and (not settings.database_url):
            engine = development_engine()
        elif settings.database_url:
            engine = build_engine(settings.database_url)
        else:
            raise auth.AuthError(
                503, "DATABASE_UNAVAILABLE", "Chưa thể kết nối dữ liệu. Vui lòng thử lại."
            )
        request.app.state.db_engine = engine
        request.app.state.owns_db_engine = True
    return engine


def lay_firestore(request):
    settings = request.app.state.settings
    if settings.storage_backend != "firestore":
        raise ValueError("Firestore is not the selected storage backend")
    client = get_firestore_client(
        settings.firebase_project_id,
        settings.firebase_client_email,
        settings.firebase_private_key,
    )
    return FirestoreAccountRepository(client)


def kiem_tra_cung_nguon(request):
    origin = request.headers.get("origin")
    expected = str(request.base_url).rstrip("/")
    if request.headers.get("sec-fetch-site") == "cross-site" or (origin and origin != expected):
        raise auth.AuthError(403, "ORIGIN_REJECTED", "Yêu cầu không hợp lệ.")


def lay_phien(cn, request, write=False, *, role=auth.STUDENT):
    raw = request.cookies.get(auth.COOKIE)
    session = auth.DichVuXacThuc(cn).tim_phien(raw)
    return kiem_tra_phien(session, request, write, role=role, raw=raw)


def lay_phien_firestore(request, write=False, *, role=auth.STUDENT, repository=None):
    raw = request.cookies.get(auth.COOKIE)
    repository = repository or lay_firestore(request)
    session = repository.session(raw)
    return kiem_tra_phien(session, request, write, role=role, raw=raw)


def kiem_tra_phien(session, request, write=False, *, role=auth.STUDENT, raw=None):
    if role == auth.ADMIN:
        if session["vaiTro"] != auth.ADMIN:
            raise auth.AuthError(403, "ADMIN_REQUIRED", "Chức năng này dành cho Quản trị viên.")
    elif role is not None:
        profile.DichVuHoSo.yeu_cau_sinh_vien(session)
    if write:
        kiem_tra_cung_nguon(request)
        value = request.headers.get("x-csrf-token", "")
        try:
            valid = value.isascii() and hmac.compare_digest(value, auth.DichVuXacThuc.ma_csrf(raw))
        except (UnicodeEncodeError, TypeError):
            valid = False
        if not valid:
            raise auth.AuthError(
                403, "CSRF_REJECTED", "Yêu cầu không hợp lệ. Vui lòng tải lại trang."
            )
    return session
