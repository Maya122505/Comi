"""Endpoint Trợ lý AI cho Sinh viên: RAG nhẹ trên DB Comi + lịch sử & ghi nhớ xuyên phiên."""

from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import Field

from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.sinh_vien.tro_ly_ai.dich_vu import _MAU_GHI_NHO, DichVuTroLyAI
from backend.app.sinh_vien.tro_ly_ai.firestore_repository import FirestoreAiRepository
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
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestoreAiRepository(repository.client).history(session["maTaiKhoan"])
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=False)
        ket_qua = DichVuTroLyAI(ket_noi).lay_lich_su_va_ghi_nho(phien["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.delete("/history")
def clear_history(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestoreAiRepository(repository.client).clear_history(session["maTaiKhoan"])
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=True)
        ket_qua = DichVuTroLyAI(ket_noi).xoa_lich_su(phien["maTaiKhoan"])
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/memories")
def add_memory(body: MemoryBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestoreAiRepository(repository.client).add_memory(
            session["maTaiKhoan"], body.noiDung
        )
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=True)
        ket_qua = DichVuTroLyAI(ket_noi).them_ghi_nho(phien["maTaiKhoan"], body.noiDung)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.delete("/memories/{ma_ghi_nho}")
def delete_memory(ma_ghi_nho: PathId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestoreAiRepository(repository.client).delete_memory(
            session["maTaiKhoan"], ma_ghi_nho
        )
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, write=True)
        ket_qua = DichVuTroLyAI(ket_noi).xoa_ghi_nho(phien["maTaiKhoan"], ma_ghi_nho)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("")
def chat(body: AiChatBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, repository=repository)
        DichVuTroLyAI.kiem_tra_gioi_han_tan_suat(session["maTaiKhoan"])
        memory_match = _MAU_GHI_NHO.match(body.message.strip())
        if memory_match:
            content = memory_match.group(1).strip()
            FirestoreAiRepository(repository.client).add_memory(
                session["maTaiKhoan"], content
            )
            reply = (
                f'Mình đã ghi nhớ: "{content}". '
                "Mình sẽ lưu thông tin này xuyên phiên để tư vấn sát thói quen của bạn hơn."
            )
            FirestoreAiRepository(repository.client).save_turn(
                session["maTaiKhoan"], body.message, reply, "local"
            )
            response.headers["Cache-Control"] = "no-store"
            return {
                "reply": reply, "mode": "local",
                "suggestions": ["Bạn đang ghi nhớ gì về mình?", "Gợi ý vài món phù hợp với mình?"],
                "links": [], "memories": FirestoreAiRepository(repository.client).history(
                    session["maTaiKhoan"]
                )["memories"], "memoryAvailable": True,
            }
        repo = FirestoreAiRepository(repository.client)
        normalized = body.message.lower()
        supported = any(key in normalized for key in ("tủ lạnh", "tu lanh", "nguyên liệu", "gợi ý", "goi y", "nấu gì", "an gi", "ăn gì", "ngân sách", "ngan sach", "thống kê", "thong ke", "chi tiêu", "chi tieu", "sức khỏe", "suc khoe", "cân nặng", "can nang", "huy hiệu", "huy hieu", "chuỗi", "chuoi", "thành tích", "ghi nhớ", "ghi nho", "nhớ gì", "nho gi", "thực đơn", "thuc don", "tuần này", "tuan nay"))
        mode = "local-rag"
        settings = request.app.state.settings
        if supported:
            reply, suggestions = repo.local_answer(session["maTaiKhoan"], body.message)
        else:
            suggestions = ["Xem thực đơn tuần", "Gợi ý món từ tủ lạnh"]
            reply = None
            if settings.gemini_api_key:
                reply = DichVuTroLyAI(None)._goi_gemini(
                    body.message, [turn.model_dump() for turn in body.history],
                    repo.gemini_context(session["maTaiKhoan"]),
                    api_key=settings.gemini_api_key, model=settings.gemini_model,
                )
            if reply:
                mode = "gemini"
            else:
                reply = "Mình chưa thể trả lời câu hỏi này. Bạn có thể hỏi về ngân sách, thực đơn tuần, tủ lạnh hoặc gợi ý món."
                mode = "local"
        repo.save_turn(session["maTaiKhoan"], body.message, reply, mode)
        response.headers["Cache-Control"] = "no-store"
        return {
            "reply": reply, "mode": mode, "suggestions": suggestions,
            "links": [{"label": "Mở Tủ lạnh", "href": "#/pantry"}],
            "memories": repo.history(session["maTaiKhoan"])["memories"], "memoryAvailable": True,
        }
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
