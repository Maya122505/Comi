"""Student persistent pantry inventory (TuLanhSinhVien) and favorite dishes (MonYeuThich)."""

from collections import defaultdict
from decimal import Decimal
from fractions import Fraction

import sqlalchemy as sa

from backend.app.models import metadata
from backend.app.services import auth, menus


def t(name: str):
    return metadata.tables["dbo." + name]


def list_pantry(cn, account: int) -> list[dict]:
    p, ing, u, grp = t("TuLanhSinhVien"), t("NguyenLieu"), t("DonVi"), t("NhomNguyenLieu")
    rows = (
        cn.execute(
            sa.select(
                p.c.maNguyenLieu,
                ing.c.tenNguyenLieu,
                grp.c.tenNhom,
                p.c.soLuong,
                p.c.maDonVi,
                u.c.kyHieu,
                p.c.ghiChu,
                p.c.ngayCapNhat,
            )
            .select_from(
                p.join(ing, ing.c.maNguyenLieu == p.c.maNguyenLieu)
                .outerjoin(grp, grp.c.maNhom == ing.c.maNhom)
                .outerjoin(u, u.c.maDonVi == p.c.maDonVi)
            )
            .where(p.c.maTaiKhoan == account)
            .order_by(p.c.ngayCapNhat.desc(), ing.c.tenNguyenLieu)
        )
        .mappings()
        .all()
    )
    return [
        {
            "maNguyenLieu": r["maNguyenLieu"],
            "tenNguyenLieu": r["tenNguyenLieu"],
            "tenNhom": r["tenNhom"] or "Khác",
            "soLuong": str(r["soLuong"]) if r["soLuong"] is not None else None,
            "maDonVi": r["maDonVi"],
            "kyHieu": r["kyHieu"],
            "ghiChu": r["ghiChu"],
        }
        for r in rows
    ]


