"""UC1/R01/R08/R09 and confirmed OQ-04. No schema changes."""

import base64
import datetime as dt
import hashlib
import hmac
import json
import logging
import os
import secrets

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.app.models import metadata

ACCOUNT = metadata.tables["dbo.TaiKhoan"]
SIGNING_KEY = (
    os.getenv("COMI_AUTH_SECRET") or os.getenv("MAMPLAN_AUTH_SECRET", "")
).encode() or secrets.token_bytes(32)
COOKIE = "mamplan_session"
ACTIVE = "HOAT_DONG"
STUDENT = "SINH_VIEN"
ADMIN = "QUAN_TRI_VIEN"


class AuthError(Exception):
    def __init__(self, status, code, thong_bao):
        self.status, self.code, self.message = (status, code, thong_bao)
        super().__init__(code)


class DichVuXacThuc:
    """Xử lý DichVuXacThuc.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    @staticmethod
    def gio_utc():
        return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)

    @staticmethod
    def chuan_hoa_email(email):
        return email.strip().lower()

    @staticmethod
    def bam_mat_khau(mat_khau):
        muoi_bam = secrets.token_bytes(16)
        chuoi_bam = hashlib.scrypt(
            mat_khau.encode("utf8"),
            salt=muoi_bam,
            n=32768,
            r=8,
            p=1,
            dklen=32,
            maxmem=64 * 1024 * 1024,
        )
        return (
            "scrypt$32768$8$1$"
            + base64.b64encode(muoi_bam).decode("ascii")
            + "$"
            + base64.b64encode(chuoi_bam).decode("ascii")
        )

    @staticmethod
    def kiem_tra_mat_khau(mat_khau, da_ma_hoa):
        try:
            method, n, r, p, muoi_bam, chuoi_bam = da_ma_hoa.split("$")
            if (method, n, r, p) != ("scrypt", "32768", "8", "1"):
                return False
            thuc_te = hashlib.scrypt(
                mat_khau.encode("utf8"),
                salt=base64.b64decode(muoi_bam, validate=True),
                n=32768,
                r=8,
                p=1,
                dklen=32,
                maxmem=64 * 1024 * 1024,
            )
            return hmac.compare_digest(thuc_te, base64.b64decode(chuoi_bam, validate=True))
        except (ValueError, TypeError):
            return False

    @staticmethod
    def bam_ma_phien(ma_phien):
        return hashlib.sha256(ma_phien.encode("ascii")).hexdigest()

    @staticmethod
    def ma_csrf(ma_phien):
        return hmac.new(ma_phien.encode("ascii"), b"mamplan:csrf:v1", hashlib.sha256).hexdigest()

    @staticmethod
    def dang_ky(engine, ten, email, mat_khau):
        thoi_diem_hien_tai = DichVuXacThuc.gio_utc()
        du_lieu_gui = dict(
            hoTen=ten.strip(),
            email=DichVuXacThuc.chuan_hoa_email(email),
            matKhauHash=DichVuXacThuc.bam_mat_khau(mat_khau),
            vaiTro=STUDENT,
            trangThai=ACTIVE,
            soLanDangNhapSai=0,
            khoaDangNhapDen=None,
            ngayTao=thoi_diem_hien_tai,
        )
        try:
            with engine.begin() as ket_noi:
                khoa = ket_noi.execute(ACCOUNT.insert().values(**du_lieu_gui)).inserted_primary_key[
                    0
                ]
        except IntegrityError as ex:
            if any((code in str(ex.orig) for code in ("2601", "2627"))):
                raise AuthError(
                    409, "EMAIL_IN_USE", "Email đã được sử dụng để đăng ký tài khoản."
                ) from None
            raise
        return {
            "maTaiKhoan": khoa,
            "message": "Đăng ký tài khoản thành công. Vui lòng đăng nhập.",
        }

    def doi_mat_khau(self, ma_tai_khoan, mat_khau_cu, mat_khau_moi):
        ket_noi = self.ket_noi
        dong = (
            ket_noi.execute(
                sa.select(ACCOUNT)
                .where(ACCOUNT.c.maTaiKhoan == ma_tai_khoan, ACCOUNT.c.trangThai == ACTIVE)
                .with_hint(ACCOUNT, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise AuthError(404, "ACCOUNT_NOT_FOUND", "Không tìm thấy tài khoản.")
        if not DichVuXacThuc.kiem_tra_mat_khau(mat_khau_cu, dong["matKhauHash"]):
            raise AuthError(
                401, "INVALID_CURRENT_PASSWORD", "Mật khẩu hiện tại không chính xác."
            )
        if mat_khau_cu == mat_khau_moi:
            raise AuthError(
                422, "SAME_PASSWORD", "Mật khẩu mới phải khác mật khẩu hiện tại."
            )
        ket_noi.execute(
            ACCOUNT.update()
            .where(ACCOUNT.c.maTaiKhoan == ma_tai_khoan)
            .values(
                matKhauHash=DichVuXacThuc.bam_mat_khau(mat_khau_moi),
                soLanDangNhapSai=0,
                khoaDangNhapDen=None,
            )
        )
        return {"message": "Đổi mật khẩu thành công."}

    def cap_lai_mat_khau_tam(self, email):
        ket_noi = self.ket_noi
        email_chuan = DichVuXacThuc.chuan_hoa_email(email)
        dong = (
            ket_noi.execute(
                sa.select(ACCOUNT)
                .where(
                    ACCOUNT.c.email == email_chuan,
                    ACCOUNT.c.vaiTro == STUDENT,
                    ACCOUNT.c.trangThai == ACTIVE,
                )
                .with_hint(ACCOUNT, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise AuthError(
                404,
                "ACCOUNT_NOT_FOUND",
                "Không tìm thấy tài khoản sinh viên đang hoạt động với email này.",
            )
        mat_khau_tam = "Comi-" + secrets.token_urlsafe(12)
        ket_noi.execute(
            ACCOUNT.update()
            .where(ACCOUNT.c.maTaiKhoan == dong["maTaiKhoan"])
            .values(
                matKhauHash=DichVuXacThuc.bam_mat_khau(mat_khau_tam),
                soLanDangNhapSai=0,
                khoaDangNhapDen=None,
            )
        )
        return {
            "email": dong["email"],
            "hoTen": dong["hoTen"],
            "temporaryPassword": mat_khau_tam,
            "message": "Đã cấp lại mật khẩu tạm thời và mở khóa đăng nhập (nếu bị khóa). Hãy gửi mật khẩu này cho sinh viên và nhắc đổi mật khẩu sau khi đăng nhập.",
        }

    @staticmethod
    def cap_ma_phien(ma_tai_khoan, thoi_diem_hien_tai=None):
        thoi_diem_hien_tai = thoi_diem_hien_tai or DichVuXacThuc.gio_utc()
        claims = {
            "sub": ma_tai_khoan,
            "iat": int(thoi_diem_hien_tai.replace(tzinfo=dt.timezone.utc).timestamp()),
            "exp": int(
                (thoi_diem_hien_tai + dt.timedelta(hours=24))
                .replace(tzinfo=dt.timezone.utc)
                .timestamp()
            ),
            "nonce": secrets.token_hex(16),
        }
        noi_dung = (
            base64.urlsafe_b64encode(json.dumps(claims, separators=(",", ":")).encode())
            .decode()
            .rstrip("=")
        )
        return noi_dung + "." + hmac.new(SIGNING_KEY, noi_dung.encode(), hashlib.sha256).hexdigest()

    @staticmethod
    def giai_ma_phien(ma_phien_goc, thoi_diem_hien_tai=None):
        """Verify the signed stateless cookie independently of the account store."""
        thoi_diem_hien_tai = thoi_diem_hien_tai or DichVuXacThuc.gio_utc()
        try:
            if not ma_phien_goc or len(ma_phien_goc) > 1024 or (not ma_phien_goc.isascii()):
                raise ValueError()
            noi_dung, signature = ma_phien_goc.split(".")
            if not hmac.compare_digest(
                signature, hmac.new(SIGNING_KEY, noi_dung.encode(), hashlib.sha256).hexdigest()
            ):
                raise ValueError()
            claims = json.loads(base64.urlsafe_b64decode(noi_dung + "=" * (-len(noi_dung) % 4)))
            stamp = int(thoi_diem_hien_tai.replace(tzinfo=dt.timezone.utc).timestamp())
            if (
                type(claims["sub"]) is not int
                or claims["sub"] <= 0
                or claims["exp"] <= stamp
                or (claims["iat"] > stamp)
                or (claims["exp"] - claims["iat"] != 86400)
            ):
                raise ValueError()
        except (ValueError, KeyError, TypeError, UnicodeError):
            raise AuthError(
                401,
                "SESSION_REQUIRED",
                "Phiên đăng nhập không hợp lệ hoặc đã hết hạn. Vui lòng đăng nhập lại.",
            ) from None
        return claims

    def tim_phien(self, ma_phien_goc, thoi_diem_hien_tai=None):
        ket_noi = self.ket_noi
        claims = self.giai_ma_phien(ma_phien_goc, thoi_diem_hien_tai)
        dong = (
            ket_noi.execute(
                sa.select(
                    ACCOUNT.c.maTaiKhoan, ACCOUNT.c.hoTen, ACCOUNT.c.email, ACCOUNT.c.vaiTro
                ).where(ACCOUNT.c.maTaiKhoan == claims["sub"], ACCOUNT.c.trangThai == ACTIVE)
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise AuthError(401, "SESSION_REQUIRED", "Vui lòng đăng nhập lại.")
        return dict(dong) | {
            "thoiDiemHetHan": dt.datetime.fromtimestamp(claims["exp"], dt.timezone.utc).replace(
                tzinfo=None
            )
        }

    @staticmethod
    def dang_nhap(engine, email, mat_khau, ma_phien_hien_tai=None):
        thoi_diem_hien_tai = DichVuXacThuc.gio_utc()
        loi = None
        ket_qua = None
        email_chuan_hoa = DichVuXacThuc.chuan_hoa_email(email)
        # Serialize password counter updates for the same account; do not revoke other sessions.
        with engine.begin() as ket_noi:
            if ma_phien_hien_tai:
                try:
                    hien_tai = DichVuXacThuc(ket_noi).tim_phien(
                        ma_phien_hien_tai, thoi_diem_hien_tai
                    )
                except AuthError:
                    pass
                else:
                    # Reuse is valid only when the explicit login targets the same account.
                    # A different email must be authenticated so one browser can switch accounts.
                    if hien_tai["email"] == email_chuan_hoa:
                        return (hien_tai, None)
            dong = (
                ket_noi.execute(
                    sa.select(ACCOUNT)
                    .where(ACCOUNT.c.email == email_chuan_hoa)
                    .with_hint(ACCOUNT, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
                )
                .mappings()
                .one_or_none()
            )
            if dong is None:
                DichVuXacThuc.kiem_tra_mat_khau(mat_khau, DUMMY_HASH)
                loi = AuthError(
                    401,
                    "INVALID_CREDENTIALS",
                    "Email hoặc mật khẩu không chính xác. Vui lòng kiểm tra lại.",
                )
            elif dong["khoaDangNhapDen"] and dong["khoaDangNhapDen"] > thoi_diem_hien_tai:
                loi = AuthError(
                    423,
                    "LOGIN_LOCKED",
                    "Đăng nhập tạm khóa đến " + dong["khoaDangNhapDen"].isoformat() + "Z.",
                )
            else:
                expired_lock = (
                    dong["khoaDangNhapDen"] is not None
                    and dong["khoaDangNhapDen"] <= thoi_diem_hien_tai
                )
                so_luong = 0 if expired_lock else dong["soLanDangNhapSai"]
                if (
                    not DichVuXacThuc.kiem_tra_mat_khau(mat_khau, dong["matKhauHash"])
                    or dong["trangThai"] != ACTIVE
                ):
                    so_luong += 1
                    until = thoi_diem_hien_tai + dt.timedelta(minutes=15) if so_luong >= 5 else None
                    ket_noi.execute(
                        ACCOUNT.update()
                        .where(ACCOUNT.c.maTaiKhoan == dong["maTaiKhoan"])
                        .values(soLanDangNhapSai=so_luong, khoaDangNhapDen=until)
                    )
                    loi = (
                        AuthError(
                            423,
                            "LOGIN_LOCKED",
                            "Đăng nhập tạm khóa đến " + until.isoformat() + "Z.",
                        )
                        if until
                        else AuthError(
                            401,
                            "INVALID_CREDENTIALS",
                            "Email hoặc mật khẩu không chính xác. Vui lòng kiểm tra lại.",
                        )
                    )
                else:
                    ma_phien = DichVuXacThuc.cap_ma_phien(dong["maTaiKhoan"], thoi_diem_hien_tai)
                    ket_noi.execute(
                        ACCOUNT.update()
                        .where(ACCOUNT.c.maTaiKhoan == dong["maTaiKhoan"])
                        .values(soLanDangNhapSai=0, khoaDangNhapDen=None)
                    )
                    ket_qua = (
                        DichVuXacThuc(ket_noi).tim_phien(ma_phien, thoi_diem_hien_tai),
                        ma_phien,
                    )
        # Raise after committing invalid-attempt counters, never rollback the lock counter itself.
        if loi:
            raise loi
        return ket_qua

    @staticmethod
    def dang_xuat(engine, ma_phien_goc):
        # Stateless auth: the router clears the current browser cookie. No server-side
        # token revocation is promised; copied tokens expire at their signed deadline.
        return None

    @staticmethod
    def du_lieu_phien(engine, phien, ma_phien):
        from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo

        complete = False
        profile_error = False
        if phien["vaiTro"] != ADMIN:
            try:
                with engine.begin() as ket_noi:
                    complete = DichVuHoSo(ket_noi).lay_hien_tai(phien["maTaiKhoan"])["complete"]
            except SQLAlchemyError:
                # Authentication already succeeded; retain the valid session and an
                # unknown completeness state, rather than inventing a missing profile.
                complete = None
                profile_error = True
                logging.getLogger("mamplan").warning(
                    "Profile unavailable after session authentication"
                )
        return {
            "account": {
                "maTaiKhoan": phien["maTaiKhoan"],
                "hoTen": phien["hoTen"],
                "email": phien["email"],
                "vaiTro": phien["vaiTro"],
            },
            "expiresAt": phien["thoiDiemHetHan"].isoformat() + "Z",
            "csrfToken": DichVuXacThuc.ma_csrf(ma_phien),
            "profileComplete": complete,
            "profileLoadError": profile_error,
            "destination": "admin"
            if phien["vaiTro"] == ADMIN
            else None
            if profile_error
            else "home"
            if complete
            else "profile",
        }


# Same work factor for an unknown email; not a password/account usable to sign in.
DUMMY_HASH = DichVuXacThuc.bam_mat_khau(secrets.token_urlsafe(32))
