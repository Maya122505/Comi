"""UC4 snapshots/allocation/checklist persistence. No current-price repricing."""

import datetime as dt
from decimal import Decimal
from fractions import Fraction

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
                t("ThucDon").c.trangThai == "DA_XAC_NHAN",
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
                plan.c.trangThai == "DA_XAC_NHAN",
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise auth.AuthError(404, "BATCH_NOT_FOUND", "Không tìm thấy đợt mua của bạn.")
    return row


def week(cn, account, start):
    menus.lock_account(cn, account, True)
    plan = (
        cn.execute(
            sa.select(t("ThucDon")).where(
                t("ThucDon").c.maTaiKhoan == account,
                t("ThucDon").c.ngayBatDauTuan == start,
                t("ThucDon").c.trangThai == "DA_XAC_NHAN",
            )
        )
        .mappings()
        .one_or_none()
    )
    result = {"start": str(start), "plan": None, "batches": [], "unallocatedMeals": []}
    if plan is None:
        return result
    result["plan"] = {"maThucDon": plan["maThucDon"], "nganSachChot": str(plan["nganSachChot"])}
    allocated = set(
        cn.execute(
            sa.select(t("BuaTrongDot").c.maBuaAn)
            .join(t("DotMua"), t("DotMua").c.maDotMua == t("BuaTrongDot").c.maDotMua)
            .where(t("DotMua").c.maThucDon == plan["maThucDon"])
        ).scalars()
    )
    for row in (
        cn.execute(
            sa.select(t("BuaAn"))
            .where(t("BuaAn").c.maThucDon == plan["maThucDon"])
            .order_by(t("BuaAn").c.ngayAn, t("BuaAn").c.maBuaAn)
        )
        .mappings()
        .all()
    ):
        if row["maBuaAn"] not in allocated:
            names = (
                cn.execute(
                    sa.select(t("PhienBanMon").c.tenMon)
                    .join(
                        t("MonTrongBua"),
                        t("MonTrongBua").c.maPhienBan == t("PhienBanMon").c.maPhienBan,
                    )
                    .where(t("MonTrongBua").c.maBuaAn == row["maBuaAn"])
                )
                .scalars()
                .all()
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
        costs = (
            cn.execute(
                sa.select(t("NguyenLieuDot").c.thanhTienDuKien).where(
                    t("NguyenLieuDot").c.maDotMua == row["maDotMua"]
                )
            )
            .scalars()
            .all()
        )
        result["batches"].append(
            {
                "maDotMua": row["maDotMua"],
                "tenDot": row["tenDot"],
                "ngayDuKienMua": str(row["ngayDuKienMua"]),
                "tongDuToan": str(sum(costs)),
                "tongThucChi": str(row["tongThucChi"]) if row["tongThucChi"] is not None else None,
            }
        )
    return result


def quantity_summary(rows):
    """Approved Q-01/Q-02 target priority and exact rational scale test."""
    by_unit = {}
    for row in rows:
        by_unit.setdefault(row["maDonViSoLuongChot"], []).append(row)
    if any(len({r["kyHieuDonViChot"] for r in group}) != 1 for group in by_unit.values()):
        return None
    first = rows[0]
    if len(by_unit) == 1:
        unit, label = first["maDonViSoLuongChot"], first["kyHieuDonViChot"]
        q = sum((Fraction(r["soLuongChot"]) for r in rows), Fraction(0))
    else:
        targets = {(r["maDonViTinhGiaChot"], r["kyHieuDonViTinhGiaChot"]) for r in rows}
        if len(targets) != 1 or any(
            len({r["heSoQuyDoiChot"] for r in group}) != 1 for group in by_unit.values()
        ):
            return None
        unit, label = next(iter(targets))
        if any(r["maDonViSoLuongChot"] == unit and r["heSoQuyDoiChot"] != 1 for r in rows):
            return None
        q = sum(
            (Fraction(r["soLuongChot"]) / Fraction(r["heSoQuyDoiChot"]) for r in rows), Fraction(0)
        )
    scaled = q * 1000
    if q <= 0 or scaled.denominator != 1 or scaled.numerator > 999999999999999999:
        return None
    return {"maDonVi": unit, "donVi": label, "soLuong": Decimal(scaled.numerator).scaleb(-3)}


def batch_sources(cn, batch_id):
    leaf, item, meal, allocated, version = (
        t(n) for n in ("NguyenLieuKeHoach", "MonTrongBua", "BuaAn", "BuaTrongDot", "PhienBanMon")
    )
    return (
        cn.execute(
            sa.select(
                leaf,
                item.c.maBuaAn,
                item.c.maPhienBan,
                meal.c.ngayAn,
                meal.c.loaiBua,
                version.c.tenMon,
            )
            .select_from(
                leaf.join(item, item.c.maMonTrongBua == leaf.c.maMonTrongBua)
                .join(meal, meal.c.maBuaAn == item.c.maBuaAn)
                .join(allocated, allocated.c.maBuaAn == meal.c.maBuaAn)
                .join(version, version.c.maPhienBan == item.c.maPhienBan)
            )
            .where(allocated.c.maDotMua == batch_id)
            .order_by(leaf.c.maNLKeHoach)
        )
        .mappings()
        .all()
    )


def aggregate(cn, meal_ids):
    items = (
        cn.execute(sa.select(t("MonTrongBua")).where(t("MonTrongBua").c.maBuaAn.in_(meal_ids)))
        .mappings()
        .all()
    )
    if {r["maBuaAn"] for r in items} != set(meal_ids):
        raise auth.AuthError(
            409, "INCOMPLETE_SHOPPING_SOURCE", "Bữa đã chọn thiếu dữ liệu món/nguyên liệu."
        )
    leaves = (
        cn.execute(
            sa.select(t("NguyenLieuKeHoach"))
            .where(t("NguyenLieuKeHoach").c.maMonTrongBua.in_([r["maMonTrongBua"] for r in items]))
            .order_by(t("NguyenLieuKeHoach").c.maNLKeHoach)
        )
        .mappings()
        .all()
    )
    if {r["maMonTrongBua"] for r in leaves} != {r["maMonTrongBua"] for r in items}:
        raise auth.AuthError(
            409,
            "INCOMPLETE_SHOPPING_SOURCE",
            "Không thể tổng hợp đầy đủ nguyên liệu của các bữa đã chọn.",
        )
    groups = {}
    for r in leaves:
        required = (
            "soLuongChot",
            "donGiaChot",
            "heSoQuyDoiChot",
            "maDonViSoLuongChot",
            "maDonViTinhGiaChot",
            "kyHieuDonViChot",
            "kyHieuDonViTinhGiaChot",
            "tenNguyenLieuChot",
            "thanhTienChot",
        )
        if (
            any(r[k] is None for k in required)
            or min(r[k] for k in ("soLuongChot", "donGiaChot", "heSoQuyDoiChot")) <= 0
            or r["thanhTienChot"] < 0
            or r["thanhTienChot"] != r["thanhTienChot"].to_integral_value()
            or any(
                not str(r[k]).strip()
                for k in ("tenNguyenLieuChot", "kyHieuDonViChot", "kyHieuDonViTinhGiaChot")
            )
        ):
            raise auth.AuthError(
                409, "INCOMPLETE_SHOPPING_SOURCE", "Dữ liệu snapshot nguyên liệu không đầy đủ."
            )
        groups.setdefault(r["maNguyenLieu"], []).append(r)
    result = []
    for ingredient, rows in groups.items():
        first = rows[0]
        summary = quantity_summary(rows)
        names = {r["tenNguyenLieuChot"] for r in rows}
        bases = {
            (
                r["maDonViTinhGiaChot"],
                r["kyHieuDonViTinhGiaChot"],
                r["donGiaChot"],
                r["heSoQuyDoiChot"],
            )
            for r in rows
        }
        total = sum(r["thanhTienChot"] for r in rows)
        if total >= Decimal("10000000000000000"):
            raise auth.AuthError(
                409, "SNAPSHOT_OVERFLOW", "Tổng dữ liệu vượt precision lưu trữ đã duyệt."
            )
        result.append(
            {
                "maNguyenLieu": ingredient,
                "tenNguyenLieuChot": next(iter(names)) if len(names) == 1 else AGGREGATE_LABEL,
                "maDonViChot": summary["maDonVi"] if summary else None,
                "kyHieuDonViChot": summary["donVi"] if summary else None,
                "soLuongCanMua": summary["soLuong"] if summary else None,
                "donGiaDuKien": first["donGiaChot"] if summary and len(bases) == 1 else None,
                "thanhTienDuKien": total,
                "daMua": False,
            }
        )
    return result


def create(cn, account, plan_id, name, day, meal_ids):
    day = validate_purchase_date(day)
    menus.lock_account(cn, account, True)
    own_plan(cn, account, plan_id)
    if len(set(meal_ids)) != len(meal_ids):
        raise auth.AuthError(422, "DUPLICATE_MEALS", "Danh sách bữa có mục trùng lặp.")
    found = set(
        cn.execute(
            sa.select(t("BuaAn").c.maBuaAn).where(
                t("BuaAn").c.maBuaAn.in_(meal_ids), t("BuaAn").c.maThucDon == plan_id
            )
        ).scalars()
    )
    used = set(
        cn.execute(
            sa.select(t("BuaTrongDot").c.maBuaAn).where(t("BuaTrongDot").c.maBuaAn.in_(meal_ids))
        ).scalars()
    )
    if found != set(meal_ids) or used:
        meal_names = {"SANG": "Sáng", "TRUA": "Trưa", "TOI": "Tối"}
        descriptions = [
            f"{row.ngayAn} · {meal_names[row.loaiBua]} (đã phân bổ)"
            for row in cn.execute(
                sa.select(t("BuaAn").c.ngayAn, t("BuaAn").c.loaiBua)
                .where(t("BuaAn").c.maBuaAn.in_(used & found))
                .order_by(t("BuaAn").c.ngayAn, t("BuaAn").c.loaiBua)
            )
        ]
        if found != set(meal_ids):
            descriptions.append("có bữa không thuộc kế hoạch đang chọn")
        raise auth.AuthError(
            409,
            "MEAL_ALLOCATION_CONFLICT",
            "Lựa chọn không còn hợp lệ: "
            + "; ".join(descriptions)
            + ". Vui lòng tải lại danh sách bữa.",
        )
    ingredients = aggregate(cn, meal_ids)
    batch = cn.execute(
        t("DotMua")
        .insert()
        .values(
            maThucDon=plan_id,
            tenDot=name,
            ngayDuKienMua=day,
            ngayMuaThucTe=None,
            tongThucChi=None,
            ngayGhiNhan=None,
        )
    ).inserted_primary_key[0]
    for meal in meal_ids:
        cn.execute(
            t("BuaTrongDot").insert().values(maBuaAn=meal, maDotMua=batch, maThucDon=plan_id)
        )
    for row in ingredients:
        cn.execute(t("NguyenLieuDot").insert().values(maDotMua=batch, **row))
    return {"maDotMua": batch, "message": "Tạo đợt mua thành công!"}


def detail(cn, account, batch_id):
    menus.lock_account(cn, account, True)
    row = own_batch(cn, account, batch_id)
    ingredients = [
        dict(r)
        for r in cn.execute(
            sa.select(t("NguyenLieuDot"))
            .where(t("NguyenLieuDot").c.maDotMua == batch_id)
            .order_by(t("NguyenLieuDot").c.maNguyenLieu)
        ).mappings()
    ]
    meals = [
        {"date": str(r["ngayAn"]), "loaiBua": r["loaiBua"]}
        for r in cn.execute(
            sa.select(t("BuaAn"))
            .join(t("BuaTrongDot"), t("BuaTrongDot").c.maBuaAn == t("BuaAn").c.maBuaAn)
            .where(t("BuaTrongDot").c.maDotMua == batch_id)
        ).mappings()
    ]
    data = {
        "maDotMua": batch_id,
        "tenDot": row["tenDot"],
        "ngayDuKienMua": str(row["ngayDuKienMua"]),
        "ngayMuaThucTe": str(row["ngayMuaThucTe"]) if row["ngayMuaThucTe"] else None,
        "tongThucChi": str(row["tongThucChi"]) if row["tongThucChi"] is not None else None,
        "tongDuToan": str(sum(r["thanhTienDuKien"] for r in ingredients)),
        "done": sum(bool(r["daMua"]) for r in ingredients),
        "total": len(ingredients),
        "meals": meals,
        "ingredients": [],
    }
    sources = batch_sources(cn, batch_id)
    if {s["maNguyenLieu"] for s in sources} != {r["maNguyenLieu"] for r in ingredients}:
        raise auth.AuthError(
            409, "SHOPPING_HISTORY_MISMATCH", "Dữ liệu lịch sử không khớp nguồn dự toán."
        )
    for r in ingredients:
        own_sources = [s for s in sources if s["maNguyenLieu"] == r["maNguyenLieu"]]
        if not own_sources or sum(s["thanhTienChot"] for s in own_sources) != r["thanhTienDuKien"]:
            raise auth.AuthError(
                409, "SHOPPING_HISTORY_MISMATCH", "Dữ liệu lịch sử không khớp nguồn dự toán."
            )
        summary = (
            {
                "maDonVi": r["maDonViChot"],
                "donVi": r["kyHieuDonViChot"],
                "soLuong": str(r["soLuongCanMua"]),
            }
            if r["soLuongCanMua"] is not None
            else None
        )
        serialized = [
            {k: (str(v) if isinstance(v, (Decimal, dt.date)) else v) for k, v in s.items()}
            for s in own_sources
        ]
        data["ingredients"].append(
            {
                "maNguyenLieu": r["maNguyenLieu"],
                "tenNguyenLieu": r["tenNguyenLieuChot"],
                "soLuong": str(r["soLuongCanMua"]) if r["soLuongCanMua"] is not None else None,
                "displayLabel": r["tenNguyenLieuChot"],
                "isAggregateLabel": len({s["tenNguyenLieuChot"] for s in own_sources}) > 1,
                "quantitySummary": summary,
                "sources": serialized,
                "donVi": r["kyHieuDonViChot"],
                "donGiaDuKien": str(r["donGiaDuKien"]) if r["donGiaDuKien"] is not None else None,
                "thanhTienDuKien": str(r["thanhTienDuKien"]),
                "daMua": r["daMua"],
            }
        )
    return data


def purchased(cn, account, batch_id, ingredient, value):
    menus.lock_account(cn, account, True)
    own_batch(cn, account, batch_id)
    obj = t("NguyenLieuDot")
    result = cn.execute(
        obj.update()
        .where(obj.c.maDotMua == batch_id, obj.c.maNguyenLieu == ingredient)
        .values(daMua=value)
    )
    if result.rowcount != 1:
        raise auth.AuthError(
            404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu trong đợt mua."
        )
    return {"maNguyenLieu": ingredient, "daMua": value}


def actual(cn, account, batch_id, amount, day):
    day = validate_purchase_date(day, actual=True)
    menus.lock_account(cn, account, True)
    own_batch(cn, account, batch_id)
    cn.execute(
        t("DotMua")
        .update()
        .where(t("DotMua").c.maDotMua == batch_id)
        .values(tongThucChi=amount, ngayMuaThucTe=day, ngayGhiNhan=auth.utcnow())
    )
    return {"maDotMua": batch_id, "tongThucChi": str(amount), "ngayMuaThucTe": str(day)}
