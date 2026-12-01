"""UC8 admin aggregate reads and export of the exact signed displayed result."""

from fastapi import APIRouter, Request, Response
from pydantic import Field

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import session_for
from backend.app.routers.proposals import Body
from backend.app.services import auth, report_xlsx, system_reports

router = APIRouter(prefix="/api/admin/reports", tags=["System reports"])


class Export(Body):
    token: str = Field(min_length=1)


@router.get("")
def report(
    request: Request,
    response: Response,
    period: str = "all",
    year: int | None = None,
    month: int | None = None,
):
    with engine_for(request).connect().execution_options(isolation_level="SERIALIZABLE") as cn:
        with cn.begin():
            session = session_for(cn, request, role=auth.ADMIN)
            result = system_reports.generate(
                cn, session["maTaiKhoan"], period=period, year=year, month=month
            )
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/export")
def export(body: Export, request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True, role=auth.ADMIN)
    report = system_reports.export_snapshot(body.token, session["maTaiKhoan"])
    data = report_xlsx.workbook(report)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": 'attachment; filename="Comi-tong-hop.xlsx"',
        },
    )
