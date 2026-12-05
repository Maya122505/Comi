"""UC5 authenticated, own-account, read-only endpoints."""

import datetime as dt

from fastapi import APIRouter, Request, Response

from backend.app.dung_chung.xac_thuc.phien import lay_bo_ket_noi, lay_phien
from backend.app.sinh_vien.thong_ke import dich_vu as statistics

router = APIRouter(prefix="/api/statistics", tags=["Spending statistics"])


@router.get("/week")
def week(request: Request, response: Response, start: dt.date | None = None):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request)
        ket_qua = statistics.DichVuThongKe(ket_noi).theo_tuan(phien["maTaiKhoan"], start)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/month")
def month(request: Request, response: Response, month: str | None = None):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request)
        ket_qua = statistics.DichVuThongKe(ket_noi).theo_thang(phien["maTaiKhoan"], month)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua
