"""UC7 admin API; generated business codes cannot be overridden by clients."""

from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Request, Response
from pydantic import Field, field_validator
from sqlalchemy.exc import IntegrityError

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import session_for
from backend.app.routers.proposals import Body, Id, Price, ProposalRoute
from backend.app.services import auth, menus
from backend.app.services import ingredient_catalog as catalog
from backend.app.services.db_integrity import ingredient_key

router = APIRouter(
    prefix="/api/admin/ingredients", tags=["Ingredient management"], route_class=ProposalRoute
)


class Factor(Body):
    maDonVi: Id
    heSoQuyDoi: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=6)]

    @field_validator("heSoQuyDoi", mode="before")
    @classmethod
    def no_bool(cls, value):
        if isinstance(value, bool):
            raise ValueError("Invalid factor")
        return value


class Create(Body):
    tenNguyenLieu: str
    maNhom: Id
    maDonViChuan: Id
    maDonViTinhGia: Id
    giaThamChieu: Price
    factors: list[Factor] = Field(default_factory=list)

    @field_validator("giaThamChieu", mode="before")
    @classmethod
    def no_bool(cls, value):
        if isinstance(value, bool):
            raise ValueError("Invalid price")
        return value


class Update(Create):
    expectedToken: str = Field(min_length=64, max_length=64)


class Stop(Body):
    expectedToken: str = Field(min_length=64, max_length=64)


def run(request, response, write, fn, *args):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, write, role=auth.ADMIN)
        if write:
            menus.lock_account(cn, session["maTaiKhoan"], True)
        result = fn(cn, *args)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/meta")
def meta(request: Request, response: Response):
    return run(request, response, False, catalog.meta)


@router.get("")
def listing(
    request: Request,
    response: Response,
    q: str = "",
    group: int | None = None,
    state: Literal["DANG_SU_DUNG", "NGUNG_SU_DUNG"] | None = None,
):
    return run(request, response, False, catalog.listing, q, group, state)


@router.get("/{identity}")
def detail(identity: int, request: Request, response: Response):
    return run(request, response, False, catalog.detail, identity)


@router.get("/{identity}/impact")
def impact(identity: int, request: Request, response: Response):
    return run(request, response, False, catalog.impact, identity)


def saving(body, request, response, identity=None):
    try:
        return run(request, response, True, catalog.save, body.model_dump(), identity)
    except IntegrityError as error:
        if any(code in str(error.orig) for code in ["2601", "2627"]):
            with engine_for(request).begin() as cn:
                session_for(cn, request, True, role=auth.ADMIN)
                catalog.duplicate(cn, ingredient_key(body.tenNguyenLieu), identity)
        raise


@router.post("", status_code=201)
def create(body: Create, request: Request, response: Response):
    return saving(body, request, response)


@router.put("/{identity}")
def update(identity: int, body: Update, request: Request, response: Response):
    return saving(body, request, response, identity)


@router.post("/{identity}/stop")
def stop(identity: int, body: Stop, request: Request, response: Response):
    return run(request, response, True, catalog.stop, identity, body.expectedToken)
