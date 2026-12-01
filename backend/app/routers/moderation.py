"""UC6.3 admin-only endpoints. Result notification is post-commit."""

import re
from collections import Counter, defaultdict
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import Field, ValidationError

from backend.app.routers.auth import engine_for
from backend.app.routers.profile import IngredientId, session_for
from backend.app.routers.proposals import Body, Id, ProposalRoute, Submit
from backend.app.services import auth, moderation, moderation_xlsx, proposals
from backend.app.validation import PathId

router = APIRouter(prefix="/api/admin", tags=["Admin moderation"], route_class=ProposalRoute)


class Mapping(Body):
    soDong: Id
    maNguyenLieu: IngredientId


class Approval(Submit):
    soNguoiCongThuc: Literal[1] = 1
    mapping: list[Mapping] = Field(min_length=1)
    toolMapping: dict[str, Id] = Field(default_factory=dict)


class Rejection(Body):
    lyDo: str


def read(request, response, operation, *args):
    with engine_for(request).begin() as cn:
        session_for(cn, request, role=auth.ADMIN)
        result = operation(cn, *args)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/proposals")
def pending(request: Request, response: Response, countOnly: bool = False):
    return read(request, response, moderation.pending_count if countOnly else moderation.pending)


@router.get("/proposals/excel")
def export_excel(request: Request, response: Response):
    with engine_for(request).begin() as cn:
        session_for(cn, request, role=auth.ADMIN)
        rows = moderation.pending(cn)
        details = {
            row["maDeXuat"]: moderation.detail(cn, row["maDeXuat"])
            for row in rows
        }
        data = moderation_xlsx.export_pending(rows, details, proposals.options(cn))
    response.headers["Cache-Control"] = "no-store"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="comi-de-xuat.xlsx"'},
    )


def _identity(value):
    text = str(value).strip()
    if not re.fullmatch(r"[1-9]\d*", text):
        raise moderation_xlsx.WorkbookError("Mã đề xuất hoặc mã danh mục không hợp lệ.")
    return int(text)


def _ingredient_identity(value):
    text = str(value).strip()
    if not re.fullmatch(r"NL[1-9]\d{0,18}", text):
        raise moderation_xlsx.WorkbookError("Mã nguyên liệu phải có dạng NL123.")
    return text


def _group_rows(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[_identity(row["Mã đề xuất"])].append(row)
    return grouped


def _source_signature(rows):
    signature = {}
    for row in rows:
        line = _identity(row["Dòng nguồn"])
        if line in signature:
            raise moderation_xlsx.WorkbookError("Một dòng nguồn bị lặp trong file Excel.")
        signature[line] = (
            row["Nguyên liệu đề xuất"].strip(),
            row["Lượng gốc"].strip().replace(",", "."),
            row["Đơn vị gốc"].strip(),
        )
    return signature


def _approval_payload(row, source_rows, recipe_rows, tool_rows):
    ingredients = []
    for item in recipe_rows:
        ingredients.append(
            {
                "maNguyenLieu": _ingredient_identity(item["Mã nguyên liệu"]),
                "soLuong": item["Lượng cuối"].strip(),
                "maDonVi": _identity(item["Mã đơn vị"]),
            }
        )
    mappings = [
        {
            "soDong": _identity(item["Dòng nguồn"]),
            "maNguyenLieu": _ingredient_identity(item["Mã nguyên liệu chuẩn"]),
        }
        for item in source_rows
    ]
    tools = []
    tool_mapping = {}
    for item in tool_rows:
        source_type = item["Loại nguồn (DANH_MUC/MOI)"].strip().upper()
        source_value = item["Dữ liệu nguồn"].strip()
        target = _identity(item["Mã dụng cụ trong kho"])
        tools.append(target)
        if source_type == "MOI":
            if not source_value:
                raise moderation_xlsx.WorkbookError("Thiếu tên dụng cụ nguồn.")
            if source_value in tool_mapping:
                raise moderation_xlsx.WorkbookError("Một dụng cụ nguồn bị lặp.")
            tool_mapping[source_value] = target
        elif source_type != "DANH_MUC":
            raise moderation_xlsx.WorkbookError("Loại nguồn dụng cụ không hợp lệ.")

    meal_value = row["Bữa ăn (SANG,TRUA,TOI)"].strip()
    recipe_metadata = {}
    if "Mô tả" in row:
        recipe_metadata = {"moTaNgan": row["Mô tả"], "doKho": row["Độ khó"], "meoNau": row["Mẹo nấu"]}
        for label, key in (("Chuẩn bị (phút)", "thoiGianChuanBi"), ("Nấu (phút)", "thoiGianNau")):
            value = str(row[label]).strip()
            if value and (not value.isascii() or not value.isdigit() or int(value) > 2147483647):
                raise moderation_xlsx.WorkbookError(f"{label} phải là số phút nguyên không âm.")
            recipe_metadata[key] = int(value) if value else None
    return {
        **recipe_metadata,
        "tenMon": row["Tên món"].strip(),
        "loaiChayMan": row["Chay/mặn (CHAY/MAN)"].strip().upper(),
        "loaiMon": row["Loại món (mã)"].strip().upper() or None,
        "buaAn": [value.strip().upper() for value in re.split(r"[,;|]", meal_value) if value.strip()],
        "huongDanCheBien": row["Cách chế biến"],
        "duongDanAnh": row["Ảnh URL"].strip() or None,
        "ingredients": ingredients,
        "mapping": mappings,
        "dungCu": tools,
        "toolMapping": tool_mapping,
        "soNguoiCongThuc": 1,
    }


def _validate_sources(detail, source_rows):
    expected = {
        int(item["soDong"]): (
            item["tenNguyenLieuDeXuat"].strip(),
            str(item["soLuong"]).strip().replace(",", "."),
            item["donViDeXuat"].strip(),
        )
        for item in detail["ingredients"]
    }
    if _source_signature(source_rows) != expected:
        raise moderation_xlsx.WorkbookError(
            "Dữ liệu nguồn đã bị sửa. Hãy tải mẫu mới và chỉ điền mã nguyên liệu chuẩn."
        )


def _validate_tools(detail, tool_rows):
    expected = Counter(
        ("DANH_MUC", str(identity))
        for identity in detail["dungCu"]
    )
    expected.update(("MOI", name) for name in detail["dungCuMoi"])
    actual = Counter(
        (
            row["Loại nguồn (DANH_MUC/MOI)"].strip().upper(),
            row["Dữ liệu nguồn"].strip(),
        )
        for row in tool_rows
    )
    if actual != expected:
        raise moderation_xlsx.WorkbookError(
            "Dữ liệu nguồn dụng cụ đã bị sửa. Hãy tải mẫu mới và chỉ điền mã dụng cụ trong kho."
        )


async def _read_xlsx_body(request):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > moderation_xlsx.MAX_UPLOAD_BYTES:
            raise auth.AuthError(413, "XLSX_TOO_LARGE", "File Excel quá lớn (tối đa 12 MB).")
        data.extend(chunk)
    return bytes(data)


@router.post("/proposals/excel")
async def import_excel(request: Request, response: Response):
    engine = engine_for(request)
    with engine.begin() as cn:
        session_for(cn, request, True, role=auth.ADMIN)
    try:
        parsed = moderation_xlsx.parse_upload(await _read_xlsx_body(request))
        proposals_by_id = {}
        for row in parsed["Đề xuất"]:
            identity = _identity(row["Mã đề xuất"])
            if identity in proposals_by_id:
                raise moderation_xlsx.WorkbookError("Mã đề xuất bị lặp trong file Excel.")
            proposals_by_id[identity] = row
        sources = _group_rows(parsed["Nguyên liệu nguồn"])
        recipes = _group_rows(parsed["Công thức chuẩn"])
        tools = _group_rows(parsed["Dụng cụ"])
        unknown = (set(sources) | set(recipes) | set(tools)) - set(proposals_by_id)
        if unknown:
            raise moderation_xlsx.WorkbookError("Có dòng tham chiếu mã đề xuất không có trong sheet Đề xuất.")
    except moderation_xlsx.WorkbookError as error:
        raise auth.AuthError(422, "INVALID_XLSX", str(error)) from error

    results = []
    for identity, row in proposals_by_id.items():
        decision = row["Quyết định (DUYET/BO_QUA/TU_CHOI)"].strip().upper()
        if decision == "BO_QUA":
            results.append({"maDeXuat": identity, "status": "skipped"})
            continue
        if decision == "TU_CHOI":
            try:
                with engine.begin() as cn:
                    session = session_for(cn, request, True, role=auth.ADMIN)
                    result = moderation.reject(
                        cn,
                        session["maTaiKhoan"],
                        identity,
                        row["Lý do từ chối"],
                    )
                moderation.notify_after_commit(engine, result)
                results.append({"maDeXuat": identity, "status": "rejected"})
            except auth.AuthError as error:
                results.append({"maDeXuat": identity, "status": "error", "message": error.message})
            continue
        if decision != "DUYET":
            results.append(
                {
                    "maDeXuat": identity,
                    "status": "error",
                    "message": "Quyết định phải là DUYET, BO_QUA hoặc TU_CHOI.",
                }
            )
            continue
        try:
            payload = Approval.model_validate(
                _approval_payload(
                    row,
                    sources.get(identity, []),
                    recipes.get(identity, []),
                    tools.get(identity, []),
                )
            ).model_dump()
            with engine.begin() as cn:
                session = session_for(cn, request, True, role=auth.ADMIN)
                detail = moderation.detail(cn, identity)
                _validate_sources(detail, sources.get(identity, []))
                _validate_tools(detail, tools.get(identity, []))
                result = moderation.approve(cn, session["maTaiKhoan"], identity, payload)
            moderation.notify_after_commit(engine, result)
            results.append({"maDeXuat": identity, "status": "approved"})
        except auth.AuthError as error:
            results.append({"maDeXuat": identity, "status": "error", "message": error.message})
        except (moderation_xlsx.WorkbookError, ValidationError) as error:
            results.append({"maDeXuat": identity, "status": "error", "message": str(error)})

    response.headers["Cache-Control"] = "no-store"
    return {
        "results": results,
        "approved": sum(item["status"] == "approved" for item in results),
        "rejected": sum(item["status"] == "rejected" for item in results),
        "skipped": sum(item["status"] == "skipped" for item in results),
        "failed": sum(item["status"] == "error" for item in results),
    }


@router.get("/options")
def options(request: Request, response: Response):
    return read(request, response, proposals.options)


@router.get("/proposals/{identity}")
def detail(identity: PathId, request: Request, response: Response):
    return read(request, response, moderation.detail, identity)


@router.post("/quote")
def quote(body: Approval, request: Request, response: Response):
    engine = engine_for(request)
    with engine.begin() as cn:
        session_for(cn, request, True, role=auth.ADMIN)
        result = proposals.prepare_lines(cn, [r.model_dump() for r in body.ingredients])[1]
    response.headers["Cache-Control"] = "no-store"
    return result


def process(request, response, operation, identity, payload):
    engine = engine_for(request)
    with engine.begin() as cn:
        session = session_for(cn, request, True, role=auth.ADMIN)
        result = operation(cn, session["maTaiKhoan"], identity, payload)
    response.headers["Cache-Control"] = "no-store"
    return moderation.notify_after_commit(engine, result)


@router.post("/proposals/{identity}/reject")
def reject(identity: PathId, body: Rejection, request: Request, response: Response):
    return process(request, response, moderation.reject, identity, body.lyDo)


@router.post("/proposals/{identity}/approve")
def approve(identity: PathId, body: Approval, request: Request, response: Response):
    return process(request, response, moderation.approve, identity, body.model_dump())