def upsert_pantry_item(
    cn,
    account: int,
    ma_nguyen_lieu: str,
    so_luong: Decimal | None = None,
    ma_don_vi: int | None = None,
    ghi_chu: str | None = None,
) -> dict:
    ing = cn.execute(
        sa.select(t("NguyenLieu").c.maNguyenLieu, t("NguyenLieu").c.maDonViChuan).where(
            t("NguyenLieu").c.maNguyenLieu == ma_nguyen_lieu
        )
    ).mappings().one_or_none()
    if ing is None:
        raise auth.AuthError(404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu trong danh mục.")
    if ma_don_vi is None and so_luong is not None:
        ma_don_vi = ing["maDonViChuan"]
    elif ma_don_vi is not None:
        unit_exists = cn.execute(
            sa.select(t("DonVi").c.maDonVi).where(t("DonVi").c.maDonVi == ma_don_vi)
        ).one_or_none()
        if unit_exists is None:
            raise auth.AuthError(422, "INVALID_UNIT", "Đơn vị không hợp lệ.")

    p = t("TuLanhSinhVien")
    existing = cn.execute(
        sa.select(p.c.maNguyenLieu).where(
            p.c.maTaiKhoan == account, p.c.maNguyenLieu == ma_nguyen_lieu
        )
    ).one_or_none()
    now = auth.utcnow()
    clean_note = ghi_chu.strip()[:120] if ghi_chu else None
    if existing is None:
        cn.execute(
            p.insert().values(
                maTaiKhoan=account,
                maNguyenLieu=ma_nguyen_lieu,
                soLuong=so_luong,
                maDonVi=ma_don_vi,
                ghiChu=clean_note,
                ngayCapNhat=now,
            )
        )
    else:
        cn.execute(
            p.update()
            .where(p.c.maTaiKhoan == account, p.c.maNguyenLieu == ma_nguyen_lieu)
            .values(
                soLuong=so_luong,
                maDonVi=ma_don_vi,
                ghiChu=clean_note,
                ngayCapNhat=now,
            )
        )
    return {"items": list_pantry(cn, account), "message": "Đã lưu nguyên liệu vào Tủ lạnh!"}


def delete_pantry_item(cn, account: int, ma_nguyen_lieu: str) -> dict:
    p = t("TuLanhSinhVien")
    cn.execute(p.delete().where(p.c.maTaiKhoan == account, p.c.maNguyenLieu == ma_nguyen_lieu))
    return {"items": list_pantry(cn, account), "message": "Đã xóa nguyên liệu khỏi Tủ lạnh."}


def pantry_ingredient_ids(cn, account: int) -> set[str]:
    p = t("TuLanhSinhVien")
    return set(
        cn.execute(sa.select(p.c.maNguyenLieu).where(p.c.maTaiKhoan == account)).scalars()
    )


def list_favorites(cn, account: int) -> list[int]:
    f = t("MonYeuThich")
    return list(
        cn.execute(
            sa.select(f.c.maMon).where(f.c.maTaiKhoan == account).order_by(f.c.ngayTao.desc())
        ).scalars()
    )


def toggle_favorite(cn, account: int, ma_mon: int) -> dict:
    dish = cn.execute(
        sa.select(t("MonAn").c.maMon).where(t("MonAn").c.maMon == ma_mon)
    ).one_or_none()
    if dish is None:
        raise auth.AuthError(404, "DISH_NOT_FOUND", "Không tìm thấy món ăn.")
    f = t("MonYeuThich")
    existing = cn.execute(
        sa.select(f.c.maMon).where(f.c.maTaiKhoan == account, f.c.maMon == ma_mon)
    ).one_or_none()
    if existing is None:
        cn.execute(
            f.insert().values(maTaiKhoan=account, maMon=ma_mon, ngayTao=auth.utcnow())
        )
        added = True
        msg = "Đã thêm vào món yêu thích!"
    else:
        cn.execute(f.delete().where(f.c.maTaiKhoan == account, f.c.maMon == ma_mon))
        added = False
        msg = "Đã bỏ khỏi món yêu thích."
    return {"maMon": ma_mon, "favorite": added, "favorites": list_favorites(cn, account), "message": msg}


def consume_meal_from_pantry(cn, account: int, dish_ids: list[int], servings: int = 1) -> dict:
    """Deduct ingredients of cooked dishes from student's TuLanhSinhVien inventory."""
    clean_ids = [int(d) for d in dish_ids if d]
    if not clean_ids:
        return {"consumedCount": 0, "consumedNames": [], "items": list_pantry(cn, account), "message": "Bữa ăn chưa có món để trừ nguyên liệu trong tủ lạnh."}

    p, pbm, tp, nl = t("TuLanhSinhVien"), t("PhienBanMon"), t("CongThucNguyenLieu"), t("NguyenLieu")
    pantry_rows = cn.execute(
        sa.select(p.c.maNguyenLieu, p.c.soLuong, p.c.maDonVi, nl.c.tenNguyenLieu, nl.c.maDonViChuan)
        .select_from(p.join(nl, nl.c.maNguyenLieu == p.c.maNguyenLieu))
        .where(p.c.maTaiKhoan == account)
    ).mappings().all()
    if not pantry_rows:
        return {"consumedCount": 0, "consumedNames": [], "items": [], "message": "Tủ lạnh đang trống, không có nguyên liệu cần trừ."}

    pantry_map = {r["maNguyenLieu"]: r for r in pantry_rows}
    ing_rows = cn.execute(
        sa.select(tp.c.maNguyenLieu, sa.func.sum(tp.c.soLuong).label("tongLuong"))
        .select_from(tp.join(pbm, pbm.c.maPhienBan == tp.c.maPhienBan))
        .where(pbm.c.maMon.in_(clean_ids), pbm.c.trangThaiPhienBan == "HIEU_LUC")
        .group_by(tp.c.maNguyenLieu)
    ).mappings().all()

    consumed_names: list[str] = []
    now = auth.utcnow()
    mult = Decimal(max(1, int(servings or 1)))
    for ir in ing_rows:
        mid = ir["maNguyenLieu"]
        pr = pantry_map.get(mid)
        if not pr:
            continue
        consumed_names.append(pr["tenNguyenLieu"])
        if pr["soLuong"] is None:
            # No explicit quantity tracked; remove item after cooking so it doesn't stay stale
            cn.execute(p.delete().where(p.c.maTaiKhoan == account, p.c.maNguyenLieu == mid))
        else:
            used = Decimal(str(ir["tongLuong"] or 0)) * mult
            rem = Decimal(str(pr["soLuong"])) - used
            if rem <= Decimal("0.001"):
                cn.execute(p.delete().where(p.c.maTaiKhoan == account, p.c.maNguyenLieu == mid))
            else:
                cn.execute(
                    p.update()
                    .where(p.c.maTaiKhoan == account, p.c.maNguyenLieu == mid)
                    .values(soLuong=rem, ngayCapNhat=now)
                )

    items = list_pantry(cn, account)
    if not consumed_names:
        return {"consumedCount": 0, "consumedNames": [], "items": items, "message": "Các món trong bữa này không trùng nguyên liệu nào đang có trong tủ lạnh."}
    return {
        "consumedCount": len(consumed_names),
        "consumedNames": consumed_names,
        "items": items,
        "message": f"Đã trừ {len(consumed_names)} nguyên liệu khỏi tủ lạnh ({', '.join(consumed_names[:3])}{'…' if len(consumed_names) > 3 else ''}).",
    }


def saved_meal_pantry_items(cn, account, meal_id):
    meal, plan, leaf = (t(name) for name in ("BuaAn", "ThucDon", "NguyenLieuKeHoach"))
    saved = cn.execute(
        sa.select(meal.c.daNau)
        .join(plan, plan.c.maThucDon == meal.c.maThucDon)
        .where(meal.c.maBuaAn == meal_id, plan.c.maTaiKhoan == account)
    ).first()
    if saved is None:
        raise auth.AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
    if not saved.daNau:
        raise auth.AuthError(409, "MEAL_NOT_COOKED", "Hãy đánh dấu bữa đã nấu trước khi ghi đồ đã hết.")
    codes = set(cn.execute(
        sa.select(leaf.c.maNguyenLieu).where(leaf.c.maBuaAn == meal_id)
    ).scalars())
    return [
        {key: item[key] for key in ("maNguyenLieu", "tenNguyenLieu")}
        for item in list_pantry(cn, account) if item["maNguyenLieu"] in codes
    ]


def mark_saved_meal_items_empty(cn, account, meal_id, ingredient_codes):
    menus.lock_account(cn, account, True)
    allowed = {item["maNguyenLieu"] for item in saved_meal_pantry_items(cn, account, meal_id)}
    selected = allowed.intersection(ingredient_codes)
    stock = t("TuLanhSinhVien")
    if selected:
        cn.execute(stock.delete().where(
            stock.c.maTaiKhoan == account, stock.c.maNguyenLieu.in_(selected)
        ))
    return {
        "removedCount": len(selected),
        "message": f"Đã đánh dấu hết {len(selected)} nguyên liệu." if selected else "Không còn nguyên liệu đã chọn trong tủ lạnh.",
    }


def snapshot_use(lines, stock_unit, stock_symbol, conversions):
    total = Fraction()
    for line in lines:
        source_symbol = line["kyHieuDonViChot"]
        amount = Fraction(line["soLuongChot"])
        if source_symbol != stock_symbol:
            factors = {factor for _, symbol, factor in conversions if symbol == source_symbol}
            target = next((factor for unit, _, factor in conversions if unit == stock_unit), None)
            if len(factors) != 1 or target is None or target <= 0 or min(factors) <= 0:
                return None
            amount *= Fraction(factors.pop()) / Fraction(target)
        total += amount
    return total


def consume_saved_meal(cn, account, meal_id):
    """Set cooked and deduct the saved meal once in the caller's transaction."""
    menus.lock_account(cn, account, True)
    meal, plan, leaf = (t(name) for name in ("BuaAn", "ThucDon", "NguyenLieuKeHoach"))
    saved = cn.execute(
        sa.select(meal.c.daNau)
        .join(plan, plan.c.maThucDon == meal.c.maThucDon)
        .where(meal.c.maBuaAn == meal_id, plan.c.maTaiKhoan == account)
    ).first()
    if saved is None:
        raise auth.AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
    if saved.daNau:
        return {"consumedCount": 0, "skipped": [], "message": "Bữa này đã được đánh dấu đã nấu."}

    by_ingredient = defaultdict(list)
    for row in cn.execute(sa.select(leaf).where(leaf.c.maBuaAn == meal_id)).mappings():
        by_ingredient[row["maNguyenLieu"]].append(row)
    if not by_ingredient:
        raise auth.AuthError(409, "INCOMPLETE_PLAN_SNAPSHOT", "Bữa đã lưu thiếu định lượng nguyên liệu.")

    pantry, unit, ingredient, conversion = (
        t(name) for name in ("TuLanhSinhVien", "DonVi", "NguyenLieu", "NguyenLieuDonVi")
    )
    stock = cn.execute(
        sa.select(pantry, unit.c.kyHieu, ingredient.c.tenNguyenLieu)
        .select_from(pantry.join(ingredient, ingredient.c.maNguyenLieu == pantry.c.maNguyenLieu)
                     .outerjoin(unit, unit.c.maDonVi == pantry.c.maDonVi))
        .where(pantry.c.maTaiKhoan == account, pantry.c.maNguyenLieu.in_(by_ingredient))
        .with_hint(pantry, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    ).mappings().all()
    factors = defaultdict(list)
    for code, unit_id, symbol, factor in cn.execute(
        sa.select(conversion.c.maNguyenLieu, conversion.c.maDonVi, unit.c.kyHieu, conversion.c.heSoQuyDoi)
        .join(unit, unit.c.maDonVi == conversion.c.maDonVi)
        .where(conversion.c.maNguyenLieu.in_(by_ingredient))
    ):
        factors[code].append((unit_id, symbol, factor))

    consumed = 0
    skipped = []
    for item in stock:
        code = item["maNguyenLieu"]
        name = item["tenNguyenLieu"]
        if item["soLuong"] is None or item["maDonVi"] is None:
            skipped.append({"name": name, "reason": "Chưa có số lượng hoặc đơn vị tồn"})
            continue
        used = snapshot_use(by_ingredient[code], item["maDonVi"], item["kyHieu"], factors[code])
        if used is None:
            skipped.append({"name": name, "reason": "Thiếu hệ số quy đổi đáng tin cậy"})
            continue
        remainder = Fraction(item["soLuong"]) - used
        milli = remainder * 1000
        if remainder > 0 and milli.denominator != 1:
            skipped.append({"name": name, "reason": "Số lượng còn lại vượt độ chính xác lưu kho"})
            continue
        key = (pantry.c.maTaiKhoan == account, pantry.c.maNguyenLieu == code)
        if remainder <= 0:
            cn.execute(pantry.delete().where(*key))
        else:
            cn.execute(
                pantry.update().where(*key).values(
                    soLuong=Decimal(milli.numerator) / 1000, ngayCapNhat=auth.utcnow()
                )
            )
        consumed += 1
    cn.execute(meal.update().where(meal.c.maBuaAn == meal_id).values(daNau=True))
    message = f"Đã đánh dấu đã nấu và cập nhật {consumed} nguyên liệu trong tủ lạnh."
    if skipped:
        message += " Giữ nguyên: " + "; ".join(f"{item['name']} ({item['reason']})" for item in skipped) + "."
    return {"consumedCount": consumed, "skipped": skipped, "message": message}


BASIC_PANTRY_KEYWORDS = (
    "gạo",
    "muối",
    "đường",
    "nước mắm",
    "dầu ăn",
    "hạt nêm",
    "nước tương",
    "tiêu",
    "tỏi",
    "hành",
)


def seed_basic_pantry(cn, account: int) -> dict:
    """One-tap add common household staples/seasonings to student's TuLanhSinhVien."""
    nl, p = t("NguyenLieu"), t("TuLanhSinhVien")
    existing = set(
        cn.execute(sa.select(p.c.maNguyenLieu).where(p.c.maTaiKhoan == account)).scalars()
    )
    all_ings = cn.execute(
        sa.select(nl.c.maNguyenLieu, nl.c.tenNguyenLieu).where(nl.c.trangThai == "DANG_SU_DUNG")
    ).mappings().all()
    now = auth.utcnow()
    added_names: list[str] = []
    for ing in all_ings:
        mid = ing["maNguyenLieu"]
        if mid in existing:
            continue
        name_l = (ing["tenNguyenLieu"] or "").lower()
        if any(kw in name_l for kw in BASIC_PANTRY_KEYWORDS):
            cn.execute(
                p.insert().values(
                    maTaiKhoan=account,
                    maNguyenLieu=mid,
                    soLuong=None,
                    maDonVi=None,
                    ghiChu="Gia vị & đồ cơ bản sẵn có",
                    ngayCapNhat=now,
                )
            )
            added_names.append(ing["tenNguyenLieu"])
            existing.add(mid)
    return {
        "addedCount": len(added_names),
        "addedNames": added_names,
        "items": list_pantry(cn, account),
        "message": (
            f"Đã đánh dấu sẵn {len(added_names)} gia vị & gạo cơ bản trong tủ lạnh!"
            if added_names
            else "Các gia vị & gạo cơ bản đều đã có sẵn trong tủ lạnh của bạn."
        ),
    }
