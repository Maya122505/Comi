"""UC6.3 admin-only endpoints. Result notification is post-commit."""

import re
from collections import Counter, defaultdict
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import Field, ValidationError

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.dung_chung.xac_thuc.phien import lay_bo_ket_noi, lay_phien
from backend.app.quan_tri_vien.duyet_de_xuat import dich_vu as moderation
from backend.app.quan_tri_vien.duyet_de_xuat import tap_tin_excel as moderation_xlsx
from backend.app.sinh_vien.de_xuat_mon import dich_vu as proposals
from backend.app.sinh_vien.de_xuat_mon.dinh_tuyen import Body, Id, ProposalRoute, Submit
from backend.app.sinh_vien.ho_so.dinh_tuyen import IngredientId
from backend.app.validation import PathId

router = APIRouter(prefix="/api/admin", tags=["Admin moderation"], route_class=ProposalRoute)


class Mapping(Body):
    __module__ = "backend.app.routers.moderation"
    soDong: Id
    maNguyenLieu: IngredientId


class Approval(Submit):
    __module__ = "backend.app.routers.moderation"
    soNguoiCongThuc: Literal[1] = 1
    mapping: list[Mapping] = Field(min_length=1)
    toolMapping: dict[str, Id] = Field(default_factory=dict)


class Rejection(Body):
    __module__ = "backend.app.routers.moderation"
    lyDo: str


@router.get("/proposals")
def pending(request: Request, response: Response, countOnly: bool = False):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, role=auth.ADMIN)
        ket_qua = (
            moderation.DichVuDuyetDeXuat(ket_noi).dem_cho_duyet()
            if countOnly
            else moderation.DichVuDuyetDeXuat(ket_noi).cho_duyet()
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/proposals/excel")
def export_excel(request: Request, response: Response):
    with lay_bo_ket_noi(request).begin() as cn:
        lay_phien(cn, request, role=auth.ADMIN)
        rows = moderation.DichVuDuyetDeXuat(cn).cho_duyet()
        details = {
            row["maDeXuat"]: moderation.DichVuDuyetDeXuat(cn).lay_chi_tiet(row["maDeXuat"])
            for row in rows
        }
        data = moderation_xlsx.TapTinDuyetDeXuat.xuat_cho_duyet(
            rows, details, proposals.DichVuDeXuatMon(cn).danh_muc_lua_chon()
        )
    response.headers["Cache-Control"] = "no-store"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="comi-de-xuat.xlsx"'},
    )


def _identity(value):
    text = moderation_xlsx.TapTinDuyetDeXuat._extract_bracket_id(value)
    if not re.fullmatch("[1-9]\\d*", text):
        raise moderation_xlsx.WorkbookError("Mã đề xuất hoặc mã danh mục không hợp lệ.")
    return int(text)


def _ingredient_identity(value):
    text = moderation_xlsx.TapTinDuyetDeXuat._extract_bracket_id(value)
    if not re.fullmatch("NL[1-9]\\d{0,18}", text):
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
        recipe_metadata = {
            "moTaNgan": row["Mô tả"],
            "doKho": row["Độ khó"],
            "meoNau": row["Mẹo nấu"],
        }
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
        "buaAn": [
            value.strip().upper() for value in re.split("[,;|]", meal_value) if value.strip()
        ],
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
    expected = Counter((("DANH_MUC", str(identity)) for identity in detail["dungCu"]))
    expected.update((("MOI", name) for name in detail["dungCuMoi"]))
    actual = Counter(
        (
            (row["Loại nguồn (DANH_MUC/MOI)"].strip().upper(), row["Dữ liệu nguồn"].strip())
            for row in tool_rows
        )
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
    engine = lay_bo_ket_noi(request)
    with engine.begin() as cn:
        lay_phien(cn, request, True, role=auth.ADMIN)
    try:
        parsed = moderation_xlsx.TapTinDuyetDeXuat.doc_tep_tai_len(await _read_xlsx_body(request))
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
            raise moderation_xlsx.WorkbookError(
                "Có dòng tham chiếu mã đề xuất không có trong sheet Đề xuất."
            )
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
                    session = lay_phien(cn, request, True, role=auth.ADMIN)
                    result = moderation.DichVuDuyetDeXuat(cn).tu_choi(
                        session["maTaiKhoan"], identity, row["Lý do từ chối"]
                    )
                moderation.DichVuDuyetDeXuat.thong_bao_sau_khi_luu(engine, result)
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
                session = lay_phien(cn, request, True, role=auth.ADMIN)
                detail = moderation.DichVuDuyetDeXuat(cn).lay_chi_tiet(identity)
                _validate_sources(detail, sources.get(identity, []))
                _validate_tools(detail, tools.get(identity, []))
                result = moderation.DichVuDuyetDeXuat(cn).duyet(
                    session["maTaiKhoan"], identity, payload
                )
            moderation.DichVuDuyetDeXuat.thong_bao_sau_khi_luu(engine, result)
            results.append({"maDeXuat": identity, "status": "approved"})
        except auth.AuthError as error:
            results.append({"maDeXuat": identity, "status": "error", "message": error.message})
        except (moderation_xlsx.WorkbookError, ValidationError) as error:
            results.append({"maDeXuat": identity, "status": "error", "message": str(error)})
    response.headers["Cache-Control"] = "no-store"
    return {
        "results": results,
        "approved": sum((item["status"] == "approved" for item in results)),
        "rejected": sum((item["status"] == "rejected" for item in results)),
        "skipped": sum((item["status"] == "skipped" for item in results)),
        "failed": sum((item["status"] == "error" for item in results)),
    }


@router.get("/options")
def options(request: Request, response: Response):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, role=auth.ADMIN)
        ket_qua = proposals.DichVuDeXuatMon(ket_noi).danh_muc_lua_chon()
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/proposals/{identity}")
def detail(identity: PathId, request: Request, response: Response):
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, role=auth.ADMIN)
        ket_qua = moderation.DichVuDuyetDeXuat(ket_noi).lay_chi_tiet(identity)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/quote")
def quote(body: Approval, request: Request, response: Response):
    engine = lay_bo_ket_noi(request)
    with engine.begin() as cn:
        lay_phien(cn, request, True, role=auth.ADMIN)
        result = proposals.DichVuDeXuatMon(cn).chuan_bi_thanh_phan(
            [r.model_dump() for r in body.ingredients]
        )[1]
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/proposals/{identity}/reject")
def reject(identity: PathId, body: Rejection, request: Request, response: Response):
    engine = lay_bo_ket_noi(request)
    with engine.begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        ket_qua = moderation.DichVuDuyetDeXuat(ket_noi).tu_choi(
            phien["maTaiKhoan"], identity, body.lyDo
        )
    response.headers["Cache-Control"] = "no-store"
    return moderation.DichVuDuyetDeXuat.thong_bao_sau_khi_luu(engine, ket_qua)


@router.post("/proposals/{identity}/approve")
def approve(identity: PathId, body: Approval, request: Request, response: Response):
    engine = lay_bo_ket_noi(request)
    with engine.begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        ket_qua = moderation.DichVuDuyetDeXuat(ket_noi).duyet(
            phien["maTaiKhoan"], identity, body.model_dump()
        )
    response.headers["Cache-Control"] = "no-store"
    return moderation.DichVuDuyetDeXuat.thong_bao_sau_khi_luu(engine, ket_qua)
