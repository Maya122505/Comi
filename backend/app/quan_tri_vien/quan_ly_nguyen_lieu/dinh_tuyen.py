"""UC7 admin API; generated business codes cannot be overridden by clients."""

import csv
import io
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal

import sqlalchemy as sa
from fastapi import APIRouter, Query, Request, Response
from pydantic import Field, field_validator
from sqlalchemy.exc import IntegrityError

from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.models import metadata
from backend.app.quan_tri_vien.duyet_de_xuat.tap_tin_excel import TapTinDuyetDeXuat
from backend.app.quan_tri_vien.quan_ly_nguyen_lieu import dich_vu as catalog
from backend.app.quan_tri_vien.quan_ly_nguyen_lieu.firestore_repository import (
    FirestoreIngredientCatalogRepository,
)
from backend.app.sinh_vien.de_xuat_mon.dinh_tuyen import Body, Id, Price, ProposalRoute
from backend.app.sinh_vien.ho_so.dinh_tuyen import IngredientId
from backend.app.sinh_vien.thuc_don import dich_vu as menus
from backend.app.validation import BIGINT_MAX, PathId

router = APIRouter(
    prefix="/api/admin/ingredients", tags=["Ingredient management"], route_class=ProposalRoute
)


class Factor(Body):
    __module__ = "backend.app.routers.ingredient_catalog"
    maDonVi: Id
    heSoQuyDoi: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=6)]

    @field_validator("heSoQuyDoi", mode="before")
    @classmethod
    def no_bool(cls, value):
        if isinstance(value, bool):
            raise ValueError("Invalid factor")
        return value


class Create(Body):
    __module__ = "backend.app.routers.ingredient_catalog"
    tenNguyenLieu: str
    maNhom: Id
    maDonViChuan: Id
    maDonViTinhGia: Id
    giaThamChieu: Price
    duongDanAnh: str | None = Field(default=None, max_length=500)
    factors: list[Factor] = Field(default_factory=list)

    @field_validator("giaThamChieu", mode="before")
    @classmethod
    def no_bool(cls, value):
        if isinstance(value, bool):
            raise ValueError("Invalid price")
        return value


class Update(Create):
    __module__ = "backend.app.routers.ingredient_catalog"
    expectedToken: str = Field(min_length=64, max_length=64)


class Stop(Body):
    __module__ = "backend.app.routers.ingredient_catalog"
    expectedToken: str = Field(min_length=64, max_length=64)


class BulkPriceBody(Body):
    __module__ = "backend.app.routers.ingredient_catalog"
    phanTram: Decimal = Field(ge=Decimal("-50"), le=Decimal("100"))
    maNhom: Id | None = None
    lyDo: str | None = Field(default=None, max_length=200)


class ReviewPriceReportBody(Body):
    __module__ = "backend.app.routers.ingredient_catalog"
    chapNhan: bool


