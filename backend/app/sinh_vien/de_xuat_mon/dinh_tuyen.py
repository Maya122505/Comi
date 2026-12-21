"""UC3.2 create/quote proposals with strict input and CSRF."""

from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import Field, field_validator, model_validator

from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.sinh_vien.de_xuat_mon import dich_vu as proposals
from backend.app.sinh_vien.de_xuat_mon.firestore_repository import FirestoreProposalRepository
from backend.app.sinh_vien.ho_so.dinh_tuyen import IngredientId
from backend.app.sinh_vien.thuc_don import dich_vu as menus
from backend.app.validation import BIGINT_MAX, Id, RequestBody


class ProposalRoute(APIRoute):
    __module__ = "backend.app.routers.proposals"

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
    __module__ = "backend.app.routers.proposals"
    pass


class Ingredient(Body):
    __module__ = "backend.app.routers.proposals"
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
                (
                    v is not None
                    for v in (self.tenNguyenLieuMoi, self.tenDonViDeXuat, self.giaUocTinh)
                )
            ):
                raise ValueError("Existing ingredient requires unit only")
        elif (
            self.maDonVi is not None
            or not self.tenNguyenLieuMoi
            or (not self.tenDonViDeXuat)
            or (self.giaUocTinh is None)
        ):
            raise ValueError("New ingredient requires name/unit/price")
        return self


class Quote(Body):
    __module__ = "backend.app.routers.proposals"
    soNguoiCongThuc: Id = 1
    ingredients: list[Ingredient] = Field(min_length=1)


class Submit(Quote):
    __module__ = "backend.app.routers.proposals"
    moTaNgan: str | None = None
    thoiGianChuanBi: Annotated[int, Field(strict=True, ge=0, le=2147483647)] | None = None
    thoiGianNau: Annotated[int, Field(strict=True, ge=0, le=2147483647)] | None = None
    doKho: str | None = Field(default=None, max_length=100)
    meoNau: str | None = None
    calo: Annotated[int, Field(strict=True, ge=0, le=10000)] | None = None
    dam: Annotated[Decimal, Field(ge=0, max_digits=8, decimal_places=1)] | None = None
    tinhBot: Annotated[Decimal, Field(ge=0, max_digits=8, decimal_places=1)] | None = None
    chatBeo: Annotated[Decimal, Field(ge=0, max_digits=8, decimal_places=1)] | None = None
    mucTieuDinhDuong: Literal["GIAM_CAN", "TANG_CAN", "CAN_BANG", "HEALTHY"] | None = None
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
    __module__ = "backend.app.routers.proposals"
    dungCu: list[Id]
    dungCuMoi: list[str] = Field(default_factory=list)


@router.get("/options")
def options(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        del session
        response.headers["Cache-Control"] = "no-store"
        return FirestoreProposalRepository(repository.client).options()
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, False)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], False)
        ket_qua = proposals.DichVuDeXuatMon(ket_noi).danh_muc_lua_chon()
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("")
def history(
    request: Request,
    response: Response,
    before: Annotated[int | None, Query(gt=0, le=BIGINT_MAX)] = None,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestoreProposalRepository(repository.client).history(session["maTaiKhoan"], before)
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, False)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], False)
        ket_qua = proposals.DichVuDeXuatMon(ket_noi).lich_su(phien["maTaiKhoan"], before)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/quote")
def quote(body: Quote, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, write=True, repository=repository)
        result = FirestoreProposalRepository(repository.client).quote([row.model_dump() for row in body.ingredients], body.soNguoiCongThuc)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], True)
        ket_qua = proposals.DichVuDeXuatMon(ket_noi).bao_gia_cong_thuc(
            [r.model_dump() for r in body.ingredients], body.soNguoiCongThuc
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("", status_code=201)
def submit(body: Submission, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestoreProposalRepository(repository.client).submit_pending(
            session["maTaiKhoan"], body.model_dump()
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], True)
        ket_qua = proposals.DichVuDeXuatMon(ket_noi).gui_de_xuat(
            phien["maTaiKhoan"], body.model_dump()
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua
