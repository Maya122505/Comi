"""UC3.3: read immutable confirmed plans; only operational flags/favorites mutate."""

import datetime as dt

import sqlalchemy as sa

from backend.app.models import metadata
from backend.app.services.auth import ACCOUNT, AuthError, utcnow


def t(name):
    return metadata.tables["dbo." + name]


def lock_account(cn, account_id, write=False):
    cn.execute(
        sa.select(ACCOUNT.c.maTaiKhoan)
        .where(ACCOUNT.c.maTaiKhoan == account_id)
        .with_hint(
            ACCOUNT,
            "WITH (UPDLOCK, HOLDLOCK)" if write else "WITH (HOLDLOCK)",
            dialect_name="mssql",
        )
    ).one()


def week_start(day=None):
    date = day or dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()
    monday = date - dt.timedelta(days=date.weekday())
    try:
        monday + dt.timedelta(days=6)
    except OverflowError:
        raise AuthError(422, "DATE_RANGE", "Tuần vượt miền ngày được hỗ trợ.") from None
    return monday


def read_week(cn, account_id, start):
    lock_account(cn, account_id)
    plan = t("ThucDon")
    row = (
        cn.execute(
            sa.select(plan).where(
                plan.c.maTaiKhoan == account_id,
                plan.c.ngayBatDauTuan == start,
                plan.c.trangThai == "DA_XAC_NHAN",
            )
        )
        .mappings()
        .one_or_none()
    )
    days = [{"date": (start + dt.timedelta(days=i)).isoformat(), "meals": []} for i in range(7)]
    result = {
        "start": start.isoformat(),
        "end": (start + dt.timedelta(days=6)).isoformat(),
        "plan": None,
        "days": days,
    }
    if row is None:
        return result
    meal, item, version = t("BuaAn"), t("MonTrongBua"), t("PhienBanMon")
    all_meals = (
        cn.execute(
            sa.select(meal)
            .where(meal.c.maThucDon == row["maThucDon"])
            .order_by(meal.c.ngayAn, meal.c.maBuaAn)
        )
        .mappings()
        .all()
    )
    favorites = set(
        cn.execute(
            sa.select(t("YeuThich").c.maMon).where(t("YeuThich").c.maTaiKhoan == account_id)
        ).scalars()
    )
    snapshots = t("NguyenLieuKeHoach")
    total = 0
    for one in all_meals:
        dishes = []
        query = (
            sa.select(
                item.c.maMonTrongBua,
                item.c.maPhienBan,
                item.c.soLuongPhan,
                version.c.maMon,
                version.c.tenMon,
                version.c.loaiChayMan,
            )
            .join(version, item.c.maPhienBan == version.c.maPhienBan)
            .where(item.c.maBuaAn == one["maBuaAn"])
            .order_by(item.c.maMonTrongBua)
        )
        for dish in cn.execute(query).mappings().all():
            leaf = (
                cn.execute(
                    sa.select(snapshots.c.thanhTienChot).where(
                        snapshots.c.maMonTrongBua == dish["maMonTrongBua"]
                    )
                )
                .scalars()
                .all()
            )
            if not leaf:
                raise AuthError(
                    409,
                    "INCOMPLETE_PLAN_SNAPSHOT",
                    "Thực đơn đã lưu thiếu dữ liệu dự toán. Vui lòng liên hệ quản trị viên.",
                )
            cost = sum(leaf)
            total += cost
            dishes.append(
                {
                    "maMonTrongBua": dish["maMonTrongBua"],
                    "maMon": dish["maMon"],
                    "tenMon": dish["tenMon"],
                    "loaiChayMan": dish["loaiChayMan"],
                    "yeuThich": dish["maMon"] in favorites,
                    "chiPhiChot": str(cost),
                }
            )
        index = (one["ngayAn"] - start).days
        if not 0 <= index < 7:
            raise AuthError(409, "PLAN_DATE_MISMATCH", "Thực đơn đã lưu có ngày không thuộc tuần.")
        if not dishes:
            raise AuthError(409, "INCOMPLETE_PLAN_SNAPSHOT", "Bữa đã lưu thiếu món ăn.")
        days[index]["meals"].append(
            {
                "maBuaAn": one["maBuaAn"],
                "loaiBua": one["loaiBua"],
                "daNau": one["daNau"],
                "dishes": dishes,
            }
        )
    if not all_meals:
        raise AuthError(409, "INCOMPLETE_PLAN_SNAPSHOT", "Thực đơn đã lưu thiếu bữa ăn.")
    result["plan"] = {
        "maThucDon": row["maThucDon"],
        "nganSachChot": str(row["nganSachChot"]),
        "tongDuToan": str(total),
        "chenhLech": str(row["nganSachChot"] - total),
    }
    return result


