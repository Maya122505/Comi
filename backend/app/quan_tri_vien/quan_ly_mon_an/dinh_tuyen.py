"""Admin dish catalog on existing approved schema. No destructive delete."""

import csv
import io
from typing import Literal

import sqlalchemy as sa
from fastapi import APIRouter, Request, Response
from pydantic import Field

from backend.app.dung_chung.cong_thuc.noi_dung import FIELDS, NoiDungCongThuc
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.dung_chung.xac_thuc.phien import (
    lay_bo_ket_noi,
    lay_firestore,
    lay_phien,
    lay_phien_firestore,
)
from backend.app.models import metadata
from backend.app.quan_tri_vien.duyet_de_xuat.tap_tin_excel import TapTinDuyetDeXuat
from backend.app.quan_tri_vien.quan_ly_mon_an import dich_vu as dish_catalog
from backend.app.quan_tri_vien.quan_ly_mon_an.firestore_repository import (
    FirestoreAdminDishRepository,
)
from backend.app.sinh_vien.de_xuat_mon.dinh_tuyen import Body, ProposalRoute, Submit
from backend.app.sinh_vien.thuc_don import dich_vu as menus
from backend.app.validation import PathId

router = APIRouter(prefix="/api/admin/dishes", tags=["Dish management"], route_class=ProposalRoute)


class DishSubmit(Submit):
    __module__ = "backend.app.routers.dish_catalog"
    loaiMon: (
        Literal["CANH", "KHO", "XAO", "CHIEN_RAN", "LUOC_HAP", "MON_NUOC", "MON_TINH_BOT", "KHAC"]
        | None
    ) = None


class Update(DishSubmit):
    __module__ = "backend.app.routers.dish_catalog"
    expectedToken: str = Field(min_length=64, max_length=64)


class State(Body):
    __module__ = "backend.app.routers.dish_catalog"
    expectedToken: str = Field(min_length=64, max_length=64)


def _export_response(data_rows, format):
    headers = [
        "maMon",
        "tenMon",
        "loaiMon",
        "loaiChayMan",
        "trangThai",
        "moTaNgan",
        "thoiGianChuanBi",
        "thoiGianNau",
        "doKho",
        "huongDanCheBien",
        "meoNau",
        "duongDanAnh",
        "dungCu",
        "buaPhuHop",
        "tenNguyenLieu",
        "soLuong",
        "donVi",
    ]
    if format.lower() == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(headers)
        writer.writerows(data_rows)
        return Response(
            content=("\ufeff" + buf.getvalue()).encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="mon-an-comi.csv"',
                "Cache-Control": "no-store",
            },
        )

    xlsx_headers = [
        "Mã món",
        "Tên món",
        "Phân loại",
        "Chế độ",
        "Trạng thái",
        "Mô tả ngắn",
        "Chuẩn bị (phút)",
        "Nấu (phút)",
        "Độ khó",
        "Cách chế biến",
        "Mẹo nấu",
        "Hình ảnh",
        "Dụng cụ",
        "Bữa phù hợp",
        "Nguyên liệu",
        "Số lượng",
        "Đơn vị",
    ]
    last_row = max(2, len(data_rows) + 1)
    merge_refs = TapTinDuyetDeXuat.gop_o_theo_nhom(data_rows, 0, range(1, 15))
    xlsx_bytes = TapTinDuyetDeXuat.tao_so_excel(
        {"Món ăn": [xlsx_headers, *data_rows]},
        freeze_sheets={"Món ăn"},
        status_cols={"Món ăn": 5},
        merge_ranges={"Món ăn": merge_refs},
        validations={
            "Món ăn": [
                (f"D2:D{last_row}", '"CHAY,MAN"'),
                (f"E2:E{last_row}", '"CONG_KHAI,NGUNG_PHUC_VU"'),
            ]
        },
    )
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="mon-an-comi.xlsx"',
            "Cache-Control": "no-store",
        },
    )


@router.get("")
def listing(
    request: Request,
    response: Response,
    q: str = "",
    state: Literal["CONG_KHAI", "NGUNG_PHUC_VU"] | None = None,
):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreAdminDishRepository(repository.client).list(q, state)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, False, role=auth.ADMIN)
        ket_qua = dish_catalog.DichVuMonAn(ket_noi).lay_danh_sach(q, state)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/export")
