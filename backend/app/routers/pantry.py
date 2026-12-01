"""API endpoints for student pantry inventory (TuLanhSinhVien) and favorite dishes (MonYeuThich)."""

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import Field

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import session_for
from backend.app.services import auth, pantry
from backend.app.validation import PathId, RequestBody

router = APIRouter(tags=["Pantry & Favorites"])


class PantryUpsertBody(RequestBody):
    maNguyenLieu: str = Field(min_length=1, max_length=21)
    soLuong: Annotated[Decimal, Field(gt=0)] | None = None
    maDonVi: int | None = None
    ghiChu: str | None = Field(default=None, max_length=120)


@router.get("/api/pantry")
def get_pantry(request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, False)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng Tủ lạnh.")
        items = pantry.list_pantry(cn, session["maTaiKhoan"])
    return {"items": items}


@router.put("/api/pantry")
def put_pantry(request: Request, body: PantryUpsertBody):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng Tủ lạnh.")
        return pantry.upsert_pantry_item(
            cn,
            session["maTaiKhoan"],
            body.maNguyenLieu,
            body.soLuong,
            body.maDonVi,
            body.ghiChu,
        )


@router.delete("/api/pantry/{ma_nguyen_lieu}")
def delete_pantry(request: Request, ma_nguyen_lieu: str):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng Tủ lạnh.")
        return pantry.delete_pantry_item(cn, session["maTaiKhoan"], ma_nguyen_lieu)


@router.get("/api/favorites")
def get_favorites(request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, False)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng danh sách yêu thích.")
        favs = pantry.list_favorites(cn, session["maTaiKhoan"])
    return {"favorites": favs}


@router.post("/api/favorites/{ma_mon}/toggle")
def post_toggle_favorite(request: Request, ma_mon: int):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng danh sách yêu thích.")
        return pantry.toggle_favorite(cn, session["maTaiKhoan"], ma_mon)


class ConsumeMealBody(RequestBody):
    dishIds: list[int] = Field(min_length=1, max_length=20)
    servings: int = Field(default=1, ge=1, le=20)


@router.post("/api/pantry/consume-meal")
def post_consume_meal(request: Request, body: ConsumeMealBody):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng Tủ lạnh.")
        return pantry.consume_meal_from_pantry(
            cn, session["maTaiKhoan"], body.dishIds, body.servings
        )


class EmptyPantryItemsBody(RequestBody):
    ingredients: list[Annotated[str, Field(min_length=1, max_length=21)]] = Field(min_length=1, max_length=1000)


@router.get("/api/meals/{meal_id}/pantry-items")
def get_saved_meal_pantry_items(request: Request, meal_id: PathId):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request)
        return {"items": pantry.saved_meal_pantry_items(cn, session["maTaiKhoan"], meal_id)}


@router.post("/api/meals/{meal_id}/pantry-items/empty")
def post_saved_meal_pantry_items_empty(request: Request, meal_id: PathId, body: EmptyPantryItemsBody):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        return pantry.mark_saved_meal_items_empty(cn, session["maTaiKhoan"], meal_id, body.ingredients)


@router.post("/api/meals/{meal_id}/cook-and-consume")
def post_cook_and_consume(request: Request, meal_id: PathId):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        return pantry.consume_saved_meal(cn, session["maTaiKhoan"], meal_id)


@router.post("/api/pantry/seed-basics")
def post_seed_basics(request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        if session["vaiTro"] != auth.STUDENT:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ sinh viên mới dùng Tủ lạnh.")
        return pantry.seed_basic_pantry(cn, session["maTaiKhoan"])
