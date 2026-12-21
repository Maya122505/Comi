"""API endpoints for dish ratings, comments and finished-dish photos."""

from typing import Annotated

from fastapi import APIRouter, Request, Response
from pydantic import Field

from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.sinh_vien.danh_gia_mon.dich_vu import DichVuDanhGiaMon
from backend.app.sinh_vien.danh_gia_mon.firestore_repository import FirestoreDishReviewRepository
from backend.app.validation import PathId, RequestBody

router = APIRouter(prefix="/api/dishes", tags=["Dish reviews"])


class DishReviewBody(RequestBody):
    soSao: Annotated[int, Field(strict=True, ge=1, le=5)]
    binhLuan: str | None = Field(default=None, max_length=1000)
    duongDanAnh: str | None = Field(default=None, max_length=500)


@router.get("/{ma_mon}/reviews")
def list_dish_reviews(ma_mon: PathId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        result = FirestoreDishReviewRepository(repository.client).list(ma_mon, session["maTaiKhoan"])
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, False)
        result = DichVuDanhGiaMon(cn).danh_sach(ma_mon, session["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return result


@router.put("/{ma_mon}/reviews")
def save_dish_review(ma_mon: PathId, body: DishReviewBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestoreDishReviewRepository(repository.client).save(
            session["maTaiKhoan"], ma_mon, body.soSao, body.binhLuan, body.duongDanAnh
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        result = DichVuDanhGiaMon(cn).luu(
            session["maTaiKhoan"],
            ma_mon,
            body.soSao,
            body.binhLuan,
            body.duongDanAnh,
        )
    response.headers["Cache-Control"] = "no-store"
    return result
