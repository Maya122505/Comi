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
SIGNING_KEY = (os.getenv("COMI_AUTH_SECRET") or os.getenv("MAMPLAN_AUTH_SECRET", "")).encode() or secrets.token_bytes(32)
COOKIE = "mamplan_session"
ACTIVE = "HOAT_DONG"
STUDENT = "SINH_VIEN"
ADMIN = "QUAN_TRI_VIEN"


class AuthError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message
        super().__init__(code)


def utcnow():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)


def normalize_email(email):
    return email.strip().lower()


def password_hash(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf8"), salt=salt, n=32768, r=8, p=1, dklen=32, maxmem=64 * 1024 * 1024
    )
    return (
        "scrypt$32768$8$1$"
        + base64.b64encode(salt).decode("ascii")
        + "$"
        + base64.b64encode(digest).decode("ascii")
    )


def password_valid(password, encoded):
    try:
        method, n, r, p, salt, digest = encoded.split("$")
        if (method, n, r, p) != ("scrypt", "32768", "8", "1"):
            return False
        actual = hashlib.scrypt(
            password.encode("utf8"),
            salt=base64.b64decode(salt, validate=True),
            n=32768,
            r=8,
            p=1,
            dklen=32,
            maxmem=64 * 1024 * 1024,
        )
        return hmac.compare_digest(actual, base64.b64decode(digest, validate=True))
    except (ValueError, TypeError):
        return False


# Same work factor for an unknown email; not a password/account usable to sign in.
DUMMY_HASH = password_hash(secrets.token_urlsafe(32))


