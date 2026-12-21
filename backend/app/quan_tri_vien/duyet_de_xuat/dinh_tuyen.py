"""UC6.3 admin-only endpoints. Result notification is post-commit."""

import logging
import re
from collections import Counter, defaultdict
from copy import deepcopy
from decimal import Decimal, InvalidOperation
from typing import Literal

import sqlalchemy as sa
from fastapi import APIRouter, Request, Response
from google.api_core.exceptions import GoogleAPICallError
from pydantic import Field, ValidationError

from backend.app.dung_chung.firebase import transaction_snapshot
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.quan_tri_vien.duyet_de_xuat import dich_vu as moderation
from backend.app.quan_tri_vien.duyet_de_xuat import tap_tin_excel as moderation_xlsx
from backend.app.quan_tri_vien.duyet_de_xuat.firestore_repository import (
    FirestoreModerationRepository,
)
from backend.app.quan_tri_vien.quan_ly_nguyen_lieu import dich_vu as ingredient_catalog
from backend.app.quan_tri_vien.quan_ly_nguyen_lieu.firestore_repository import (
    FirestoreIngredientCatalogRepository,
)
from backend.app.sinh_vien.de_xuat_mon import dich_vu as proposals
from backend.app.sinh_vien.de_xuat_mon.dinh_tuyen import Body, Id, ProposalRoute, Submit
from backend.app.sinh_vien.de_xuat_mon.firestore_repository import FirestoreProposalRepository
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo
from backend.app.sinh_vien.ho_so.dinh_tuyen import IngredientId
from backend.app.sinh_vien.thong_bao.firestore_repository import FirestoreNotificationRepository
from backend.app.validation import PathId

router = APIRouter(prefix="/api/admin", tags=["Admin moderation"], route_class=ProposalRoute)
logger = logging.getLogger(__name__)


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
def pending(
    request: Request,
    response: Response,
    countOnly: bool = False,
    state: Literal["CHO_DUYET", "TU_CHOI"] = "CHO_DUYET",
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        if session["vaiTro"] != auth.ADMIN:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ quản trị viên mới được duyệt đề xuất.")
        firestore_repo = FirestoreModerationRepository(repository.client)
        result = firestore_repo.count(state) if countOnly else firestore_repo.list(state)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, role=auth.ADMIN)
        dich_vu = moderation.DichVuDuyetDeXuat(ket_noi)
        if state == "TU_CHOI":
            ket_qua = dich_vu.dem_da_tu_choi() if countOnly else dich_vu.da_tu_choi()
        else:
            ket_qua = dich_vu.dem_cho_duyet() if countOnly else dich_vu.cho_duyet()
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/xlsx/rows")
async def parse_xlsx_rows(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, write=True, role=auth.ADMIN, repository=repository)
        try:
            rows = moderation_xlsx.TapTinDuyetDeXuat.doc_bang_don(
                await _read_xlsx_body(request)
            )
        except moderation_xlsx.WorkbookError as error:
            raise auth.AuthError(422, "INVALID_XLSX", str(error)) from error
        response.headers["Cache-Control"] = "no-store"
        return {"rows": rows}
    engine = lay_bo_ket_noi(request)
    with engine.begin() as cn:
        lay_phien(cn, request, True, role=auth.ADMIN)
    try:
        rows = moderation_xlsx.TapTinDuyetDeXuat.doc_bang_don(await _read_xlsx_body(request))
    except moderation_xlsx.WorkbookError as error:
        raise auth.AuthError(422, "INVALID_XLSX", str(error)) from error
    response.headers["Cache-Control"] = "no-store"
    return {"rows": rows}


