"""Admin dish catalog on existing approved schema. No destructive delete."""

import csv
import io
from typing import Literal

import sqlalchemy as sa
from fastapi import APIRouter, Request, Response
from pydantic import Field

from backend.app.models import metadata
from backend.app.routers.auth import engine_for
from backend.app.routers.ingredient_catalog import run
from backend.app.routers.profile import session_for
from backend.app.routers.proposals import Body, ProposalRoute, Submit
from backend.app.services import auth, dish_catalog
from backend.app.services.recipe_content import FIELDS, fields
from backend.app.validation import PathId

router = APIRouter(prefix="/api/admin/dishes", tags=["Dish management"], route_class=ProposalRoute)


class DishSubmit(Submit):
    loaiMon: (
        Literal["CANH", "KHO", "XAO", "CHIEN_RAN", "LUOC_HAP", "MON_NUOC", "MON_TINH_BOT", "KHAC"]
        | None
    ) = None


class Update(DishSubmit):
    expectedToken: str = Field(min_length=64, max_length=64)


class State(Body):
    expectedToken: str = Field(min_length=64, max_length=64)


@router.get("")
def listing(
    request: Request,
    response: Response,
    q: str = "",
    state: Literal["CONG_KHAI", "NGUNG_PHUC_VU"] | None = None,
):
    return run(request, response, False, dish_catalog.listing, q, state)


@router.get("/export")
def export_csv(request: Request):
    with engine_for(request).begin() as cn:
        session_for(cn, request, False, role=auth.ADMIN)
        ma  = metadata.tables["dbo.MonAn"]
        pbm = metadata.tables["dbo.PhienBanMon"]
        ctnl = metadata.tables["dbo.CongThucNguyenLieu"]
        nl   = metadata.tables["dbo.NguyenLieu"]
        dv   = metadata.tables["dbo.DonVi"]
        mdc  = metadata.tables["dbo.MonDungCu"]
        dc   = metadata.tables["dbo.DungCu"]
        bph  = metadata.tables["dbo.BuaPhuHop"]

        # Dụng cụ: gộp thành dict maMon -> "Nồi, Chảo, ..."
        dc_rows = (
            cn.execute(
                sa.select(pbm.c.maMon, dc.c.tenDungCu)
                .select_from(
                    pbm.join(mdc, mdc.c.maPhienBan == pbm.c.maPhienBan)
                       .join(dc,  dc.c.maDungCu   == mdc.c.maDungCu)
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
                    ma.join(pbm, sa.and_(
                        pbm.c.maMon == ma.c.maMon,
                        pbm.c.trangThaiPhienBan == "HIEU_LUC",
                    ))
                    .join(ctnl, ctnl.c.maPhienBan == pbm.c.maPhienBan)
                    .join(nl,   nl.c.maNguyenLieu == ctnl.c.maNguyenLieu)
                    .join(dv,   dv.c.maDonVi      == ctnl.c.maDonVi)
                )
                .where(ma.c.trangThai.in_(["CONG_KHAI", "NGUNG_PHUC_VU"]))
                .order_by(ma.c.maMon, nl.c.tenNguyenLieu)
            )
            .mappings()
            .all()
        )

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([
        "maMon", "tenMon", "loaiMon", "loaiChayMan", "trangThai",
        "moTaNgan", "thoiGianChuanBi", "thoiGianNau", "doKho",
        "huongDanCheBien", "meoNau", "duongDanAnh", "dungCu", "buaPhuHop",
        "tenNguyenLieu", "soLuong", "donVi",
    ])
    for r in rows:
        dc_str = ", ".join(dungcu_map.get(r["maMon"], []))
        bua_str = ", ".join(bua_map.get(r["maMon"], []))
        parsed = fields(r)
        w.writerow([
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
        ])
    content = "\ufeff" + buf.getvalue()
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="mon-an-comi.csv"',
            "Cache-Control": "no-store",
        },
    )


class BulkDishRow(Body):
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
    rows: list[BulkDishRow] = Field(min_length=1, max_length=1000)


@router.post("/bulk-import")
def bulk_import(body: BulkDishImport, request: Request, response: Response):
    return run(
        request, response, True, dish_catalog.bulk_update, [row.model_dump() for row in body.rows]
    )


@router.post("/quote")
def quote(body: DishSubmit, request: Request, response: Response):
    return run(request, response, True, lambda cn: dish_catalog.validate(cn, body.model_dump())[2])


class ToolCreate(Body):
    tenDungCu: str = Field(min_length=1, max_length=200)


@router.post("/tools", status_code=201)
def create_tool(body: ToolCreate, request: Request, response: Response):
    return run(request, response, True, dish_catalog.create_tool, body.tenDungCu)


@router.get("/{identity}")
def detail(identity: PathId, request: Request, response: Response):
    return run(request, response, False, dish_catalog.detail, identity)


@router.post("", status_code=201)
def create(body: DishSubmit, request: Request, response: Response):
    return run(request, response, True, dish_catalog.save, body.model_dump())


@router.put("/{identity}")
def update(identity: PathId, body: Update, request: Request, response: Response):
    return run(request, response, True, dish_catalog.save, body.model_dump(exclude_unset=True), identity)


@router.post("/{identity}/stop")
def stop(identity: PathId, body: State, request: Request, response: Response):
    return run(
        request, response, True, dish_catalog.availability, identity, body.expectedToken, False
    )


@router.post("/{identity}/activate")
def activate(identity: PathId, body: State, request: Request, response: Response):
    return run(
        request, response, True, dish_catalog.availability, identity, body.expectedToken, True
    )
