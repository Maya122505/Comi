"""UC8 admin aggregate reads and export of the exact signed displayed result."""

from fastapi import APIRouter, Request, Response
from pydantic import Field

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.quan_tri_vien.bao_cao import dich_vu as system_reports
from backend.app.quan_tri_vien.bao_cao import tap_tin_excel as report_xlsx
from backend.app.quan_tri_vien.bao_cao.firestore_repository import FirestoreReportRepository
from backend.app.sinh_vien.de_xuat_mon.dinh_tuyen import Body

router = APIRouter(prefix="/api/admin/reports", tags=["System reports"])


class Export(Body):
    __module__ = "backend.app.routers.system_reports"
    token: str = Field(min_length=1)


@router.get("")
def report(
    request: Request,
    response: Response,
    period: str = "all",
    year: int | None = None,
    month: int | None = None,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreReportRepository(repository.client).report(session["maTaiKhoan"], period, year, month)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).connect().execution_options(isolation_level="SERIALIZABLE") as cn:
        with cn.begin():
            session = lay_phien(cn, request, role=auth.ADMIN)
            result = system_reports.DichVuBaoCao(cn).tao_bao_cao(
                session["maTaiKhoan"], period=period, year=year, month=month
            )
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/export")
def export(body: Export, request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        session = lay_phien_firestore(request, write=True, role=auth.ADMIN)
    else:
        with lay_bo_ket_noi(request).begin() as cn:
            session = lay_phien(cn, request, True, role=auth.ADMIN)
    report = system_reports.DichVuBaoCao.xuat_ban_da_chot(body.token, session["maTaiKhoan"])
    data = report_xlsx.TapTinBaoCao.tao_so_excel(report)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": 'attachment; filename="Comi-tong-hop.xlsx"',
        },
    )