def token_hash(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def csrf_token(token):
    return hmac.new(token.encode("ascii"), b"mamplan:csrf:v1", hashlib.sha256).hexdigest()


def register(engine, name, email, password):
    now = utcnow()
    payload = dict(
        hoTen=name.strip(),
        email=normalize_email(email),
        matKhauHash=password_hash(password),
        vaiTro=STUDENT,
        trangThai=ACTIVE,
        soLanDangNhapSai=0,
        khoaDangNhapDen=None,
        ngayTao=now,
    )
    try:
        with engine.begin() as cn:
            key = cn.execute(ACCOUNT.insert().values(**payload)).inserted_primary_key[0]
    except IntegrityError as ex:
        if any(code in str(ex.orig) for code in ("2601", "2627")):
            raise AuthError(
                409, "EMAIL_IN_USE", "Email đã được sử dụng để đăng ký tài khoản."
            ) from None
        raise
    return {"maTaiKhoan": key, "message": "Đăng ký tài khoản thành công. Vui lòng đăng nhập."}


def issue_token(account, now=None):
    now = now or utcnow()
    claims = {
        "sub": account,
        "iat": int(now.replace(tzinfo=dt.timezone.utc).timestamp()),
        "exp": int((now + dt.timedelta(hours=24)).replace(tzinfo=dt.timezone.utc).timestamp()),
        "nonce": secrets.token_hex(16),
    }
    body = (
        base64.urlsafe_b64encode(json.dumps(claims, separators=(",", ":")).encode())
        .decode()
        .rstrip("=")
    )
    return body + "." + hmac.new(SIGNING_KEY, body.encode(), hashlib.sha256).hexdigest()


def lookup_session(connection, raw_token, now=None):
    now = now or utcnow()
    try:
        if not raw_token or len(raw_token) > 1024 or not raw_token.isascii():
            raise ValueError()
        body, signature = raw_token.split(".")
        if not hmac.compare_digest(
            signature, hmac.new(SIGNING_KEY, body.encode(), hashlib.sha256).hexdigest()
        ):
            raise ValueError()
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        stamp = int(now.replace(tzinfo=dt.timezone.utc).timestamp())
        if (
            type(claims["sub"]) is not int
            or claims["sub"] <= 0
            or claims["exp"] <= stamp
            or claims["iat"] > stamp
            or claims["exp"] - claims["iat"] != 86400
        ):
            raise ValueError()
    except (ValueError, KeyError, TypeError, UnicodeError):
        raise AuthError(
            401,
            "SESSION_REQUIRED",
            "Phiên đăng nhập không hợp lệ hoặc đã hết hạn. Vui lòng đăng nhập lại.",
        ) from None
    row = (
        connection.execute(
            sa.select(
                ACCOUNT.c.maTaiKhoan, ACCOUNT.c.hoTen, ACCOUNT.c.email, ACCOUNT.c.vaiTro
            ).where(ACCOUNT.c.maTaiKhoan == claims["sub"], ACCOUNT.c.trangThai == ACTIVE)
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AuthError(401, "SESSION_REQUIRED", "Vui lòng đăng nhập lại.")
    return dict(row) | {
        "thoiDiemHetHan": dt.datetime.fromtimestamp(claims["exp"], dt.timezone.utc).replace(
            tzinfo=None
        )
    }


def login(engine, email, password, current_token=None):
    now = utcnow()
    error = None
    result = None
    # Serialize password counter updates for the same account; do not revoke other sessions.
    with engine.begin() as cn:
        if current_token:
            try:
                current = lookup_session(cn, current_token, now)
            except AuthError:
                pass
            else:
                return current, None
        row = (
            cn.execute(
                sa.select(ACCOUNT)
                .where(ACCOUNT.c.email == normalize_email(email))
                .with_hint(ACCOUNT, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            password_valid(password, DUMMY_HASH)
            error = AuthError(
                401,
                "INVALID_CREDENTIALS",
                "Email hoặc mật khẩu không chính xác. Vui lòng kiểm tra lại.",
            )
        elif row["khoaDangNhapDen"] and row["khoaDangNhapDen"] > now:
            error = AuthError(
                423,
                "LOGIN_LOCKED",
                "Đăng nhập tạm khóa đến " + row["khoaDangNhapDen"].isoformat() + "Z.",
            )
        else:
            expired_lock = row["khoaDangNhapDen"] is not None and row["khoaDangNhapDen"] <= now
            count = 0 if expired_lock else row["soLanDangNhapSai"]
            if not password_valid(password, row["matKhauHash"]) or row["trangThai"] != ACTIVE:
                count += 1
                until = now + dt.timedelta(minutes=15) if count >= 5 else None
                cn.execute(
                    ACCOUNT.update()
                    .where(ACCOUNT.c.maTaiKhoan == row["maTaiKhoan"])
                    .values(soLanDangNhapSai=count, khoaDangNhapDen=until)
                )
                error = (
                    AuthError(
                        423, "LOGIN_LOCKED", "Đăng nhập tạm khóa đến " + until.isoformat() + "Z."
                    )
                    if until
                    else AuthError(
                        401,
                        "INVALID_CREDENTIALS",
                        "Email hoặc mật khẩu không chính xác. Vui lòng kiểm tra lại.",
                    )
                )
            else:
                token = issue_token(row["maTaiKhoan"], now)
                cn.execute(
                    ACCOUNT.update()
                    .where(ACCOUNT.c.maTaiKhoan == row["maTaiKhoan"])
                    .values(soLanDangNhapSai=0, khoaDangNhapDen=None)
                )
                result = lookup_session(cn, token, now), token
    # Raise after committing invalid-attempt counters, never rollback the lock counter itself.
    if error:
        raise error
    return result


def logout(engine, raw_token):
    # Stateless auth: the router clears the current browser cookie. No server-side
    # token revocation is promised; copied tokens expire at their signed deadline.
    return None


def public_session(engine, session, token):
    from backend.app.services.profile import current

    complete = False
    profile_error = False
    if session["vaiTro"] != ADMIN:
        try:
            with engine.begin() as cn:
                complete = current(cn, session["maTaiKhoan"])["complete"]
        except SQLAlchemyError:
            # Authentication already succeeded; retain the valid session and an
            # unknown completeness state, rather than inventing a missing profile.
            complete = None
            profile_error = True
            logging.getLogger("mamplan").warning("Profile unavailable after session authentication")
    return {
        "account": {
            "maTaiKhoan": session["maTaiKhoan"],
            "hoTen": session["hoTen"],
            "email": session["email"],
            "vaiTro": session["vaiTro"],
        },
        "expiresAt": session["thoiDiemHetHan"].isoformat() + "Z",
        "csrfToken": csrf_token(token),
        "profileComplete": complete,
        "profileLoadError": profile_error,
        "destination": "admin"
        if session["vaiTro"] == ADMIN
        else (None if profile_error else ("home" if complete else "profile")),
    }
