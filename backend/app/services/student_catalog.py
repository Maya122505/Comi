"""Approved OQ14: browse public/current recipes without personal profile filtering."""

import math
import unicodedata

import sqlalchemy as sa

from backend.app.services import auth, private_recipes, rice_side
from backend.app.services.profile import table as t
from backend.app.services.recipe_content import fields as recipe_fields

PAGE_SIZE = 21
SEARCH_SCAN_SIZE = 500


def listing(cn, account, q="", page=1):
    d, v = t("MonAn"), t("PhienBanMon")
    base = (
        sa.select(
            d.c.maMon,
            v.c.maPhienBan,
            v.c.tenMon,
            v.c.loaiChayMan,
            v.c.loaiMon,
            v.c.duongDanAnh,
            d.c.trangThai,
        )
        .join(v, v.c.maMon == d.c.maMon)
        .where(private_recipes.visible(d, account), v.c.trangThaiPhienBan == "HIEU_LUC")
    )
    rice_ids = [r["maMon"] for r in rice_side.identities()]
    if rice_ids:
        base = base.where(d.c.maMon.not_in(rice_ids))
    key = unicodedata.normalize("NFC", q).casefold().strip()
    if not key:
        sub = base.subquery()
        total = cn.execute(sa.select(sa.func.count()).select_from(sub)).scalar() or 0
        rows = (
            cn.execute(base.order_by(d.c.maMon).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE + 1))
            .mappings()
            .all()
        )
        has_more = len(rows) > PAGE_SIZE
        rows = rows[:PAGE_SIZE]
    else:
        all_rows = cn.execute(base.order_by(d.c.maMon)).mappings().all()
        matched = [
            r
            for r in all_rows
            if key in unicodedata.normalize("NFC", r["tenMon"]).casefold()
        ]
        total = len(matched)
        start = (page - 1) * PAGE_SIZE
        rows = matched[start : start + PAGE_SIZE]
        has_more = (start + PAGE_SIZE) < total

    items = [dict(row) for row in rows]
    total_pages = math.ceil(total / PAGE_SIZE) if total > 0 else 1
    return dict(
        items=items,
        page=page,
        pageSize=PAGE_SIZE,
        hasMore=has_more,
        total=total,
        totalPages=total_pages,
    )


def detail(cn, account, identity):
    if rice_side.is_dish(identity):
        raise auth.AuthError(
            404, "CATALOG_DISH_UNAVAILABLE", "Phần cơm được chọn tại màn hình lập thực đơn."
        )
    d, v = t("MonAn"), t("PhienBanMon")
    parent = cn.execute(
        sa.select(d.c.maMon)
        .where(d.c.maMon == identity, private_recipes.visible(d, account))
        .with_hint(d, "WITH (HOLDLOCK)", dialect_name="mssql")
    ).first()
    if parent is None:
        raise auth.AuthError(
            404,
            "CATALOG_DISH_UNAVAILABLE",
            "Món không còn trong kho đang phục vụ. Vui lòng tải lại danh sách.",
        )
    row = (
        cn.execute(sa.select(v).where(v.c.maMon == identity, v.c.trangThaiPhienBan == "HIEU_LUC"))
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise auth.AuthError(
            409, "CATALOG_VERSION_MISSING", "Món thiếu công thức hiện hành. Vui lòng thử lại sau."
        )
    recipe, ing, unit = t("CongThucNguyenLieu"), t("NguyenLieu"), t("DonVi")
    ingredients = [
        dict(
            tenNguyenLieu=r["tenNguyenLieu"],
            soLuong=str(r["soLuong"]),
            donVi=r["kyHieu"],
            duongDanAnh=r["duongDanAnh"],
        )
        for r in cn.execute(
            sa.select(ing.c.tenNguyenLieu, ing.c.duongDanAnh, recipe.c.soLuong, unit.c.kyHieu)
            .select_from(
                recipe.join(ing, ing.c.maNguyenLieu == recipe.c.maNguyenLieu).join(
                    unit, unit.c.maDonVi == recipe.c.maDonVi
                )
            )
            .where(recipe.c.maPhienBan == row["maPhienBan"])
            .order_by(recipe.c.maNguyenLieu)
        ).mappings()
    ]
    tools = list(
        cn.execute(
            sa.select(t("MonDungCu").c.tenDungCuChot)
            .where(t("MonDungCu").c.maPhienBan == row["maPhienBan"])
            .order_by(t("MonDungCu").c.maDungCu)
        ).scalars()
    )
    meals = list(
        cn.execute(
            sa.select(t("BuaPhuHop").c.loaiBua).where(
                t("BuaPhuHop").c.maPhienBan == row["maPhienBan"]
            )
        ).scalars()
    )
    if not ingredients or not tools or not meals:
        raise auth.AuthError(
            409,
            "CATALOG_RECIPE_INCOMPLETE",
            "Công thức hiện hành thiếu dữ liệu. Vui lòng thử lại sau.",
        )
    return dict(
        maMon=identity,
        maPhienBan=row["maPhienBan"],
        tenMon=row["tenMon"],
        loaiChayMan=row["loaiChayMan"],
        loaiMon=row["loaiMon"],
        duongDanAnh=row["duongDanAnh"],
        **recipe_fields(row),
        buaAn=meals,
        ingredients=ingredients,
        tools=tools,
    )