@router.get("/proposals/excel")
def export_excel(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        firestore_repo = FirestoreModerationRepository(repository.client)
        rows = firestore_repo.list()
        details = {}
        for row in rows:
            detail = firestore_repo.detail(row["maDeXuat"])
            details[row["maDeXuat"]] = detail | {
                "dungCu": detail["tools"],
                "buaAn": detail["meals"],
            }
        client = repository.client
        options = FirestoreProposalRepository(client).options()
        ingredient_meta = {
            "groups": [item.to_dict() for item in client.collection("ingredient_groups").stream()],
            "units": [item.to_dict() for item in client.collection("units").stream()],
        }
        data = moderation_xlsx.TapTinDuyetDeXuat.xuat_cho_duyet(
            rows, details, options, ingredient_meta=ingredient_meta
        )
        response.headers["Cache-Control"] = "no-store"
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="comi-de-xuat.xlsx"'},
        )
    with lay_bo_ket_noi(request).begin() as cn:
        lay_phien(cn, request, role=auth.ADMIN)
        rows = moderation.DichVuDuyetDeXuat(cn).cho_duyet()
        details = {
            row["maDeXuat"]: moderation.DichVuDuyetDeXuat(cn).lay_chi_tiet(row["maDeXuat"])
            for row in rows
        }
        data = moderation_xlsx.TapTinDuyetDeXuat.xuat_cho_duyet(
            rows,
            details,
            proposals.DichVuDeXuatMon(cn).danh_muc_lua_chon(),
            ingredient_meta=ingredient_catalog.DichVuNguyenLieu(cn).lay_danh_muc(),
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


def _resolve_tools(cn, tool_rows):
    """Resolve plain tool names (e.g. 'Nồi', 'Chảo') or 'Tên [id]' to catalog tool IDs."""
    dc_tbl = DichVuHoSo.lay_bang("DungCu")
    dc_by_name = {
        r["tenDungCu"].strip().casefold(): str(r["maDungCu"])
        for r in cn.execute(
            sa.select(dc_tbl.c.maDungCu, dc_tbl.c.tenDungCu).where(
                dc_tbl.c.trangThai == "DANG_SU_DUNG"
            )
        ).mappings()
    }
    for item in tool_rows:
        raw_target = (item.get("Mã dụng cụ trong kho") or "").strip()
        if raw_target.isascii() and raw_target.isdigit():
            continue
        lookup = raw_target or (item.get("Tên dụng cụ nguồn") or "").strip()
        tid = dc_by_name.get(lookup.casefold())
        if not tid:
            raise moderation_xlsx.WorkbookError(
                f"Không tìm thấy dụng cụ '{lookup}' trong danh mục."
            )
        item["Mã dụng cụ trong kho"] = tid
        if item.get("Loại nguồn (DANH_MUC/MOI)", "").strip().upper() != "MOI":
            item["Dữ liệu nguồn"] = tid


def _resolve_and_create_ingredients(cn, src_list, rec_list):
    nl_tbl = DichVuHoSo.lay_bang("NguyenLieu")
    nh_tbl = DichVuHoSo.lay_bang("NhomNguyenLieu")
    dv_tbl = DichVuHoSo.lay_bang("DonVi")
    norm = moderation_xlsx.TapTinDuyetDeXuat._norm_text
    extract = moderation_xlsx.TapTinDuyetDeXuat._extract_bracket_id

    existing_ing = {
        norm(r.tenNguyenLieu): r.maNguyenLieu
        for r in cn.execute(
            sa.select(nl_tbl.c.maNguyenLieu, nl_tbl.c.tenNguyenLieu).where(
                nl_tbl.c.maDeXuatNguon.is_(None)
            )
        ).all()
    }
    groups_by_norm = {
        norm(r.tenNhom): r.maNhom
        for r in cn.execute(sa.select(nh_tbl.c.maNhom, nh_tbl.c.tenNhom)).all()
    }
    units_by_norm = {}
    for r in cn.execute(sa.select(dv_tbl.c.maDonVi, dv_tbl.c.kyHieu, dv_tbl.c.tenDonVi)).all():
        units_by_norm[norm(r.kyHieu)] = r.maDonVi
        units_by_norm[norm(r.tenDonVi)] = r.maDonVi

    rec_by_line = {str(r.get("_source_line") or ""): r for r in rec_list if r.get("_source_line")}

    for src in src_list:
        line_key = str(src.get("Dòng nguồn") or "").strip()
        rec = rec_by_line.get(line_key)
        raw_ing = str(src.get("Mã nguyên liệu chuẩn") or "").strip()
        extracted_ing = extract(raw_ing)

        # Resolve plain ingredient name if admin typed a name instead of NL123
        if extracted_ing and not re.fullmatch("NL[1-9]\\d{0,18}", extracted_ing):
            found = existing_ing.get(norm(raw_ing))
            if found:
                src["Mã nguyên liệu chuẩn"] = found
                if rec is not None:
                    rec["Mã nguyên liệu"] = found
                extracted_ing = found

        # Auto-create new ingredient if Mã nguyên liệu chuẩn is empty and quick-create fields are filled
        if not extracted_ing:
            grp_raw = str(src.get("Nhóm nếu tạo mới (dropdown)") or "").strip()
            unit_raw = str(src.get("Đơn vị chuẩn nếu tạo mới (dropdown)") or "").strip()
            price_raw = str(src.get("Giá tham chiếu nếu tạo mới") or "").strip()
            if grp_raw or price_raw:
                if not grp_raw or not unit_raw or not price_raw:
                    raise moderation_xlsx.WorkbookError(
                        f"Dòng '{src.get('Nguyên liệu đề xuất', '')}': để tạo mới nguyên liệu cần điền đủ Nhóm, Đơn vị chuẩn và Giá tham chiếu."
                    )
                proposed_name = str(src.get("Nguyên liệu đề xuất") or "").strip()
                if not proposed_name:
                    raise moderation_xlsx.WorkbookError("Thiếu tên nguyên liệu đề xuất để tạo mới.")
                new_id = existing_ing.get(norm(proposed_name))
                grp_id_str = extract(grp_raw)
                grp_id = (
                    int(grp_id_str)
                    if re.fullmatch("[1-9]\\d*", grp_id_str)
                    else groups_by_norm.get(norm(grp_raw))
                )
                unit_id_str = extract(unit_raw)
                unit_id = (
                    int(unit_id_str)
                    if re.fullmatch("[1-9]\\d*", unit_id_str)
                    else units_by_norm.get(norm(unit_raw))
                )
                if not grp_id:
                    raise moderation_xlsx.WorkbookError(f"Nhóm nguyên liệu không hợp lệ: {grp_raw}")
                if not unit_id:
                    raise moderation_xlsx.WorkbookError(f"Đơn vị chuẩn không hợp lệ: {unit_raw}")
                try:
                    price_val = Decimal(price_raw.replace(",", ""))
                except InvalidOperation:
                    raise moderation_xlsx.WorkbookError(
                        f"Giá tham chiếu không hợp lệ: {price_raw}"
                    ) from None
                if price_val <= 0:
                    raise moderation_xlsx.WorkbookError("Giá tham chiếu phải lớn hơn 0.")
                if not new_id:
                    created = ingredient_catalog.DichVuNguyenLieu(cn).luu(
                        {
                            "tenNguyenLieu": proposed_name,
                            "maNhom": grp_id,
                            "maDonViChuan": unit_id,
                            "maDonViTinhGia": unit_id,
                            "giaThamChieu": price_val,
                            "duongDanAnh": None,
                            "factors": [],
                        }
                    )
                    new_id = created["maNguyenLieu"]
                    existing_ing[norm(proposed_name)] = new_id
                src["Mã nguyên liệu chuẩn"] = new_id
                if rec is not None:
                    rec["Mã nguyên liệu"] = new_id
                    if not str(rec.get("Mã đơn vị") or "").strip():
                        rec["Mã đơn vị"] = str(unit_id)

        # Resolve plain unit symbol on recipe row if needed
        if rec is not None:
            raw_u = str(rec.get("Mã đơn vị") or "").strip()
            ext_u = extract(raw_u)
            if ext_u and not re.fullmatch("[1-9]\\d*", ext_u):
                uid = units_by_norm.get(norm(raw_u))
                if uid:
                    rec["Mã đơn vị"] = str(uid)


def _resolve_firestore_catalog_names(detail, tools, source_rows, recipe_rows, tool_rows):
    """Resolve workbook names against the same active catalog used for approval."""
    norm = moderation_xlsx.TapTinDuyetDeXuat._norm_text
    extract = moderation_xlsx.TapTinDuyetDeXuat._extract_bracket_id
    ingredient_ids = {
        norm(item["tenNguyenLieu"]): item["maNguyenLieu"]
        for item in detail["ingredients"]
        if item.get("trangThai") == "DANG_SU_DUNG"
    }
    unit_ids = {
        norm(item[key]): str(item["maDonVi"])
        for item in detail["units"]
        for key in ("kyHieu", "tenDonVi")
        if item.get(key)
    }
    tool_ids = {
        item["tenDungCu"].strip().casefold(): str(item["maDungCu"])
        for item in tools["items"]
        if item.get("trangThai") == "DANG_SU_DUNG"
    }
    recipe_by_line = {
        str(item["_source_line"]): item for item in recipe_rows if item.get("_source_line")
    }
    for source in source_rows:
        recipe = recipe_by_line.get(str(source["Dòng nguồn"]).strip())
        value = source["Mã nguyên liệu chuẩn"].strip()
        if value and not re.fullmatch(r"NL[1-9]\d{0,18}", extract(value)):
            value = ingredient_ids.get(norm(value), value)
            source["Mã nguyên liệu chuẩn"] = value
            if recipe is not None:
                recipe["Mã nguyên liệu"] = value
    for recipe in recipe_rows:
        value = recipe["Mã nguyên liệu"].strip()
        if value and not re.fullmatch(r"NL[1-9]\d{0,18}", extract(value)):
            recipe["Mã nguyên liệu"] = ingredient_ids.get(norm(value), value)
        value = recipe["Mã đơn vị"].strip()
        if value and not re.fullmatch(r"[1-9]\d*", extract(value)):
            recipe["Mã đơn vị"] = unit_ids.get(norm(value), value)
    for item in tool_rows:
        value = item["Mã dụng cụ trong kho"].strip()
        if re.fullmatch(r"[1-9]\d*", extract(value)):
            continue
        name = value or item.get("Tên dụng cụ nguồn", "").strip()
        identity = tool_ids.get(name.casefold())
        if not identity:
            raise moderation_xlsx.WorkbookError(f"Không tìm thấy dụng cụ '{name}' trong danh mục.")
        item["Mã dụng cụ trong kho"] = identity


def _prepare_firestore_excel(client, transaction, catalog, tools, row, sources, recipes, tool_rows):
    from backend.app.quan_tri_vien.quan_ly_nguyen_lieu.dinh_tuyen import Create

    sources, recipes, tool_rows = deepcopy((sources, recipes, tool_rows))
    _resolve_firestore_catalog_names(catalog, tools, sources, recipes, tool_rows)
    norm = moderation_xlsx.TapTinDuyetDeXuat._norm_text
    extract = moderation_xlsx.TapTinDuyetDeXuat._extract_bracket_id
    quick_create = [
        source
        for source in sources
        if not source["Mã nguyên liệu chuẩn"].strip()
        and (source.get("Nhóm nếu tạo mới (dropdown)") or source.get("Giá tham chiếu nếu tạo mới"))
    ]
    writes = []
    if quick_create:
        profile_ref = client.collection("catalog_profile_index").document("ingredients")
        sequence_ref = client.collection("migration_meta").document("ingredient_sequence")
        profile = transaction_snapshot(transaction, profile_ref).to_dict()
        if profile is None:
            raise auth.AuthError(503, "CATALOG_UNAVAILABLE", "Chưa thể tải danh mục.")
        sequence = FirestoreIngredientCatalogRepository._sequence_value(
            transaction_snapshot(transaction, sequence_ref), "nguyên liệu"
        )
        groups = [
            item.to_dict()
            for item in client.collection("ingredient_groups").stream(transaction=transaction)
        ]
        recipe_by_line = {
            str(item["_source_line"]): item for item in recipes if item.get("_source_line")
        }
        existing = {
            norm(item["tenNguyenLieu"]): item["maNguyenLieu"]
            for item in catalog["ingredients"]
            if item.get("trangThai") != "RIENG_TU"
        }
        for source in quick_create:
            name = source["Nguyên liệu đề xuất"].strip()
            group_value = source.get("Nhóm nếu tạo mới (dropdown)", "").strip()
            unit_value = source.get("Đơn vị chuẩn nếu tạo mới (dropdown)", "").strip()
            price_value = source.get("Giá tham chiếu nếu tạo mới", "").strip()
            if not all((name, group_value, unit_value, price_value)):
                raise moderation_xlsx.WorkbookError(
                    f"Dòng '{name}': cần điền đủ nhóm, đơn vị chuẩn và giá tham chiếu."
                )
            group = next(
                (
                    item
                    for item in groups
                    if str(item["maNhom"]) == extract(group_value)
                    or norm(item["tenNhom"]) == norm(group_value)
                ),
                None,
            )
            unit = next(
                (
                    item
                    for item in catalog["units"]
                    if str(item["maDonVi"]) == extract(unit_value)
                    or norm(unit_value) in (norm(item.get("kyHieu")), norm(item.get("tenDonVi")))
                ),
                None,
            )
            if group is None or unit is None:
                raise moderation_xlsx.WorkbookError(
                    f"Dòng '{name}': nhóm hoặc đơn vị chuẩn không hợp lệ."
                )
            data = Create.model_validate(
                {
                    "tenNguyenLieu": name,
                    "maNhom": group["maNhom"],
                    "maDonViChuan": unit["maDonVi"],
                    "maDonViTinhGia": unit["maDonVi"],
                    "giaThamChieu": price_value.replace(",", ""),
                }
            ).model_dump()
            identity = existing.get(norm(name))
            if identity is None:
                identity = f"NL{sequence}"
                reference = client.collection("ingredients").document(identity)
                if transaction_snapshot(transaction, reference).exists or any(
                    item["maNguyenLieu"] == identity for item in catalog["ingredients"]
                ):
                    raise auth.AuthError(
                        503, "FIRESTORE_SEQUENCE_COLLISION", "Bộ đếm mã nguyên liệu không hợp lệ."
                    )
                name = FirestoreIngredientCatalogRepository._validate_name(name)
                ingredient = {
                    "maNguyenLieu": identity,
                    "tenNguyenLieu": name,
                    "maNhom": data["maNhom"],
                    "maDonViChuan": data["maDonViChuan"],
                    "maDonViTinhGia": data["maDonViTinhGia"],
                    "giaThamChieu": f"{data['giaThamChieu']:.2f}",
                    "donViQuyDoi": [{"maDonVi": data["maDonViChuan"], "heSoQuyDoi": "1.000000"}],
                    "trangThai": "DANG_SU_DUNG",
                    "maDeXuatNguon": None,
                    "nhomThayThe": None,
                    "duongDanAnh": None,
                }
                catalog["ingredients"].append(ingredient)
                profile = FirestoreIngredientCatalogRepository._replace_index_rows(
                    profile,
                    "maNguyenLieu",
                    {
                        key: ingredient[key]
                        for key in ("maNguyenLieu", "tenNguyenLieu", "trangThai")
                    },
                )
                writes.append((reference, ingredient))
                existing[norm(name)] = identity
                sequence += 1
            source["Mã nguyên liệu chuẩn"] = identity
            recipe = recipe_by_line.get(str(source["Dòng nguồn"]).strip())
            if recipe is not None:
                recipe["Mã nguyên liệu"] = identity
                if not recipe["Mã đơn vị"].strip():
                    recipe["Mã đơn vị"] = str(unit["maDonVi"])
        if writes:
            import json

            if any(
                len(json.dumps(value, ensure_ascii=False, default=str).encode("utf-8")) > 900_000
                for value in (catalog, profile)
            ):
                raise auth.AuthError(
                    503, "CATALOG_INDEX_TOO_LARGE", "Danh mục vượt giới hạn lưu trữ an toàn."
                )
            writes.extend(
                (
                    (client.collection("catalog_detail_index").document("current"), catalog),
                    (profile_ref, profile),
                    (sequence_ref, {"next_id": sequence}),
                )
            )
    return Approval.model_validate(
        _approval_payload(row, sources, recipes, tool_rows)
    ).model_dump(), writes


@router.post("/proposals/excel")
async def import_excel(request: Request, response: Response):
    firestore_mode = request.app.state.settings.storage_backend == "firestore"
    if firestore_mode:
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, role=auth.ADMIN, repository=repository)
        moderation_store = FirestoreModerationRepository(repository.client)
        notification_store = FirestoreNotificationRepository(repository.client)
    else:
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
        if firestore_mode:
            try:
                if decision == "TU_CHOI":
                    result = moderation_store.reject(session["maTaiKhoan"], identity, row["Lý do từ chối"])
                    status = "rejected"
                elif decision == "DUYET":
                    src_rows = sources.get(identity, [])
                    rec_rows = recipes.get(identity, [])
                    tl_rows = tools.get(identity, [])
                    detail = moderation_store.detail(identity)
                    _validate_sources(detail, src_rows)
                    _validate_tools(detail | {"dungCu": detail["tools"]}, tl_rows)
                    def prepare(transaction, catalog, tool_catalog):
                        return _prepare_firestore_excel(repository.client, transaction, catalog, tool_catalog, row, src_rows, rec_rows, tl_rows)

                    result = moderation_store.approve(session["maTaiKhoan"], identity, None, prepare=prepare)
                    status = "approved"
                else:
                    raise moderation_xlsx.WorkbookError("Quyết định phải là DUYET, BO_QUA hoặc TU_CHOI.")
                try:
                    notification_store.create_proposal_result(result["maNguoiGui"], identity, result["notification"])
                except GoogleAPICallError:
                    logger.exception("Proposal result committed; Firestore notification failed for proposal %s", identity)
                results.append({"maDeXuat": identity, "status": status})
            except (auth.AuthError, moderation_xlsx.WorkbookError, ValidationError, KeyError) as error:
                results.append({"maDeXuat": identity, "status": "error", "message": error.message if isinstance(error, auth.AuthError) else str(error)})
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
            src_rows = sources.get(identity, [])
            rec_rows = recipes.get(identity, [])
            tl_rows = tools.get(identity, [])
            with engine.begin() as cn:
                session = lay_phien(cn, request, True, role=auth.ADMIN)
                _resolve_and_create_ingredients(cn, src_rows, rec_rows)
                _resolve_tools(cn, tl_rows)
                payload = Approval.model_validate(
                    _approval_payload(row, src_rows, rec_rows, tl_rows)
                ).model_dump()
                detail = moderation.DichVuDuyetDeXuat(cn).lay_chi_tiet(identity)
                _validate_sources(detail, src_rows)
                if detail.get("dungCuMoi") and payload.get("dungCu"):
                    for new_t in detail["dungCuMoi"]:
                        payload["toolMapping"].setdefault(new_t, payload["dungCu"][0])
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
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        if session["vaiTro"] != auth.ADMIN:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ quản trị viên mới được tải danh mục duyệt.")
        response.headers["Cache-Control"] = "no-store"
        return FirestoreProposalRepository(repository.client).options()
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, role=auth.ADMIN)
        ket_qua = proposals.DichVuDeXuatMon(ket_noi).danh_muc_lua_chon()
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/proposals/{identity}")
def detail(
    identity: PathId,
    request: Request,
    response: Response,
    allowRejected: bool = False,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        if session["vaiTro"] != auth.ADMIN:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ quản trị viên mới được xem đề xuất.")
        try:
            result = FirestoreModerationRepository(repository.client).detail(identity, allowRejected)
        except KeyError as error:
            code = str(error).strip("'")
            status = 404 if code == "PROPOSAL_NOT_FOUND" else 409
            raise auth.AuthError(status, code, "Không thể tải đề xuất.") from error
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, role=auth.ADMIN)
        ket_qua = moderation.DichVuDuyetDeXuat(ket_noi).lay_chi_tiet(
            identity, allow_rejected=allowRejected
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/quote")
def quote(body: Approval, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, write=True, role=auth.ADMIN, repository=repository)
        result = FirestoreProposalRepository(repository.client).quote([row.model_dump() for row in body.ingredients])
        response.headers["Cache-Control"] = "no-store"
        return {key: result[key] for key in ("tongDuKien", "complete", "message")}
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
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, role=auth.ADMIN, repository=repository)
        if session["vaiTro"] != auth.ADMIN:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ quản trị viên mới được từ chối đề xuất.")
        try:
            result = FirestoreModerationRepository(repository.client).reject(session["maTaiKhoan"], identity, body.lyDo)
        except KeyError as error:
            code = str(error).strip("'")
            status = 404 if code == "PROPOSAL_NOT_FOUND" else 409 if code == "PROPOSAL_ALREADY_PROCESSED" else 422
            raise auth.AuthError(status, code, "Không thể từ chối đề xuất.") from error
        notification_saved = False
        try:
            FirestoreNotificationRepository(repository.client).create_proposal_result(
                result["maNguoiGui"], identity, result["notification"]
            )
            notification_saved = True
        except GoogleAPICallError:
            logger.exception(
                "Proposal result committed; Firestore notification failed for proposal %s",
                identity,
            )
        response.headers["Cache-Control"] = "no-store"
        return {
            key: value
            for key, value in result.items()
            if key not in {"maNguoiGui", "notification"}
        } | {"notificationSaved": notification_saved}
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
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(request, write=True, role=auth.ADMIN, repository=repository)
        if session["vaiTro"] != auth.ADMIN:
            raise auth.AuthError(403, "FORBIDDEN", "Chỉ quản trị viên mới được duyệt đề xuất.")
        result = FirestoreModerationRepository(repository.client).approve(
            session["maTaiKhoan"], identity, body.model_dump()
        )
        notification_saved = False
        try:
            FirestoreNotificationRepository(repository.client).create_proposal_result(
                result["maNguoiGui"], identity, result["notification"]
            )
            notification_saved = True
        except GoogleAPICallError:
            logger.exception(
                "Proposal approval committed; Firestore notification failed for proposal %s",
                identity,
            )
        response.headers["Cache-Control"] = "no-store"
        return {
            key: value
            for key, value in result.items()
            if key not in {"maNguoiGui", "notification"}
        } | {"notificationSaved": notification_saved}
    engine = lay_bo_ket_noi(request)
    with engine.begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        ket_qua = moderation.DichVuDuyetDeXuat(ket_noi).duyet(
            phien["maTaiKhoan"], identity, body.model_dump()
        )
    response.headers["Cache-Control"] = "no-store"
    return moderation.DichVuDuyetDeXuat.thong_bao_sau_khi_luu(engine, ket_qua)
