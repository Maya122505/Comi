"""Danh sách đánh giá ẩn danh dành cho Quản trị viên."""

from fastapi import APIRouter, Query, Request, Response

from backend.app.dung_chung.danh_gia.dich_vu import DichVuDanhGia
from backend.app.dung_chung.xac_thuc.dich_vu import ADMIN
from backend.app.dung_chung.xac_thuc.phien import lay_bo_ket_noi, lay_phien

router = APIRouter(tags=["App feedback"])


@router.get("/api/admin/feedback")
def list_feedback(
    request: Request,
    response: Response,
    offset: int = Query(default=0, ge=0, le=1000000),
):
    response.headers["Cache-Control"] = "no-store"
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, role=ADMIN)
        return DichVuDanhGia(ket_noi).lay_danh_sach(offset)
