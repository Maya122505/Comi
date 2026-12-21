"""UC5 authenticated, own-account, read-only endpoints."""

import datetime as dt
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Request, Response
from pydantic import Field, StrictInt

from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.sinh_vien.thong_ke import dich_vu as statistics
from backend.app.sinh_vien.thong_ke.firestore_repository import FirestoreStatisticsRepository
from backend.app.validation import PathId, RequestBody

router = APIRouter(prefix="/api/statistics", tags=["Spending statistics"])


class LivingExpenseBody(RequestBody):
    danhMuc: Literal["DIEN_NUOC", "TIEN_NHA", "WIFI", "DO_DUNG", "DI_LAI", "KHAC"]
    moTa: str = Field(min_length=1, max_length=200)
    soTien: Annotated[StrictInt, Field(gt=0, le=999999999999999999)]
    ngayChi: dt.date | None = None


class HealthTodayBody(RequestBody):
    canNang: Annotated[Decimal, Field(ge=Decimal("25"), le=Decimal("250"))] | None = None
    soLyNuoc: Annotated[StrictInt, Field(ge=0, le=30)] | None = None
    ghiChu: str | None = Field(default=None, max_length=200)


@router.get("/week")
def week(request: Request, response: Response, start: dt.date | None = None):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        result = FirestoreStatisticsRepository(repository.client).week(
            session["maTaiKhoan"], statistics.menus.DichVuThucDon.dau_tuan(start)
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request)
        ket_qua = statistics.DichVuThongKe(ket_noi).theo_tuan(phien["maTaiKhoan"], start)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/month")
def month(request: Request, response: Response, month: str | None = None):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        result = FirestoreStatisticsRepository(repository.client).month(session["maTaiKhoan"], month)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request)
        ket_qua = statistics.DichVuThongKe(ket_noi).theo_thang(phien["maTaiKhoan"], month)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/gamification")
def gamification(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        result = FirestoreStatisticsRepository(repository.client).gamification(session["maTaiKhoan"])
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request)
        ket_qua = statistics.DichVuThongKe(ket_noi).gamification(phien["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/living-expenses")
def list_living_expenses(request: Request, response: Response, month: str | None = None):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        result = FirestoreStatisticsRepository(repository.client).expenses(session["maTaiKhoan"], month)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request)
        ket_qua = statistics.DichVuThongKe(ket_noi).lay_chi_tieu_sinh_hoat(
            phien["maTaiKhoan"], month
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/living-expenses", status_code=201)
def add_living_expense(body: LivingExpenseBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestoreStatisticsRepository(repository.client).add_expense(
            session["maTaiKhoan"], body.danhMuc, body.moTa, body.soTien, body.ngayChi
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=True)
        ket_qua = statistics.DichVuThongKe(ket_noi).them_chi_tieu_sinh_hoat(
            phien["maTaiKhoan"], body.danhMuc, body.moTa, body.soTien, body.ngayChi
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.delete("/living-expenses/{expense_id}")
def delete_living_expense(expense_id: PathId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestoreStatisticsRepository(repository.client).delete_expense(
            session["maTaiKhoan"], expense_id
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=True)
        ket_qua = statistics.DichVuThongKe(ket_noi).xoa_chi_tieu_sinh_hoat(
            phien["maTaiKhoan"], expense_id
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/health-tracker")
def get_health_tracker(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        result = FirestoreStatisticsRepository(repository.client).health(session["maTaiKhoan"])
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request)
        ket_qua = statistics.DichVuThongKe(ket_noi).lay_theo_doi_suc_khoe(phien["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.put("/health-tracker/today")
def update_health_today(body: HealthTodayBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestoreStatisticsRepository(repository.client).update_health(
            session["maTaiKhoan"], body.canNang, body.soLyNuoc, body.ghiChu
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=True)
        ket_qua = statistics.DichVuThongKe(ket_noi).cap_nhat_suc_khoe_hom_nay(
            phien["maTaiKhoan"], body.canNang, body.soLyNuoc, body.ghiChu
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua
