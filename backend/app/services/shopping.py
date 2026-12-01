"""UC4 snapshots/allocation/checklist persistence. No current-price repricing."""

import datetime as dt
from decimal import Decimal

import sqlalchemy as sa

from backend.app.services import auth, menus
from backend.app.services.profile import table as t

AGGREGATE_LABEL = "Nguyên liệu có nhiều tên trong thực đơn"
# Current Vietnamese civil time (UTC+07:00), independent of the host timezone.
VIETNAM_TIMEZONE = dt.timezone(dt.timedelta(hours=7), "Asia/Ho_Chi_Minh")


def validate_purchase_date(value, *, actual=False, now=None):
    """OQ-10: calendar date only; actual purchase cannot be after Vietnam today."""
    if isinstance(value, dt.datetime):
        raise auth.AuthError(422, "INVALID_PURCHASE_DATE", "Ngày mua phải là ngày lịch hợp lệ.")
    if isinstance(value, str):
        try:
            parsed = dt.date.fromisoformat(value)
            if parsed.isoformat() != value:
                raise ValueError
            value = parsed
        except ValueError:
            raise auth.AuthError(
                422, "INVALID_PURCHASE_DATE", "Ngày mua phải có dạng YYYY-MM-DD hợp lệ."
            ) from None
    if not isinstance(value, dt.date):
        raise auth.AuthError(422, "INVALID_PURCHASE_DATE", "Ngày mua phải là ngày lịch hợp lệ.")
    instant = now if now is not None else dt.datetime.now(dt.timezone.utc)
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("The validation clock must be timezone-aware")
    if actual and value > instant.astimezone(VIETNAM_TIMEZONE).date():
        raise auth.AuthError(
            422, "INVALID_ACTUAL_DATE", "Ngày mua thực tế không được sau ngày hôm nay tại Việt Nam."
        )
    return value


def own_plan(cn, account, plan_id):
    row = (
        cn.execute(
            sa.select(t("ThucDon")).where(
                t("ThucDon").c.maThucDon == plan_id,
                t("ThucDon").c.maTaiKhoan == account,
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise auth.AuthError(404, "PLAN_NOT_FOUND", "Không tìm thấy kế hoạch đã xác nhận của bạn.")
    return row


def own_batch(cn, account, batch_id):
    obj = t("DotMua")
    plan = t("ThucDon")
    row = (
        cn.execute(
            sa.select(obj)
            .join(plan, plan.c.maThucDon == obj.c.maThucDon)
            .where(
                obj.c.maDotMua == batch_id,
                plan.c.maTaiKhoan == account,
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise auth.AuthError(404, "BATCH_NOT_FOUND", "Không tìm thấy đợt mua của bạn.")
    return row


def quantity_summary(rows):
    """Lean snapshots retain final units, not historical conversion operands."""
    if not rows or len({r["kyHieuDonViChot"] for r in rows}) != 1:
        return None
    total = sum((Decimal(r["soLuongChot"]) for r in rows), Decimal(0))
    if total <= 0 or total >= Decimal("1000000000000000"):
        return None
    return {"donVi": rows[0]["kyHieuDonViChot"], "soLuong": str(total)}


def source_rows(cn, meal_ids):
    leaf, meal, version = t("NguyenLieuKeHoach"), t("BuaAn"), t("PhienBanMon")
    return (
        cn.execute(
            sa.select(leaf, meal.c.ngayAn, meal.c.loaiBua, meal.c.heSoNauGop, version.c.tenMon)
            .select_from(
                leaf.join(meal, meal.c.maBuaAn == leaf.c.maBuaAn).join(
                    version, version.c.maPhienBan == leaf.c.maPhienBan
                )
            )
            .where(meal.c.maBuaAn.in_(meal_ids))
            .order_by(leaf.c.maBuaAn, leaf.c.maPhienBan, leaf.c.maNguyenLieu)
        )
        .mappings()
        .all()
    )


def grouped_sources(rows):
    groups = {}
    for r in rows:
        if (
            not r["tenNguyenLieuChot"].strip()
            or not r["kyHieuDonViChot"].strip()
            or r["soLuongChot"] <= 0
            or r["thanhTienChot"] < 0
            or r["thanhTienChot"] != r["thanhTienChot"].to_integral_value()
        ):
            raise auth.AuthError(
                409, "INCOMPLETE_SHOPPING_SOURCE", "Dữ liệu nguyên liệu đã chốt không hợp lệ."
            )
        groups.setdefault(r["maNguyenLieu"], []).append(r)
    return groups


def batch_sources(cn, batch_id):
    ids = list(
        cn.execute(
            sa.select(t("BuaAn").c.maBuaAn).where(t("BuaAn").c.maDotMua == batch_id)
        ).scalars()
    )
    return source_rows(cn, ids)


def batch_estimate(cn, batch_id):
    rows = batch_sources(cn, batch_id)
    if not rows:
        raise auth.AuthError(409, "INCOMPLETE_SHOPPING_SOURCE", "Đợt mua thiếu nguồn nguyên liệu.")
    return sum((r["thanhTienChot"] for r in rows), Decimal(0))


def week(cn, account, start):
    menus.lock_account(cn, account, True)
    plan = (
        cn.execute(
            sa.select(t("ThucDon")).where(
                t("ThucDon").c.maTaiKhoan == account,
                t("ThucDon").c.ngayBatDauTuan == start,
            )
        )
        .mappings()
        .one_or_none()
    )
    eat_out_tbl = t("BuaAnNgoai")
    eat_out_total = cn.scalar(
        sa.select(sa.func.coalesce(sa.func.sum(eat_out_tbl.c.chiPhi), 0)).where(
            eat_out_tbl.c.maTaiKhoan == account,
            eat_out_tbl.c.ngayAn >= start,
            eat_out_tbl.c.ngayAn <= start + dt.timedelta(days=6),
        )
    )
    result = {
        "start": str(start),
        "plan": None,
        "batches": [],
        "unallocatedMeals": [],
        "eatOutTotal": str(int(eat_out_total or 0)),
    }
    if plan is None:
        return result
    result["plan"] = {"maThucDon": plan["maThucDon"], "nganSachChot": str(plan["nganSachChot"])}
    meals = (
        cn.execute(
            sa.select(t("BuaAn"))
            .where(t("BuaAn").c.maThucDon == plan["maThucDon"])
            .order_by(t("BuaAn").c.ngayAn, t("BuaAn").c.maBuaAn)
        )
        .mappings()
        .all()
    )
    for row in meals:
        if row["maDotMua"] is None:
            names = list(
                cn.execute(
                    sa.select(t("PhienBanMon").c.tenMon)
                    .join(
                        t("MonTrongBua"),
                        t("MonTrongBua").c.maPhienBan == t("PhienBanMon").c.maPhienBan,
                    )
                    .where(t("MonTrongBua").c.maBuaAn == row["maBuaAn"])
                ).scalars()
            )
            result["unallocatedMeals"].append(
                {
                    "maBuaAn": row["maBuaAn"],
                    "date": str(row["ngayAn"]),
                    "loaiBua": row["loaiBua"],
                    "dishes": names,
                }
            )
    for row in (
        cn.execute(
            sa.select(t("DotMua"))
            .where(t("DotMua").c.maThucDon == plan["maThucDon"])
            .order_by(t("DotMua").c.maDotMua)
        )
        .mappings()
        .all()
    ):
        result["batches"].append(
            {
                "maDotMua": row["maDotMua"],
                "tenDot": row["tenDot"],
                "tongDuToan": str(batch_estimate(cn, row["maDotMua"])),
                "tongThucChi": str(row["tongThucChi"]) if row["tongThucChi"] is not None else None,
            }
        )
    return result


def aggregate(cn, meal_ids):
    items = (
        cn.execute(sa.select(t("MonTrongBua")).where(t("MonTrongBua").c.maBuaAn.in_(meal_ids)))
        .mappings()
        .all()
    )
    rows = source_rows(cn, meal_ids)
    if {r["maBuaAn"] for r in items} != set(meal_ids) or {
        (r["maBuaAn"], r["maPhienBan"]) for r in rows
    } != {(r["maBuaAn"], r["maPhienBan"]) for r in items}:
        raise auth.AuthError(
            409, "INCOMPLETE_SHOPPING_SOURCE", "Bữa đã chọn thiếu dữ liệu món/nguyên liệu."
        )
    return [{"maNguyenLieu": key, "daMua": False} for key in grouped_sources(rows)]


def create(cn, account, plan_id, name, meal_ids):
    menus.lock_account(cn, account, True)
    plan = own_plan(cn, account, plan_id)
    if name is None:
        start = plan["ngayBatDauTuan"]
        end = start + dt.timedelta(days=6)
        number = (
            cn.execute(
                sa.select(sa.func.count())
                .select_from(t("DotMua"))
                .where(t("DotMua").c.maThucDon == plan_id)
            ).scalar_one()
            + 1
        )
        name = f"Đợt {number} ({start:%d/%m/%Y} - {end:%d/%m/%Y})"
    if not meal_ids or len(set(meal_ids)) != len(meal_ids):
        raise auth.AuthError(422, "INVALID_MEALS", "Vui lòng chọn bữa không trùng nhau.")
    rows = (
        cn.execute(sa.select(t("BuaAn")).where(t("BuaAn").c.maBuaAn.in_(meal_ids))).mappings().all()
    )
    if len(rows) != len(meal_ids) or any(
        r["maThucDon"] != plan_id or r["maDotMua"] is not None for r in rows
    ):
        raise auth.AuthError(
            409,
            "MEAL_ALLOCATION_CONFLICT",
            "Có bữa đã phân bổ hoặc không thuộc kế hoạch. Vui lòng tải lại danh sách bữa.",
        )
    ingredients = aggregate(cn, meal_ids)
    batch = cn.execute(
        t("DotMua")
        .insert()
        .values(maThucDon=plan_id, tenDot=name, ngayMuaThucTe=None, tongThucChi=None)
    ).inserted_primary_key[0]
    cn.execute(t("BuaAn").update().where(t("BuaAn").c.maBuaAn.in_(meal_ids)).values(maDotMua=batch))
    for row in ingredients:
        cn.execute(
            t("NguyenLieuDot").insert().values(
                maDotMua=batch, daCoSan=False, **row
            )
        )
    return {"maDotMua": batch, "message": "Tạo đợt mua thành công!"}


def detail(cn, account, batch_id):
    menus.lock_account(cn, account, True)
    row = own_batch(cn, account, batch_id)
    checklist = (
        cn.execute(
            sa.select(t("NguyenLieuDot"))
            .where(t("NguyenLieuDot").c.maDotMua == batch_id)
            .order_by(t("NguyenLieuDot").c.maNguyenLieu)
        )
        .mappings()
        .all()
    )
    groups = grouped_sources(batch_sources(cn, batch_id))
    if not groups or set(groups) != {r["maNguyenLieu"] for r in checklist}:
        raise auth.AuthError(
            409, "SHOPPING_HISTORY_MISMATCH", "Checklist không khớp nguồn nguyên liệu đã chốt."
        )
    data = {
        "maDotMua": batch_id,
        "tenDot": row["tenDot"],
        "ngayMuaThucTe": str(row["ngayMuaThucTe"]) if row["ngayMuaThucTe"] else None,
        "tongThucChi": str(row["tongThucChi"]) if row["tongThucChi"] is not None else None,
        "tongDuToan": str(
            sum((s["thanhTienChot"] for rows in groups.values() for s in rows), Decimal(0))
        ),
        "done": sum(bool(r["daMua"]) for r in checklist),
        "available": sum(bool(r["daCoSan"]) for r in checklist),
        "needed": sum(not r["daMua"] and not r["daCoSan"] for r in checklist),
        "tongCanChiDuKien": str(
            sum(
                (
                    s["thanhTienChot"]
                    for r in checklist
                    if not r["daCoSan"]
                    for s in groups[r["maNguyenLieu"]]
                ),
                Decimal(0),
            )
        ),
        "total": len(checklist),
        "meals": [
            {"date": str(r["ngayAn"]), "loaiBua": r["loaiBua"]}
            for r in cn.execute(
                sa.select(t("BuaAn")).where(t("BuaAn").c.maDotMua == batch_id)
            ).mappings()
        ],
        "ingredients": [],
    }
    ingredient_table, group_table = t("NguyenLieu"), t("NhomNguyenLieu")
    labels = {
        item["maNguyenLieu"]: (item["maNhom"], item["tenNhom"])
        for item in cn.execute(
            sa.select(ingredient_table.c.maNguyenLieu, group_table.c.maNhom, group_table.c.tenNhom)
            .select_from(
                ingredient_table.join(
                    group_table, ingredient_table.c.maNhom == group_table.c.maNhom
                )
            )
            .where(ingredient_table.c.maNguyenLieu.in_(groups))
        )
        .mappings()
        .all()
    }
    pantry_set = set(
        cn.execute(
            sa.select(t("TuLanhSinhVien").c.maNguyenLieu).where(
                t("TuLanhSinhVien").c.maTaiKhoan == account
            )
        ).scalars()
    )
    for r in checklist:
        sources = groups[r["maNguyenLieu"]]
        names = {s["tenNguyenLieuChot"] for s in sources}
        label = next(iter(names)) if len(names) == 1 else AGGREGATE_LABEL
        data["ingredients"].append(
            {
                "maNguyenLieu": r["maNguyenLieu"],
                "displayLabel": label,
                "group": {"id": labels[r["maNguyenLieu"]][0], "name": labels[r["maNguyenLieu"]][1]},
                "isAggregateLabel": len(names) > 1,
                "quantitySummary": quantity_summary(sources),
                "thanhTienDuKien": str(sum(s["thanhTienChot"] for s in sources)),
                "daMua": r["daMua"],
                "daCoSan": r["daCoSan"],
                "trongTuLanh": r["maNguyenLieu"] in pantry_set,
                "sources": [
                    {k: str(v) if isinstance(v, (Decimal, dt.date)) else v for k, v in s.items()}
                    for s in sources
                ],
            }
        )
    return data


def purchased(cn, account, batch_id, ingredient, value, available=False):
    if value and available:
        raise auth.AuthError(422, "INVALID_STATE", "Nguyên liệu không thể vừa Đã có vừa Đã mua.")
    menus.lock_account(cn, account, True)
    own_batch(cn, account, batch_id)
    obj = t("NguyenLieuDot")
    result = cn.execute(
        obj.update()
        .where(obj.c.maDotMua == batch_id, obj.c.maNguyenLieu == ingredient)
        .values(daMua=value, daCoSan=available)
    )
    if result.rowcount != 1:
        raise auth.AuthError(
            404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu trong đợt mua."
        )
    return {"maNguyenLieu": ingredient, "daMua": value, "daCoSan": available}


def actual(cn, account, batch_id, amount, day):
    day = validate_purchase_date(day, actual=True)
    menus.lock_account(cn, account, True)
    own_batch(cn, account, batch_id)
    cn.execute(
        t("DotMua")
        .update()
        .where(t("DotMua").c.maDotMua == batch_id)
        .values(tongThucChi=amount, ngayMuaThucTe=day)
    )
    return {"maDotMua": batch_id, "tongThucChi": str(amount), "ngayMuaThucTe": str(day)}
