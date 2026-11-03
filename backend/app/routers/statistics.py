"""UC5 authenticated, own-account, read-only endpoints."""

import datetime as dt

from fastapi import APIRouter, Request, Response

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import session_for
from backend.app.services import statistics

router = APIRouter(prefix="/api/statistics", tags=["Spending statistics"])


def read(request, response, operation, value):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request)
        result = operation(cn, session["maTaiKhoan"], value)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/week")
def week(request: Request, response: Response, start: dt.date | None = None):
    return read(request, response, statistics.week, start)


@router.get("/month")
def month(request: Request, response: Response, month: str | None = None):
    return read(request, response, statistics.month, month)
