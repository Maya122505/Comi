"""Firestore account persistence for the staged Comi migration.

The live authentication router still uses SQL until every dependent endpoint has
been migrated. Document IDs retain SQL account IDs so existing references survive.
"""

import datetime as dt
import hashlib
import logging
import secrets

from google.api_core.exceptions import GoogleAPICallError
from google.cloud import firestore

from backend.app.dung_chung.co_so_firestore import KhoDuLieuFirestoreCoSo
from backend.app.dung_chung.xac_thuc.dich_vu import (
    ACTIVE,
    ADMIN,
    DUMMY_HASH,
    STUDENT,
    AuthError,
    DichVuXacThuc,
)


def email_document_id(email: str) -> str:
    normalized = email.strip().lower()
    if not normalized:
        raise ValueError("Email is required")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class DuplicateEmailError(Exception):
    """The email already belongs to an account."""


class FirestoreAccountRepository(KhoDuLieuFirestoreCoSo):
    """Account reads are direct document lookups; registration is atomic."""

    def __init__(self, client):
        super().__init__(client)

    def account_ref(self, account_id: int):
        if type(account_id) is not int or account_id <= 0:
            raise ValueError("A positive account ID is required")
        return self.client.collection("accounts").document(str(account_id))

    def email_ref(self, email: str):
        return self.client.collection("account_emails").document(email_document_id(email))

    def get(self, account_id: int):
        snapshot = self.account_ref(account_id).get()
        return snapshot.to_dict() if snapshot.exists else None

    def find_by_email(self, email: str):
        index = self.email_ref(email).get()
        if not index.exists:
            return None
        account_id = index.to_dict()["maTaiKhoan"]
        return self.get(account_id)

    def session(self, cookie: str, now=None):
        """Verify the existing cookie and read only its owner's account document."""
        claims = DichVuXacThuc.giai_ma_phien(cookie, now)
        account = self.get(claims["sub"])
        if account is None or account.get("trangThai") != ACTIVE:
            raise AuthError(401, "SESSION_REQUIRED", "Vui lòng đăng nhập lại.")
        return {
            key: account[key] for key in ("maTaiKhoan", "hoTen", "email", "vaiTro")
        } | {
            "thoiDiemHetHan": dt.datetime.fromtimestamp(
                claims["exp"], dt.timezone.utc
            ).replace(tzinfo=None)
        }

    def session_response(self, cookie: str, now=None):
        """Build the current /auth/me and /auth/login response without SQL reads."""
        session = self.session(cookie, now)
        complete = False
        profile_error = False
        if session["vaiTro"] != ADMIN:
            from backend.app.sinh_vien.ho_so.firestore_repository import FirestoreProfileRepository

            try:
                complete = FirestoreProfileRepository(self.client).read(
                    session["maTaiKhoan"]
                )["complete"]
            except GoogleAPICallError:
                complete = None
                profile_error = True
                logging.getLogger("mamplan").warning(
                    "Profile unavailable after session authentication"
                )
        return {
            "account": {
                key: session[key] for key in ("maTaiKhoan", "hoTen", "email", "vaiTro")
            },
            "expiresAt": session["thoiDiemHetHan"].isoformat() + "Z",
            "csrfToken": DichVuXacThuc.ma_csrf(cookie),
            "profileComplete": complete,
            "profileLoadError": profile_error,
            "destination": "admin"
            if session["vaiTro"] == ADMIN
            else None
            if profile_error
            else "home"
            if complete
            else "profile",
        }

    @staticmethod
    def _utc_naive(value):
        if value is None:
            return None
        return value.astimezone(dt.timezone.utc).replace(tzinfo=None) if value.tzinfo else value

    def authenticate(self, email: str, password: str, current_cookie: str | None = None):
        """Preserve SQL login error codes, lock counter and 24-hour signed cookie."""
        normalized = email.strip().lower()
        now = DichVuXacThuc.gio_utc()
        if current_cookie:
            try:
                current = self.session(current_cookie, now)
            except AuthError:
                pass
            else:
                if current["email"] == normalized:
                    return current, None
        index_ref = self.email_ref(normalized)
        transaction = self.client.transaction()

        @firestore.transactional
        def check(txn):
            index = index_ref.get(transaction=txn)
            if not index.exists:
                DichVuXacThuc.kiem_tra_mat_khau(password, DUMMY_HASH)
                return AuthError(
                    401, "INVALID_CREDENTIALS",
                    "Email hoặc mật khẩu không chính xác. Vui lòng kiểm tra lại.",
                ), None
            account_ref = self.account_ref(index.to_dict()["maTaiKhoan"])
            snapshot = account_ref.get(transaction=txn)
            if not snapshot.exists:
                raise RuntimeError("Account email index is inconsistent")
            account = snapshot.to_dict()
            locked_until = self._utc_naive(account.get("khoaDangNhapDen"))
            if locked_until and locked_until > now:
                return AuthError(
                    423, "LOGIN_LOCKED", "Đăng nhập tạm khóa đến "
                    + locked_until.isoformat() + "Z.",
                ), None
            count = 0 if locked_until and locked_until <= now else account["soLanDangNhapSai"]
            if (
                not DichVuXacThuc.kiem_tra_mat_khau(password, account["matKhauHash"])
                or account["trangThai"] != ACTIVE
            ):
                count += 1
                until = now + dt.timedelta(minutes=15) if count >= 5 else None
                txn.update(account_ref, {"soLanDangNhapSai": count, "khoaDangNhapDen": until})
                if until:
                    return AuthError(
                        423, "LOGIN_LOCKED", "Đăng nhập tạm khóa đến "
                        + until.isoformat() + "Z.",
                    ), None
                return AuthError(
                    401, "INVALID_CREDENTIALS",
                    "Email hoặc mật khẩu không chính xác. Vui lòng kiểm tra lại.",
                ), None
            txn.update(account_ref, {"soLanDangNhapSai": 0, "khoaDangNhapDen": None})
            return None, DichVuXacThuc.cap_ma_phien(account["maTaiKhoan"], now)

        error, token = check(transaction)
        if error:
            raise error
        return self.session(token, now), token

    def register(self, account: dict):
        """Reserve a numeric ID and normalized email in one Firestore transaction.

        The migration must initialize `migration_meta/account_sequence.next_id`
        above the maximum imported SQL account ID before registration is enabled.
        """
        email = account["email"].strip().lower()
        index_ref = self.email_ref(email)
        sequence_ref = self.client.collection("migration_meta").document("account_sequence")
        transaction = self.client.transaction()

        @firestore.transactional
        def create(txn):
            index = index_ref.get(transaction=txn)
            sequence = sequence_ref.get(transaction=txn)
            if index.exists:
                raise DuplicateEmailError(email)
            if not sequence.exists:
                raise RuntimeError("Account sequence has not been initialized")
            account_id = sequence.to_dict()["next_id"]
            if type(account_id) is not int or account_id <= 0:
                raise RuntimeError("Invalid account sequence")
            data = dict(account, maTaiKhoan=account_id, email=email)
            txn.set(self.account_ref(account_id), data)
            txn.set(index_ref, {"maTaiKhoan": account_id})
            txn.update(sequence_ref, {"next_id": account_id + 1})
            return account_id

        return create(transaction)

    def change_password(self, account_id: int, current_password: str, new_password: str):
        """Match the SQL password change contract with one account transaction."""
        account_ref = self.account_ref(account_id)
        transaction = self.client.transaction()

        @firestore.transactional
        def change(txn):
            snapshot = account_ref.get(transaction=txn)
            if not snapshot.exists or snapshot.to_dict().get("trangThai") != ACTIVE:
                raise AuthError(404, "ACCOUNT_NOT_FOUND", "Không tìm thấy tài khoản.")
            account = snapshot.to_dict()
            if not DichVuXacThuc.kiem_tra_mat_khau(current_password, account["matKhauHash"]):
                raise AuthError(401, "INVALID_CURRENT_PASSWORD", "Mật khẩu hiện tại không chính xác.")
            if current_password == new_password:
                raise AuthError(422, "SAME_PASSWORD", "Mật khẩu mới phải khác mật khẩu hiện tại.")
            txn.update(account_ref, {
                "matKhauHash": DichVuXacThuc.bam_mat_khau(new_password),
                "soLanDangNhapSai": 0,
                "khoaDangNhapDen": None,
            })

        change(transaction)
        return {"message": "Đổi mật khẩu thành công."}

    def reset_student_password(self, email: str):
        """Issue a temporary password only for an active student account."""
        index_ref = self.email_ref(email)
        transaction = self.client.transaction()

        @firestore.transactional
        def reset(txn):
            index = index_ref.get(transaction=txn)
            account_ref = self.account_ref(index.to_dict()["maTaiKhoan"]) if index.exists else None
            snapshot = account_ref.get(transaction=txn) if account_ref else None
            if not snapshot or not snapshot.exists:
                raise AuthError(404, "ACCOUNT_NOT_FOUND", "Không tìm thấy tài khoản sinh viên đang hoạt động với email này.")
            account = snapshot.to_dict()
            if account["vaiTro"] != STUDENT or account["trangThai"] != ACTIVE:
                raise AuthError(404, "ACCOUNT_NOT_FOUND", "Không tìm thấy tài khoản sinh viên đang hoạt động với email này.")
            temporary_password = "Comi-" + secrets.token_urlsafe(12)
            txn.update(account_ref, {
                "matKhauHash": DichVuXacThuc.bam_mat_khau(temporary_password),
                "soLanDangNhapSai": 0,
                "khoaDangNhapDen": None,
            })
            return {
                "email": account["email"],
                "hoTen": account["hoTen"],
                "temporaryPassword": temporary_password,
                "message": "Đã cấp lại mật khẩu tạm thời và mở khóa đăng nhập (nếu bị khóa). Hãy gửi mật khẩu này cho sinh viên và nhắc đổi mật khẩu sau khi đăng nhập.",
            }

        return reset(transaction)
