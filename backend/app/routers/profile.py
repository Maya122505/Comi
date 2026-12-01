"""Authenticated own-profile API. No account/profile ID accepted from client."""

import datetime as dt
import hmac
from decimal import Decimal
from typing import Annotated, Literal

import sqlalchemy as sa
from fastapi import APIRouter, Request, Response
from pydantic import Field, field_validator, model_validator

from backend.app.routers.auth import engine_for, same_origin
from backend.app.services import auth, profile
from backend.app.services.db_integrity import ingredient_key
from backend.app.validation import Id, RequestBody, calendar_date_input

router = APIRouter(prefix="/api", tags=["Eating profile"])
IngredientId = Annotated[str, Field(pattern=r"^NL[1-9][0-9]{0,18}$")]


class Body(RequestBody):
    pass


class Budget(Body):
    soNguoiAn: Annotated[int, Field(strict=True, ge=1, le=2147483647)] | None = None

    @field_validator("soNguoiAn", mode="before")
    @classmethod
    def supplied_count_not_null(cls, value):
        if value is None:
            raise ValueError("Số người ăn phải là số nguyên từ 1 trở lên")
        return value

    nganSachTuan: Decimal = Field(
        gt=0, lt=Decimal("10000000000000000"), max_digits=18, decimal_places=0
    )


class Tools(Body):
    dungCu: list[Id] = Field(min_length=1)


class Diet(Body):
    cheDoAn: Literal["AN_MAN", "CHAY_TRUONG", "CHAY_LINH_HOAT"]
    ngayAnChay: list[dt.date] = Field(default_factory=list)
    ngayKhongAnChay: list[dt.date] = Field(default_factory=list)

    @field_validator("ngayAnChay", "ngayKhongAnChay", mode="before")
    @classmethod
    def calendar_days(cls, values):
        if not isinstance(values, list):
            raise ValueError("A list of calendar dates is required")
        return [calendar_date_input(value) for value in values]

    @model_validator(mode="after")
    def disjoint_days(self):
        if set(self.ngayAnChay) & set(self.ngayKhongAnChay):
            raise ValueError("Một ngày không thể vừa chọn vừa bỏ ăn chay")
        return self


class Avoid(Body):
    diUng: list[IngredientId]
    khongMuonAn: list[IngredientId]


def session_for(cn, request, write=False, *, role=auth.STUDENT):
    raw = request.cookies.get(auth.COOKIE)
    session = auth.lookup_session(cn, raw)
    if role == auth.ADMIN:
        if session["vaiTro"] != auth.ADMIN:
            raise auth.AuthError(403, "ADMIN_REQUIRED", "Chức năng này dành cho Quản trị viên.")
    else:
        profile.require_student(session)
    if write:
        same_origin(request)
        value = request.headers.get("x-csrf-token", "")
        try:
            valid = value.isascii() and hmac.compare_digest(value, auth.csrf_token(raw))
        except (UnicodeEncodeError, TypeError):
            valid = False
        if not valid:
            raise auth.AuthError(
                403, "CSRF_REJECTED", "Yêu cầu không hợp lệ. Vui lòng tải lại trang."
            )
    return session


@router.get("/profile")
def get_profile(request: Request, response: Response):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request)
        result = profile.current(cn, session["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return result


def update_profile(request, response, kind, body):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, write=True)
        result = profile.save(cn, session["maTaiKhoan"], kind, body.model_dump())
    response.headers["Cache-Control"] = "no-store"
    return result


@router.put("/profile/budget")
def budget(body: Budget, request: Request, response: Response):
    return update_profile(request, response, "budget", body)


@router.put("/profile/tools")
def tools(body: Tools, request: Request, response: Response):
    return update_profile(request, response, "tools", body)


@router.put("/profile/diet")
def diet(body: Diet, request: Request, response: Response):
    return update_profile(request, response, "diet", body)


@router.put("/profile/avoid")
def avoid(body: Avoid, request: Request, response: Response):
    return update_profile(request, response, "avoid", body)


@router.get("/catalog/tools")
def catalog_tools(request: Request, response: Response):
    with engine_for(request).begin() as cn:
        session_for(cn, request)
        obj = profile.table("DungCu")
        result = [
            dict(r)
            for r in cn.execute(
                sa.select(obj.c.maDungCu, obj.c.tenDungCu, obj.c.trangThai).order_by(obj.c.maDungCu)
            ).mappings()
        ]
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/catalog/ingredients")
def catalog_ingredients(request: Request, response: Response, q: str = ""):
    with engine_for(request).begin() as cn:
        session_for(cn, request)
        obj = profile.table("NguyenLieu")
        statement = sa.select(obj.c.maNguyenLieu, obj.c.tenNguyenLieu, obj.c.trangThai)
        if q.strip():
            try:
                search_key = ingredient_key(q).replace("[", "[[]")
            except ValueError:
                raise auth.AuthError(
                    422, "INVALID_SEARCH", "Nội dung tìm kiếm không hợp lệ."
                ) from None
            statement = statement.where(obj.c.tenNguyenLieu.contains(search_key, autoescape=True))
        result = [dict(r) for r in cn.execute(statement.order_by(obj.c.maNguyenLieu)).mappings()]
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/calendar/week")
def calendar_week(request: Request, response: Response, start: dt.date | None = None):
    from lunar_vn import solar_to_lunar

    with engine_for(request).begin() as cn:
        session_for(cn, request)
    day = start or dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()
    monday = day - dt.timedelta(days=day.weekday())
    rows = []
    try:
        for i in range(7):
            solar = monday + dt.timedelta(days=i)
            lunar = None
            if 1900 <= solar.year <= 2100:
                value = solar_to_lunar(solar, time_zone=7)
                lunar = {
                    "day": value.day,
                    "month": value.month,
                    "year": value.year,
                    "leap": value.leap,
                }
            rows.append({"date": solar.isoformat(), "lunar": lunar})
    except OverflowError:
        raise auth.AuthError(
            422, "DATE_RANGE", "Tuần vượt miền ngày được Database hỗ trợ."
        ) from None
    response.headers["Cache-Control"] = "no-store"
    return {
        "start": monday.isoformat(),
        "days": rows,
        "timezone": "UTC+07:00",
        "lunarDisplayRange": ["1900-01-01", "2100-12-31"],
    }
