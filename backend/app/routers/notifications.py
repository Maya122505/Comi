"""Read own in-app proposal result notifications; no read-state policy invented."""

import sqlalchemy as sa
from fastapi import APIRouter, Request, Response

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import session_for
from backend.app.services import auth, menus
from backend.app.services.profile import table as t
from backend.app.validation import PathId

router = APIRouter(prefix="/api/notifications", tags=["In-app notifications"])


@router.post("/{identity}/read")
def mark_read(identity: PathId, request: Request, response: Response):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        menus.lock_account(cn, session["maTaiKhoan"], True)
        obj = t("ThongBao")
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
    with engine_for(request).begin() as cn:
        session = session_for(cn, request)
        rows = [
            dict(
                maThongBao=r["maThongBao"],
                noiDung=r["noiDung"],
                daDoc=r["daDoc"],
            )
            for r in cn.execute(
                sa.select(t("ThongBao"))
                .where(t("ThongBao").c.maTaiKhoan == session["maTaiKhoan"])
                .order_by(t("ThongBao").c.maThongBao.desc())
            )
            .mappings()
            .all()
        ]
    response.headers["Cache-Control"] = "no-store"
    return rows
