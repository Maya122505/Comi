"""Approved OQ14: browse public/current recipes without personal profile filtering."""

import unicodedata

import sqlalchemy as sa

from backend.app.services import auth
from backend.app.services.profile import table as t


def favorite_flag(account, dish):
    f = t("YeuThich")
    exists = sa.exists(sa.select(f.c.maMon).where(f.c.maMon == dish, f.c.maTaiKhoan == account))
    return sa.case((exists, True), else_=False)


def listing(cn, account, q=""):
    d, v = t("MonAn"), t("PhienBanMon")
    stmt = (
        sa.select(
            d.c.maMon,
            v.c.maPhienBan,
            v.c.tenMon,
            v.c.loaiChayMan,
            favorite_flag(account, d.c.maMon).label("yeuThich"),
        )
        .join(v, v.c.maMon == d.c.maMon)
        .where(d.c.trangThai == "CONG_KHAI", v.c.trangThaiPhienBan == "HIEU_LUC")
        .order_by(d.c.maMon)
    )
    key = unicodedata.normalize("NFC", q).casefold().strip()
    return [
        dict(r)
        for r in cn.execute(stmt).mappings()
        if key in unicodedata.normalize("NFC", r["tenMon"]).casefold()
    ]


def detail(cn, account, identity):
    d, v = t("MonAn"), t("PhienBanMon")
    parent = cn.execute(
        sa.select(d.c.maMon)
        .where(d.c.maMon == identity, d.c.trangThai == "CONG_KHAI")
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
        dict(tenNguyenLieu=r["tenNguyenLieu"], soLuong=str(r["soLuong"]), donVi=r["kyHieu"])
        for r in cn.execute(
            sa.select(ing.c.tenNguyenLieu, recipe.c.soLuong, unit.c.kyHieu)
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
        huongDanCheBien=row["huongDanCheBien"],
        buaAn=meals,
        ingredients=ingredients,
        tools=tools,
        yeuThich=bool(
            cn.scalar(
                sa.select(favorite_flag(account, d.c.maMon))
                .select_from(d)
                .where(d.c.maMon == identity)
            )
        ),
    )
