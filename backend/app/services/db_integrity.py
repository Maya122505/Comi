"""RC1 persistence helpers; no HTTP business workflow or extra schema."""

import unicodedata
from decimal import ROUND_HALF_UP, Decimal, localcontext

import sqlalchemy as sa

from backend.app.models import metadata


class HistoricalContentError(ValueError):
    pass


def ingredient_key(value):
    value = unicodedata.normalize(
        "NFC", " ".join(unicodedata.normalize("NFC", value).split()).casefold()
    )
    if not value or len(value.encode("utf-16-le")) // 2 > 200:
        raise ValueError("Ingredient key must fit NVARCHAR(200) and cannot be empty")
    return value


def description_value(value):
    return "" if value is None or not value.strip() else value


def description_patch(payload, old):
    return description_value(payload["moTa"]) if "moTa" in payload else old


def frozen_line_cost(q, price, factor):
    if any(v is None for v in (q, price, factor)):
        raise ValueError("Incomplete source cost")
    with localcontext() as ctx:
        ctx.prec = 38
        q, price, factor = map(Decimal, (q, price, factor))
        if min(q, price, factor) <= 0:
            raise ValueError("Cost operands must be positive")
        value = (q / factor * price).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        if value >= Decimal("10000000000000000"):
            raise ValueError("Cost exceeds DECIMAL(18,2)")
        return value


def aggregate_frozen(rows):
    if not rows:
        raise ValueError("Missing ingredient snapshots")
    required = (
        "donGiaChot",
        "heSoQuyDoiChot",
        "maDonViTinhGiaChot",
        "kyHieuDonViTinhGiaChot",
        "soLuongChot",
        "thanhTienChot",
    )
    for row in rows:
        if any(row.get(key) is None for key in required):
            raise ValueError("Incomplete snapshot")
        if min(Decimal(row[k]) for k in ("donGiaChot", "heSoQuyDoiChot", "soLuongChot")) <= 0:
            raise ValueError("Invalid snapshot operands")
    bases = {
        (
            r["maDonViTinhGiaChot"],
            r["kyHieuDonViTinhGiaChot"],
            Decimal(r["donGiaChot"]),
            Decimal(r["heSoQuyDoiChot"]),
        )
        for r in rows
    }
    return (
        Decimal(rows[0]["donGiaChot"]) if len(bases) == 1 else None,
        sum((Decimal(r["thanhTienChot"]) for r in rows), Decimal(0)),
    )


def assert_content_editable(connection, table_name, key):
    table = metadata.tables["dbo." + table_name]
    pk = next(iter(table.primary_key))
    row = (
        connection.execute(
            sa.select(table)
            .where(pk == key)
            .with_hint(table, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        )
        .mappings()
        .one()
    )
    if table_name == "PhienBanMon" or (
        table_name == "ThucDon" and row["trangThai"] == "DA_XAC_NHAN"
    ):
        raise HistoricalContentError(
            "Published recipe / confirmed plan content cannot be overwritten"
        )


def replace_recipe_version(connection, dish_id, content, ingredient_rows, tool_ids, meals):
    """Caller owns transaction. No commit inside; all content/links rollback together."""
    dish, ver = (metadata.tables["dbo." + name] for name in ("MonAn", "PhienBanMon"))
    connection.execute(
        sa.select(dish.c.maMon)
        .where(dish.c.maMon == dish_id)
        .with_hint(dish, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).one()
    if not ingredient_rows or not tool_ids or not meals:
        raise ValueError("Recipe requires ingredients, tools and suitable meals")
    if not content.get("tenMon", "").strip() or not content.get("huongDanCheBien", "").strip():
        raise ValueError("Name and instructions are mandatory")
    previous_description = connection.execute(
        sa.select(ver.c.moTa).where(ver.c.maMon == dish_id, ver.c.trangThaiPhienBan == "HIEU_LUC")
    ).scalar_one_or_none()
    seq = (
        connection.execute(
            sa.select(sa.func.max(ver.c.soPhienBan)).where(ver.c.maMon == dish_id)
        ).scalar_one()
        or 0
    )
    connection.execute(
        ver.update()
        .where(ver.c.maMon == dish_id, ver.c.trangThaiPhienBan == "HIEU_LUC")
        .values(trangThaiPhienBan="HET_HIEU_LUC")
    )
    payload = {k: content[k] for k in ("tenMon", "loaiChayMan", "huongDanCheBien", "ngayTao")}
    payload.update(
        maMon=dish_id,
        soPhienBan=seq + 1,
        moTa=description_value(content["moTa"])
        if "moTa" in content
        else (previous_description or ""),
        trangThaiPhienBan="HIEU_LUC",
    )
    key = connection.execute(ver.insert().values(**payload)).inserted_primary_key[0]
    for row in ingredient_rows:
        connection.execute(
            metadata.tables["dbo.CongThucNguyenLieu"].insert().values(maPhienBan=key, **row)
        )
    tool = metadata.tables["dbo.DungCu"]
    for tool_id in tool_ids:
        label = connection.execute(
            sa.select(tool.c.tenDungCu)
            .where(tool.c.maDungCu == tool_id)
            .with_hint(tool, "WITH (HOLDLOCK)", dialect_name="mssql")
        ).scalar_one()
        connection.execute(
            metadata.tables["dbo.MonDungCu"]
            .insert()
            .values(maPhienBan=key, maDungCu=tool_id, tenDungCuChot=label)
        )
    for meal in meals:
        connection.execute(
            metadata.tables["dbo.BuaPhuHop"].insert().values(maPhienBan=key, loaiBua=meal)
        )
    return key
