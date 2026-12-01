"""UC4 own-account shopping; approved RC1 only."""

import datetime as dt
from decimal import Decimal

from fastapi import APIRouter, Request, Response
from pydantic import Field, StrictBool, field_validator, model_validator

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import IngredientId, session_for
from backend.app.services import menus, shopping
from backend.app.validation import Id as PositiveId
from backend.app.validation import PathId, RequestBody

router = APIRouter(prefix="/api/shopping", tags=["Shopping"])


class Body(RequestBody):
    pass


class Create(Body):
    maThucDon: PositiveId
    tenDot: str | None = None
    meals: list[PositiveId] = Field(min_length=1)

    @field_validator("tenDot")
    @classmethod
    def name(cls, value):
        if value is None:
            return None
        value = value.strip()
        if not value or len(value.encode("utf-16-le")) // 2 > 200:
            raise ValueError("Invalid name")
        return value


class Purchased(Body):
    daMua: StrictBool
    daCoSan: StrictBool = False

    @model_validator(mode="after")
    def exclusive_state(self):
        if self.daMua and self.daCoSan:
            raise ValueError("Ingredient cannot be both purchased and on hand")
        return self


class Actual(Body):
    tongThucChi: Decimal = Field(ge=0, lt=Decimal("10000000000000000"), allow_inf_nan=False)
    ngayMuaThucTe: str

    @field_validator("tongThucChi", mode="before")
    @classmethod
    def no_bool(cls, value):
        if isinstance(value, bool):
            raise ValueError("Invalid amount")
        return value

    @field_validator("tongThucChi")
    @classmethod
    def integer_amount(cls, value):
        if value != value.to_integral_value():
            raise ValueError("Integer VND required")
        return value


def run(request, response, write, operation, *args):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, write)
        result = operation(cn, session["maTaiKhoan"], *args)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/week")
def week(request: Request, response: Response, start: dt.date | None = None):
    return run(request, response, False, shopping.week, menus.week_start(start))


@router.post("/batches", status_code=201)
def create(body: Create, request: Request, response: Response):
    return run(
        request,
        response,
        True,
        shopping.create,
        body.maThucDon,
        body.tenDot,
        body.meals,
    )


@router.get("/batches/{batch_id}")
def detail(batch_id: PathId, request: Request, response: Response):
    return run(request, response, False, shopping.detail, batch_id)


@router.put("/batches/{batch_id}/ingredients/{ingredient_id}")
def purchased(
    batch_id: PathId,
    ingredient_id: IngredientId,
    body: Purchased,
    request: Request,
    response: Response,
):
    return run(
        request,
        response,
        True,
        shopping.purchased,
        batch_id,
        ingredient_id,
        body.daMua,
        body.daCoSan,
    )


@router.put("/batches/{batch_id}/actual")
def actual(batch_id: PathId, body: Actual, request: Request, response: Response):
    return run(
        request, response, True, shopping.actual, batch_id, body.tongThucChi, body.ngayMuaThucTe
    )
