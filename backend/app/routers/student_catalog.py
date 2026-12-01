"""Student-only current catalog; historical menu recipe API remains separate."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel

from backend.app.routers.proposals import run
from backend.app.services import student_catalog
from backend.app.validation import BIGINT_MAX, PathId

router = APIRouter(prefix="/api/catalog/dishes", tags=["Student dish catalog"])


class DishListItem(BaseModel):
    maMon: int
    maPhienBan: int
    tenMon: str
    loaiChayMan: str
    trangThai: str
    loaiMon: str | None = None
    duongDanAnh: str | None = None


class DishPage(BaseModel):
    items: list[DishListItem]
    page: int
    pageSize: Literal[21] = 21
    hasMore: bool
    total: int = 0
    totalPages: int = 1


@router.get("", response_model=DishPage)
def listing(
    request: Request,
    response: Response,
    q: str = "",
    page: Annotated[int, Query(ge=1, le=BIGINT_MAX // student_catalog.PAGE_SIZE)] = 1,
):
    return run(request, response, False, student_catalog.listing, q, page)


@router.get("/{identity}")
def detail(identity: PathId, request: Request, response: Response):
    return run(request, response, False, student_catalog.detail, identity)
