"""FastAPI and same-origin static frontend; no database startup side effects."""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from backend.app.config import Settings
from backend.app.dung_chung.hinh_anh.dinh_tuyen import router as images_router
from backend.app.dung_chung.suc_khoe.dinh_tuyen import router as health_router
from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.khach.xac_thuc.dinh_tuyen import router as auth_router
from backend.app.quan_tri_vien.bao_cao.dinh_tuyen import router as system_reports_router
from backend.app.quan_tri_vien.danh_gia.dinh_tuyen import router as admin_feedback_router
from backend.app.quan_tri_vien.duyet_de_xuat.dinh_tuyen import router as moderation_router
from backend.app.quan_tri_vien.quan_ly_mon_an.dinh_tuyen import router as dish_catalog_router
from backend.app.quan_tri_vien.quan_ly_nguyen_lieu.dinh_tuyen import (
    router as ingredient_catalog_router,
)
from backend.app.sinh_vien.danh_gia.dinh_tuyen import router as feedback_router
from backend.app.sinh_vien.danh_gia_mon.dinh_tuyen import router as dish_reviews_router
from backend.app.sinh_vien.de_xuat_mon.dinh_tuyen import router as proposals_router
from backend.app.sinh_vien.di_cho.dinh_tuyen import router as shopping_router
from backend.app.sinh_vien.gia_ca_nhan.dinh_tuyen import router as personal_prices_router
from backend.app.sinh_vien.ho_so.dinh_tuyen import router as profile_router
from backend.app.sinh_vien.kho_mon_an.dinh_tuyen import router as student_catalog_router
from backend.app.sinh_vien.kho_nguyen_lieu.dinh_tuyen import router as pantry_router
from backend.app.sinh_vien.lap_thuc_don.dinh_tuyen import router as planning_router
from backend.app.sinh_vien.phong_tro.dinh_tuyen import router as room_router
from backend.app.sinh_vien.thong_bao.dinh_tuyen import router as notifications_router
from backend.app.sinh_vien.thong_ke.dinh_tuyen import router as statistics_router
from backend.app.sinh_vien.thuc_don.dinh_tuyen import router as menus_router
from backend.app.sinh_vien.tro_ly_ai.dinh_tuyen import router as ai_chat_router

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
logger = logging.getLogger("mamplan")


def create_app():
    settings = Settings.from_env()
    if settings.app_env == "production":
        auth_secret = os.getenv("COMI_AUTH_SECRET") or os.getenv("MAMPLAN_AUTH_SECRET", "")
        preview_secret = os.getenv("COMI_PREVIEW_SECRET") or os.getenv(
            "MAMPLAN_PREVIEW_SECRET", ""
        )
        if len(auth_secret.encode()) < 32 or len(preview_secret.encode()) < 32:
            raise RuntimeError(
                "Production requires COMI_AUTH_SECRET and COMI_PREVIEW_SECRET (>= 32 bytes)."
            )
        if settings.storage_backend == "firestore" and not all((settings.firebase_project_id, settings.firebase_client_email, settings.firebase_private_key)):
            raise RuntimeError("Production Firestore requires Firebase service account credentials.")

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            if getattr(app.state, "owns_db_engine", False):
                app.state.db_engine.dispose()

    app = FastAPI(
        title="Comi API",
        version="0.2.0",
        lifespan=lifespan,
        description="Comi API — hệ thống tự động lập thực đơn và tối ưu ngân sách cho sinh viên.",
        debug=False,
        docs_url="/api/docs" if settings.app_env != "production" else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.app_env != "production" else None,
    )
    app.state.settings = settings
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        elif request.url.path == "/":
            response.headers["Cache-Control"] = "no-cache"
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
            )
        elif response.status_code == 200 and request.url.path.startswith(
            ("/css/", "/js/", "/assets/")
        ):
            if request.query_params.get("v"):
                response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            elif request.url.path.startswith("/assets/"):
                response.headers["Cache-Control"] = "no-cache"
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException):
        messages = {404: "Không tìm thấy tài nguyên.", 405: "Phương thức không được hỗ trợ."}
        return JSONResponse(
            status_code=error.status_code,
            content={
                "error": {
                    "code": f"HTTP_{error.status_code}",
                    "message": messages.get(error.status_code, "Yêu cầu không hợp lệ."),
                }
            },
            headers=error.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        # Never echo payloads/secrets in framework errors.
        return JSONResponse(
            status_code=422,
            content={
                "error": {"code": "VALIDATION_ERROR", "message": "Dữ liệu yêu cầu không hợp lệ."}
            },
        )

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, error: Exception):
        logger.error("Unhandled application error: %s", type(error).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Chưa thể xử lý yêu cầu. Vui lòng thử lại.",
                }
            },
        )

    @app.exception_handler(AuthError)
    async def auth_error(request: Request, error: AuthError):
        return JSONResponse(
            status_code=error.status,
            content={"error": {"code": error.code, "message": error.message}},
            headers={"Cache-Control": "no-store"},
        )

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, error: SQLAlchemyError):
        logger.error("Database request failed: %s", type(error).__name__)
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "DATABASE_UNAVAILABLE",
                    "message": "Chưa thể xử lý dữ liệu. Vui lòng thử lại.",
                }
            },
            headers={"Cache-Control": "no-store"},
        )

    app.include_router(auth_router)
    app.include_router(student_catalog_router)
    app.include_router(system_reports_router)
    app.include_router(profile_router)
    app.include_router(shopping_router)
    app.include_router(statistics_router)
    app.include_router(proposals_router)
    app.include_router(moderation_router)
    app.include_router(ingredient_catalog_router)
    app.include_router(images_router)
    app.include_router(dish_catalog_router)
    app.include_router(notifications_router)
    app.include_router(feedback_router)
    app.include_router(admin_feedback_router)
    app.include_router(pantry_router)
    app.include_router(menus_router)
    app.include_router(planning_router)
    app.include_router(dish_reviews_router)
    app.include_router(personal_prices_router)
    app.include_router(room_router)
    app.include_router(ai_chat_router)
    app.include_router(health_router)
    for directory in ("assets", "css", "js"):
        app.mount(f"/{directory}", StaticFiles(directory=FRONTEND / directory), name=directory)

    @app.get("/", include_in_schema=False)
    def frontend():
        return FileResponse(FRONTEND / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/manifest.webmanifest", include_in_schema=False)
    def pwa_manifest():
        return FileResponse(
            FRONTEND / "manifest.webmanifest", media_type="application/manifest+json"
        )

    @app.get("/sw.js", include_in_schema=False)
    def pwa_sw():
        return FileResponse(
            FRONTEND / "sw.js",
            media_type="application/javascript",
            headers={"Cache-Control": "no-cache"},
        )

    return app


app = create_app()
