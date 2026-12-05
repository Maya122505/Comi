"""UC4 own-account shopping; approved RC1 only."""

import datetime as dt
from decimal import Decimal

from fastapi import APIRouter, Request, Response
from pydantic import Field, StrictBool, field_validator, model_validator

from backend.app.dung_chung.xac_thuc.phien import lay_bo_ket_noi, lay_phien
from backend.app.sinh_vien.di_cho import dich_vu as shopping
from backend.app.sinh_vien.ho_so.dinh_tuyen import IngredientId
from backend.app.sinh_vien.thuc_don import dich_vu as menus
from backend.app.validation import Id as PositiveId
from backend.app.validation import PathId, RequestBody

router = APIRouter(prefix="/api/shopping", tags=["Shopping"])


class Body(RequestBody):
    __module__ = "backend.app.routers.shopping"
    pass


class Create(Body):
    __module__ = "backend.app.routers.shopping"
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
    __module__ = "backend.app.routers.shopping"
    daMua: StrictBool
    daCoSan: StrictBool = False

    @model_validator(mode="after")
    def exclusive_state(self):
        if self.daMua and self.daCoSan:
            raise ValueError("Ingredient cannot be both purchased and on hand")
        return self


class Actual(Body):
    __module__ = "backend.app.routers.shopping"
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


@router.get("/week")
def week(request: Request, response: Response, start: dt.date | None = None):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, False)
        ket_qua = shopping.DichVuDiCho(ket_noi).theo_tuan(
            phien["maTaiKhoan"], menus.DichVuThucDon.dau_tuan(start)
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/batches", status_code=201)
def create(body: Create, request: Request, response: Response):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = shopping.DichVuDiCho(ket_noi).tao(
            phien["maTaiKhoan"], body.maThucDon, body.tenDot, body.meals
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/batches/{batch_id}")
def detail(batch_id: PathId, request: Request, response: Response):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, False)
        ket_qua = shopping.DichVuDiCho(ket_noi).lay_chi_tiet(phien["maTaiKhoan"], batch_id)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.put("/batches/{batch_id}/ingredients/{ingredient_id}")
def purchased(
    batch_id: PathId,
    ingredient_id: IngredientId,
    body: Purchased,
    request: Request,
    response: Response,
):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = shopping.DichVuDiCho(ket_noi).cap_nhat_trang_thai_mua(
            phien["maTaiKhoan"], batch_id, ingredient_id, body.daMua, body.daCoSan
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.put("/batches/{batch_id}/actual")
def actual(batch_id: PathId, body: Actual, request: Request, response: Response):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = shopping.DichVuDiCho(ket_noi).ghi_thuc_chi(
            phien["maTaiKhoan"], batch_id, body.tongThucChi, body.ngayMuaThucTe
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua
