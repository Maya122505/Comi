"""UC3.3 endpoints; generation/confirmation await OQ-05."""

import datetime as dt
from typing import Annotated, Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator

from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.sinh_vien.thuc_don import dich_vu as menus
from backend.app.sinh_vien.thuc_don.firestore_repository import FirestoreMenuRepository
from backend.app.validation import PathId, calendar_date_input

router = APIRouter(prefix="/api", tags=["Confirmed menus"])


class CookedBody(BaseModel):
    __module__ = "backend.app.routers.menus"
    model_config = ConfigDict(extra="forbid")
    daNau: StrictBool


class ReplacePantryBody(BaseModel):
    __module__ = "backend.app.routers.menus"
    model_config = ConfigDict(extra="forbid")
    maMon: PathId
    availableIngredients: list[str] = []


@router.get("/menus/week")
def week(request: Request, response: Response, start: dt.date | None = None):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        result = FirestoreMenuRepository(repository.client).week(
            session["maTaiKhoan"], menus.DichVuThucDon.dau_tuan(start)
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request)
        result = menus.DichVuThucDon(cn).doc_tuan(
            session["maTaiKhoan"], menus.DichVuThucDon.dau_tuan(start)
        )
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/meals/{meal_id}/recipes/{version_id}")
def recipe(meal_id: PathId, version_id: PathId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        result = FirestoreMenuRepository(repository.client).recipe(
            session["maTaiKhoan"], meal_id, version_id
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request)
        result = menus.DichVuThucDon(cn).lay_cong_thuc(session["maTaiKhoan"], meal_id, version_id)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.put("/meals/{meal_id}/cooked")
def cooked(meal_id: PathId, body: CookedBody, request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        return FirestoreMenuRepository(repository.client).mark_cooked(
            session["maTaiKhoan"], meal_id, body.daNau
        )
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        return menus.DichVuThucDon(cn).danh_dau_da_nau(session["maTaiKhoan"], meal_id, body.daNau)


@router.post("/meals/{meal_id}/skip")
def skip_meal(meal_id: PathId, request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        return FirestoreMenuRepository(repository.client).skip_meal(session["maTaiKhoan"], meal_id)
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        return menus.DichVuThucDon(cn).bo_bua(session["maTaiKhoan"], meal_id)


class BatchDinnerBody(BaseModel):
    __module__ = "backend.app.routers.menus"
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool | None = None
    multiplier: int = 2
    previousMultiplier: int = 1


@router.post("/meals/{meal_id}/replace-pantry")
def replace_pantry(meal_id: PathId, body: ReplacePantryBody, request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        return FirestoreMenuRepository(repository.client).replace_pantry(session["maTaiKhoan"], meal_id, body.maMon, body.availableIngredients)
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        return menus.DichVuThucDon(cn).doi_mon_theo_kho(
            session["maTaiKhoan"], meal_id, body.maMon, body.availableIngredients
        )


class EatOutBody(BaseModel):
    __module__ = "backend.app.routers.menus"
    model_config = ConfigDict(extra="forbid")
    ngayAn: dt.date
    loaiBua: Literal["SANG", "TRUA", "TOI"]
    chiPhi: Annotated[StrictInt, Field(ge=0, le=999999999999999999)]
    ghiChu: str | None = None
    xacNhanVuotNganSach: StrictBool = True

    @field_validator("ngayAn", mode="before")
    @classmethod
    def valid_date(cls, value):
        return calendar_date_input(value)


@router.put("/eat-out")
def upsert_eat_out(body: EatOutBody, request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        return FirestoreMenuRepository(repository.client).upsert_eat_out(
            session["maTaiKhoan"], body.ngayAn, body.loaiBua, body.chiPhi, body.ghiChu, body.xacNhanVuotNganSach
        )
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        return menus.DichVuThucDon(cn).luu_an_ngoai(
            session["maTaiKhoan"],
            body.ngayAn,
            body.loaiBua,
            body.chiPhi,
            body.ghiChu,
            body.xacNhanVuotNganSach,
        )


@router.delete("/eat-out")
def delete_eat_out(ngayAn: dt.date, loaiBua: Literal["SANG", "TRUA", "TOI"], request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        return FirestoreMenuRepository(repository.client).delete_eat_out(
            session["maTaiKhoan"], ngayAn, loaiBua
        )
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        return menus.DichVuThucDon(cn).xoa_an_ngoai(session["maTaiKhoan"], ngayAn, loaiBua)


@router.post("/meals/{meal_id}/batch-dinner")
def batch_dinner(meal_id: PathId, body: BatchDinnerBody, request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        mult = body.multiplier if body.enabled is None else 2 if body.enabled else 1
        prev = body.previousMultiplier if body.enabled is None else 1 if body.enabled else 2
        return FirestoreMenuRepository(repository.client).batch_dinner(session["maTaiKhoan"], meal_id, mult, prev)
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        mult = body.multiplier if body.enabled is None else 2 if body.enabled else 1
        prev = body.previousMultiplier if body.enabled is None else 1 if body.enabled else 2
        return menus.DichVuThucDon(cn).nau_gop(session["maTaiKhoan"], meal_id, mult, prev)


class SwapMealDishBody(BaseModel):
    __module__ = "backend.app.routers.menus"
    model_config = ConfigDict(extra="forbid")
    maPhienBan: PathId


@router.get("/meals/{meal_id}/dishes/{version_id}/alternatives")
def meal_dish_alternatives(meal_id: PathId, version_id: PathId, request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        return FirestoreMenuRepository(repository.client).saved_dish_alternatives(session["maTaiKhoan"], meal_id, version_id)
    with lay_bo_ket_noi(request).connect() as cn:
        session = lay_phien(cn, request, False)
        return menus.DichVuThucDon(cn).mon_thay_the_trong_bua(
            session["maTaiKhoan"], meal_id, version_id
        )


@router.post("/meals/{meal_id}/dishes/{version_id}/swap")
def swap_meal_dish(meal_id: PathId, version_id: PathId, body: SwapMealDishBody, request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        return FirestoreMenuRepository(repository.client).swap_saved_dish(session["maTaiKhoan"], meal_id, version_id, body.maPhienBan)
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        return menus.DichVuThucDon(cn).doi_mon_trong_bua(
            session["maTaiKhoan"], meal_id, version_id, body.maPhienBan
        )


@router.delete("/meals/{meal_id}/dishes/{version_id}")
def remove_meal_dish(meal_id: PathId, version_id: PathId, request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        return FirestoreMenuRepository(repository.client).remove_dish(session["maTaiKhoan"], meal_id, version_id)
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        return menus.DichVuThucDon(cn).bo_mon_trong_bua(session["maTaiKhoan"], meal_id, version_id)


class AddMealDishBody(BaseModel):
    __module__ = "backend.app.routers.menus"
    model_config = ConfigDict(extra="forbid")
    ngayAn: dt.date
    loaiBua: Literal["SANG", "TRUA", "TOI"]
    maPhienBan: PathId

    @field_validator("ngayAn", mode="before")
    @classmethod
    def valid_date(cls, value):
        return calendar_date_input(value)


@router.get("/plans/{plan_id}/eligible-dishes")
def plan_eligible_dishes(
    plan_id: PathId,
    request: Request,
    ngayAn: dt.date | None = None,
    loaiBua: Literal["SANG", "TRUA", "TOI"] | None = None,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        return FirestoreMenuRepository(repository.client).eligible_dishes(session["maTaiKhoan"], plan_id, ngayAn, loaiBua)
    with lay_bo_ket_noi(request).connect() as cn:
        session = lay_phien(cn, request, False)
        return menus.DichVuThucDon(cn).mon_hop_le_cho_thuc_don(
            session["maTaiKhoan"], plan_id, ngayAn, loaiBua
        )


@router.post("/plans/{plan_id}/meals/add-dish")
def add_dish_to_plan_slot(plan_id: PathId, body: AddMealDishBody, request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        return FirestoreMenuRepository(repository.client).add_dish(session["maTaiKhoan"], plan_id, body.ngayAn, body.loaiBua, body.maPhienBan)
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        return menus.DichVuThucDon(cn).them_mon_vao_bua(
            session["maTaiKhoan"], plan_id, body.ngayAn, body.loaiBua, body.maPhienBan
        )


class CloneMenuBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sourceWeekStart: dt.date
    targetWeekStart: dt.date

    @field_validator("sourceWeekStart", "targetWeekStart", mode="before")
    @classmethod
    def valid_date(cls, value):
        return calendar_date_input(value)


@router.post("/menus/clone", status_code=201)
def clone_menu_week(body: CloneMenuBody, request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        return FirestoreMenuRepository(repository.client).copy_week(session["maTaiKhoan"], body.targetWeekStart, source_start=body.sourceWeekStart)
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        return menus.DichVuThucDon(cn).nhan_ban_tuan(
            session["maTaiKhoan"], body.sourceWeekStart, body.targetWeekStart
        )


class ShareCommunityMenuBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    maThucDon: PathId
    tieuDe: str = Field(min_length=2, max_length=150)
    moTa: str | None = Field(default=None, max_length=400)
    mucTieu: Literal["GIAM_CAN", "TANG_CAN", "CAN_BANG", "HEALTHY"] | None = None


class ApplyCommunityMenuBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    targetWeekStart: dt.date

    @field_validator("targetWeekStart", mode="before")
    @classmethod
    def valid_target_date(cls, value):
        return calendar_date_input(value)


@router.get("/menus/community")
def list_community_menus(
    request: Request,
    response: Response,
    mucTieu: Literal["GIAM_CAN", "TANG_CAN", "CAN_BANG", "HEALTHY"] | None = None,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestoreMenuRepository(repository.client).community_list(mucTieu)
    with lay_bo_ket_noi(request).begin() as cn:
        lay_phien(cn, request, False)
        result = menus.DichVuThucDon(cn).danh_sach_thuc_don_cong_dong(mucTieu)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/menus/community/share", status_code=201)
def share_community_menu(body: ShareCommunityMenuBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestoreMenuRepository(repository.client).share_community(session["maTaiKhoan"], body.maThucDon, body.tieuDe, body.moTa, body.mucTieu)
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        result = menus.DichVuThucDon(cn).chia_se_thuc_don_cong_dong(
            session["maTaiKhoan"], body.maThucDon, body.tieuDe, body.moTa, body.mucTieu
        )
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/menus/community/{template_id}/apply", status_code=201)
def apply_community_menu(
    template_id: PathId, body: ApplyCommunityMenuBody, request: Request, response: Response
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestoreMenuRepository(repository.client).copy_week(session["maTaiKhoan"], body.targetWeekStart, template_id=template_id)
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        result = menus.DichVuThucDon(cn).ap_dung_thuc_don_cong_dong(
            session["maTaiKhoan"], template_id, body.targetWeekStart
        )
    response.headers["Cache-Control"] = "no-store"
    return result
