"""UC3.3: read immutable confirmed plans; only operational flags/favorites mutate."""

import datetime as dt
from decimal import Decimal

import sqlalchemy as sa

from backend.app.models import metadata
from backend.app.services import rice_side
from backend.app.services.auth import ACCOUNT, AuthError
from backend.app.services.recipe_content import fields as recipe_fields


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
            )
        )
        .mappings()
        .one_or_none()
    )
    from backend.app.services import profile

    prof = profile.current(cn, account_id)
    end_date = start + dt.timedelta(days=6)
    days = []
    for i in range(7):
        d = start + dt.timedelta(days=i)
        day_diet = None
        if prof.get("cheDoAn"):
            try:
                day_diet = "CHAY" if profile.vegetarian_date(prof, d) else "MAN"
            except AuthError:
                day_diet = None
        days.append({"date": d.isoformat(), "dayDiet": day_diet, "meals": []})
    eat_out_tbl = t("BuaAnNgoai")
    result = {
        "start": start.isoformat(),
        "end": end_date.isoformat(),
        "plan": None,
        "days": days,
        "eatOutMeals": [
            {
                "ngayAn": str(r["ngayAn"]),
                "loaiBua": r["loaiBua"],
                "chiPhi": str(r["chiPhi"]),
                "ghiChu": r["ghiChu"],
            }
            for r in cn.execute(
                sa.select(eat_out_tbl).where(
                    eat_out_tbl.c.maTaiKhoan == account_id,
                    eat_out_tbl.c.ngayAn >= start,
                    eat_out_tbl.c.ngayAn <= end_date,
                )
            ).mappings()
        ],
        "reusedMeals": [],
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
    purchased_meal_ids = set()
    batch_meals = [m for m in all_meals if m.get("maDotMua") is not None]
    if batch_meals:
        dot_item_tbl, leaf_tbl = t("NguyenLieuDot"), t("NguyenLieuKeHoach")
        purchased_meal_ids = set(
            cn.execute(
                sa.select(meal.c.maBuaAn)
                .distinct()
                .select_from(
                    meal.join(leaf_tbl, leaf_tbl.c.maBuaAn == meal.c.maBuaAn).join(
                        dot_item_tbl,
                        sa.and_(
                            dot_item_tbl.c.maDotMua == meal.c.maDotMua,
                            dot_item_tbl.c.maNguyenLieu == leaf_tbl.c.maNguyenLieu,
                        ),
                    )
                )
                .where(
                    meal.c.maThucDon == row["maThucDon"],
                    meal.c.maDotMua.is_not(None),
                    dot_item_tbl.c.daMua == sa.true(),
                )
            )
            .scalars()
            .all()
        )
    snapshots = t("NguyenLieuKeHoach")
    total = 0
    for one in all_meals:
        dishes = []
        query = (
            sa.select(
                item.c.maPhienBan,
                version.c.maMon,
                version.c.tenMon,
                version.c.loaiChayMan,
                version.c.loaiMon,
                version.c.duongDanAnh,
            )
            .join(version, item.c.maPhienBan == version.c.maPhienBan)
            .where(item.c.maBuaAn == one["maBuaAn"])
            .order_by(item.c.maPhienBan)
        )
        for dish in cn.execute(query).mappings().all():
            leaf = (
                cn.execute(
                    sa.select(snapshots.c.thanhTienChot).where(
                        snapshots.c.maBuaAn == one["maBuaAn"],
                        snapshots.c.maPhienBan == dish["maPhienBan"],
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
            rice = rice_side.is_dish(dish["maMon"])
            rice_amount = None
            if rice:
                grams = cn.execute(
                    sa.select(snapshots.c.soLuongChot).where(
                        snapshots.c.maBuaAn == one["maBuaAn"],
                        snapshots.c.maPhienBan == dish["maPhienBan"],
                    )
                ).scalar_one()
                rice_amount = {
                    "grams": format(grams.normalize(), "f"),
                    "tins": format((grams / 250).normalize(), "f"),
                }
            dishes.append(
                {
                    "maPhienBan": dish["maPhienBan"],
                    "maMon": dish["maMon"],
                    "tenMon": (
                        f"Cơm trắng ({rice_amount['tins']} lon)" if rice else dish["tenMon"]
                    ),
                    "loaiChayMan": dish["loaiChayMan"],
                    "loaiMon": dish["loaiMon"],
                    "duongDanAnh": dish["duongDanAnh"],
                    "chiPhiChot": str(cost),
                    "isRice": rice,
                    "rice": rice_amount,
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
                "daMuaNguyenLieu": one["maBuaAn"] in purchased_meal_ids,
                "heSoNauGop": one.get("heSoNauGop", 1),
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
    eat_out_tbl, reused_tbl = t("BuaAnNgoai"), t("BuaDungLai")
    result["eatOutMeals"] = [
        {
            "ngayAn": str(r["ngayAn"]),
            "loaiBua": r["loaiBua"],
            "chiPhi": str(r["chiPhi"]),
            "ghiChu": r["ghiChu"],
        }
        for r in cn.execute(
            sa.select(eat_out_tbl).where(
                eat_out_tbl.c.maTaiKhoan == account_id,
                eat_out_tbl.c.ngayAn >= start,
                eat_out_tbl.c.ngayAn <= end_date,
            )
        ).mappings()
    ]
    result["reusedMeals"] = [
        {
            "ngayAn": str(r["ngayAn"]),
            "loaiBua": r["loaiBua"],
            "maBuaAnNguon": r["maBuaAnNguon"],
            "sourceDate": str(r["sourceDate"]),
            "sourceKind": r["sourceKind"],
        }
        for r in cn.execute(
            sa.select(
                reused_tbl.c.ngayAn,
                reused_tbl.c.loaiBua,
                reused_tbl.c.maBuaAnNguon,
                meal.c.ngayAn.label("sourceDate"),
                meal.c.loaiBua.label("sourceKind"),
            )
            .join(meal, meal.c.maBuaAn == reused_tbl.c.maBuaAnNguon)
            .where(
                reused_tbl.c.maTaiKhoan == account_id,
                reused_tbl.c.ngayAn >= start,
                reused_tbl.c.ngayAn <= end_date,
            )
        ).mappings()
    ]
    return result


def recipe(cn, account_id, meal_id, version_id):
    lock_account(cn, account_id)
    item, meal, plan, version = t("MonTrongBua"), t("BuaAn"), t("ThucDon"), t("PhienBanMon")
    row = (
        cn.execute(
            sa.select(version)
            .join(item, item.c.maPhienBan == version.c.maPhienBan)
            .join(meal, meal.c.maBuaAn == item.c.maBuaAn)
            .join(plan, plan.c.maThucDon == meal.c.maThucDon)
            .where(
                item.c.maBuaAn == meal_id,
                item.c.maPhienBan == version_id,
                plan.c.maTaiKhoan == account_id,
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
            sa.select(leaf)
            .where(leaf.c.maBuaAn == meal_id, leaf.c.maPhienBan == version_id)
            .order_by(leaf.c.maNguyenLieu)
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
        "loaiMon": row["loaiMon"],
        "duongDanAnh": row["duongDanAnh"],
        **recipe_fields(row),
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
        )
    ).first()
    if own is None:
        raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
    cn.execute(meal.update().where(meal.c.maBuaAn == meal_id).values(daNau=value))
    return {"maBuaAn": meal_id, "daNau": value}


def _ensure_meal_not_purchased(cn, meal_row, action_label="đổi món"):
    """Block modifying a meal whose DotMua already has purchased (daMua=True) ingredients for it."""
    batch_id = meal_row.get("maDotMua")
    if batch_id is None:
        return
    dot_item, leaf_tbl = t("NguyenLieuDot"), t("NguyenLieuKeHoach")
    hit = cn.execute(
        sa.select(dot_item.c.maNguyenLieu)
        .join(leaf_tbl, leaf_tbl.c.maNguyenLieu == dot_item.c.maNguyenLieu)
        .where(
            dot_item.c.maDotMua == batch_id,
            dot_item.c.daMua == sa.true(),
            leaf_tbl.c.maBuaAn == meal_row["maBuaAn"],
        )
        .limit(1)
    ).first()
    if hit is not None:
        raise AuthError(
            409,
            "MEAL_INGREDIENTS_PURCHASED",
            f"Bữa ăn thuộc đợt mua đã có nguyên liệu được đánh dấu Đã mua, không thể {action_label}.",
        )


def _sync_batch_after_meal_change(cn, batch_id, available_keywords=()):
    """Keep DotMua / NguyenLieuDot consistent with NguyenLieuKeHoach after meal skip/replace."""
    meal_tbl, leaf_tbl, dot_tbl, item_tbl = (
        t("BuaAn"),
        t("NguyenLieuKeHoach"),
        t("DotMua"),
        t("NguyenLieuDot"),
    )
    remaining_ids = set(
        cn.execute(
            sa.select(leaf_tbl.c.maNguyenLieu)
            .join(meal_tbl, meal_tbl.c.maBuaAn == leaf_tbl.c.maBuaAn)
            .where(meal_tbl.c.maDotMua == batch_id)
        )
        .scalars()
        .all()
    )
    batch_row = cn.execute(sa.select(dot_tbl).where(dot_tbl.c.maDotMua == batch_id)).mappings().first()
    if not remaining_ids:
        if batch_row and batch_row["tongThucChi"] is not None:
            raise AuthError(
                409,
                "BATCH_ALREADY_PAID",
                "Đợt mua chứa bữa này đã ghi nhận tổng thực chi, không thể hủy bữa.",
            )
        purchased = cn.execute(
            sa.select(item_tbl.c.maNguyenLieu).where(
                item_tbl.c.maDotMua == batch_id, item_tbl.c.daMua == sa.true()
            )
        ).first()
        if purchased:
            raise AuthError(
                409,
                "BATCH_HAS_PURCHASED_ITEMS",
                "Đợt mua đã có nguyên liệu đánh dấu Đã mua.",
            )
        cn.execute(item_tbl.delete().where(item_tbl.c.maDotMua == batch_id))
        cn.execute(dot_tbl.delete().where(dot_tbl.c.maDotMua == batch_id))
        return

    existing_rows = (
        cn.execute(sa.select(item_tbl).where(item_tbl.c.maDotMua == batch_id))
        .mappings()
        .all()
    )
    existing_ids = {r["maNguyenLieu"] for r in existing_rows}
    for row in existing_rows:
        if row["maNguyenLieu"] not in remaining_ids:
            if row["daMua"]:
                raise AuthError(
                    409,
                    "INGREDIENT_ALREADY_PURCHASED",
                    "Nguyên liệu của bữa này đã đánh dấu Đã mua ở Đi chợ, nên tiền chợ đã chi rồi.",
                )
            cn.execute(
                item_tbl.delete().where(
                    item_tbl.c.maDotMua == batch_id,
                    item_tbl.c.maNguyenLieu == row["maNguyenLieu"],
                )
            )
    kw_lower = [k.strip().lower() for k in (available_keywords or ()) if k and k.strip()]
    ing_names = {}
    if kw_lower:
        ing_tbl = t("NguyenLieu")
        ing_names = {
            r["maNguyenLieu"]: r["tenNguyenLieu"]
            for r in cn.execute(
                sa.select(ing_tbl.c.maNguyenLieu, ing_tbl.c.tenNguyenLieu).where(
                    ing_tbl.c.maNguyenLieu.in_(remaining_ids)
                )
            ).mappings()
        }
    for ing_id in sorted(remaining_ids - existing_ids):
        name_l = ing_names.get(ing_id, "").lower()
        is_avail = any(kw in name_l for kw in kw_lower)
        cn.execute(
            item_tbl.insert().values(
                maDotMua=batch_id,
                maNguyenLieu=ing_id,
                daMua=False,
                daCoSan=is_avail,
            )
        )
    if kw_lower:
        for ing_id in remaining_ids & existing_ids:
            name_l = ing_names.get(ing_id, "").lower()
            if any(kw in name_l for kw in kw_lower):
                cn.execute(
                    item_tbl.update()
                    .where(
                        item_tbl.c.maDotMua == batch_id,
                        item_tbl.c.maNguyenLieu == ing_id,
                        item_tbl.c.daMua == sa.false(),
                    )
                    .values(daCoSan=True)
                )


def skip_meal(cn, account_id, meal_id):
    lock_account(cn, account_id, True)
    meal_tbl, plan_tbl, item_tbl, leaf_tbl = (
        t("BuaAn"),
        t("ThucDon"),
        t("MonTrongBua"),
        t("NguyenLieuKeHoach"),
    )
    row = (
        cn.execute(
            sa.select(meal_tbl)
            .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
            .where(meal_tbl.c.maBuaAn == meal_id, plan_tbl.c.maTaiKhoan == account_id)
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
    if row["daNau"]:
        raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu, không thể hủy.")
    _ensure_meal_not_purchased(cn, row, "hủy bữa")
    batch_id = row["maDotMua"]
    reused_tbl = t("BuaDungLai")
    cn.execute(reused_tbl.delete().where(reused_tbl.c.maBuaAnNguon == meal_id))
    cn.execute(leaf_tbl.delete().where(leaf_tbl.c.maBuaAn == meal_id))
    cn.execute(item_tbl.delete().where(item_tbl.c.maBuaAn == meal_id))
    cn.execute(meal_tbl.delete().where(meal_tbl.c.maBuaAn == meal_id))
    if batch_id is not None:
        _sync_batch_after_meal_change(cn, batch_id)
    return {
        "maBuaAn": meal_id,
        "skipped": True,
        "date": str(row["ngayAn"]),
        "loaiBua": row["loaiBua"],
    }


def replace_pantry(cn, account_id, meal_id, dish_id, available_keywords=()):
    import time

    from backend.app.services import planning

    lock_account(cn, account_id, True)
    meal_tbl, plan_tbl, item_tbl, leaf_tbl = (
        t("BuaAn"),
        t("ThucDon"),
        t("MonTrongBua"),
        t("NguyenLieuKeHoach"),
    )
    row = (
        cn.execute(
            sa.select(meal_tbl)
            .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
            .where(meal_tbl.c.maBuaAn == meal_id, plan_tbl.c.maTaiKhoan == account_id)
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
    _ensure_meal_not_purchased(cn, row, "đổi món")
    ctx = planning.context(cn, account_id, time.monotonic() + 5)
    tpl = next((v for v in ctx["templates"].values() if v["maMon"] == dish_id), None)
    if tpl is None:
        raise AuthError(
            409,
            "DISH_NOT_ELIGIBLE",
            "Món này không phù hợp với dụng cụ, chế độ ăn hoặc nguyên liệu cần tránh trong hồ sơ.",
        )
    batch_id = row["maDotMua"]
    reused_tbl = t("BuaDungLai")
    cn.execute(reused_tbl.delete().where(reused_tbl.c.maBuaAnNguon == meal_id))
    cn.execute(leaf_tbl.delete().where(leaf_tbl.c.maBuaAn == meal_id))
    cn.execute(item_tbl.delete().where(item_tbl.c.maBuaAn == meal_id))
    vid = tpl["maPhienBan"]
    cn.execute(item_tbl.insert().values(maBuaAn=meal_id, maPhienBan=vid))
    for leaf in tpl["leaves"]:
        frozen = {
            k: leaf[k]
            for k in (
                "maNguyenLieu",
                "tenNguyenLieuChot",
                "soLuongChot",
                "kyHieuDonViChot",
                "thanhTienChot",
            )
        }
        cn.execute(leaf_tbl.insert().values(maBuaAn=meal_id, maPhienBan=vid, **frozen))
    _ensure_plan_budget(cn, account_id, row["ngayAn"], ctx["budget"])
    if batch_id is not None:
        _sync_batch_after_meal_change(cn, batch_id, available_keywords)
    return {"maBuaAn": meal_id, "maMon": dish_id, "tenMon": tpl["tenMon"]}


def _next_main_slots(start_date, start_kind, extra_count):
    slots = []
    cur_date = start_date
    cur_kind = start_kind
    for _ in range(extra_count):
        if cur_kind == "SANG":
            cur_kind = "TRUA"
        elif cur_kind == "TRUA":
            cur_kind = "TOI"
        else:
            cur_date = cur_date + dt.timedelta(days=1)
            cur_kind = "TRUA"
        slots.append((cur_date, cur_kind))
    return slots


def batch_dinner(cn, account_id, meal_id, multiplier=2, previous_multiplier=1):
    from decimal import Decimal

    lock_account(cn, account_id, True)
    if multiplier < 1 or multiplier > 4 or previous_multiplier < 1 or previous_multiplier > 4:
        raise AuthError(422, "INVALID_MULTIPLIER", "Hệ số nấu gộp phải từ 1 đến 4 bữa.")
    meal_tbl, plan_tbl, item_tbl, leaf_tbl = (
        t("BuaAn"),
        t("ThucDon"),
        t("MonTrongBua"),
        t("NguyenLieuKeHoach"),
    )
    row = (
        cn.execute(
            sa.select(meal_tbl)
            .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
            .where(meal_tbl.c.maBuaAn == meal_id, plan_tbl.c.maTaiKhoan == account_id)
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
    if row["loaiBua"] not in ("SANG", "TRUA", "TOI"):
        raise AuthError(422, "INVALID_MEAL_KIND", "Loại bữa ăn không hợp lệ để nấu gộp.")
    if row["loaiBua"] == "SANG" and multiplier > 3:
        raise AuthError(422, "INVALID_MULTIPLIER", "Bữa sáng chỉ hỗ trợ nấu gộp tối đa 3 bữa trong ngày (Sáng, Trưa, Tối).")

    stored_multiplier = int(row["heSoNauGop"] or 1)
    target_slots = _next_main_slots(row["ngayAn"], row["loaiBua"], multiplier - 1) if multiplier > 1 else []
    result = {
        "maBuaAn": meal_id,
        "multiplier": multiplier,
        "date": str(row["ngayAn"]),
        "loaiBua": row["loaiBua"],
        "targets": [{"date": str(d), "loaiBua": k} for d, k in target_slots],
    }
    if multiplier == stored_multiplier:
        return result
    if previous_multiplier != stored_multiplier:
        raise AuthError(409, "STALE_MEAL", "Bữa nấu gộp đã thay đổi. Vui lòng tải lại thực đơn.")
    if row["daNau"]:
        raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu.")
    affected_batches = {row["maDotMua"]} if row["maDotMua"] is not None else set()
    eat_tbl, reused_tbl = t("BuaAnNgoai"), t("BuaDungLai")
    for t_date, t_kind in target_slots:
        if cn.scalar(sa.select(eat_tbl.c.maBuaAnNgoai).where(
            eat_tbl.c.maTaiKhoan == account_id, eat_tbl.c.ngayAn == t_date, eat_tbl.c.loaiBua == t_kind
        )) is not None or cn.scalar(sa.select(reused_tbl.c.maBuaAnNguon).where(
            reused_tbl.c.maTaiKhoan == account_id, reused_tbl.c.ngayAn == t_date,
            reused_tbl.c.loaiBua == t_kind, reused_tbl.c.maBuaAnNguon != meal_id,
        )) is not None:
            raise AuthError(409, "MEAL_MODE_CONFLICT", "Bữa đích đã ghi ăn ngoài hoặc dùng lại từ bữa khác.")
        target_meal = cn.execute(
            sa.select(meal_tbl).join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon).where(
                plan_tbl.c.maTaiKhoan == account_id,
                meal_tbl.c.ngayAn == t_date,
                meal_tbl.c.loaiBua == t_kind,
            )
        ).mappings().one_or_none()
        if target_meal is not None:
            if target_meal["maThucDon"] != row["maThucDon"]:
                raise AuthError(409, "MEAL_MODE_CONFLICT", "Bữa đích thuộc thực đơn tuần khác.")
            if target_meal["daNau"]:
                raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa đích đã hoàn thành nấu.")
            _ensure_meal_not_purchased(cn, target_meal, "nấu gộp")
            target_id = target_meal["maBuaAn"]
            if cn.scalar(sa.select(reused_tbl.c.maBuaAnNguon).where(
                reused_tbl.c.maBuaAnNguon == target_id
            ).limit(1)) is not None:
                raise AuthError(409, "MEAL_MODE_CONFLICT", "Bữa đích đang là nguồn nấu gộp của bữa khác.")
            cn.execute(leaf_tbl.delete().where(leaf_tbl.c.maBuaAn == target_id))
            cn.execute(item_tbl.delete().where(item_tbl.c.maBuaAn == target_id))
            cn.execute(meal_tbl.delete().where(meal_tbl.c.maBuaAn == target_id))
            if target_meal["maDotMua"] is not None:
                affected_batches.add(target_meal["maDotMua"])

    if multiplier != stored_multiplier:
        factor = Decimal(multiplier) / Decimal(stored_multiplier)
        leaves = cn.execute(
            sa.select(
                leaf_tbl.c.maPhienBan,
                leaf_tbl.c.maNguyenLieu,
                leaf_tbl.c.soLuongChot,
                leaf_tbl.c.thanhTienChot,
            ).where(leaf_tbl.c.maBuaAn == meal_id)
        ).mappings().all()
        for lf in leaves:
            new_qty = max(
                Decimal("0.001"), (lf["soLuongChot"] * factor).quantize(Decimal("0.001"))
            )
            new_cost = (lf["thanhTienChot"] * factor).quantize(Decimal("1"))
            cn.execute(
                leaf_tbl.update()
                .where(
                    leaf_tbl.c.maBuaAn == meal_id,
                    leaf_tbl.c.maPhienBan == lf["maPhienBan"],
                    leaf_tbl.c.maNguyenLieu == lf["maNguyenLieu"],
                )
                .values(soLuongChot=new_qty, thanhTienChot=new_cost)
            )
    cn.execute(meal_tbl.update().where(meal_tbl.c.maBuaAn == meal_id).values(heSoNauGop=multiplier))
    reused_tbl = t("BuaDungLai")
    cn.execute(reused_tbl.delete().where(reused_tbl.c.maBuaAnNguon == meal_id))
    for t_date, t_kind in target_slots:
        cn.execute(
            reused_tbl.delete().where(
                reused_tbl.c.maTaiKhoan == account_id,
                reused_tbl.c.ngayAn == t_date,
                reused_tbl.c.loaiBua == t_kind,
            )
        )
        cn.execute(
            reused_tbl.insert().values(
                maTaiKhoan=account_id,
                maBuaAnNguon=meal_id,
                ngayAn=t_date,
                loaiBua=t_kind,
            )
        )
    _ensure_plan_budget(cn, account_id, row["ngayAn"], _current_weekly_budget(cn, account_id))
    for batch_id in sorted(affected_batches):
        _sync_batch_after_meal_change(cn, batch_id)
    return result


def upsert_eat_out(
    cn, account_id, ngay_an, loai_bua, chi_phi, ghi_chu=None, confirm_over_budget=True
):
    from decimal import Decimal

    lock_account(cn, account_id, True)
    tbl = t("BuaAnNgoai")
    if not confirm_over_budget and chi_phi > 0:
        from backend.app.services.planning import daily_budget

        weekly_budget = _current_weekly_budget(cn, account_id)
        if weekly_budget is not None:
            day_limit = daily_budget(weekly_budget)
            day_total, week_total = _plan_budget_totals(cn, account_id, ngay_an, exclude_eatout_meal=loai_bua)
            day_total += Decimal(chi_phi)
            week_total += Decimal(chi_phi)
            over_day = day_total > day_limit
            over_week = week_total > weekly_budget
            if over_day or over_week:
                def fmt(v):
                    return f"{int(v):,} VNĐ".replace(",", ".")
                parts = []
                if over_day:
                    parts.append(f"tổng hôm nay lên {fmt(day_total)} (vượt hạn mức ngày {fmt(day_limit)})")
                if over_week:
                    parts.append(f"tổng tuần lên {fmt(week_total)} (vượt ngân sách tuần {fmt(weekly_budget)})")
                raise AuthError(
                    409,
                    "EATOUT_BUDGET_EXCEEDED",
                    f"Khoản ăn ngoài này làm {' và '.join(parts)}.",
                )

    existing = cn.execute(
        sa.select(tbl.c.maBuaAnNgoai).where(
            tbl.c.maTaiKhoan == account_id,
            tbl.c.ngayAn == ngay_an,
            tbl.c.loaiBua == loai_bua,
        )
    ).first()
    if existing:
        cn.execute(
            tbl.update()
            .where(tbl.c.maBuaAnNgoai == existing[0])
            .values(chiPhi=chi_phi, ghiChu=ghi_chu)
        )
    else:
        cn.execute(
            tbl.insert().values(
                maTaiKhoan=account_id,
                ngayAn=ngay_an,
                loaiBua=loai_bua,
                chiPhi=chi_phi,
                ghiChu=ghi_chu,
            )
        )
    return {"ngayAn": str(ngay_an), "loaiBua": loai_bua, "chiPhi": str(chi_phi)}


def delete_eat_out(cn, account_id, ngay_an, loai_bua):
    lock_account(cn, account_id, True)
    tbl = t("BuaAnNgoai")
    cn.execute(
        tbl.delete().where(
            tbl.c.maTaiKhoan == account_id,
            tbl.c.ngayAn == ngay_an,
            tbl.c.loaiBua == loai_bua,
        )
    )
    return {"ngayAn": str(ngay_an), "loaiBua": loai_bua, "deleted": True}


def _plan_budget_totals(cn, account_id, ngay_an, exclude_eatout_meal=None):
    plan_tbl, meal_tbl, leaf_tbl, eat_tbl = (
        t("ThucDon"),
        t("BuaAn"),
        t("NguyenLieuKeHoach"),
        t("BuaAnNgoai"),
    )
    w_start = week_start(ngay_an)
    w_end = w_start + dt.timedelta(days=6)
    day_cook = cn.execute(
        sa.select(sa.func.coalesce(sa.func.sum(leaf_tbl.c.thanhTienChot), 0))
        .select_from(
            leaf_tbl.join(meal_tbl, meal_tbl.c.maBuaAn == leaf_tbl.c.maBuaAn).join(
                plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon
            )
        )
        .where(plan_tbl.c.maTaiKhoan == account_id, meal_tbl.c.ngayAn == ngay_an)
    ).scalar_one()
    day_eat_q = sa.select(sa.func.coalesce(sa.func.sum(eat_tbl.c.chiPhi), 0)).where(
        eat_tbl.c.maTaiKhoan == account_id,
        eat_tbl.c.ngayAn == ngay_an,
    )
    if exclude_eatout_meal:
        day_eat_q = day_eat_q.where(eat_tbl.c.loaiBua != exclude_eatout_meal)
    day_eat = cn.execute(day_eat_q).scalar_one()

    week_cook = cn.execute(
        sa.select(sa.func.coalesce(sa.func.sum(leaf_tbl.c.thanhTienChot), 0))
        .select_from(
            leaf_tbl.join(meal_tbl, meal_tbl.c.maBuaAn == leaf_tbl.c.maBuaAn).join(
                plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon
            )
        )
        .where(
            plan_tbl.c.maTaiKhoan == account_id,
            meal_tbl.c.ngayAn >= w_start,
            meal_tbl.c.ngayAn <= w_end,
        )
    ).scalar_one()
    week_eat = cn.execute(
        sa.select(sa.func.coalesce(sa.func.sum(eat_tbl.c.chiPhi), 0)).where(
            eat_tbl.c.maTaiKhoan == account_id,
            eat_tbl.c.ngayAn >= w_start,
            eat_tbl.c.ngayAn <= w_end,
        )
    ).scalar_one()
    if exclude_eatout_meal:
        replaced_eat = cn.execute(
            sa.select(sa.func.coalesce(sa.func.sum(eat_tbl.c.chiPhi), 0)).where(
                eat_tbl.c.maTaiKhoan == account_id,
                eat_tbl.c.ngayAn == ngay_an,
                eat_tbl.c.loaiBua == exclude_eatout_meal,
            )
        ).scalar_one()
        week_eat = Decimal(week_eat) - Decimal(replaced_eat)
    return Decimal(day_cook) + Decimal(day_eat), Decimal(week_cook) + Decimal(week_eat)


def _current_weekly_budget(cn, account_id):
    household = t("HoSoAnUong")
    value = cn.scalar(sa.select(household.c.nganSachTuan).where(household.c.maTaiKhoan == account_id))
    return Decimal(value) if value is not None else None


def _ensure_plan_budget(cn, account_id, day, weekly_budget):
    from backend.app.services.planning import daily_budget

    if weekly_budget is None:
        return
    day_total, week_total = _plan_budget_totals(cn, account_id, day)
    if day_total > daily_budget(weekly_budget):
        raise AuthError(409, "DAILY_BUDGET_EXCEEDED", "Tổng chi phí tự nấu và ăn ngoài vượt ngân sách ngày.")
    if week_total > weekly_budget:
        raise AuthError(409, "WEEKLY_BUDGET_EXCEEDED", "Tổng chi phí tự nấu và ăn ngoài vượt ngân sách tuần.")


def meal_dish_alternatives(cn, account_id, meal_id, version_id):
    import time

    from backend.app.services import planning, profile

    meal_tbl, plan_tbl, item_tbl, ver_tbl, leaf_tbl = (
        t("BuaAn"),
        t("ThucDon"),
        t("MonTrongBua"),
        t("PhienBanMon"),
        t("NguyenLieuKeHoach"),
    )
    row = (
        cn.execute(
            sa.select(meal_tbl)
            .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
            .where(meal_tbl.c.maBuaAn == meal_id, plan_tbl.c.maTaiKhoan == account_id)
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
    if row["daNau"]:
        raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu, không thể đổi món.")
    _ensure_meal_not_purchased(cn, row, "đổi món")
    existing = (
        cn.execute(
            sa.select(item_tbl.c.maPhienBan, ver_tbl.c.maMon, ver_tbl.c.loaiMon)
            .join(ver_tbl, ver_tbl.c.maPhienBan == item_tbl.c.maPhienBan)
            .where(item_tbl.c.maBuaAn == meal_id)
        )
        .mappings()
        .all()
    )
    if not any(x["maPhienBan"] == version_id for x in existing):
        raise AuthError(404, "MEAL_DISH_NOT_FOUND", "Không tìm thấy món ăn này trong bữa ăn.")
    existing_dish_ids = {x["maMon"] for x in existing}
    rice_ids = {r["maMon"] for r in rice_side.identities()}
    other_dishes = [x for x in existing if x["maPhienBan"] != version_id and x["maMon"] not in rice_ids]
    other_types = {x["loaiMon"] for x in other_dishes if x["loaiMon"]}
    has_staple = bool(other_types & rice_side.STAPLE_TYPES)
    old_cost = Decimal(
        cn.execute(
            sa.select(sa.func.coalesce(sa.func.sum(leaf_tbl.c.thanhTienChot), 0)).where(
                leaf_tbl.c.maBuaAn == meal_id,
                leaf_tbl.c.maPhienBan == version_id,
            )
        ).scalar_one()
    )
    ctx = planning.context(cn, account_id, time.monotonic() + 5)
    is_veg = profile.vegetarian_date(ctx["profile"], row["ngayAn"])
    weekly_budget = ctx["budget"]
    daily_limit = planning.daily_budget(weekly_budget)
    day_total, week_total = _plan_budget_totals(cn, account_id, row["ngayAn"])

    cur_tpl = ctx["templates"].get(version_id)
    cur_cost = cur_tpl["cost"] if cur_tpl else 0
    mult = int(row["heSoNauGop"] or 1)
    current_rice, possible_rice = _projected_rice_costs(
        cn, ctx, row["maThucDon"], meal_id, existing, mult, excluded_version=version_id
    )
    candidates = []
    for tpl in ctx["templates"].values():
        if tpl["maMon"] in existing_dish_ids:
            continue
        if row["loaiBua"] not in tpl["meals"]:
            continue
        if is_veg and tpl["loaiChayMan"] != "CHAY":
            continue
        if tpl["loaiMon"] and tpl["loaiMon"] in other_types:
            continue
        if daily_limit is not None:
            rice_cost = 0 if has_staple or tpl["loaiMon"] in rice_side.STAPLE_TYPES else possible_rice
            delta = Decimal(tpl["cost"] * mult) - old_cost + rice_cost - current_rice
            if day_total + delta > daily_limit or week_total + delta > weekly_budget:
                continue
        candidates.append(tpl)
    candidates.sort(key=lambda tpl: (abs(tpl["cost"] - cur_cost), tpl["cost"], tpl["tenMon"]))
    return {
        "maBuaAn": meal_id,
        "maPhienBan": version_id,
        "heSoNauGop": mult,
        "items": [
            {
                "maPhienBan": tpl["maPhienBan"],
                "maMon": tpl["maMon"],
                "tenMon": tpl["tenMon"],
                "loaiMon": tpl["loaiMon"],
                "loaiChayMan": tpl["loaiChayMan"],
                "duongDanAnh": tpl.get("duongDanAnh"),
                "cost": str(tpl["cost"] * mult),
            }
            for tpl in candidates[:30]
        ],
    }


def _sync_meal_rice(cn, ctx, plan_id, meal_id, mult):
    item_tbl, ver_tbl, leaf_tbl = t("MonTrongBua"), t("PhienBanMon"), t("NguyenLieuKeHoach")
    rows = (
        cn.execute(
            sa.select(item_tbl.c.maPhienBan, ver_tbl.c.maMon, ver_tbl.c.loaiMon)
            .join(ver_tbl, ver_tbl.c.maPhienBan == item_tbl.c.maPhienBan)
            .where(item_tbl.c.maBuaAn == meal_id)
        )
        .mappings()
        .all()
    )
    rice_ids = {r["maMon"] for r in rice_side.identities()}
    rice_vids = [r["maPhienBan"] for r in rows if r["maMon"] in rice_ids]
    non_rice = [r for r in rows if r["maMon"] not in rice_ids]
    has_staple = any(r["loaiMon"] in rice_side.STAPLE_TYPES for r in non_rice)

    if has_staple or not non_rice:
        for r_vid in rice_vids:
            cn.execute(
                leaf_tbl.delete().where(
                    leaf_tbl.c.maBuaAn == meal_id, leaf_tbl.c.maPhienBan == r_vid
                )
            )
            cn.execute(
                item_tbl.delete().where(
                    item_tbl.c.maBuaAn == meal_id, item_tbl.c.maPhienBan == r_vid
                )
            )
        return

    if rice_vids:
        return

    rice_tpl = _saved_plan_rice_component(cn, ctx, plan_id)
    if rice_tpl is None:
        return
    cn.execute(item_tbl.insert().values(maBuaAn=meal_id, maPhienBan=rice_tpl["maPhienBan"]))
    for leaf in rice_tpl["leaves"]:
        frozen = {
            k: (leaf[k] * mult if k in ("soLuongChot", "thanhTienChot") else leaf[k])
            for k in (
                "maNguyenLieu",
                "tenNguyenLieuChot",
                "soLuongChot",
                "kyHieuDonViChot",
                "thanhTienChot",
            )
        }
        cn.execute(
            leaf_tbl.insert().values(
                maBuaAn=meal_id, maPhienBan=rice_tpl["maPhienBan"], **frozen
            )
        )


def _saved_plan_rice_component(cn, ctx, plan_id):
    meal_tbl, item_tbl, ver_tbl, leaf_tbl = t("BuaAn"), t("MonTrongBua"), t("PhienBanMon"), t("NguyenLieuKeHoach")
    rice_ids = {r["maMon"] for r in rice_side.identities()}
    available = {v["maMon"]: vid for vid, v in ctx.get("riceTemplates", {}).items()}
    preferred = next(
        (available[r["maMon"]] for r in rice_side.identities() if r["maMon"] in available),
        None,
    )
    if preferred is None:
        return

    existing_grams = cn.execute(
        sa.select(leaf_tbl.c.soLuongChot / meal_tbl.c.heSoNauGop)
        .select_from(
            leaf_tbl.join(meal_tbl, meal_tbl.c.maBuaAn == leaf_tbl.c.maBuaAn)
            .join(item_tbl, sa.and_(item_tbl.c.maBuaAn == leaf_tbl.c.maBuaAn, item_tbl.c.maPhienBan == leaf_tbl.c.maPhienBan))
            .join(ver_tbl, ver_tbl.c.maPhienBan == item_tbl.c.maPhienBan)
        )
        .where(meal_tbl.c.maThucDon == plan_id, ver_tbl.c.maMon.in_(rice_ids))
        .limit(1)
    ).scalar_one_or_none()
    tins = (
        format((Decimal(existing_grams) / Decimal(250)).normalize(), "f")
        if existing_grams and existing_grams > 0
        else "1"
    )
    return rice_side.component(ctx, {"riceTins": tins, "riceVersion": preferred, "versions": []})


def _projected_rice_costs(cn, ctx, plan_id, meal_id, existing, mult, excluded_version=None):
    rice_ids = {r["maMon"] for r in rice_side.identities()}
    rice_versions = [row["maPhienBan"] for row in existing if row["maMon"] in rice_ids]
    if excluded_version in rice_versions:
        rice_versions.remove(excluded_version)
    if rice_versions:
        leaves = t("NguyenLieuKeHoach")
        current = Decimal(cn.scalar(
            sa.select(sa.func.coalesce(sa.func.sum(leaves.c.thanhTienChot), 0)).where(
                leaves.c.maBuaAn == meal_id, leaves.c.maPhienBan.in_(rice_versions)
            )
        ))
        return current, current
    if any(row["loaiMon"] in rice_side.STAPLE_TYPES and row["maPhienBan"] != excluded_version for row in existing):
        return Decimal(0), Decimal(0)
    component = _saved_plan_rice_component(cn, ctx, plan_id)
    return Decimal(0), Decimal(component["cost"] * mult if component else 0)


def _validate_dish_for_meal_slot(
    cn, ctx, ngay_an, loai_bua, tpl, meal_id=None, exclude_version_id=None
):
    from backend.app.services import profile

    if loai_bua not in tpl["meals"]:
        raise AuthError(409, "DISH_NOT_ELIGIBLE", "Món ăn không phù hợp với bữa ăn này.")
    if profile.vegetarian_date(ctx["profile"], ngay_an) and tpl.get("loaiChayMan") != "CHAY":
        raise AuthError(409, "DISH_NOT_ELIGIBLE", "Ngày này đang áp dụng chế độ ăn chay.")

    if meal_id is not None and tpl.get("loaiMon"):
        item_tbl, ver_tbl = t("MonTrongBua"), t("PhienBanMon")
        rice_ids = [r["maMon"] for r in rice_side.identities()]
        other_types = cn.execute(
            sa.select(ver_tbl.c.loaiMon)
            .select_from(item_tbl.join(ver_tbl, ver_tbl.c.maPhienBan == item_tbl.c.maPhienBan))
            .where(
                item_tbl.c.maBuaAn == meal_id,
                item_tbl.c.maPhienBan != exclude_version_id if exclude_version_id else sa.true(),
                ver_tbl.c.maMon.notin_(rice_ids) if rice_ids else sa.true(),
            )
        ).scalars().all()
        if tpl["loaiMon"] in other_types:
            raise AuthError(
                409,
                "DUPLICATE_DISH_TYPE",
                "Không thể chọn hai món cùng phân loại trong một bữa.",
            )


def swap_meal_dish(cn, account_id, meal_id, version_id, new_version_id):
    import time

    from backend.app.services import planning

    lock_account(cn, account_id, True)
    meal_tbl, plan_tbl, item_tbl, leaf_tbl = (
        t("BuaAn"),
        t("ThucDon"),
        t("MonTrongBua"),
        t("NguyenLieuKeHoach"),
    )
    row = (
        cn.execute(
            sa.select(meal_tbl)
            .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
            .where(meal_tbl.c.maBuaAn == meal_id, plan_tbl.c.maTaiKhoan == account_id)
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
    if row["daNau"]:
        raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu, không thể đổi món.")
    _ensure_meal_not_purchased(cn, row, "đổi món")
    existing = cn.execute(
        sa.select(item_tbl.c.maPhienBan).where(item_tbl.c.maBuaAn == meal_id)
    ).scalars().all()
    if version_id not in existing:
        raise AuthError(404, "MEAL_DISH_NOT_FOUND", "Không tìm thấy món ăn này trong bữa ăn.")
    if new_version_id == version_id:
        return {"maBuaAn": meal_id, "maPhienBanMoi": version_id}
    if new_version_id in existing:
        raise AuthError(409, "DUPLICATE_DISH", "Món này đã có trong bữa ăn.")
    ctx = planning.context(cn, account_id, time.monotonic() + 5)
    tpl = ctx["templates"].get(new_version_id)
    if tpl is None:
        raise AuthError(
            409,
            "DISH_NOT_ELIGIBLE",
            "Món này không phù hợp với dụng cụ, chế độ ăn hoặc nguyên liệu cần tránh trong hồ sơ.",
        )
    mult = int(row["heSoNauGop"] or 1)
    _validate_dish_for_meal_slot(
        cn,
        ctx,
        row["ngayAn"],
        row["loaiBua"],
        tpl,
        meal_id=meal_id,
        exclude_version_id=version_id,
    )
    cn.execute(
        leaf_tbl.delete().where(
            leaf_tbl.c.maBuaAn == meal_id, leaf_tbl.c.maPhienBan == version_id
        )
    )
    cn.execute(
        item_tbl.delete().where(
            item_tbl.c.maBuaAn == meal_id, item_tbl.c.maPhienBan == version_id
        )
    )
    cn.execute(item_tbl.insert().values(maBuaAn=meal_id, maPhienBan=new_version_id))
    for leaf in tpl["leaves"]:
        frozen = {
            k: (leaf[k] * mult if k in ("soLuongChot", "thanhTienChot") else leaf[k])
            for k in (
                "maNguyenLieu",
                "tenNguyenLieuChot",
                "soLuongChot",
                "kyHieuDonViChot",
                "thanhTienChot",
            )
        }
        cn.execute(
            leaf_tbl.insert().values(maBuaAn=meal_id, maPhienBan=new_version_id, **frozen)
        )
    _sync_meal_rice(cn, ctx, row["maThucDon"], meal_id, mult)
    _ensure_plan_budget(cn, account_id, row["ngayAn"], ctx["budget"])
    if row["maDotMua"] is not None:
        _sync_batch_after_meal_change(cn, row["maDotMua"])
    return {
        "maBuaAn": meal_id,
        "maPhienBanCu": version_id,
        "maPhienBanMoi": new_version_id,
        "maMon": tpl["maMon"],
        "tenMon": tpl["tenMon"],
    }


def remove_meal_dish(cn, account_id, meal_id, version_id):
    lock_account(cn, account_id, True)
    meal_tbl, plan_tbl, item_tbl, leaf_tbl = (
        t("BuaAn"),
        t("ThucDon"),
        t("MonTrongBua"),
        t("NguyenLieuKeHoach"),
    )
    row = (
        cn.execute(
            sa.select(meal_tbl)
            .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
            .where(meal_tbl.c.maBuaAn == meal_id, plan_tbl.c.maTaiKhoan == account_id)
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
    if row["daNau"]:
        raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu, không thể bỏ món.")
    _ensure_meal_not_purchased(cn, row, "bỏ món")
    existing = cn.execute(
        sa.select(item_tbl.c.maPhienBan).where(item_tbl.c.maBuaAn == meal_id)
    ).scalars().all()
    if version_id not in existing:
        raise AuthError(404, "MEAL_DISH_NOT_FOUND", "Không tìm thấy món ăn này trong bữa ăn.")
    if len(existing) <= 1:
        raise AuthError(
            409,
            "LAST_DISH_IN_MEAL",
            "Bữa ăn chỉ còn 1 món. Hãy chọn Không nấu nếu muốn bỏ cả bữa.",
        )
    cn.execute(
        leaf_tbl.delete().where(
            leaf_tbl.c.maBuaAn == meal_id, leaf_tbl.c.maPhienBan == version_id
        )
    )
    cn.execute(
        item_tbl.delete().where(
            item_tbl.c.maBuaAn == meal_id, item_tbl.c.maPhienBan == version_id
        )
    )
    if row["maDotMua"] is not None:
        _sync_batch_after_meal_change(cn, row["maDotMua"])
    return {"maBuaAn": meal_id, "maPhienBan": version_id, "removed": True}


def plan_eligible_dishes(cn, account_id, plan_id, ngay_an=None, loai_bua=None):
    import time

    from backend.app.services import planning, profile

    plan_tbl = t("ThucDon")
    plan = (
        cn.execute(
            sa.select(plan_tbl.c.maThucDon).where(
                plan_tbl.c.maThucDon == plan_id, plan_tbl.c.maTaiKhoan == account_id
            )
        )
        .first()
    )
    if plan is None:
        raise AuthError(404, "PLAN_NOT_FOUND", "Không tìm thấy thực đơn.")
    ctx = planning.context(cn, account_id, time.monotonic() + 5)
    is_veg = profile.vegetarian_date(ctx["profile"], ngay_an) if ngay_an else False
    weekly_budget = ctx["budget"]
    daily_limit = (
        planning.daily_budget(weekly_budget)
        if ngay_an
        else None
    )
    day_total, week_total = (
        _plan_budget_totals(cn, account_id, ngay_an, exclude_eatout_meal=loai_bua)
        if daily_limit is not None
        else (Decimal(0), Decimal(0))
    )
    existing = []
    meal_id, mult = None, 1
    if ngay_an and loai_bua:
        meal_tbl, item_tbl, ver_tbl = t("BuaAn"), t("MonTrongBua"), t("PhienBanMon")
        meal = cn.execute(sa.select(meal_tbl).where(
            meal_tbl.c.maThucDon == plan_id, meal_tbl.c.ngayAn == ngay_an, meal_tbl.c.loaiBua == loai_bua
        )).mappings().one_or_none()
        if meal is not None:
            meal_id, mult = meal["maBuaAn"], int(meal["heSoNauGop"] or 1)
            existing = cn.execute(
                sa.select(item_tbl.c.maPhienBan, ver_tbl.c.maMon, ver_tbl.c.loaiMon)
                .join(ver_tbl, ver_tbl.c.maPhienBan == item_tbl.c.maPhienBan)
                .where(item_tbl.c.maBuaAn == meal_id)
            ).mappings().all()
    rice_ids = {r["maMon"] for r in rice_side.identities()}
    existing_types = {row["loaiMon"] for row in existing if row["maMon"] not in rice_ids and row["loaiMon"]}
    existing_ids = {row["maMon"] for row in existing}
    current_rice, possible_rice = (Decimal(0), Decimal(0))
    if daily_limit is not None and loai_bua:
        current_rice, possible_rice = _projected_rice_costs(cn, ctx, plan_id, meal_id, existing, mult)
    candidates = []
    for tpl in ctx["templates"].values():
        if loai_bua and loai_bua not in tpl["meals"]:
            continue
        if ngay_an and is_veg and tpl["loaiChayMan"] != "CHAY":
            continue
        if tpl["maMon"] in existing_ids or tpl["loaiMon"] in existing_types:
            continue
        if daily_limit is not None:
            has_staple = bool(existing_types & rice_side.STAPLE_TYPES) or tpl["loaiMon"] in rice_side.STAPLE_TYPES
            rice_cost = 0 if has_staple else possible_rice
            cost = Decimal(tpl["cost"] * mult) + rice_cost - current_rice
            if day_total + cost > daily_limit or week_total + cost > weekly_budget:
                continue
        candidates.append(tpl)
    candidates.sort(key=lambda tpl: (tpl["cost"], tpl["tenMon"]))
    return {
        "maThucDon": plan_id,
        "items": [
            {
                "maPhienBan": tpl["maPhienBan"],
                "maMon": tpl["maMon"],
                "tenMon": tpl["tenMon"],
                "loaiMon": tpl["loaiMon"],
                "loaiChayMan": tpl["loaiChayMan"],
                "duongDanAnh": tpl.get("duongDanAnh"),
                "cost": str(tpl["cost"]),
            }
            for tpl in candidates[:40]
        ],
    }


def add_dish_to_plan_slot(cn, account_id, plan_id, ngay_an, loai_bua, version_id):
    import time

    from backend.app.services import planning

    lock_account(cn, account_id, True)
    plan_tbl, meal_tbl, item_tbl, leaf_tbl = (
        t("ThucDon"),
        t("BuaAn"),
        t("MonTrongBua"),
        t("NguyenLieuKeHoach"),
    )
    plan = (
        cn.execute(
            sa.select(plan_tbl).where(
                plan_tbl.c.maThucDon == plan_id, plan_tbl.c.maTaiKhoan == account_id
            )
        )
        .mappings()
        .one_or_none()
    )
    if plan is None:
        raise AuthError(404, "PLAN_NOT_FOUND", "Không tìm thấy thực đơn.")
    w_start = plan["ngayBatDauTuan"]
    if ngay_an < w_start or ngay_an > w_start + dt.timedelta(days=6):
        raise AuthError(422, "DATE_OUT_OF_PLAN", "Ngày không nằm trong tuần của thực đơn.")
    ctx = planning.context(cn, account_id, time.monotonic() + 5)
    tpl = ctx["templates"].get(version_id)
    if tpl is None:
        raise AuthError(
            409,
            "DISH_NOT_ELIGIBLE",
            "Món này không phù hợp với dụng cụ, chế độ ăn hoặc nguyên liệu cần tránh trong hồ sơ.",
        )
    meal_row = (
        cn.execute(
            sa.select(meal_tbl).where(
                meal_tbl.c.maThucDon == plan_id,
                meal_tbl.c.ngayAn == ngay_an,
                meal_tbl.c.loaiBua == loai_bua,
            )
        )
        .mappings()
        .one_or_none()
    )
    if meal_row is None:
        meal_id = cn.execute(
            meal_tbl.insert()
            .returning(meal_tbl.c.maBuaAn)
            .values(
                maThucDon=plan_id,
                ngayAn=ngay_an,
                loaiBua=loai_bua,
                daNau=False,
                heSoNauGop=1,
            )
        ).scalar_one()
        mult = 1
        batch_id = None
    else:
        if meal_row["daNau"]:
            raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu.")
        _ensure_meal_not_purchased(cn, meal_row, "thêm món")
        meal_id = meal_row["maBuaAn"]
        mult = int(meal_row["heSoNauGop"] or 1)
        batch_id = meal_row["maDotMua"]
        existing = cn.execute(
            sa.select(item_tbl.c.maPhienBan).where(item_tbl.c.maBuaAn == meal_id)
        ).scalars().all()
        if version_id in existing:
            raise AuthError(409, "DUPLICATE_DISH", "Món này đã có trong bữa ăn.")
    _validate_dish_for_meal_slot(
        cn,
        ctx,
        ngay_an,
        loai_bua,
        tpl,
        meal_id=meal_row["maBuaAn"] if meal_row is not None else None,

    )
    cn.execute(
        t("BuaDungLai").delete().where(
            t("BuaDungLai").c.maTaiKhoan == account_id,
            t("BuaDungLai").c.ngayAn == ngay_an,
            t("BuaDungLai").c.loaiBua == loai_bua,
        )
    )
    cn.execute(
        t("BuaAnNgoai").delete().where(
            t("BuaAnNgoai").c.maTaiKhoan == account_id,
            t("BuaAnNgoai").c.ngayAn == ngay_an,
            t("BuaAnNgoai").c.loaiBua == loai_bua,
        )
    )
    cn.execute(item_tbl.insert().values(maBuaAn=meal_id, maPhienBan=version_id))
    for leaf in tpl["leaves"]:
        frozen = {
            k: (leaf[k] * mult if k in ("soLuongChot", "thanhTienChot") else leaf[k])
            for k in (
                "maNguyenLieu",
                "tenNguyenLieuChot",
                "soLuongChot",
                "kyHieuDonViChot",
                "thanhTienChot",
            )
        }
        cn.execute(leaf_tbl.insert().values(maBuaAn=meal_id, maPhienBan=version_id, **frozen))
    _sync_meal_rice(cn, ctx, plan_id, meal_id, mult)
    _ensure_plan_budget(cn, account_id, ngay_an, ctx["budget"])
    if batch_id is not None:
        _sync_batch_after_meal_change(cn, batch_id)
    return {"maBuaAn": meal_id, "maMon": tpl["maMon"], "tenMon": tpl["tenMon"]}
