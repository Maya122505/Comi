"""Sinh viên chỉ đọc và lưu đánh giá của tài khoản đang đăng nhập."""

from fastapi import APIRouter, Request, Response
from pydantic import Field

from backend.app.dung_chung.danh_gia.dich_vu import DichVuDanhGia
from backend.app.dung_chung.danh_gia.firestore_repository import FirestoreFeedbackRepository
from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.validation import RequestBody

router = APIRouter(tags=["App feedback"])


class FeedbackBody(RequestBody):
    # Giữ định danh schema công khai khi chuyển file.
    __module__ = "backend.app.routers.feedback"
    soSao: int = Field(strict=True, ge=1, le=5)
    noiDung: str | None = Field(default=None, max_length=500)


@router.get("/api/feedback")
def read_feedback(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        return FirestoreFeedbackRepository(repository.client).read(session["maTaiKhoan"])
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request)
        return DichVuDanhGia(ket_noi).lay_cua_tai_khoan(phien["maTaiKhoan"])


@router.put("/api/feedback")
def save_feedback(body: FeedbackBody, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        return FirestoreFeedbackRepository(repository.client).save(
            session["maTaiKhoan"], body.soSao, body.noiDung
        )
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        return DichVuDanhGia(ket_noi).luu(phien["maTaiKhoan"], body.soSao, body.noiDung)
