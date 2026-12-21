"""Read own in-app proposal result notifications; no read-state policy invented."""

import sqlalchemy as sa
from fastapi import APIRouter, Request, Response

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo
from backend.app.sinh_vien.thong_bao.firestore_repository import FirestoreNotificationRepository
from backend.app.sinh_vien.thuc_don import dich_vu as menus
from backend.app.validation import PathId

router = APIRouter(prefix="/api/notifications", tags=["In-app notifications"])


@router.post("/{identity}/read")
def mark_read(identity: PathId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestoreNotificationRepository(repository.client).mark_read(
            session["maTaiKhoan"], identity
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request, True)
        menus.DichVuThucDon(cn).khoa_tai_khoan(session["maTaiKhoan"], True)
        obj = DichVuHoSo.lay_bang("ThongBao")
        row = cn.execute(
            sa.select(obj.c.maThongBao).where(
                obj.c.maThongBao == identity, obj.c.maTaiKhoan == session["maTaiKhoan"]
            )
        ).first()
        if row is None:
            raise auth.AuthError(404, "NOTIFICATION_NOT_FOUND", "Không tìm thấy thông báo.")
        cn.execute(
            obj.update()
            .where(obj.c.maThongBao == identity, obj.c.maTaiKhoan == session["maTaiKhoan"])
            .values(daDoc=True)
        )
    response.headers["Cache-Control"] = "no-store"
    return dict(maThongBao=identity, daDoc=True)


@router.get("")
def list_notifications(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestoreNotificationRepository(repository.client).list(session["maTaiKhoan"])
    with lay_bo_ket_noi(request).begin() as cn:
        session = lay_phien(cn, request)
        rows = [
            dict(maThongBao=r["maThongBao"], noiDung=r["noiDung"], daDoc=r["daDoc"])
            for r in cn.execute(
                sa.select(DichVuHoSo.lay_bang("ThongBao"))
                .where(DichVuHoSo.lay_bang("ThongBao").c.maTaiKhoan == session["maTaiKhoan"])
                .order_by(DichVuHoSo.lay_bang("ThongBao").c.maThongBao.desc())
            )
            .mappings()
            .all()
        ]
    response.headers["Cache-Control"] = "no-store"
    return rows