@router.get("/meta")
def meta(request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreIngredientCatalogRepository(repository.client).meta()
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, False, role=auth.ADMIN)
        ket_qua = catalog.DichVuNguyenLieu(ket_noi).lay_danh_muc()
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/export")
def export_csv(request: Request, format: str = "xlsx"):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        store = FirestoreIngredientCatalogRepository(repository.client)
        meta_info = store.meta()
        groups = {row["maNhom"]: row["tenNhom"] for row in meta_info["groups"]}
        units = {row["maDonVi"]: row["kyHieu"] for row in meta_info["units"]}
        rows = []
        factors_map = {}
        for ingredient in sorted(store._catalog()["ingredients"], key=lambda row: row["maNguyenLieu"]):
            rows.append(ingredient | {"tenNhom": groups.get(ingredient.get("maNhom")),
                                      "donViChuan": units.get(ingredient.get("maDonViChuan")),
                                      "donViTinhGia": units.get(ingredient.get("maDonViTinhGia"))})
            factors_map[ingredient["maNguyenLieu"]] = [factor | {"kyHieu": units.get(factor["maDonVi"], "")} for factor in ingredient.get("donViQuyDoi", [])]
        return _export_ingredient_rows(rows, factors_map, meta_info, format)
    with lay_bo_ket_noi(request).begin() as cn:
        lay_phien(cn, request, False, role=auth.ADMIN)
        nl = metadata.tables["dbo.NguyenLieu"]
        nh = metadata.tables["dbo.NhomNguyenLieu"]
        dvc = metadata.tables["dbo.DonVi"]
        dvg = dvc.alias("dvg")
        nldv = metadata.tables["dbo.NguyenLieuDonVi"]
        dvf = dvc.alias("dvf")
        # Thông tin cơ bản nguyên liệu
        rows = (
            cn.execute(
                sa.select(
                    nl.c.maNguyenLieu,
                    nl.c.tenNguyenLieu,
                    nl.c.maNhom,
                    nh.c.tenNhom,
                    nl.c.maDonViChuan,
                    dvc.c.kyHieu.label("donViChuan"),
                    nl.c.maDonViTinhGia,
                    dvg.c.kyHieu.label("donViTinhGia"),
                    nl.c.giaThamChieu,
                    nl.c.trangThai,
                )
                .select_from(
                    nl.outerjoin(nh, nh.c.maNhom == nl.c.maNhom)
                    .outerjoin(dvc, dvc.c.maDonVi == nl.c.maDonViChuan)
                    .outerjoin(dvg, dvg.c.maDonVi == nl.c.maDonViTinhGia)
                )
                .order_by(nl.c.maNguyenLieu)
            )
            .mappings()
            .all()
        )
        # Quy đổi đơn vị: dict maNguyenLieu -> list of (kyHieu, maDonVi, heSoQuyDoi)
        factor_rows = (
            cn.execute(
                sa.select(
                    nldv.c.maNguyenLieu,
                    nldv.c.maDonVi,
                    dvf.c.kyHieu.label("kyHieu"),
                    nldv.c.heSoQuyDoi,
                )
                .select_from(nldv.join(dvf, dvf.c.maDonVi == nldv.c.maDonVi))
                .order_by(nldv.c.maNguyenLieu, nldv.c.maDonVi)
            )
            .mappings()
            .all()
        )
        from collections import defaultdict

        factors_map: dict = defaultdict(list)
        for f in factor_rows:
            factors_map[f["maNguyenLieu"]].append(f)
        meta_info = catalog.DichVuNguyenLieu(cn).lay_danh_muc()
    return _export_ingredient_rows(rows, factors_map, meta_info, format)


def _export_ingredient_rows(rows, factors_map, meta_info, format):
    headers = [
        "maNguyenLieu",
        "tenNguyenLieu",
        "maNhom",
        "tenNhom",
        "maDonViChuan",
        "donViChuan",
        "maDonViTinhGia",
        "donViTinhGia",
        "giaThamChieu",
        "trangThai",
        "quyDoi_maDonVi",
        "quyDoi_kyHieu",
        "quyDoi_heSo",
    ]
    data_rows = []
    for r in rows:
        factors = factors_map.get(r["maNguyenLieu"], [])
        if factors:
            for f in factors:
                data_rows.append(
                    [
                        r["maNguyenLieu"],
                        r["tenNguyenLieu"],
                        r["maNhom"] or "",
                        r["tenNhom"] or "",
                        r["maDonViChuan"] or "",
                        r["donViChuan"] or "",
                        r["maDonViTinhGia"] or "",
                        r["donViTinhGia"] or "",
                        str(r["giaThamChieu"]) if r["giaThamChieu"] is not None else "",
                        r["trangThai"],
                        f["maDonVi"],
                        f["kyHieu"],
                        str(f["heSoQuyDoi"]),
                    ]
                )
        else:
            data_rows.append(
                [
                    r["maNguyenLieu"],
                    r["tenNguyenLieu"],
                    r["maNhom"] or "",
                    r["tenNhom"] or "",
                    r["maDonViChuan"] or "",
                    r["donViChuan"] or "",
                    r["maDonViTinhGia"] or "",
                    r["donViTinhGia"] or "",
                    str(r["giaThamChieu"]) if r["giaThamChieu"] is not None else "",
                    r["trangThai"],
                    "",
                    "",
                    "",
                ]
            )
    if format.lower() == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(headers)
        w.writerows(data_rows)
        content = "\ufeff" + buf.getvalue()
        return Response(
            content=content.encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="nguyen-lieu-comi.csv"',
                "Cache-Control": "no-store",
            },
        )
    groups = [g["tenNhom"] for g in (meta_info.get("groups") or [])]
    units = [u["kyHieu"] for u in (meta_info.get("units") or [])]
    lookup_rows = [["Nhóm nguyên liệu", "Đơn vị"]]
    for i in range(max(len(groups), len(units))):
        lookup_rows.append([groups[i] if i < len(groups) else "", units[i] if i < len(units) else ""])
    last_row = max(2, len(data_rows) + 1)
    dv_rules = [(f"J2:J{last_row}", '"DANG_SU_DUNG,NGUNG_SU_DUNG"')]
    if groups:
        dv_rules.append((f"D2:D{last_row}", f"'Danh mục'!$A$2:$A${len(groups) + 1}"))
    if units:
        dv_rules.append((f"F2:F{last_row}", f"'Danh mục'!$B$2:$B${len(units) + 1}"))
        dv_rules.append((f"H2:H{last_row}", f"'Danh mục'!$B$2:$B${len(units) + 1}"))
    xlsx_headers = [
        "Mã nguyên liệu",
        "Tên nguyên liệu",
        "Mã nhóm",
        "Nhóm nguyên liệu",
        "Mã đơn vị chuẩn",
        "Đơn vị chuẩn",
        "Mã đơn vị tính giá",
        "Đơn vị tính giá",
        "Giá tham chiếu (VNĐ)",
        "Trạng thái",
        "Mã đơn vị quy đổi",
        "Đơn vị quy đổi",
        "Hệ số quy đổi",
    ]
    merge_refs = TapTinDuyetDeXuat.gop_o_theo_nhom(data_rows, 0, range(1, 11))
    xlsx_bytes = TapTinDuyetDeXuat.tao_so_excel(
        {"Nguyên liệu": [xlsx_headers, *data_rows], "Danh mục": lookup_rows},
        hidden_sheets={"Danh mục"},
        freeze_sheets={"Nguyên liệu"},
        status_cols={"Nguyên liệu": 10},
        merge_ranges={"Nguyên liệu": merge_refs},
        validations={"Nguyên liệu": dv_rules},
    )
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="nguyen-lieu-comi.xlsx"',
            "Cache-Control": "no-store",
        },
    )


class BulkIngredientRow(Body):
    __module__ = "backend.app.routers.ingredient_catalog"
    maNguyenLieu: str | None = Field(default=None, max_length=21)
    tenNguyenLieu: str | None = Field(default=None, max_length=200)
    maNhom: int | None = None
    tenNhom: str | None = None
    maDonViChuan: int | None = None
    donViChuan: str | None = None
    maDonViTinhGia: int | None = None
    donViTinhGia: str | None = None
    giaThamChieu: str | int | float | None = None
    trangThai: Literal["DANG_SU_DUNG", "NGUNG_SU_DUNG"] | None = None
    quyDoi_maDonVi: int | None = None
    quyDoi_kyHieu: str | None = None
    quyDoi_heSo: str | int | float | None = None


class BulkIngredientImport(Body):
    __module__ = "backend.app.routers.ingredient_catalog"
    rows: list[BulkIngredientRow] = Field(min_length=1, max_length=1000)


