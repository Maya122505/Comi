"""UC3.1 generate/review/swap/confirm. No persisted drafts or schema changes."""

import datetime as dt
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Request, Response
from pydantic import Field, StrictInt, field_validator

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import session_for
from backend.app.services import planning, rice_side
from backend.app.validation import RequestBody, calendar_date_input

router = APIRouter(prefix="/api/planning", tags=["Create menu"])


class StrictBody(RequestBody):
    pass


class Meal(StrictBody):
    date: dt.date
    loaiBua: Literal["SANG", "TRUA", "TOI"]
    count: Annotated[int, Field(strict=True, ge=1)] = 1
    multiplier: Annotated[int, Field(strict=True, ge=1, le=4)] = 1
    riceTins: Decimal | None = None
    maxMinutes: Annotated[int, Field(strict=True, ge=1)] | None = None

    @field_validator("riceTins", mode="before")
    @classmethod
    def rice_amount(cls, value):
        return rice_side.amount(value)

    types: (
        list[
            Literal[
                "CANH", "KHO", "XAO", "CHIEN_RAN", "LUOC_HAP", "MON_NUOC", "MON_TINH_BOT", "KHAC"
            ]
            | None
        ]
        | None
    ) = None

    @field_validator("date", mode="before")
    @classmethod
    def calendar_date(cls, value):
        return calendar_date_input(value)


class PlannedEatOut(StrictBody):
    ngayAn: dt.date
    loaiBua: Literal["SANG", "TRUA", "TOI"]
    chiPhi: Annotated[int, Field(strict=True, ge=0, le=999_999_999_999_999_999)]
    ghiChu: str | None = Field(default=None, max_length=120)

    @field_validator("ngayAn", mode="before")
    @classmethod
    def calendar_date(cls, value):
        return calendar_date_input(value)


class Generate(StrictBody):
    start: dt.date
    meals: list[Meal] = Field(min_length=1)
    eatOutTotal: Annotated[Decimal, Field(ge=0)] = Decimal(0)
    eatOutMeals: list[PlannedEatOut] | None = Field(default=None, max_length=21)
    preferPantry: bool = True
    preferFavorites: bool = True
    priorityOrder: list[Literal["OWN", "FAVORITES", "PANTRY"]] | None = Field(default=None, max_length=3)

    @field_validator("priorityOrder")
    @classmethod
    def unique_priorities(cls, value):
        if value is not None and len(value) != len(set(value)):
            raise ValueError("Priorities must be unique")
        return value

    @field_validator("start", mode="before")
    @classmethod
    def calendar_date(cls, value):
        return calendar_date_input(value)


class Proof(StrictBody):
    proof: str = Field(min_length=1)


class Slot(Proof):
    mealIndex: Annotated[int, Field(strict=True, ge=0)]
    slotIndex: Annotated[int, Field(strict=True, ge=0)]


class Swap(Slot):
    maPhienBan: StrictInt


def run(request, response, operation, *args):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        result = operation(cn, session["maTaiKhoan"], *args)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/preview")
def preview(body: Generate, request: Request, response: Response):
    return run(
        request,
        response,
        planning.preview,
        body.start,
        [m.model_dump() for m in body.meals],
        body.eatOutTotal,
        body.preferPantry,
        body.preferFavorites,
        [m.model_dump(mode="json") for m in body.eatOutMeals] if body.eatOutMeals is not None else None,
        body.priorityOrder,
    )


@router.post("/alternatives")
def alternatives(body: Slot, request: Request, response: Response):
    result = run(
        request, response, planning.alternatives, body.proof, body.mealIndex, body.slotIndex
    )
    return {
        "choices": [
            {k: v[k] for k in ("maPhienBan", "maMon", "tenMon", "loaiChayMan", "loaiMon", "duongDanAnh") if k in v}
            | {"chiPhi": str(v["cost"])}
            for v in result[3]
        ]
    }


@router.post("/swap")
def swap(body: Swap, request: Request, response: Response):
    return run(
        request,
        response,
        planning.swap,
        body.proof,
        body.mealIndex,
        body.slotIndex,
        body.maPhienBan,
    )


@router.post("/confirm", status_code=201)
def confirm(body: Proof, request: Request, response: Response):
    return run(request, response, planning.confirm, body.proof)


@router.post("/restore")
def restore(body: Proof, request: Request, response: Response):
    def checked(cn, account, proof):
        ctx, start, meals = planning.validated(cn, account, proof)
        return planning.public_preview(ctx, account, start, meals)

    return run(request, response, checked, body.proof)
