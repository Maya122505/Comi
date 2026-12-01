import datetime as dt

import sqlalchemy as sa
from fastapi import APIRouter, Query, Request, Response
from pydantic import Field

from backend.app.models import metadata
from backend.app.routers.auth import engine_for
from backend.app.routers.profile import session_for
from backend.app.services import auth, menus
from backend.app.validation import RequestBody

router = APIRouter(tags=["App feedback"])
feedback = metadata.tables["dbo.DanhGiaUngDung"]


class FeedbackBody(RequestBody):
    soSao: int = Field(strict=True, ge=1, le=5)
    noiDung: str | None = Field(default=None, max_length=500)


@router.get("/api/feedback")
def read_feedback(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with engine_for(request).begin() as cn:
        session = session_for(cn, request)
        row = cn.execute(
            sa.select(feedback.c.soSao, feedback.c.noiDung)
            .where(feedback.c.maTaiKhoan == session["maTaiKhoan"])
        ).mappings().one_or_none()
        return {"review": dict(row) if row else None}


@router.put("/api/feedback")
def save_feedback(body: FeedbackBody, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        account = session["maTaiKhoan"]
        menus.lock_account(cn, account, True)
        review = {"soSao": body.soSao, "noiDung": (body.noiDung or "").strip() or None}
        values = review | {"ngayCapNhat": dt.datetime.now(dt.UTC).replace(tzinfo=None)}
        existing = cn.scalar(sa.select(feedback.c.maTaiKhoan).where(feedback.c.maTaiKhoan == account))
        if existing is None:
            cn.execute(feedback.insert().values(maTaiKhoan=account, **values))
        else:
            cn.execute(feedback.update().where(feedback.c.maTaiKhoan == account).values(**values))
        return {"review": review}


@router.get("/api/admin/feedback")
def list_feedback(request: Request, response: Response, offset: int = Query(default=0, ge=0, le=1_000_000)):
    response.headers["Cache-Control"] = "no-store"
    with engine_for(request).begin() as cn:
        session_for(cn, request, role=auth.ADMIN)
        rows = cn.execute(
            sa.select(feedback.c.soSao, feedback.c.noiDung, feedback.c.ngayCapNhat)
            .order_by(feedback.c.ngayCapNhat.desc(), feedback.c.maTaiKhoan.desc())
            .offset(offset).limit(26)
        ).mappings().all()
    return {
        "items": [
            dict(row) | {"ngayCapNhat": row.ngayCapNhat.replace(tzinfo=dt.UTC).isoformat()}
            for row in rows[:25]
        ],
        "nextOffset": offset + 25 if len(rows) > 25 else None,
    }