def recipe(cn, account_id, item_id):
    lock_account(cn, account_id)
    item, meal, plan, version = t("MonTrongBua"), t("BuaAn"), t("ThucDon"), t("PhienBanMon")
    row = (
        cn.execute(
            sa.select(version, item.c.maMonTrongBua)
            .join(item, item.c.maPhienBan == version.c.maPhienBan)
            .join(meal, meal.c.maBuaAn == item.c.maBuaAn)
            .join(plan, plan.c.maThucDon == meal.c.maThucDon)
            .where(
                item.c.maMonTrongBua == item_id,
                plan.c.maTaiKhoan == account_id,
                plan.c.trangThai == "DA_XAC_NHAN",
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AuthError(404, "RECIPE_NOT_FOUND", "Không tìm thấy công thức trong thực đơn của bạn.")
    leaf = t("NguyenLieuKeHoach")
    ingredients = [
        {
            "tenNguyenLieu": r["tenNguyenLieuChot"],
            "soLuong": str(r["soLuongChot"]),
            "donVi": r["kyHieuDonViChot"],
        }
        for r in cn.execute(
            sa.select(leaf).where(leaf.c.maMonTrongBua == item_id).order_by(leaf.c.maNLKeHoach)
        ).mappings()
    ]
    tools = (
        cn.execute(
            sa.select(t("MonDungCu").c.tenDungCuChot).where(
                t("MonDungCu").c.maPhienBan == row["maPhienBan"]
            )
        )
        .scalars()
        .all()
    )
    if not ingredients or not tools:
        raise AuthError(409, "INCOMPLETE_PLAN_SNAPSHOT", "Công thức đã lưu thiếu dữ liệu lịch sử.")
    return {
        "tenMon": row["tenMon"],
        "loaiChayMan": row["loaiChayMan"],
        "huongDanCheBien": row["huongDanCheBien"],
        "ingredients": ingredients,
        "tools": tools,
    }


def cooked(cn, account_id, meal_id, value):
    lock_account(cn, account_id, True)
    meal, plan = t("BuaAn"), t("ThucDon")
    own = cn.execute(
        sa.select(meal.c.maBuaAn)
        .join(plan, plan.c.maThucDon == meal.c.maThucDon)
        .where(
            meal.c.maBuaAn == meal_id,
            plan.c.maTaiKhoan == account_id,
            plan.c.trangThai == "DA_XAC_NHAN",
        )
    ).first()
    if own is None:
        raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
    cn.execute(meal.update().where(meal.c.maBuaAn == meal_id).values(daNau=value))
    return {"maBuaAn": meal_id, "daNau": value}


def favorite(cn, account_id, dish_id, value):
    lock_account(cn, account_id, True)
    if (
        cn.execute(sa.select(t("MonAn").c.maMon).where(t("MonAn").c.maMon == dish_id)).first()
        is None
    ):
        raise AuthError(404, "DISH_NOT_FOUND", "Không tìm thấy món ăn.")
    obj = t("YeuThich")
    where = (obj.c.maTaiKhoan == account_id, obj.c.maMon == dish_id)
    exists = cn.execute(sa.select(obj.c.maMon).where(*where)).first()
    if value and not exists:
        cn.execute(obj.insert().values(maTaiKhoan=account_id, maMon=dish_id, ngayThem=utcnow()))
    elif not value and exists:
        cn.execute(obj.delete().where(*where))
    return {"maMon": dish_id, "yeuThich": value}