def _bulk_create_ingredients(cn, create_rows):
    if not create_rows:
        return 0
    nhom_by_name = {
        r["tenNhom"].strip().casefold(): r["maNhom"]
        for r in cn.execute(
            sa.select(
                metadata.tables["dbo.NhomNguyenLieu"].c.maNhom,
                metadata.tables["dbo.NhomNguyenLieu"].c.tenNhom,
            )
        ).mappings()
        if r["tenNhom"]
    }
    dv_by_label = {}
    for r in cn.execute(
        sa.select(
            metadata.tables["dbo.DonVi"].c.maDonVi,
            metadata.tables["dbo.DonVi"].c.kyHieu,
            metadata.tables["dbo.DonVi"].c.tenDonVi,
        )
    ).mappings():
        if r["kyHieu"]:
            dv_by_label[r["kyHieu"].strip().casefold()] = r["maDonVi"]
        if r["tenDonVi"]:
            dv_by_label[r["tenDonVi"].strip().casefold()] = r["maDonVi"]
    groups = {}
    for idx, item in create_rows:
        name = (item.tenNguyenLieu or "").strip()
        if not name:
            raise auth.AuthError(
                422, "INVALID_NAME", f"Dòng {idx}: Nguyên liệu mới cần có tenNguyenLieu."
            )
        groups.setdefault(name.casefold(), []).append((idx, name, item))
    created = 0
    for items in groups.values():
        first_idx, ing_name, _ = items[0]

        def pick(attr):
            for _, _, it in items:
                val = getattr(it, attr, None)
                if val is not None and str(val).strip() != "":
                    return val
            return None

        ma_nhom = pick("maNhom")
        if ma_nhom is None:
            ten_nhom = pick("tenNhom")
            if ten_nhom:
                ma_nhom = nhom_by_name.get(str(ten_nhom).strip().casefold())
        if ma_nhom is None:
            raise auth.AuthError(
                422,
                "INVALID_GROUP",
                f"Nguyên liệu mới '{ing_name}' (dòng {first_idx}): Thiếu hoặc sai nhóm (maNhom / tenNhom).",
            )
        ma_dv_chuan = pick("maDonViChuan")
        if ma_dv_chuan is None:
            dv_chuan_name = pick("donViChuan")
            if dv_chuan_name:
                ma_dv_chuan = dv_by_label.get(str(dv_chuan_name).strip().casefold())
        if ma_dv_chuan is None:
            raise auth.AuthError(
                422,
                "INVALID_UNIT",
                f"Nguyên liệu mới '{ing_name}' (dòng {first_idx}): Thiếu hoặc sai đơn vị chuẩn (maDonViChuan / donViChuan).",
            )
        ma_dv_gia = pick("maDonViTinhGia")
        if ma_dv_gia is None:
            dv_gia_name = pick("donViTinhGia")
            if dv_gia_name:
                ma_dv_gia = dv_by_label.get(str(dv_gia_name).strip().casefold())
        if ma_dv_gia is None:
            ma_dv_gia = ma_dv_chuan
        raw_price = pick("giaThamChieu")
        if raw_price is None:
            raise auth.AuthError(
                422,
                "INVALID_PRICE",
                f"Nguyên liệu mới '{ing_name}' (dòng {first_idx}): Thiếu giaThamChieu.",
            )
        try:
            price = Decimal(str(raw_price).strip().replace(",", ""))
        except InvalidOperation:
            raise auth.AuthError(
                422,
                "INVALID_PRICE",
                f"Nguyên liệu mới '{ing_name}' (dòng {first_idx}): giaThamChieu không hợp lệ.",
            ) from None
        if price <= 0:
            raise auth.AuthError(
                422,
                "INVALID_PRICE",
                f"Nguyên liệu mới '{ing_name}' (dòng {first_idx}): giaThamChieu phải lớn hơn 0.",
            )
        factors = []
        for idx, _, it in items:
            f_unit = it.quyDoi_maDonVi
            if f_unit is None and it.quyDoi_kyHieu and it.quyDoi_kyHieu.strip():
                f_unit = dv_by_label.get(it.quyDoi_kyHieu.strip().casefold())
                if f_unit is None:
                    raise auth.AuthError(
                        422,
                        "INVALID_UNIT",
                        f"Dòng {idx} ('{ing_name}'): Không tìm thấy đơn vị quy đổi '{it.quyDoi_kyHieu.strip()}'.",
                    )
            if (
                f_unit is None
                and it.quyDoi_heSo is not None
                and (str(it.quyDoi_heSo).strip() != "")
            ):
                raise auth.AuthError(
                    422,
                    "INVALID_UNIT",
                    f"Dòng {idx} ('{ing_name}'): Có hệ số quy đổi nhưng thiếu đơn vị quy đổi.",
                )
            if f_unit is not None:
                if it.quyDoi_heSo is None or str(it.quyDoi_heSo).strip() == "":
                    raise auth.AuthError(
                        422, "INVALID_CONVERSION", f"Dòng {idx} ('{ing_name}'): Thiếu quyDoi_heSo."
                    )
                try:
                    he_so = Decimal(str(it.quyDoi_heSo).strip().replace(",", "."))
                except InvalidOperation:
                    raise auth.AuthError(
                        422,
                        "INVALID_CONVERSION",
                        f"Dòng {idx} ('{ing_name}'): quyDoi_heSo không hợp lệ.",
                    ) from None
                if he_so <= 0:
                    raise auth.AuthError(
                        422,
                        "INVALID_CONVERSION",
                        f"Dòng {idx} ('{ing_name}'): quyDoi_heSo phải lớn hơn 0.",
                    )
                factors.append({"maDonVi": int(f_unit), "heSoQuyDoi": he_so})
        payload = {
            "tenNguyenLieu": ing_name,
            "maNhom": int(ma_nhom),
            "maDonViChuan": int(ma_dv_chuan),
            "maDonViTinhGia": int(ma_dv_gia),
            "giaThamChieu": price,
            "factors": factors,
        }
        try:
            saved = catalog.DichVuNguyenLieu(cn).luu(payload, identity=None)
            if pick("trangThai") == "NGUNG_SU_DUNG":
                catalog.DichVuNguyenLieu(cn).ngung_su_dung(saved["maNguyenLieu"], saved["token"])
        except auth.AuthError as err:
            raise auth.AuthError(
                err.status,
                err.code,
                f"Nguyên liệu mới '{ing_name}' (dòng {first_idx}): {err.message}",
            ) from err
        created += 1
    return created


