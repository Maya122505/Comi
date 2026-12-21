"""Authenticated image upload and content-addressed image delivery."""

import hashlib
import io
import os
import re
import tempfile
import warnings
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError

from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.dung_chung.xac_thuc.phien import lay_bo_ket_noi, lay_phien, lay_phien_firestore

router = APIRouter(tags=["Images"])
MAX_BYTES = 5 * 1024 * 1024
FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}


def image_directory():
    return Path(
        os.environ.get("COMI_UPLOAD_DIR") or Path(__file__).resolve().parents[4] / "var" / "uploads"
    )


def store_image(data):
    if not data or len(data) > MAX_BYTES:
        raise AuthError(413, "IMAGE_TOO_LARGE", "Ảnh tối đa 5 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as picture:
                extension = FORMATS.get(picture.format)
                if extension is None or picture.width * picture.height > 25000000:
                    raise ValueError()
                picture.verify()
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombWarning,
        Image.DecompressionBombError,
    ):
        raise AuthError(
            422, "INVALID_IMAGE", "Chọn ảnh JPG, PNG hoặc WebP hợp lệ, tối đa 25 triệu điểm ảnh."
        ) from None
    directory = image_directory()
    directory.mkdir(parents=True, exist_ok=True)
    name = hashlib.sha256(data).hexdigest() + "." + extension
    target = directory / name
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as output:
            temporary = Path(output.name)
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, target)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()
    return {"url": "/uploads/" + name}


@router.post("/api/images", status_code=201)
async def upload(request: Request):
    if request.app.state.settings.storage_backend == "firestore":
        lay_phien_firestore(request, write=True, role=None)
    else:
        with lay_bo_ket_noi(request).begin() as cn:
            lay_phien(cn, request, True, role=None)
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > MAX_BYTES:
            raise AuthError(413, "IMAGE_TOO_LARGE", "Ảnh tối đa 5 MB.")
    return store_image(bytes(data))


@router.get("/uploads/{name}", include_in_schema=False)
def image(name: str):
    if not re.fullmatch("[0-9a-f]{64}\\.(jpg|png|webp)", name):
        raise AuthError(404, "IMAGE_NOT_FOUND", "Không tìm thấy ảnh.")
    path = image_directory() / name
    if not path.is_file():
        raise AuthError(404, "IMAGE_NOT_FOUND", "Không tìm thấy ảnh.")
    return FileResponse(path, headers={"Cache-Control": "public, max-age=31536000, immutable"})
