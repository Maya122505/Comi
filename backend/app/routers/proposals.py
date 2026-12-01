"""UC3.2 create/quote proposals with strict input and CSRF."""

from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import Field, field_validator, model_validator

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import IngredientId, session_for
from backend.app.services import menus, proposals
from backend.app.validation import BIGINT_MAX, Id, RequestBody


class ProposalRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def validated(request):
            try:
                return await original(request)
            except RequestValidationError as error:
                labels = {
                    "tenMon": "Tên món ăn",
                    "buaAn": "Bữa ăn phù hợp",
                    "dungCu": "Dụng cụ",
                    "huongDanCheBien": "Các bước chế biến",
                    "loaiChayMan": "Phân loại chay/mặn",
                    "loaiMon": "Loại món",
                    "ingredients": "Nguyên liệu",
                    "soLuong": "Định lượng",
                    "soNguoiCongThuc": "Số người của công thức",
                    "maDonVi": "Đơn vị",
                    "giaUocTinh": "Giá ước tính",
                    "tenNguyenLieuMoi": "Tên nguyên liệu mới",
                    "tenDonViDeXuat": "Đơn vị nguyên liệu mới",
                }
                fields = []
                for item in error.errors():
                    loc = item.get("loc", ())
                    field = next((part for part in reversed(loc) if part in labels), None)
                    label = labels.get(field, "Thông tin đề xuất")
                    if "ingredients" in loc:
                        index = next((part for part in loc if isinstance(part, int)), None)
                        if index is not None:
                            label += f" (dòng {index + 1})"
                    if label not in fields:
                        fields.append(label)
                return JSONResponse(
                    status_code=422,
                    content={
                        "error": {
                            "code": "PROPOSAL_VALIDATION",
                            "message": "Vui lòng kiểm tra: " + ", ".join(fields) + ".",
                            "fields": fields,
                        }
                    },
                    headers={"Cache-Control": "no-store"},
                )

        return validated


router = APIRouter(
    prefix="/api/proposals", tags=["Student recipe proposals"], route_class=ProposalRoute
)
Quantity = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=3)]
Price = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)]


class Body(RequestBody):
    pass


class Ingredient(Body):
    duongDanAnh: str | None = Field(default=None, max_length=500)
    soLuong: Quantity
    maNguyenLieu: IngredientId | None = None
    maDonVi: Id | None = None
    tenNguyenLieuMoi: str | None = None
    tenDonViDeXuat: str | None = None
    giaUocTinh: Price | None = None

    @field_validator("soLuong", "giaUocTinh", mode="before")
    @classmethod
    def reject_bool(cls, value):
        if isinstance(value, bool):
            raise ValueError("Invalid numeric value")
        return value

    @model_validator(mode="after")
    def one_source(self):
        if self.maNguyenLieu is not None:
            if self.maDonVi is None or any(
                v is not None for v in (self.tenNguyenLieuMoi, self.tenDonViDeXuat, self.giaUocTinh)
            ):
                raise ValueError("Existing ingredient requires unit only")
        elif (
            self.maDonVi is not None
            or not self.tenNguyenLieuMoi
            or not self.tenDonViDeXuat
            or self.giaUocTinh is None
        ):
            raise ValueError("New ingredient requires name/unit/price")
        return self


class Quote(Body):
    soNguoiCongThuc: Id = 1
    ingredients: list[Ingredient] = Field(min_length=1)


class Submit(Quote):
    moTaNgan: str | None = None
    thoiGianChuanBi: Annotated[int, Field(strict=True, ge=0, le=2147483647)] | None = None
    thoiGianNau: Annotated[int, Field(strict=True, ge=0, le=2147483647)] | None = None
    doKho: str | None = Field(default=None, max_length=100)
    meoNau: str | None = None
    tenMon: str
    loaiMon: (
        Literal["CANH", "KHO", "XAO", "CHIEN_RAN", "LUOC_HAP", "MON_NUOC", "MON_TINH_BOT", "KHAC"]
        | None
    ) = None
    huongDanCheBien: str
    loaiChayMan: Literal["CHAY", "MAN"]
    buaAn: list[Literal["SANG", "TRUA", "TOI"]] = Field(min_length=1)
    dungCu: list[Id] = Field(min_length=1)
    duongDanAnh: str | None = Field(default=None, max_length=500)


class Submission(Submit):
    dungCu: list[Id]
    dungCuMoi: list[str] = Field(default_factory=list)


def run(request, response, write, operation, *args):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, write)
        menus.lock_account(cn, session["maTaiKhoan"], write)
        result = operation(cn, session["maTaiKhoan"], *args)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/options")
def options(request: Request, response: Response):
    return run(request, response, False, lambda cn, account: proposals.options(cn))


@router.get("")
def history(
    request: Request,
    response: Response,
    before: Annotated[int | None, Query(gt=0, le=BIGINT_MAX)] = None,
):
    return run(request, response, False, proposals.history, before)


@router.post("/quote")
def quote(body: Quote, request: Request, response: Response):
    return run(
        request,
        response,
        True,
        lambda cn, account: proposals.recipe_quote(
            cn, [r.model_dump() for r in body.ingredients], body.soNguoiCongThuc
        ),
    )


@router.post("", status_code=201)
def submit(body: Submission, request: Request, response: Response):
    return run(request, response, True, proposals.submit, body.model_dump())
