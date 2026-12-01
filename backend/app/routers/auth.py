"""Same-origin session API; role is never accepted from registration input."""

import hmac
import re

from fastapi import APIRouter, Request, Response
from pydantic import Field, SecretStr, field_validator, model_validator

from backend.app.database import build_engine
from backend.app.development_db import development_engine
from backend.app.services import auth
from backend.app.validation import RequestBody

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def engine_for(request):
    engine = getattr(request.app.state, "db_engine", None)
    if engine is None:
        settings = request.app.state.settings
        if settings.app_env == "development" and not settings.database_url:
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


def same_origin(request):
    origin = request.headers.get("origin")
    expected = str(request.base_url).rstrip("/")
    if request.headers.get("sec-fetch-site") == "cross-site" or (origin and origin != expected):
        raise auth.AuthError(403, "ORIGIN_REJECTED", "Yêu cầu không hợp lệ.")


class LoginBody(RequestBody):
    email: str = Field(min_length=3, max_length=255)
    password: SecretStr

    @field_validator("email")
    @classmethod
    def email_format(cls, value):
        value = value.strip()
        if not value.isascii() or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Email không đúng định dạng")
        return value

    @field_validator("password")
    @classmethod
    def password_size(cls, value):
        if not 1 <= len(value.get_secret_value()) <= 128:
            raise ValueError("Password required and at most128 characters")
        return value


class RegisterBody(LoginBody):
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
        if not 15 <= len(self.password.get_secret_value()) <= 128:
            raise ValueError("Password must have15–128 characters")
        if self.password.get_secret_value() != self.confirmPassword.get_secret_value():
            raise ValueError("Password confirmation mismatch")
        return self


@router.post("/register", status_code=201)
def register(body: RegisterBody, request: Request):
    same_origin(request)
    return auth.register(
        engine_for(request), body.hoTen, body.email, body.password.get_secret_value()
    )


@router.post("/login")
def login(body: LoginBody, request: Request, response: Response):
    same_origin(request)
    engine = engine_for(request)
    old = request.cookies.get(auth.COOKIE)
    session, new = auth.login(engine, body.email, body.password.get_secret_value(), old)
    token = new or old
    result = auth.public_session(engine, session, token)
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
    engine = engine_for(request)
    raw = request.cookies.get(auth.COOKIE)
    with engine.connect() as cn:
        session = auth.lookup_session(cn, raw)
    response.headers["Cache-Control"] = "no-store"
    return auth.public_session(engine, session, raw)


@router.post("/logout", status_code=204)
def logout(request: Request):
    same_origin(request)
    raw = request.cookies.get(auth.COOKIE)
    # Expired/revoked sessions can still be signed out safely. Repeating logout is idempotent.
    if raw:
        try:
            expected = auth.csrf_token(raw)
        except UnicodeEncodeError:
            expected = "invalid"
        supplied = request.headers.get("x-csrf-token", "")
        if not supplied or not supplied.isascii() or not hmac.compare_digest(supplied, expected):
            raise auth.AuthError(
                403, "CSRF_REJECTED", "Yêu cầu không hợp lệ. Vui lòng tải lại trang."
            )
        auth.logout(engine_for(request), raw)
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    response.delete_cookie(
        auth.COOKIE,
        path="/api",
        httponly=True,
        secure=request.app.state.settings.app_env == "production",
        samesite="strict",
    )
    return response
