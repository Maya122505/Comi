"""UC3.3 endpoints; generation/confirmation await OQ-05."""

import datetime as dt
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import session_for
from backend.app.services import menus
from backend.app.validation import PathId, calendar_date_input

router = APIRouter(prefix="/api", tags=["Confirmed menus"])


class CookedBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    daNau: StrictBool


class ReplacePantryBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    maMon: PathId
    availableIngredients: list[str] = []


@router.get("/menus/week")
def week(request: Request, response: Response, start: dt.date | None = None):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request)
        result = menus.read_week(cn, session["maTaiKhoan"], menus.week_start(start))
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/meals/{meal_id}/recipes/{version_id}")
def recipe(meal_id: PathId, version_id: PathId, request: Request, response: Response):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request)
        result = menus.recipe(cn, session["maTaiKhoan"], meal_id, version_id)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.put("/meals/{meal_id}/cooked")
def cooked(meal_id: PathId, body: CookedBody, request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        return menus.cooked(cn, session["maTaiKhoan"], meal_id, body.daNau)


@router.post("/meals/{meal_id}/skip")
def skip_meal(meal_id: PathId, request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        return menus.skip_meal(cn, session["maTaiKhoan"], meal_id)


class BatchDinnerBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool | None = None
    multiplier: int = 2
    previousMultiplier: int = 1


@router.post("/meals/{meal_id}/replace-pantry")
def replace_pantry(meal_id: PathId, body: ReplacePantryBody, request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        return menus.replace_pantry(
            cn, session["maTaiKhoan"], meal_id, body.maMon, body.availableIngredients
        )


class EatOutBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ngayAn: dt.date
    loaiBua: Literal["SANG", "TRUA", "TOI"]
    chiPhi: Annotated[Decimal, Field(ge=0)]
    ghiChu: str | None = None
    xacNhanVuotNganSach: StrictBool = True

    @field_validator("ngayAn", mode="before")
    @classmethod
    def valid_date(cls, value):
        return calendar_date_input(value)


@router.put("/eat-out")
def upsert_eat_out(body: EatOutBody, request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        return menus.upsert_eat_out(
            cn,
            session["maTaiKhoan"],
            body.ngayAn,
            body.loaiBua,
            body.chiPhi,
            body.ghiChu,
            body.xacNhanVuotNganSach,
        )


@router.delete("/eat-out")
def delete_eat_out(ngayAn: dt.date, loaiBua: Literal["SANG", "TRUA", "TOI"], request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        return menus.delete_eat_out(cn, session["maTaiKhoan"], ngayAn, loaiBua)


@router.post("/meals/{meal_id}/batch-dinner")
def batch_dinner(meal_id: PathId, body: BatchDinnerBody, request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        mult = body.multiplier if body.enabled is None else (2 if body.enabled else 1)
        prev = body.previousMultiplier if body.enabled is None else (1 if body.enabled else 2)
        return menus.batch_dinner(cn, session["maTaiKhoan"], meal_id, mult, prev)


class SwapMealDishBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    maPhienBan: PathId


@router.get("/meals/{meal_id}/dishes/{version_id}/alternatives")
def meal_dish_alternatives(meal_id: PathId, version_id: PathId, request: Request):
    with engine_for(request).connect() as cn:
        session = session_for(cn, request, False)
        return menus.meal_dish_alternatives(cn, session["maTaiKhoan"], meal_id, version_id)


@router.post("/meals/{meal_id}/dishes/{version_id}/swap")
def swap_meal_dish(meal_id: PathId, version_id: PathId, body: SwapMealDishBody, request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        return menus.swap_meal_dish(
            cn, session["maTaiKhoan"], meal_id, version_id, body.maPhienBan
        )


@router.delete("/meals/{meal_id}/dishes/{version_id}")
def remove_meal_dish(meal_id: PathId, version_id: PathId, request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        return menus.remove_meal_dish(cn, session["maTaiKhoan"], meal_id, version_id)


class AddMealDishBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ngayAn: dt.date
    loaiBua: Literal["SANG", "TRUA", "TOI"]
    maPhienBan: PathId

    @field_validator("ngayAn", mode="before")
    @classmethod
    def valid_date(cls, value):
        return calendar_date_input(value)


@router.get("/plans/{plan_id}/eligible-dishes")
def plan_eligible_dishes(
    plan_id: PathId,
    request: Request,
    ngayAn: dt.date | None = None,
    loaiBua: Literal["SANG", "TRUA", "TOI"] | None = None,
):
    with engine_for(request).connect() as cn:
        session = session_for(cn, request, False)
        return menus.plan_eligible_dishes(cn, session["maTaiKhoan"], plan_id, ngayAn, loaiBua)


@router.post("/plans/{plan_id}/meals/add-dish")
def add_dish_to_plan_slot(plan_id: PathId, body: AddMealDishBody, request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        return menus.add_dish_to_plan_slot(
            cn, session["maTaiKhoan"], plan_id, body.ngayAn, body.loaiBua, body.maPhienBan
        )
