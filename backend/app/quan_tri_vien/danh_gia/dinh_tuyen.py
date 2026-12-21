"""Danh sách đánh giá ẩn danh dành cho Quản trị viên."""

from fastapi import APIRouter, Query, Request, Response

from backend.app.dung_chung.danh_gia.dich_vu import DichVuDanhGia
from backend.app.dung_chung.danh_gia.firestore_repository import FirestoreFeedbackRepository
from backend.app.dung_chung.xac_thuc.dich_vu import ADMIN
from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)

router = APIRouter(tags=["App feedback"])


@router.get("/api/admin/feedback")
def list_feedback(
    request: Request,
    response: Response,
    offset: int = Query(default=0, ge=0, le=1000000),
):
    response.headers["Cache-Control"] = "no-store"
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=ADMIN, repository=repository)
        return FirestoreFeedbackRepository(repository.client).list_admin(offset)
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, role=ADMIN)
        return DichVuDanhGia(ket_noi).lay_danh_sach(offset)
