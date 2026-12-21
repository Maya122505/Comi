"""Authenticated own-profile API. No account/profile ID accepted from client."""

import datetime as dt
from decimal import Decimal
from typing import Annotated, Literal

import sqlalchemy as sa
from fastapi import APIRouter, Request, Response
from pydantic import Field, field_validator, model_validator

from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.firebase import get_firestore_client
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.sinh_vien.ho_so import dich_vu as profile
from backend.app.sinh_vien.ho_so.firestore_repository import FirestoreProfileRepository
from backend.app.validation import Id, RequestBody, calendar_date_input

router = APIRouter(prefix="/api", tags=["Eating profile"])
IngredientId = Annotated[str, Field(pattern="^NL[1-9][0-9]{0,18}$")]


class Body(RequestBody):
    __module__ = "backend.app.routers.profile"
    pass


class Budget(Body):
    __module__ = "backend.app.routers.profile"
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
    __module__ = "backend.app.routers.profile"
    dungCu: list[Id] = Field(min_length=1)


class Diet(Body):
    __module__ = "backend.app.routers.profile"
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
    __module__ = "backend.app.routers.profile"
    diUng: list[IngredientId]
    khongMuonAn: list[IngredientId]


class Nutrition(Body):
    mucTieuDinhDuong: Literal["GIAM_CAN", "TANG_CAN", "CAN_BANG", "HEALTHY"] | None = None
    mucTieuCaloNgay: Annotated[int, Field(strict=True, ge=800, le=6000)] | None = None
    doiTuongSuDung: Literal["SINH_VIEN", "VAN_PHONG", "GIA_DINH", "TAP_GYM"] | None = None
    cheDoSucKhoe: Literal["BINH_THUONG", "IT_TINH_BOT", "GIAU_DAM", "IT_BEO"] | None = None


@router.get("/profile")
def get_profile(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestoreProfileRepository(repository.client).read(session["maTaiKhoan"])
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request)
        if not request.app.state.settings.firestore_profile_reads:
            result = profile.DichVuHoSo(cn).lay_hien_tai(session["maTaiKhoan"])
    if request.app.state.settings.firestore_profile_reads:
        settings = request.app.state.settings
        client = get_firestore_client(
            settings.firebase_project_id,
            settings.firebase_client_email,
            settings.firebase_private_key,
        )
        result = FirestoreProfileRepository(client).read(session["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return result


def update_profile(request, response, kind, body):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestoreProfileRepository(repository.client).save(
            session["maTaiKhoan"], kind, body.model_dump()
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, write=True)
        result = profile.DichVuHoSo(cn).luu(session["maTaiKhoan"], kind, body.model_dump())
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


@router.put("/profile/nutrition")
def nutrition(body: Nutrition, request: Request, response: Response):
    return update_profile(request, response, "nutrition", body)


@router.get("/catalog/tools")
def catalog_tools(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return firestore_catalog_items(request, "tools")
    with lay_bo_ket_noi(request).begin() as cn:
        lay_phien(cn, request)
        if not request.app.state.settings.firestore_catalog_reads:
            obj = profile.DichVuHoSo.lay_bang("DungCu")
            result = [
                dict(r)
                for r in cn.execute(
                    sa.select(obj.c.maDungCu, obj.c.tenDungCu, obj.c.trangThai).order_by(obj.c.maDungCu)
                ).mappings()
            ]
    if request.app.state.settings.firestore_catalog_reads:
        result = firestore_catalog_items(request, "tools")
    response.headers["Cache-Control"] = "no-store"
    return result


def firestore_catalog_items(request: Request, kind: str):
    settings = request.app.state.settings
    client = get_firestore_client(
        settings.firebase_project_id,
        settings.firebase_client_email,
        settings.firebase_private_key,
    )
    snapshot = client.collection("catalog_profile_index").document(kind).get()
    if not snapshot.exists:
        raise auth.AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục. Vui lòng thử lại.")
    return snapshot.to_dict()["items"]


@router.get("/catalog/ingredients")
def catalog_ingredients(request: Request, response: Response, q: str = ""):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, repository=repository)
        rows = firestore_catalog_items(request, "ingredients")
        if q.strip():
            try:
                search_key = QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(q)
            except ValueError:
                raise auth.AuthError(
                    422, "INVALID_SEARCH", "Nội dung tìm kiếm không hợp lệ."
                ) from None
            rows = [row for row in rows if search_key in row["tenNguyenLieu"]]
        response.headers["Cache-Control"] = "no-store"
        return rows
    with lay_bo_ket_noi(request).begin() as cn:
        lay_phien(cn, request)
        firestore_mode = request.app.state.settings.firestore_catalog_reads
        if not firestore_mode:
            obj = profile.DichVuHoSo.lay_bang("NguyenLieu")
            statement = sa.select(obj.c.maNguyenLieu, obj.c.tenNguyenLieu, obj.c.trangThai)
        if q.strip():
            try:
                search_key = QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(q)
            except ValueError:
                raise auth.AuthError(
                    422, "INVALID_SEARCH", "Nội dung tìm kiếm không hợp lệ."
                ) from None
            if not firestore_mode:
                statement = statement.where(
                    obj.c.tenNguyenLieu.contains(search_key.replace("[", "[[]"), autoescape=True)
                )
        if not firestore_mode:
            result = [dict(r) for r in cn.execute(statement.order_by(obj.c.maNguyenLieu)).mappings()]
    if firestore_mode:
        result = firestore_catalog_items(request, "ingredients")
        if q.strip():
            result = [row for row in result if search_key in row["tenNguyenLieu"]]
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/calendar/week")
def calendar_week(request: Request, response: Response, start: dt.date | None = None):
    from lunar_vn import solar_to_lunar

    if request.app.state.settings.storage_backend == "firestore":
        lay_phien_firestore(request)
    else:
        with lay_bo_ket_noi(request).begin() as cn:
            lay_phien(cn, request)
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
