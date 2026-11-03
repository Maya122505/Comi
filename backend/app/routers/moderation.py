"""UC6.3 admin-only endpoints. Result notification is post-commit."""

from fastapi import APIRouter, Request, Response
from pydantic import Field

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import session_for
from backend.app.routers.proposals import Body, Id, ProposalRoute, Submit
from backend.app.services import auth, moderation, proposals

router = APIRouter(prefix="/api/admin", tags=["Admin moderation"], route_class=ProposalRoute)


class Mapping(Body):
    maThanhPhanDX: Id
    maNguyenLieu: Id


class Approval(Submit):
    mapping: list[Mapping] = Field(min_length=1)


class Rejection(Body):
    lyDo: str


def read(request, response, operation, *args):
    with engine_for(request).begin() as cn:
        session_for(cn, request, role=auth.ADMIN)
        result = operation(cn, *args)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/proposals")
def pending(request: Request, response: Response):
    return read(request, response, moderation.pending)


@router.get("/options")
def options(request: Request, response: Response):
    return read(request, response, proposals.options)


@router.get("/proposals/{identity}")
def detail(identity: int, request: Request, response: Response):
    return read(request, response, moderation.detail, identity)


@router.post("/quote")
def quote(body: Approval, request: Request, response: Response):
    return read(
        request,
        response,
        lambda cn: proposals.prepare_lines(cn, [r.model_dump() for r in body.ingredients])[1],
    )


def process(request, response, operation, identity, payload):
    engine = engine_for(request)
    with engine.begin() as cn:
        session = session_for(cn, request, True, role=auth.ADMIN)
        result = operation(cn, session["maTaiKhoan"], identity, payload)
    response.headers["Cache-Control"] = "no-store"
    return moderation.notify_after_commit(engine, result)


@router.post("/proposals/{identity}/reject")
def reject(identity: int, body: Rejection, request: Request, response: Response):
    return process(request, response, moderation.reject, identity, body.lyDo)


@router.post("/proposals/{identity}/approve")
def approve(identity: int, body: Approval, request: Request, response: Response):
    return process(request, response, moderation.approve, identity, body.model_dump())
