"""UC3.2 create/quote proposals with strict input and CSRF."""

from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import UUID4, BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy.exc import IntegrityError

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import session_for
from backend.app.services import menus, proposals


class ProposalRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def validated(request):
            try:
                return await original(request)
            except RequestValidationError as error:
                if request.url.path == "/api/proposals" and any(
                    "clientRequestId" in item.get("loc", ()) for item in error.errors()
                ):
                    return JSONResponse(
                        status_code=422,
                        content={
                            "error": {
                                "code": "PROPOSAL_REQUEST_KEY",
                                "message": "Mã yêu cầu gửi không hợp lệ hoặc trang đang dùng phiên bản cũ. Vui lòng giữ lại nội dung đang nhập và tải lại trang.",
                                "fields": ["Mã yêu cầu gửi"],
                            }
                        },
                        headers={"Cache-Control": "no-store"},
                    )
                labels = {
                    "tenMon": "Tên món ăn",
                    "buaAn": "Bữa ăn phù hợp",
                    "dungCu": "Dụng cụ",
                    "huongDanCheBien": "Các bước chế biến",
                    "loaiChayMan": "Phân loại chay/mặn",
                    "ingredients": "Nguyên liệu",
                    "soLuong": "Định lượng",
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
Id = Annotated[int, Field(strict=True, gt=0)]
Quantity = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=3)]
Price = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Ingredient(Body):
    soLuong: Quantity
    maNguyenLieu: Id | None = None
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
    ingredients: list[Ingredient] = Field(min_length=1)


class Submit(Quote):
    tenMon: str
    huongDanCheBien: str
    loaiChayMan: Literal["CHAY", "MAN"]
    buaAn: list[Literal["SANG", "TRUA", "TOI"]] = Field(min_length=1)
    dungCu: list[Id] = Field(min_length=1)


class Submission(Submit):
    clientRequestId: UUID4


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


@router.post("/quote")
def quote(body: Quote, request: Request, response: Response):
    return run(
        request,
        response,
        True,
        lambda cn, account: proposals.prepare_lines(cn, [r.model_dump() for r in body.ingredients])[
            1
        ],
    )


@router.post("", status_code=201)
def submit(body: Submission, request: Request, response: Response):
    payload = body.model_dump(exclude={"clientRequestId"})
    try:
        result = run(request, response, True, proposals.submit_once, body.clientRequestId, payload)
    except IntegrityError as error:
        if "UX_DeXuatMon_NguoiGui_RequestKey" not in str(error.orig):
            raise
        result = run(request, response, True, proposals.submit_once, body.clientRequestId, payload)
    response.status_code = 200 if result["replayed"] else 201
    return result
