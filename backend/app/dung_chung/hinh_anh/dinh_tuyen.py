"""Authenticated image upload and content-addressed image delivery."""

import hashlib
import io
import os
import re
import tempfile
import warnings
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from PIL import Image, UnidentifiedImageError

from backend.app.dung_chung.xac_thuc.dich_vu import AuthError
from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)

router = APIRouter(tags=["Images"])
MAX_BYTES = 5 * 1024 * 1024
FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
MEDIA_TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
CHUNK_BYTES = 768 * 1024
CACHE_HEADERS = {"Cache-Control": "public, max-age=31536000, immutable"}


def image_directory():
    return Path(
        os.environ.get("COMI_UPLOAD_DIR") or Path(__file__).resolve().parents[4] / "var" / "uploads"
    )


def image_name(data):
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
    return hashlib.sha256(data).hexdigest() + "." + extension


def store_image(data):
    name = image_name(data)
    directory = image_directory()
    directory.mkdir(parents=True, exist_ok=True)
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


def store_firestore_image(client, data):
    """Deduplicate content and commit the manifest and chunks atomically."""
    name = image_name(data)
    ref = client.collection("uploaded_images").document(name)
    if not ref.get().exists:
        chunks = [data[offset:offset + CHUNK_BYTES] for offset in range(0, len(data), CHUNK_BYTES)]
        metadata = {"size": len(data), "mediaType": MEDIA_TYPES[name.rsplit(".", 1)[1]]}
        if len(chunks) == 1:
            ref.set(metadata | {"data": data, "chunks": 0})
        else:
            batch = client.batch()
            batch.set(ref, metadata | {"chunks": len(chunks)})
            for index, chunk in enumerate(chunks):
                batch.set(ref.collection("chunks").document(str(index)), {"data": chunk})
            batch.commit()
    return {"url": "/uploads/" + name}


def read_firestore_image(client, name):
    ref = client.collection("uploaded_images").document(name)
    snapshot = ref.get()
    if not snapshot.exists:
        return None
    metadata = snapshot.to_dict()
    count = metadata.get("chunks")
    if type(count) is not int or not 0 <= count <= (MAX_BYTES + CHUNK_BYTES - 1) // CHUNK_BYTES:
        raise AuthError(503, "IMAGE_UNAVAILABLE", "Chưa thể tải ảnh. Vui lòng thử lại.")
    if count == 0:
        data = metadata.get("data")
    else:
        refs = [ref.collection("chunks").document(str(index)) for index in range(count)]
        chunks = {row.id: (row.to_dict() or {}).get("data") for row in client.get_all(refs)}
        if any(not isinstance(chunks.get(str(index)), bytes) for index in range(count)):
            raise AuthError(503, "IMAGE_UNAVAILABLE", "Chưa thể tải ảnh. Vui lòng thử lại.")
        data = b"".join(chunks[str(index)] for index in range(count))
    if (
        not isinstance(data, bytes)
        or len(data) != metadata.get("size")
        or len(data) > MAX_BYTES
        or hashlib.sha256(data).hexdigest() != name.split(".", 1)[0]
    ):
        raise AuthError(503, "IMAGE_UNAVAILABLE", "Chưa thể tải ảnh. Vui lòng thử lại.")
    return Response(data, media_type=MEDIA_TYPES[name.rsplit(".", 1)[1]], headers=CACHE_HEADERS)


@router.post("/api/images", status_code=201)
async def upload(request: Request):
    repository = None
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, write=True, role=None, repository=repository)
    else:
        with lay_bo_ket_noi(request).begin() as cn:
            lay_phien(cn, request, True, role=None)
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > MAX_BYTES:
            raise AuthError(413, "IMAGE_TOO_LARGE", "Ảnh tối đa 5 MB.")
    if repository is not None:
        return await run_in_threadpool(store_firestore_image, repository.client, bytes(data))
    return await run_in_threadpool(store_image, bytes(data))


@router.get("/uploads/{name}", include_in_schema=False)
def image(name: str, request: Request):
    if not re.fullmatch("[0-9a-f]{64}\\.(jpg|png|webp)", name):
        raise AuthError(404, "IMAGE_NOT_FOUND", "Không tìm thấy ảnh.")
    path = image_directory() / name
    if path.is_file():
        return FileResponse(path, headers=CACHE_HEADERS)
    if request.app.state.settings.storage_backend == "firestore":
        stored = read_firestore_image(lay_firestore(request).client, name)
        if stored is not None:
            return stored
    raise AuthError(404, "IMAGE_NOT_FOUND", "Không tìm thấy ảnh.")
