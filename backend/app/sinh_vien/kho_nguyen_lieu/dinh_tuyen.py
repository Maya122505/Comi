"""API endpoints for student pantry inventory (TuLanhSinhVien) and favorite dishes (MonYeuThich)."""

import datetime as dt
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import Field

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.dung_chung.xac_thuc.phien import lay_bo_ket_noi, lay_phien
from backend.app.sinh_vien.kho_nguyen_lieu import dich_vu as pantry
from backend.app.validation import PathId, RequestBody

router = APIRouter(tags=["Pantry & Favorites"])


class PantryUpsertBody(RequestBody):
    __module__ = "backend.app.routers.pantry"
    maNguyenLieu: str = Field(min_length=1, max_length=21)
    soLuong: Annotated[Decimal, Field(gt=0)] | None = None
    maDonVi: int | None = None
    ghiChu: str | None = Field(default=None, max_length=120)
    hanSuDung: dt.date | None = None


@router.get("/api/pantry")
def get_pantry(request: Request):
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, False)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng Tủ lạnh.")
        items = pantry.DichVuKhoNguyenLieu(cn).lay_kho(session["maTaiKhoan"])
    return {"items": items}


@router.put("/api/pantry")
def put_pantry(request: Request, body: PantryUpsertBody):
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng Tủ lạnh.")
        return pantry.DichVuKhoNguyenLieu(cn).luu_nguyen_lieu(
            session["maTaiKhoan"],
            body.maNguyenLieu,
            body.soLuong,
            body.maDonVi,
            body.ghiChu,
            body.hanSuDung,
        )


@router.delete("/api/pantry/{ma_nguyen_lieu}")
def delete_pantry(request: Request, ma_nguyen_lieu: str):
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng Tủ lạnh.")
        return pantry.DichVuKhoNguyenLieu(cn).xoa_nguyen_lieu(session["maTaiKhoan"], ma_nguyen_lieu)


@router.get("/api/favorites")
def get_favorites(request: Request):
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, False)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng danh sách yêu thích.")
        favs = pantry.DichVuKhoNguyenLieu(cn).lay_mon_yeu_thich(session["maTaiKhoan"])
    return {"favorites": favs}


@router.post("/api/favorites/{ma_mon}/toggle")
def post_toggle_favorite(request: Request, ma_mon: int):
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng danh sách yêu thích.")
        return pantry.DichVuKhoNguyenLieu(cn).doi_yeu_thich(session["maTaiKhoan"], ma_mon)


@router.get("/api/blocked-dishes")
def get_blocked_dishes(request: Request):
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, False)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng danh sách chặn món.")
        blocked = pantry.DichVuKhoNguyenLieu(cn).lay_mon_khong_thich(session["maTaiKhoan"])
    return {"blocked": blocked}


@router.post("/api/blocked-dishes/{ma_mon}/toggle")
def post_toggle_blocked_dish(request: Request, ma_mon: int):
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng danh sách chặn món.")
        return pantry.DichVuKhoNguyenLieu(cn).doi_chan_mon(session["maTaiKhoan"], ma_mon)


class ConsumeMealBody(RequestBody):
    __module__ = "backend.app.routers.pantry"
    dishIds: list[int] = Field(min_length=1, max_length=20)
    servings: int = Field(default=1, ge=1, le=20)


@router.post("/api/pantry/consume-meal")
def post_consume_meal(request: Request, body: ConsumeMealBody):
    """Legacy endpoint; disable it because dish IDs do not identify a week."""
    del request, body
    raise auth.AuthError(
        410,
        "LEGACY_ENDPOINT_DISABLED",
        "Đường dẫn cũ đã bị khóa. Hãy dùng thao tác nấu và trừ kho từ một bữa ăn cụ thể.",
    )


class EmptyPantryItemsBody(RequestBody):
    __module__ = "backend.app.routers.pantry"
    ingredients: list[Annotated[str, Field(min_length=1, max_length=21)]] = Field(
        min_length=1, max_length=1000
    )


@router.get("/api/meals/{meal_id}/pantry-items")
def get_saved_meal_pantry_items(request: Request, meal_id: PathId):
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request)
        return {
            "items": pantry.DichVuKhoNguyenLieu(cn).nguyen_lieu_trong_kho_cua_bua(
                session["maTaiKhoan"], meal_id
            )
        }


@router.post("/api/meals/{meal_id}/pantry-items/empty")
def post_saved_meal_pantry_items_empty(
    request: Request, meal_id: PathId, body: EmptyPantryItemsBody
):
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        return pantry.DichVuKhoNguyenLieu(cn).danh_dau_nguyen_lieu_het(
            session["maTaiKhoan"], meal_id, body.ingredients
        )


@router.post("/api/meals/{meal_id}/cook-and-consume")
def post_cook_and_consume(request: Request, meal_id: PathId):
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        return pantry.DichVuKhoNguyenLieu(cn).tru_kho_bua_da_luu(session["maTaiKhoan"], meal_id)


@router.post("/api/pantry/seed-basics")
def post_seed_basics(request: Request):
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng Tủ lạnh.")
        return pantry.DichVuKhoNguyenLieu(cn).them_gia_vi_co_ban(session["maTaiKhoan"])


@router.get("/api/pantry/suggestions")
def get_pantry_suggestions(request: Request):
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, False)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng Tủ lạnh.")
        return pantry.DichVuKhoNguyenLieu(cn).goi_y_mon_tu_tu_lanh(session["maTaiKhoan"])
