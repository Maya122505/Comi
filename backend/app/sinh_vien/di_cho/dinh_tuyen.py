"""UC4 own-account shopping; approved RC1 only."""

import datetime as dt
from decimal import Decimal
from email.parser import BytesParser
from email.policy import default as email_default_policy

from fastapi import APIRouter, Request, Response
from pydantic import Field, StrictBool, field_validator, model_validator
from starlette.concurrency import run_in_threadpool

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.sinh_vien.di_cho import dich_vu as shopping
from backend.app.sinh_vien.di_cho import hoa_don as receipt_parser
from backend.app.sinh_vien.di_cho.firestore_repository import FirestoreShoppingRepository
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
    addToPantry: StrictBool = False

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
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        result = FirestoreShoppingRepository(repository.client).week(
            session["maTaiKhoan"], menus.DichVuThucDon.dau_tuan(start)
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, False)
        ket_qua = shopping.DichVuDiCho(ket_noi).theo_tuan(
            phien["maTaiKhoan"], menus.DichVuThucDon.dau_tuan(start)
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/batches", status_code=201)
def create(body: Create, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestoreShoppingRepository(repository.client).create(
            session["maTaiKhoan"], body.maThucDon, body.tenDot, body.meals
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = shopping.DichVuDiCho(ket_noi).tao(
            phien["maTaiKhoan"], body.maThucDon, body.tenDot, body.meals
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/batches/{batch_id}")
def detail(batch_id: PathId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        result = FirestoreShoppingRepository(repository.client).detail(
            session["maTaiKhoan"], batch_id
        )
        response.headers["Cache-Control"] = "no-store"
        return result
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
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestoreShoppingRepository(repository.client).update_ingredient(
            session["maTaiKhoan"], batch_id, ingredient_id,
            body.daMua, body.daCoSan, body.addToPantry,
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        svc = shopping.DichVuDiCho(ket_noi)
        ket_qua = (
            svc.cap_nhat_trang_thai_mua(
                phien["maTaiKhoan"],
                batch_id,
                ingredient_id,
                body.daMua,
                body.daCoSan,
                cong_tu_lanh=True,
            )
            if body.addToPantry
            else svc.cap_nhat_trang_thai_mua(
                phien["maTaiKhoan"], batch_id, ingredient_id, body.daMua, body.daCoSan
            )
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


class ReceiptBody(Body):
    anhHoaDon: str | None = Field(default=None, max_length=500)


class ReceiptParseBody(Body):
    rawText: str = Field(min_length=1, max_length=15000)


@router.put("/batches/{batch_id}/actual")
def actual(batch_id: PathId, body: Actual, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestoreShoppingRepository(repository.client).save_actual(
            session["maTaiKhoan"], batch_id, body.tongThucChi, body.ngayMuaThucTe
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = shopping.DichVuDiCho(ket_noi).ghi_thuc_chi(
            phien["maTaiKhoan"], batch_id, body.tongThucChi, body.ngayMuaThucTe
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.put("/batches/{batch_id}/receipt")
def save_receipt(batch_id: PathId, body: ReceiptBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        result = FirestoreShoppingRepository(repository.client).save_receipt(
            session["maTaiKhoan"], batch_id, body.anhHoaDon
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True)
        ket_qua = shopping.DichVuDiCho(ket_noi).luu_anh_hoa_don(
            phien["maTaiKhoan"], batch_id, body.anhHoaDon
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/batches/{batch_id}/receipt/parse")
def parse_receipt_text(
    batch_id: PathId, body: ReceiptParseBody, request: Request, response: Response
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        detail = FirestoreShoppingRepository(repository.client).detail(session["maTaiKhoan"], batch_id)
    else:
        with lay_bo_ket_noi(request).begin() as ket_noi:
            phien = lay_phien(ket_noi, request, True)
            detail = shopping.DichVuDiCho(ket_noi).lay_chi_tiet(phien["maTaiKhoan"], batch_id)
    buyable = [i for i in detail.get("ingredients", []) if not i.get("daCoSan")]
    ket_qua = receipt_parser.phan_tich_hoa_don(body.rawText, buyable)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


MAX_RECEIPT_BYTES = 8 * 1024 * 1024


def _extract_receipt_bytes(raw_body: bytes, content_type: str) -> bytes:
    """Extract raw image bytes from either direct image/* body or multipart/form-data."""
    ct = (content_type or "").lower()
    if ct.startswith("multipart/form-data"):
        header = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1", "replace")
        msg = BytesParser(policy=email_default_policy).parsebytes(header + raw_body)
        if msg.is_multipart():
            for part in msg.iter_parts():
                part_ct = (part.get_content_type() or "").lower()
                if part.get_filename() or part_ct.startswith("image/"):
                    if part_ct and not part_ct.startswith("image/") and part_ct != "application/octet-stream":
                        raise auth.AuthError(
                            422, "INVALID_IMAGE", "Vui lòng chọn tệp ảnh hóa đơn (JPG/PNG/WebP)."
                        )
                    payload = part.get_payload(decode=True)
                    if payload:
                        return payload
        raise auth.AuthError(422, "INVALID_IMAGE", "Vui lòng chọn tệp ảnh hóa đơn (JPG/PNG/WebP).")
    if ct and not ct.startswith("image/") and ct != "application/octet-stream":
        raise auth.AuthError(422, "INVALID_IMAGE", "Vui lòng chọn tệp ảnh hóa đơn (JPG/PNG/WebP).")
    return raw_body


@router.post("/batches/{batch_id}/receipt/ocr")
async def ocr_receipt_image(
    batch_id: PathId,
    request: Request,
    response: Response,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        detail = FirestoreShoppingRepository(repository.client).detail(session["maTaiKhoan"], batch_id)
    else:
        with lay_bo_ket_noi(request).begin() as ket_noi:
            phien = lay_phien(ket_noi, request, True)
            detail = shopping.DichVuDiCho(ket_noi).lay_chi_tiet(phien["maTaiKhoan"], batch_id)
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > MAX_RECEIPT_BYTES:
            raise auth.AuthError(413, "IMAGE_TOO_LARGE", "Ảnh hóa đơn không được vượt quá 8 MB.")
    image_bytes = _extract_receipt_bytes(bytes(data), request.headers.get("content-type", ""))
    buyable = [i for i in detail.get("ingredients", []) if not i.get("daCoSan")]
    raw_text = await run_in_threadpool(receipt_parser.doc_chu_tu_anh, image_bytes)
    ket_qua = receipt_parser.phan_tich_hoa_don(raw_text, buyable)
    ket_qua["ocrEngine"] = "rapidocr-offline"
    response.headers["Cache-Control"] = "no-store"
    return ket_qua