@router.post("/bulk-import")
def bulk_import(body: BulkIngredientImport, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, True, role=auth.ADMIN, repository=repository)
        result = FirestoreIngredientCatalogRepository(repository.client).bulk_import(
            [row.model_dump() for row in body.rows]
        )
        response.headers["Cache-Control"] = "no-store"
        return result

    def _apply(cn):
        nl = metadata.tables["dbo.NguyenLieu"]
        nhom_tbl = metadata.tables["dbo.NhomNguyenLieu"]
        dv_tbl = metadata.tables["dbo.DonVi"]
        nldv_tbl = metadata.tables["dbo.NguyenLieuDonVi"]
        nhom_by_name = {
            r["tenNhom"].strip().casefold(): r["maNhom"]
            for r in cn.execute(sa.select(nhom_tbl.c.maNhom, nhom_tbl.c.tenNhom)).mappings()
        }
        dv_by_name = {}
        for r in cn.execute(
            sa.select(dv_tbl.c.maDonVi, dv_tbl.c.tenDonVi, dv_tbl.c.kyHieu)
        ).mappings():
            if r["kyHieu"]:
                dv_by_name[r["kyHieu"].strip().casefold()] = r["maDonVi"]
            if r["tenDonVi"]:
                dv_by_name[r["tenDonVi"].strip().casefold()] = r["maDonVi"]
        existing = {
            r["maNguyenLieu"]: dict(r)
            for r in cn.execute(
                sa.select(
                    nl.c.maNguyenLieu,
                    nl.c.tenNguyenLieu,
                    nl.c.giaThamChieu,
                    nl.c.trangThai,
                    nl.c.maNhom,
                    nl.c.maDonViChuan,
                    nl.c.maDonViTinhGia,
                )
            ).mappings()
        }
        existing_factors: dict[str, dict[int, Decimal]] = {}
        for r in cn.execute(
            sa.select(nldv_tbl.c.maNguyenLieu, nldv_tbl.c.maDonVi, nldv_tbl.c.heSoQuyDoi)
        ).mappings():
            existing_factors.setdefault(r["maNguyenLieu"], {})[int(r["maDonVi"])] = Decimal(
                str(r["heSoQuyDoi"])
            ).normalize()
        updated = 0
        skipped = 0
        create_rows = []
        existing_groups: dict[str, list[tuple[int, BulkIngredientRow]]] = {}
        for idx, item in enumerate(body.rows, 1):
            ing_id = (item.maNguyenLieu or "").strip()
            if not ing_id:
                create_rows.append((idx, item))
                continue
            existing_groups.setdefault(ing_id, []).append((idx, item))
        for ing_id, group_items in existing_groups.items():
            idx, item = group_items[0]
            cur = existing.get(ing_id)
            if cur is None:
                skipped += 1
                continue
            vals = {}
            if item.tenNguyenLieu and item.tenNguyenLieu.strip():
                vals["tenNguyenLieu"] = item.tenNguyenLieu.strip()
            if item.giaThamChieu is not None and str(item.giaThamChieu).strip() != "":
                try:
                    p_val = Decimal(str(item.giaThamChieu).strip().replace(",", ""))
                    if p_val > 0:
                        vals["giaThamChieu"] = p_val
                except InvalidOperation:
                    pass
            if item.trangThai:
                vals["trangThai"] = item.trangThai
            if item.tenNhom and item.tenNhom.strip():
                mapped_nhom = nhom_by_name.get(item.tenNhom.strip().casefold())
                if mapped_nhom is not None:
                    vals["maNhom"] = mapped_nhom
            elif item.maNhom is not None:
                vals["maNhom"] = item.maNhom
            if item.donViChuan and item.donViChuan.strip():
                mapped_dvc = dv_by_name.get(item.donViChuan.strip().casefold())
                if mapped_dvc is not None:
                    vals["maDonViChuan"] = mapped_dvc
            elif item.maDonViChuan is not None:
                vals["maDonViChuan"] = item.maDonViChuan
            if item.donViTinhGia and item.donViTinhGia.strip():
                mapped_dvg = dv_by_name.get(item.donViTinhGia.strip().casefold())
                if mapped_dvg is not None:
                    vals["maDonViTinhGia"] = mapped_dvg
            elif item.maDonViTinhGia is not None:
                vals["maDonViTinhGia"] = item.maDonViTinhGia
            diff = {k: v for k, v in vals.items() if cur.get(k) != v}
            new_factors: dict[int, Decimal] = {}
            has_factor_data = False
            for r_idx, f_item in group_items:
                f_unit_id = f_item.quyDoi_maDonVi
                if f_unit_id is None and f_item.quyDoi_kyHieu and f_item.quyDoi_kyHieu.strip():
                    f_unit_id = dv_by_name.get(f_item.quyDoi_kyHieu.strip().casefold())
                f_val_raw = str(f_item.quyDoi_heSo or "").strip().replace(",", ".")
                if f_unit_id is not None and f_val_raw:
                    has_factor_data = True
                    try:
                        f_dec = Decimal(f_val_raw)
                    except InvalidOperation:
                        raise auth.AuthError(
                            422,
                            "INVALID_FACTOR",
                            f"Dòng {r_idx} ({ing_id}): Hệ số quy đổi '{f_val_raw}' không hợp lệ.",
                        ) from None
                    if f_dec <= 0:
                        raise auth.AuthError(
                            422,
                            "INVALID_FACTOR",
                            f"Dòng {r_idx} ({ing_id}): Hệ số quy đổi phải lớn hơn 0.",
                        )
                    new_factors[int(f_unit_id)] = f_dec.normalize()
            cur_factors = existing_factors.get(ing_id, {})
            factors_changed = has_factor_data and new_factors != cur_factors
            if not diff and not factors_changed:
                skipped += 1
                continue
            if diff:
                cn.execute(nl.update().where(nl.c.maNguyenLieu == ing_id).values(**diff))
                cur.update(diff)
            if factors_changed:
                cn.execute(nldv_tbl.delete().where(nldv_tbl.c.maNguyenLieu == ing_id))
                for dv_id, he_so in new_factors.items():
                    cn.execute(
                        nldv_tbl.insert().values(
                            maNguyenLieu=ing_id, maDonVi=dv_id, heSoQuyDoi=he_so
                        )
                    )
                existing_factors[ing_id] = new_factors
            updated += 1
        created = _bulk_create_ingredients(cn, create_rows)
        if created and updated:
            msg = f"Đã thêm {created} nguyên liệu mới, cập nhật {updated} nguyên liệu (bỏ qua {skipped} dòng)."
        elif created:
            msg = f"Đã thêm {created} nguyên liệu mới vào kho."
        else:
            msg = f"Đã cập nhật {updated} nguyên liệu (bỏ qua {skipped} dòng)."
        return {"updated": updated, "created": created, "skipped": skipped, "message": msg}

    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], True)
        ket_qua = _apply(ket_noi)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("")
