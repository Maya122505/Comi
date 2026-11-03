"""UC3.3 endpoints; generation/confirmation await OQ-05."""

import datetime as dt

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, StrictBool

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import session_for
from backend.app.services import menus

router = APIRouter(prefix="/api", tags=["Confirmed menus"])


class CookedBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    daNau: StrictBool


class FavoriteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    yeuThich: StrictBool


@router.get("/menus/week")
def week(request: Request, response: Response, start: dt.date | None = None):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request)
        result = menus.read_week(cn, session["maTaiKhoan"], menus.week_start(start))
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/menu-items/{item_id}/recipe")
def recipe(item_id: int, request: Request, response: Response):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request)
        result = menus.recipe(cn, session["maTaiKhoan"], item_id)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.put("/meals/{meal_id}/cooked")
def cooked(meal_id: int, body: CookedBody, request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        return menus.cooked(cn, session["maTaiKhoan"], meal_id, body.daNau)


@router.put("/dishes/{dish_id}/favorite")
def favorite(dish_id: int, body: FavoriteBody, request: Request):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, True)
        return menus.favorite(cn, session["maTaiKhoan"], dish_id, body.yeuThich)