def export_csv(request: Request, format: str = "xlsx"):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        rows = FirestoreAdminDishRepository(repository.client).export_rows()
        return _export_response(rows, format)
    with lay_bo_ket_noi(request).begin() as cn:
        lay_phien(cn, request, False, role=auth.ADMIN)
        ma = metadata.tables["dbo.MonAn"]
        pbm = metadata.tables["dbo.PhienBanMon"]
        ctnl = metadata.tables["dbo.CongThucNguyenLieu"]
        nl = metadata.tables["dbo.NguyenLieu"]
        dv = metadata.tables["dbo.DonVi"]
        mdc = metadata.tables["dbo.MonDungCu"]
        dc = metadata.tables["dbo.DungCu"]
        bph = metadata.tables["dbo.BuaPhuHop"]
        # Dụng cụ: gộp thành dict maMon -> "Nồi, Chảo, ..."
        dc_rows = (
            cn.execute(
                sa.select(pbm.c.maMon, dc.c.tenDungCu)
                .select_from(
                    pbm.join(mdc, mdc.c.maPhienBan == pbm.c.maPhienBan).join(
                        dc, dc.c.maDungCu == mdc.c.maDungCu
                    )
                )
                .where(pbm.c.trangThaiPhienBan == "HIEU_LUC")
                .order_by(pbm.c.maMon, dc.c.tenDungCu)
            )
            .mappings()
            .all()
        )
        dungcu_map: dict[int, list[str]] = {}
        for r in dc_rows:
            dungcu_map.setdefault(r["maMon"], []).append(r["tenDungCu"])
        # Bữa phù hợp: gộp thành dict maMon -> "TRUA, TOI"
        bua_rows = (
            cn.execute(
                sa.select(pbm.c.maMon, bph.c.loaiBua)
                .select_from(pbm.join(bph, bph.c.maPhienBan == pbm.c.maPhienBan))
                .where(pbm.c.trangThaiPhienBan == "HIEU_LUC")
                .order_by(pbm.c.maMon, bph.c.loaiBua)
            )
            .mappings()
            .all()
        )
        bua_map: dict[int, list[str]] = {}
        for r in bua_rows:
            bua_map.setdefault(r["maMon"], []).append(r["loaiBua"])
        # Nguyên liệu: mỗi dòng 1 nguyên liệu
        rows = (
            cn.execute(
                sa.select(
                    ma.c.maMon,
                    pbm.c.maPhienBan,
                    pbm.c.tenMon,
                    pbm.c.loaiMon,
                    pbm.c.loaiChayMan,
                    pbm.c.huongDanCheBien,
                    pbm.c.duongDanAnh,
                    *(pbm.c[key] for key in FIELDS),
                    ma.c.trangThai,
                    nl.c.tenNguyenLieu,
                    ctnl.c.soLuong,
                    dv.c.tenDonVi,
                    dv.c.kyHieu,
                )
                .select_from(
                    ma.join(
                        pbm,
                        sa.and_(pbm.c.maMon == ma.c.maMon, pbm.c.trangThaiPhienBan == "HIEU_LUC"),
                    )
                    .join(ctnl, ctnl.c.maPhienBan == pbm.c.maPhienBan)
                    .join(nl, nl.c.maNguyenLieu == ctnl.c.maNguyenLieu)
                    .join(dv, dv.c.maDonVi == ctnl.c.maDonVi)
                )
                .where(ma.c.trangThai.in_(["CONG_KHAI", "NGUNG_PHUC_VU"]))
                .order_by(ma.c.maMon, nl.c.tenNguyenLieu)
            )
            .mappings()
            .all()
        )
    data_rows = []
    for r in rows:
        dc_str = ", ".join(dungcu_map.get(r["maMon"], []))
        bua_str = ", ".join(bua_map.get(r["maMon"], []))
        parsed = NoiDungCongThuc.cac_truong(r)
        data_rows.append(
            [
                r["maMon"],
                r["tenMon"],
                r["loaiMon"] or "",
                r["loaiChayMan"] or "",
                r["trangThai"],
                parsed["moTaNgan"] or "",
                parsed["thoiGianChuanBi"] if parsed["thoiGianChuanBi"] is not None else "",
                parsed["thoiGianNau"] if parsed["thoiGianNau"] is not None else "",
                parsed["doKho"] or "",
                parsed["huongDanCheBien"],
                parsed["meoNau"] or "",
                r["duongDanAnh"] or "",
                dc_str,
                bua_str,
                r["tenNguyenLieu"],
                r["soLuong"],
                r["kyHieu"] or r["tenDonVi"],
            ]
        )
    return _export_response(data_rows, format)


class BulkDishRow(Body):
    __module__ = "backend.app.routers.dish_catalog"
    maMon: int | None = Field(default=None, gt=0)
    tenMon: str | None = Field(default=None, max_length=200)
    loaiMon: (
        Literal["CANH", "KHO", "XAO", "CHIEN_RAN", "LUOC_HAP", "MON_NUOC", "MON_TINH_BOT", "KHAC"]
        | None
    ) = None
    loaiChayMan: Literal["MAN", "CHAY"] | None = None
    trangThai: Literal["CONG_KHAI", "NGUNG_PHUC_VU"] | None = None
    moTaNgan: str | None = Field(default=None, max_length=500)
    thoiGianChuanBi: str | None = None
    thoiGianNau: str | None = None
    doKho: Literal["Dễ", "Trung bình", "Cần khéo tay"] | None = None
    huongDanCheBien: str | None = None
    meoNau: str | None = Field(default=None, max_length=500)
    duongDanAnh: str | None = Field(default=None, max_length=500)
    dungCu: str | None = None
    buaPhuHop: str | None = None
    tenNguyenLieu: str | None = None
    soLuong: str | None = None
    donVi: str | None = None


class BulkDishImport(Body):
    __module__ = "backend.app.routers.dish_catalog"
    rows: list[BulkDishRow] = Field(min_length=1, max_length=1000)


@router.post("/bulk-import")
def bulk_import(body: BulkDishImport, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, write=True, role=auth.ADMIN, repository=repository)
        response.headers["Cache-Control"] = "no-store"
        return FirestoreAdminDishRepository(repository.client).bulk_import([row.model_dump() for row in body.rows])
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], True)
        ket_qua = dish_catalog.DichVuMonAn(ket_noi).cap_nhat_hang_loat(
            [row.model_dump() for row in body.rows]
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/quote")
def quote(body: DishSubmit, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreAdminDishRepository(repository.client).quote(body.model_dump())
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], True)
        ket_qua = dish_catalog.DichVuMonAn(ket_noi).kiem_tra(body.model_dump())[2]
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


class ToolCreate(Body):
    __module__ = "backend.app.routers.dish_catalog"
    tenDungCu: str = Field(min_length=1, max_length=200)


@router.post("/tools", status_code=201)
def create_tool(body: ToolCreate, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreAdminDishRepository(repository.client).create_tool(body.tenDungCu)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], True)
        ket_qua = dish_catalog.DichVuMonAn(ket_noi).them_dung_cu(body.tenDungCu)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.get("/{identity}")
def detail(identity: PathId, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreAdminDishRepository(repository.client).detail(identity)
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        lay_phien(ket_noi, request, False, role=auth.ADMIN)
        ket_qua = dish_catalog.DichVuMonAn(ket_noi).lay_chi_tiet(identity)
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("", status_code=201)
def create(body: DishSubmit, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreAdminDishRepository(repository.client).save(body.model_dump())
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], True)
        ket_qua = dish_catalog.DichVuMonAn(ket_noi).luu(body.model_dump())
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.put("/{identity}")
def update(identity: PathId, body: Update, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreAdminDishRepository(repository.client).save(
            body.model_dump(exclude_unset=True), identity
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], True)
        ket_qua = dish_catalog.DichVuMonAn(ket_noi).luu(
            body.model_dump(exclude_unset=True), identity
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/{identity}/stop")
def stop(identity: PathId, body: State, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreAdminDishRepository(repository.client).change_state(
            identity, body.expectedToken, False
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], True)
        ket_qua = dish_catalog.DichVuMonAn(ket_noi).doi_trang_thai(
            identity, body.expectedToken, False
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua


@router.post("/{identity}/activate")
def activate(identity: PathId, body: State, request: Request, response: Response):
    if request.app.state.settings.storage_backend == "firestore":
        repository = lay_firestore(request)
        lay_phien_firestore(request, role=auth.ADMIN, repository=repository)
        result = FirestoreAdminDishRepository(repository.client).change_state(
            identity, body.expectedToken, True
        )
        response.headers["Cache-Control"] = "no-store"
        return result
    with lay_bo_ket_noi(request).begin() as ket_noi:
        phien = lay_phien(ket_noi, request, True, role=auth.ADMIN)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(phien["maTaiKhoan"], True)
        ket_qua = dish_catalog.DichVuMonAn(ket_noi).doi_trang_thai(
            identity, body.expectedToken, True
        )
    response.headers["Cache-Control"] = "no-store"
    return ket_qua