def listing(
    request: Request,
    response: Response,
    q: str = "",
    group: Annotated[int | None, Query(gt=0, le=BIGINT_MAX)] = None,
    state: Literal["DANG_SU_DUNG", "NGUNG_SU_DUNG"] | None = None,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreIngredientCatalogRepository(repository.client).list(q, group, state)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, False, role=auth.ADMIN)
        ket_qua = catalog.DichVuNguyenLieu(ket_noi).lay_danh_sach(q, group, state)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/bulk-price")
def bulk_price(body: BulkPriceBody, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(
            request, True, role=auth.ADMIN, repository=repository
        )
        result = FirestoreIngredientCatalogRepository(repository.client).bulk_price(
            session["maTaiKhoan"], body.phanTram, body.maNhom, body.lyDo
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        ket_qua = catalog.DichVuNguyenLieu(ket_noi).cap_nhat_gia_hang_loat(
            phien["maTaiKhoan"], body.phanTram, body.maNhom, body.lyDo
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/price-reports")
def list_price_reports(
    request: Request,
    response: Response,
    state: Literal["CHO_DUYET", "DA_DUYET", "TU_CHOI"] | None = None,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreIngredientCatalogRepository(
            repository.client
        ).list_price_reports(state)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, False, role=auth.ADMIN)
        ket_qua = catalog.DichVuNguyenLieu(ket_noi).danh_sach_bao_gia(state)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/price-reports/{report_id}/review")
def review_price_report(
    report_id: PathId,
    body: ReviewPriceReportBody,
    request: Request,
    response: Response,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        session = lay_phien_firestore(
            request, True, role=auth.ADMIN, repository=repository
        )
        result = FirestoreIngredientCatalogRepository(
            repository.client
        ).review_price_report(session["maTaiKhoan"], report_id, body.chapNhan)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        ket_qua = catalog.DichVuNguyenLieu(ket_noi).duyet_bao_gia(
            phien["maTaiKhoan"], report_id, body.chapNhan
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/{identity}")
def detail(identity: IngredientId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreIngredientCatalogRepository(repository.client).detail(identity)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, False, role=auth.ADMIN)
        ket_qua = catalog.DichVuNguyenLieu(ket_noi).lay_chi_tiet(identity)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/{identity}/price-history")
def price_history(identity: IngredientId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreIngredientCatalogRepository(repository.client).price_history(identity)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, False, role=auth.ADMIN)
        ket_qua = catalog.DichVuNguyenLieu(ket_noi).lich_su_gia(identity)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/{identity}/impact")
def impact(identity: IngredientId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreIngredientCatalogRepository(repository.client).impact(identity)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, False, role=auth.ADMIN)
        ket_qua = catalog.DichVuNguyenLieu(ket_noi).kiem_tra_anh_huong(identity)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


def saving(body, request, response, identity=None):
    if request.app.state.settings.storage_backend == "firestore":
        payload = body.model_dump()
        if "duongDanAnh" not in body.model_fields_set:
            payload.pop("duongDanAnh", None)
        repository = lay_firestore(request)
        lay_phien_firestore(request, True, role=auth.ADMIN, repository=repository)
        result = FirestoreIngredientCatalogRepository(repository.client).save(
            payload, identity
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    try:
        payload = body.model_dump()
        if "duongDanAnh" not in body.model_fields_set:
            payload.pop("duongDanAnh", None)
        with lay_bo_ket_noi(request).begin() as ket_noi:
            phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
            menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], True)
            ket_qua = catalog.DichVuNguyenLieu(ket_noi).luu(payload, identity)
        response.headers["Cache-Control"] = "no-store"
        return ket_qua
    except IntegrityError as error:
        if any((code in str(error.orig) for code in ["2601", "2627"])):
            with lay_bo_ket_noi(request).begin() as cn:
                lay_phien(cn, request, True, role=auth.ADMIN)
                catalog.DichVuNguyenLieu(cn).kiem_tra_trung(
                    QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(body.tenNguyenLieu), identity
                )
        raise


@router.post("", status_code=201)
def create(body: Create, request: Request, response: Response):
    return saving(body, request, response)


@router.put("/{identity}")
def update(identity: IngredientId, body: Update, request: Request, response: Response):
    return saving(body, request, response, identity)


@router.post("/{identity}/stop")
def stop(identity: IngredientId, body: Stop, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(
            request, True, role=auth.ADMIN, repository=repository
        )
        result = FirestoreIngredientCatalogRepository(repository.client).stop(
            identity, body.expectedToken
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], True)
        ket_qua = catalog.DichVuNguyenLieu(ket_noi).ngung_su_dung(identity, body.expectedToken)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua
