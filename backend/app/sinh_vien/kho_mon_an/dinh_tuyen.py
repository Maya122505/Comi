"""Student-only current catalog; historical menu recipe API remains separate."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel

from backend.app.dung_chung.firebase import get_firestore_client
from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.sinh_vien.de_xuat_mon.dinh_tuyen import ProposalRoute, Submission
from backend.app.sinh_vien.kho_mon_an import dich_vu as student_catalog
from backend.app.sinh_vien.kho_mon_an.firestore_detail_repository import (
    FirestoreDishDetailRepository,
)
from backend.app.sinh_vien.kho_mon_an.firestore_private_repository import (
    FirestorePrivateDishRepository,
)
from backend.app.sinh_vien.kho_mon_an.firestore_repository import FirestoreDishListRepository
from backend.app.sinh_vien.thuc_don import dich_vu as menus
from backend.app.validation import BIGINT_MAX, PathId

router = APIRouter(
    prefix="/api/catalog/dishes", tags=["Student dish catalog"], route_class=ProposalRoute
)


class DishListItem(BaseModel):
    __module__ = "backend.app.routers.student_catalog"
    maMon: int
    maPhienBan: int
    tenMon: str
    loaiChayMan: str
    trangThai: str
    loaiMon: str | None = None
    duongDanAnh: str | None = None
    calo: int | None = None
    mucTieuDinhDuong: str | None = None


class DishPage(BaseModel):
    __module__ = "backend.app.routers.student_catalog"
    items: list[DishListItem]
    page: int
    pageSize: Literal[21] = 21
    hasMore: bool
    total: int = 0
    totalPages: int = 1


@router.get("", response_model=DishPage)
def listing(
    request: Request,
    response: Response,
    q: str = "",
    page: Annotated[int, Query(ge=1, le=BIGINT_MAX // student_catalog.PAGE_SIZE)] = 1,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        result = FirestoreDishListRepository(repository.client).list(
            session["maTaiKhoan"], q, page
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, False)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], False)
        firestore_mode = request.app.state.settings.firestore_dish_list_reads
        if not firestore_mode:
            ket_qua = student_catalog.DichVuKhoMonAn(ket_noi).lay_danh_sach(
                phien["maTaiKhoan"], q, page
            )
    if firestore_mode:
        settings = request.app.state.settings
        client = get_firestore_client(
            settings.firebase_project_id,
            settings.firebase_client_email,
            settings.firebase_private_key,
        )
        ket_qua = FirestoreDishListRepository(client).list(phien["maTaiKhoan"], q, page)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/{identity}")
def detail(identity: PathId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        result = FirestoreDishDetailRepository(repository.client).detail(
            session["maTaiKhoan"], identity
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, False)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], False)
        firestore_mode = request.app.state.settings.firestore_dish_detail_reads
        if not firestore_mode:
            ket_qua = student_catalog.DichVuKhoMonAn(ket_noi).lay_chi_tiet(
                phien["maTaiKhoan"], identity
            )
    if firestore_mode:
        settings = request.app.state.settings
        client = get_firestore_client(
            settings.firebase_project_id,
            settings.firebase_client_email,
            settings.firebase_private_key,
        )
        ket_qua = FirestoreDishDetailRepository(client).detail(phien["maTaiKhoan"], identity)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.put("/{identity}/private")
def update_private(identity: PathId, body: Submission, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestorePrivateDishRepository(repository.client).update(session["maTaiKhoan"], identity, body.model_dump())
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = student_catalog.DichVuKhoMonAn(ket_noi).sua_mon_rieng(
            phien["maTaiKhoan"], identity, body.model_dump()
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.delete("/{identity}/private")
def hide_private(identity: PathId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestorePrivateDishRepository(repository.client).hide(
            session["maTaiKhoan"], identity
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = student_catalog.DichVuKhoMonAn(ket_noi).an_mon_rieng(
            phien["maTaiKhoan"], identity
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/{identity}/private/resubmit", status_code=201)
def resubmit_private(identity: PathId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestorePrivateDishRepository(repository.client).resubmit(session["maTaiKhoan"], identity)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = student_catalog.DichVuKhoMonAn(ket_noi).gui_duyet_lai_mon_rieng(
            phien["maTaiKhoan"], identity
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua
