"""Endpoint Trợ lý AI cho Sinh viên: RAG nhẹ trên DB Comi + lịch sử & ghi nhớ xuyên phiên."""

from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import Field

from backend.app.dung_chung.xac_thuc.phien import lay_bo_ket_noi, lay_phien
from backend.app.sinh_vien.tro_ly_ai.dich_vu import DichVuTroLyAI
from backend.app.validation import PathId, RequestBody

router = APIRouter(prefix="/api/ai-chat", tags=["Student AI assistant"])


class ChatTurn(RequestBody):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1200)


class AiChatBody(RequestBody):
    message: str = Field(min_length=1, max_length=600)
    history: list[ChatTurn] = Field(default_factory=list, max_length=12)


class MemoryBody(RequestBody):
    noiDung: str = Field(min_length=1, max_length=300)


@router.get("/history")
def get_history(request: Request, response: Response):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=False)
        ket_qua = DichVuTroLyAI(ket_noi).lay_lich_su_va_ghi_nho(phien["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.delete("/history")
def clear_history(request: Request, response: Response):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=True)
        ket_qua = DichVuTroLyAI(ket_noi).xoa_lich_su(phien["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/memories")
def add_memory(body: MemoryBody, request: Request, response: Response):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=True)
        ket_qua = DichVuTroLyAI(ket_noi).them_ghi_nho(phien["maTaiKhoan"], body.noiDung)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.delete("/memories/{ma_ghi_nho}")
def delete_memory(ma_ghi_nho: PathId, request: Request, response: Response):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=True)
        ket_qua = DichVuTroLyAI(ket_noi).xoa_ghi_nho(phien["maTaiKhoan"], ma_ghi_nho)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("")
def chat(body: AiChatBody, request: Request, response: Response):
    engine = lay_bo_ket_noi(request)
    settings = request.app.state.settings
    history_payload = [turn.model_dump() for turn in body.history]
    with engine.begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=True)
        ma_tai_khoan = phien["maTaiKhoan"]
        DichVuTroLyAI.kiem_tra_gioi_han_tan_suat(ma_tai_khoan)
        prepared = DichVuTroLyAI(ket_noi).chuan_bi_tra_loi(
            ma_tai_khoan,
            phien.get("hoTen", ""),
            body.message,
            history_payload,
        )
    if prepared["done"]:
        response.headers["Cache-Control"] = "no-store"
        return prepared["result"]

    ket_qua_gemini = None
    if settings.gemini_api_key:
        ket_qua_gemini = DichVuTroLyAI(None)._goi_gemini(
            prepared["noi_dung"],
            prepared["lich_su_hieu_luc"],
            prepared["ngu_canh"],
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )

    with engine.begin() as ket_noi:
        ket_qua = DichVuTroLyAI(ket_noi).hoan_tat_tra_loi(
            ma_tai_khoan, prepared, ket_qua_gemini
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua
