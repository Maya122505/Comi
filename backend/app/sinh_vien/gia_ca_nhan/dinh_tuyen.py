"""Student personal ingredient price & regional market multiplier routes."""

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.sinh_vien.gia_ca_nhan.dich_vu import DichVuGiaCaNhan
from backend.app.sinh_vien.gia_ca_nhan.firestore_repository import FirestorePersonalPriceRepository

router = APIRouter(prefix="/api/personal-prices", tags=["PersonalPrices"])


class RegionFactorBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    heSoGiaKhuVuc: str | float = Field(description="Hệ số giá khu vực từ 0.50 đến 2.00")


class PersonalPriceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    giaCaNhan: str | int | None = None


class BatchPersonalPriceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    maNguyenLieu: str
    giaCaNhan: str | int


class BatchPersonalPriceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[BatchPersonalPriceItem]


class MarketPriceReportBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    maNguyenLieu: str
    giaDeXuat: str | int
    khuVuc: str | None = Field(default=None, max_length=120)
    ghiChu: str | None = Field(default=None, max_length=200)


@router.get("")
def list_personal_prices(
    request: Request,
    response: Response,
    q: str = Query(default="", max_length=120),
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestorePersonalPriceRepository(repository.client).list(session["maTaiKhoan"], q)
    with lay_bo_ket_noi(request).begin() as cn:
        phien = lay_phien(cn, request, False)
        ket_qua = DichVuGiaCaNhan(cn).lay_danh_sach(phien["maTaiKhoan"], q=q)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.put("/region")
def update_region_factor(
    body: RegionFactorBody,
    request: Request,
    response: Response,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestorePersonalPriceRepository(repository.client).update_region(
            session["maTaiKhoan"], body.heSoGiaKhuVuc
        )
    with lay_bo_ket_noi(request).begin() as cn:
        phien = lay_phien(cn, request, True)
        ket_qua = DichVuGiaCaNhan(cn).cap_nhat_he_so_khu_vuc(
            phien["maTaiKhoan"], body.heSoGiaKhuVuc
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.put("/batch")
def batch_update_personal_prices(
    body: BatchPersonalPriceBody,
    request: Request,
    response: Response,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestorePersonalPriceRepository(repository.client).update_batch(
            session["maTaiKhoan"], [item.model_dump() for item in body.items]
        )
    with lay_bo_ket_noi(request).begin() as cn:
        phien = lay_phien(cn, request, True)
        ket_qua = DichVuGiaCaNhan(cn).cap_nhat_nhieu_gia(
            phien["maTaiKhoan"], [item.model_dump() for item in body.items]
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/reports")
def list_my_market_reports(
    request: Request,
    response: Response,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestorePersonalPriceRepository(repository.client).market_reports(session["maTaiKhoan"])
    with lay_bo_ket_noi(request).begin() as cn:
        phien = lay_phien(cn, request, False)
        ket_qua = DichVuGiaCaNhan(cn).danh_sach_bao_gia_cua_toi(phien["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/report", status_code=201)
def submit_market_report(
    body: MarketPriceReportBody,
    request: Request,
    response: Response,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestorePersonalPriceRepository(repository.client).submit_market_report(session["maTaiKhoan"], body.maNguyenLieu, body.giaDeXuat, body.khuVuc, body.ghiChu)
    with lay_bo_ket_noi(request).begin() as cn:
        phien = lay_phien(cn, request, True)
        ket_qua = DichVuGiaCaNhan(cn).gui_bao_gia(
            phien["maTaiKhoan"],
            body.maNguyenLieu,
            body.giaDeXuat,
            body.khuVuc,
            body.ghiChu,
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.put("/{ma_nguyen_lieu}")
def update_single_personal_price(
    ma_nguyen_lieu: str,
    body: PersonalPriceBody,
    request: Request,
    response: Response,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestorePersonalPriceRepository(repository.client).update_one(
            session["maTaiKhoan"], ma_nguyen_lieu, body.giaCaNhan
        )
    with lay_bo_ket_noi(request).begin() as cn:
        phien = lay_phien(cn, request, True)
        ket_qua = DichVuGiaCaNhan(cn).cap_nhat_gia(
            phien["maTaiKhoan"], ma_nguyen_lieu, body.giaCaNhan
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.delete("")
def reset_personal_prices(
    request: Request,
    response: Response,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestorePersonalPriceRepository(repository.client).reset(session["maTaiKhoan"])
    with lay_bo_ket_noi(request).begin() as cn:
        phien = lay_phien(cn, request, True)
        ket_qua = DichVuGiaCaNhan(cn).xoa_tat_ca_gia_ca_nhan(phien["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return ket_qua
