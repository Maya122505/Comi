"""UC3.1 generate/review/swap/confirm. No persisted drafts or schema changes."""

import datetime as dt
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Request, Response
from pydantic import Field, StrictInt, field_validator

from backend.app.dung_chung.com_kem import com_kem as rice_side
from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning
from backend.app.sinh_vien.lap_thuc_don.firestore_repository import FirestorePlanningRepository
from backend.app.validation import RequestBody, calendar_date_input

router = APIRouter(prefix="/api/planning", tags=["Create menu"])


class StrictBody(RequestBody):
    __module__ = "backend.app.routers.planning"
    pass


class Meal(StrictBody):
    __module__ = "backend.app.routers.planning"
    date: dt.date
    loaiBua: Literal["SANG", "TRUA", "TOI"]
    count: Annotated[int, Field(strict=True, ge=1)] = 1
    multiplier: Annotated[int, Field(strict=True, ge=1, le=4)] = 1
    riceTins: Decimal | None = None
    maxMinutes: Annotated[int, Field(strict=True, ge=1)] | None = None

    @field_validator("riceTins", mode="before")
    @classmethod
    def rice_amount(cls, value):
        return rice_side.ComKem.so_luong(value)

    types: (
        list[
            Literal[
                "CANH", "KHO", "XAO", "CHIEN_RAN", "LUOC_HAP", "MON_NUOC", "MON_TINH_BOT", "KHAC"
            ]
            | None
        ]
        | None
    ) = None

    @field_validator("date", mode="before")
    @classmethod
    def calendar_date(cls, value):
        return calendar_date_input(value)


class PlannedEatOut(StrictBody):
    __module__ = "backend.app.routers.planning"
    ngayAn: dt.date
    loaiBua: Literal["SANG", "TRUA", "TOI"]
    chiPhi: Annotated[int, Field(strict=True, ge=0, le=999999999999999999)]
    ghiChu: str | None = Field(default=None, max_length=120)

    @field_validator("ngayAn", mode="before")
    @classmethod
    def calendar_date(cls, value):
        return calendar_date_input(value)


class Generate(StrictBody):
    __module__ = "backend.app.routers.planning"
    start: dt.date
    meals: list[Meal] = Field(min_length=1)
    eatOutTotal: Annotated[StrictInt, Field(ge=0, le=999999999999999999)] = 0
    eatOutMeals: list[PlannedEatOut] | None = Field(default=None, max_length=21)
    preferPantry: bool = True
    preferFavorites: bool = True
    priorityOrder: list[Literal["OWN", "FAVORITES", "PANTRY"]] | None = Field(
        default=None, max_length=3
    )

    @field_validator("priorityOrder")
    @classmethod
    def unique_priorities(cls, value):
        if value is not None and len(value) != len(set(value)):
            raise ValueError("Priorities must be unique")
        return value

    @field_validator("start", mode="before")
    @classmethod
    def calendar_date(cls, value):
        return calendar_date_input(value)


class Proof(StrictBody):
    __module__ = "backend.app.routers.planning"
    proof: str = Field(min_length=1)


class Slot(Proof):
    __module__ = "backend.app.routers.planning"
    mealIndex: Annotated[int, Field(strict=True, ge=0)]
    slotIndex: Annotated[int, Field(strict=True, ge=0)]


class Swap(Slot):
    __module__ = "backend.app.routers.planning"
    maPhienBan: StrictInt


@router.post("/preview")
def preview(body: Generate, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestorePlanningRepository(repository.client).preview(
            session["maTaiKhoan"], body.start, [meal.model_dump() for meal in body.meals],
            body.preferPantry, body.preferFavorites, body.priorityOrder,
            body.eatOutTotal, [m.model_dump(mode="json") for m in body.eatOutMeals] if body.eatOutMeals is not None else None,
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = planning.DichVuLapThucDon(ket_noi).xem_truoc(
            phien["maTaiKhoan"],
            body.start,
            [m.model_dump() for m in body.meals],
            body.eatOutTotal,
            body.preferPantry,
            body.preferFavorites,
            [m.model_dump(mode="json") for m in body.eatOutMeals]
            if body.eatOutMeals is not None
            else None,
            body.priorityOrder,
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/alternatives")
def alternatives(body: Slot, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestorePlanningRepository(repository.client).alternatives(
            session["maTaiKhoan"], body.proof, body.mealIndex, body.slotIndex
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = planning.DichVuLapThucDon(ket_noi).mon_thay_the(
            phien["maTaiKhoan"], body.proof, body.mealIndex, body.slotIndex
        )
    response.headers["Cache-Control"] = "no-store"
    result = ket_qua
    return {
        "choices": [
            {
                k: v[k]
                for k in ("maPhienBan", "maMon", "tenMon", "loaiChayMan", "loaiMon", "duongDanAnh")
                if k in v
            }
            | {"chiPhi": str(v["cost"])}
            for v in result[3]
        ]
    }


@router.post("/swap")
def swap(body: Swap, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestorePlanningRepository(repository.client).swap(
            session["maTaiKhoan"], body.proof, body.mealIndex, body.slotIndex, body.maPhienBan
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = planning.DichVuLapThucDon(ket_noi).doi_mon(
            phien["maTaiKhoan"], body.proof, body.mealIndex, body.slotIndex, body.maPhienBan
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/confirm", status_code=201)
def confirm(body: Proof, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestorePlanningRepository(repository.client).confirm(
            session["maTaiKhoan"], body.proof
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = planning.DichVuLapThucDon(ket_noi).xac_nhan(phien["maTaiKhoan"], body.proof)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/restore")
def restore(body: Proof, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestorePlanningRepository(repository.client).restore(
            session["maTaiKhoan"], body.proof
        )
        response.headers["Cache-Control"] = "no-store"
        return result

    def checked(cn, account, proof):
        ctx, start, meals = planning.DichVuLapThucDon(cn).kiem_tra_ban_chon(account, proof)
        return planning.DichVuLapThucDon.du_lieu_xem_truoc(ctx, account, start, meals)

    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = checked(ket_noi, phien["maTaiKhoan"], body.proof)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua
