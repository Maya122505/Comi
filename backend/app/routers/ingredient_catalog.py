"""UC7 admin API; generated business codes cannot be overridden by clients."""

import csv
import io
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal

import sqlalchemy as sa
from fastapi import APIRouter, Query, Request, Response
from pydantic import Field, field_validator
from sqlalchemy.exc import IntegrityError

from backend.app.models import metadata
from backend.app.routers.auth import engine_for
from backend.app.routers.profile import IngredientId, session_for
from backend.app.routers.proposals import Body, Id, Price, ProposalRoute
from backend.app.services import auth, menus
from backend.app.services import ingredient_catalog as catalog
from backend.app.services.db_integrity import ingredient_key
from backend.app.validation import BIGINT_MAX

router = APIRouter(
    prefix="/api/admin/ingredients", tags=["Ingredient management"], route_class=ProposalRoute
)


class Factor(Body):
    maDonVi: Id
    heSoQuyDoi: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=6)]

    @field_validator("heSoQuyDoi", mode="before")
    @classmethod
    def no_bool(cls, value):
        if isinstance(value, bool):
            raise ValueError("Invalid factor")
        return value


class Create(Body):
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
    expectedToken: str = Field(min_length=64, max_length=64)


class Stop(Body):
    expectedToken: str = Field(min_length=64, max_length=64)


def run(request, response, write, fn, *args):
    with engine_for(request).begin() as cn:
        session = session_for(cn, request, write, role=auth.ADMIN)
        if write:
            menus.lock_account(cn, session["maTaiKhoan"], True)
        result = fn(cn, *args)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/meta")
def meta(request: Request, response: Response):
    return run(request, response, False, catalog.meta)


@router.get("/export")
def export_csv(request: Request):
    with engine_for(request).begin() as cn:
        session_for(cn, request, False, role=auth.ADMIN)
        nl  = metadata.tables["dbo.NguyenLieu"]
        nh  = metadata.tables["dbo.NhomNguyenLieu"]
        dvc = metadata.tables["dbo.DonVi"]
        dvg = dvc.alias("dvg")
        nldv = metadata.tables["dbo.NguyenLieuDonVi"]
        dvf  = dvc.alias("dvf")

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
                    nl
                    .outerjoin(nh,  nh.c.maNhom      == nl.c.maNhom)
                    .outerjoin(dvc, dvc.c.maDonVi     == nl.c.maDonViChuan)
                    .outerjoin(dvg, dvg.c.maDonVi     == nl.c.maDonViTinhGia)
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

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([
        "maNguyenLieu", "tenNguyenLieu", "maNhom", "tenNhom",
        "maDonViChuan", "donViChuan", "maDonViTinhGia", "donViTinhGia",
        "giaThamChieu", "trangThai",
        "quyDoi_maDonVi", "quyDoi_kyHieu", "quyDoi_heSo",
    ])
    for r in rows:
        factors = factors_map.get(r["maNguyenLieu"], [])
        if factors:
            for f in factors:
                w.writerow([
                    r["maNguyenLieu"], r["tenNguyenLieu"],
                    r["maNhom"] or "", r["tenNhom"] or "",
                    r["maDonViChuan"] or "", r["donViChuan"] or "",
                    r["maDonViTinhGia"] or "", r["donViTinhGia"] or "",
                    str(r["giaThamChieu"]) if r["giaThamChieu"] is not None else "",
                    r["trangThai"],
                    f["maDonVi"], f["kyHieu"], str(f["heSoQuyDoi"]),
                ])
        else:
            w.writerow([
                r["maNguyenLieu"], r["tenNguyenLieu"],
                r["maNhom"] or "", r["tenNhom"] or "",
                r["maDonViChuan"] or "", r["donViChuan"] or "",
                r["maDonViTinhGia"] or "", r["donViTinhGia"] or "",
                str(r["giaThamChieu"]) if r["giaThamChieu"] is not None else "",
                r["trangThai"],
                "", "", "",
            ])
    content = "\ufeff" + buf.getvalue()
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="nguyen-lieu-comi.csv"',
            "Cache-Control": "no-store",
        },
    )


class BulkIngredientRow(Body):
    maNguyenLieu: str = Field(min_length=1, max_length=21)
    tenNguyenLieu: str | None = Field(default=None, max_length=200)
    maNhom: int | None = None
    maDonViChuan: int | None = None
    maDonViTinhGia: int | None = None
    giaThamChieu: str | int | float | None = None
    trangThai: Literal["DANG_SU_DUNG", "NGUNG_SU_DUNG"] | None = None


class BulkIngredientImport(Body):
    rows: list[BulkIngredientRow] = Field(min_length=1, max_length=1000)


@router.post("/bulk-import")
def bulk_import(body: BulkIngredientImport, request: Request, response: Response):
    def _apply(cn):
        nl = metadata.tables["dbo.NguyenLieu"]
        updated = 0
        skipped = 0
        for item in body.rows:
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
            if not vals:
                skipped += 1
                continue
            if item.maNhom is not None:
                vals["maNhom"] = item.maNhom
            if item.maDonViChuan is not None:
                vals["maDonViChuan"] = item.maDonViChuan
            if item.maDonViTinhGia is not None:
                vals["maDonViTinhGia"] = item.maDonViTinhGia
            if not vals:
                skipped += 1
                continue
            res = cn.execute(
                nl.update().where(nl.c.maNguyenLieu == item.maNguyenLieu).values(**vals)
            )
            if res.rowcount:
                updated += 1
            else:
                skipped += 1
        return {
            "updated": updated,
            "skipped": skipped,
            "message": f"Đã cập nhật {updated} nguyên liệu (bỏ qua {skipped} dòng).",
        }

    return run(request, response, True, _apply)


@router.get("")
def listing(
    request: Request,
    response: Response,
    q: str = "",
    group: Annotated[int | None, Query(gt=0, le=BIGINT_MAX)] = None,
    state: Literal["DANG_SU_DUNG", "NGUNG_SU_DUNG"] | None = None,
):
    return run(request, response, False, catalog.listing, q, group, state)


@router.get("/{identity}")
def detail(identity: IngredientId, request: Request, response: Response):
    return run(request, response, False, catalog.detail, identity)


@router.get("/{identity}/impact")
def impact(identity: IngredientId, request: Request, response: Response):
    return run(request, response, False, catalog.impact, identity)


def saving(body, request, response, identity=None):
    try:
        payload = body.model_dump()
        if "duongDanAnh" not in body.model_fields_set:
            payload.pop("duongDanAnh", None)
        return run(request, response, True, catalog.save, payload, identity)
    except IntegrityError as error:
        if any(code in str(error.orig) for code in ["2601", "2627"]):
            with engine_for(request).begin() as cn:
                session_for(cn, request, True, role=auth.ADMIN)
                catalog.duplicate(cn, ingredient_key(body.tenNguyenLieu), identity)
        raise


@router.post("", status_code=201)
def create(body: Create, request: Request, response: Response):
    return saving(body, request, response)


@router.put("/{identity}")
def update(identity: IngredientId, body: Update, request: Request, response: Response):
    return saving(body, request, response, identity)


@router.post("/{identity}/stop")
def stop(identity: IngredientId, body: Stop, request: Request, response: Response):
    return run(request, response, True, catalog.stop, identity, body.expectedToken)
