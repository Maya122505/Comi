"""UC3.1 generate/review/swap/confirm. No persisted drafts or schema changes."""

import datetime as dt
from typing import Annotated, Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import session_for
from backend.app.services import planning

router = APIRouter(prefix="/api/planning", tags=["Create menu"])


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Meal(StrictBody):
    date: dt.date
    loaiBua: Literal["SANG", "TRUA", "TOI"]
    count: Annotated[int, Field(strict=True, ge=1)] = 1


class Generate(StrictBody):
    start: dt.date
    meals: list[Meal] = Field(min_length=1)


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
        request, response, planning.preview, body.start, [m.model_dump() for m in body.meals]
    )


@router.post("/alternatives")
def alternatives(body: Slot, request: Request, response: Response):
    result = run(
        request, response, planning.alternatives, body.proof, body.mealIndex, body.slotIndex
    )
    return {
        "choices": [
            {k: v[k] for k in ("maPhienBan", "maMon", "tenMon", "loaiChayMan")}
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
