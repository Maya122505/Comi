"""API endpoints for shared roommate workspace & expense splitting."""
# The Firestore branch is intentionally compact; retain existing endpoint style.
# ruff: noqa: E701, E702

from typing import Annotated, Literal

from fastapi import APIRouter, Request, Response
from pydantic import Field, StrictInt

from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.sinh_vien.ho_so.dinh_tuyen import IngredientId
from backend.app.sinh_vien.phong_tro.dich_vu import DichVuPhongTro
from backend.app.sinh_vien.phong_tro.firestore_repository import FirestoreRoomRepository
from backend.app.validation import PathId, RequestBody

router = APIRouter(prefix="/api/room", tags=["Shared roommate workspace"])


class CreateRoomBody(RequestBody):
    tenPhong: str = Field(min_length=1, max_length=120)


class JoinRoomBody(RequestBody):
    maMoi: str = Field(min_length=4, max_length=16)


class ExpenseBody(RequestBody):
    moTa: str = Field(min_length=1, max_length=200)
    soTien: Annotated[StrictInt, Field(gt=0, le=999999999999999999)]
    danhMuc: Literal["AN_UONG", "DIEN_NUOC", "WIFI_NHA", "DO_DUNG", "KHAC"] = "AN_UONG"


class RoomShoppingToggleBody(RequestBody):
    daMua: bool = False
    daCoSan: bool = False


@router.get("")
def get_room(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repo = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repo)
        return FirestoreRoomRepository(repo.client).get(session["maTaiKhoan"])
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, False)
        result = DichVuPhongTro(cn).xem_phong(session["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("", status_code=201)
def create_room(body: CreateRoomBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repo = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repo)
        return FirestoreRoomRepository(repo.client).create(session["maTaiKhoan"], body.tenPhong)
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        result = DichVuPhongTro(cn).tao_phong(session["maTaiKhoan"], body.tenPhong)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/join")
def join_room(body: JoinRoomBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repo = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repo)
        return FirestoreRoomRepository(repo.client).join(session["maTaiKhoan"], body.maMoi)
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        result = DichVuPhongTro(cn).tham_gia(session["maTaiKhoan"], body.maMoi)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/leave")
def leave_room(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repo = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repo)
        return FirestoreRoomRepository(repo.client).leave(session["maTaiKhoan"])
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        result = DichVuPhongTro(cn).roi_phong(session["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/expenses", status_code=201)
def add_room_expense(body: ExpenseBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repo = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repo)
        return FirestoreRoomRepository(repo.client).add_expense(
            session["maTaiKhoan"], body.moTa, body.soTien, body.danhMuc
        )
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        result = DichVuPhongTro(cn).them_chi_tieu(
            session["maTaiKhoan"], body.moTa, body.soTien, body.danhMuc
        )
    response.headers["Cache-Control"] = "no-store"
    return result


@router.delete("/expenses/{expense_id}")
def delete_room_expense(expense_id: PathId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repo = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repo)
        return FirestoreRoomRepository(repo.client).delete_expense(
            session["maTaiKhoan"], expense_id
        )
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        result = DichVuPhongTro(cn).xoa_chi_tieu(session["maTaiKhoan"], expense_id)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/shopping")
def get_room_shopping(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repo = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repo)
        return FirestoreRoomRepository(repo.client).shopping(session["maTaiKhoan"])
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, False)
        result = DichVuPhongTro(cn).xem_di_cho_nhom(session["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return result


@router.put("/shopping/{batch_id}/ingredients/{ingredient_id}")
def toggle_room_shopping_item(
    batch_id: PathId,
    ingredient_id: IngredientId,
    body: RoomShoppingToggleBody,
    request: Request,
    response: Response,
):
    if request.app.state.settings.storage_backend == "firestore":
        repo = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repo)
        return FirestoreRoomRepository(repo.client).toggle_shopping(
            session["maTaiKhoan"], batch_id, ingredient_id, body.daMua, body.daCoSan
        )
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        result = DichVuPhongTro(cn).cap_nhat_di_cho_nhom(
            session["maTaiKhoan"], batch_id, ingredient_id, body.daMua, body.daCoSan
        )
    response.headers["Cache-Control"] = "no-store"
    return result
