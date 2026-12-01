"""UC8 aggregates; approved current-state cohorts, no individual student data."""

import base64
import datetime as dt
import hashlib
import hmac
import json
import secrets

import sqlalchemy as sa

from backend.app.services import auth
from backend.app.services.profile import table as t
from backend.app.services.shopping import VIETNAM_TIMEZONE

KEY = secrets.token_bytes(32)  # Process-local, independent from planning/auth secrets.


def _period_bounds(period: str, year: int | None, month: int | None):
    now_vn = dt.datetime.now(dt.timezone.utc).astimezone(VIETNAM_TIMEZONE)
    y = year if year is not None else now_vn.year
    m = month if month is not None else now_vn.month
    if period not in ("all", "month", "year"):
        raise auth.AuthError(422, "INVALID_REPORT_PERIOD", "Kỳ báo cáo không hợp lệ.")
    if y < 2020 or y > 2100:
        raise auth.AuthError(422, "INVALID_REPORT_YEAR", "Năm báo cáo không hợp lệ.")
    if period == "month":
        if m < 1 or m > 12:
            raise auth.AuthError(422, "INVALID_REPORT_MONTH", "Tháng báo cáo không hợp lệ.")
        start_d = dt.date(y, m, 1)
        end_d = dt.date(y + 1, 1, 1) if m == 12 else dt.date(y, m + 1, 1)
        return "MONTH", f"Tháng {m:02d}/{y}", y, m, start_d, end_d
    if period == "year":
        return "YEAR", f"Năm {y}", y, None, dt.date(y, 1, 1), dt.date(y + 1, 1, 1)
    return "ALL_TIME", "Toàn thời gian", y, None, None, None


def _build_chart_series(cn, plan, eat_out_tbl, period, eff_year, start_d, end_d):
    plan_rows = cn.execute(
        sa.select(plan.c.ngayBatDauTuan, plan.c.nganSachChot).where(
            *([plan.c.ngayBatDauTuan >= start_d, plan.c.ngayBatDauTuan < end_d] if start_d else [])
        )
    ).mappings().all()
    eat_rows = cn.execute(
        sa.select(eat_out_tbl.c.ngayAn, eat_out_tbl.c.chiPhi).where(
            *([eat_out_tbl.c.ngayAn >= start_d, eat_out_tbl.c.ngayAn < end_d] if start_d else [])
        )
    ).mappings().all()

    if period == "month":
        buckets = [
            dict(key=i, label=f"Tuần {i}", gmv=0, eatOut=0, plans=0)
            for i in range(1, 5)
        ]
        for r in plan_rows:
            d = r["ngayBatDauTuan"]
            idx = min(3, (d.day - 1) // 7)
            buckets[idx]["gmv"] += int(float(r["nganSachChot"] or 0))
            buckets[idx]["plans"] += 1
        for r in eat_rows:
            d = r["ngayAn"]
            idx = min(3, (d.day - 1) // 7)
            buckets[idx]["eatOut"] += int(float(r["chiPhi"] or 0))
        return buckets

    if period == "year":
        buckets = [
            dict(key=m, label=f"T{m}", gmv=0, eatOut=0, plans=0)
            for m in range(1, 13)
        ]
        for r in plan_rows:
            m = r["ngayBatDauTuan"].month
            buckets[m - 1]["gmv"] += int(float(r["nganSachChot"] or 0))
            buckets[m - 1]["plans"] += 1
        for r in eat_rows:
            m = r["ngayAn"].month
            buckets[m - 1]["eatOut"] += int(float(r["chiPhi"] or 0))
        return buckets

    # period == "all": group chronologically by YYYY-MM (up to last 12 months with data)
    by_ym = {}
    for r in plan_rows:
        d = r["ngayBatDauTuan"]
        ym = (d.year, d.month)
        b = by_ym.setdefault(ym, dict(label=f"T{d.month}/{d.year}", gmv=0, eatOut=0, plans=0))
        b["gmv"] += int(float(r["nganSachChot"] or 0))
        b["plans"] += 1
    for r in eat_rows:
        d = r["ngayAn"]
        ym = (d.year, d.month)
        b = by_ym.setdefault(ym, dict(label=f"T{d.month}/{d.year}", gmv=0, eatOut=0, plans=0))
        b["eatOut"] += int(float(r["chiPhi"] or 0))
    return [by_ym[k] for k in sorted(by_ym)[-12:]]


def _build_group_spending(cn, plan_ing, meal_tbl, meal_filters):
    ing_tbl = t("NguyenLieu")
    grp_tbl = t("NhomNguyenLieu")
    joined = (
        plan_ing.join(ing_tbl, ing_tbl.c.maNguyenLieu == plan_ing.c.maNguyenLieu)
        .join(grp_tbl, grp_tbl.c.maNhom == ing_tbl.c.maNhom)
    )
    if meal_filters:
        joined = joined.join(meal_tbl, meal_tbl.c.maBuaAn == plan_ing.c.maBuaAn)
    stmt = (
        sa.select(
            grp_tbl.c.tenNhom,
            sa.func.coalesce(sa.func.sum(plan_ing.c.thanhTienChot), 0).label("totalMoney"),
        )
        .select_from(joined)
        .where(*meal_filters)
        .group_by(grp_tbl.c.tenNhom)
        .order_by(sa.desc("totalMoney"))
    )
    return [
        dict(name=str(r["tenNhom"]), amount=int(float(r["totalMoney"] or 0)))
        for r in cn.execute(stmt).mappings()
        if int(float(r["totalMoney"] or 0)) > 0
    ]


def generate(cn, account, period: str = "all", year: int | None = None, month: int | None = None):
    scope, scope_label, eff_year, eff_month, start_d, end_d = _period_bounds(period, year, month)
    student, plan, proposal, version, dish = [
        t(n) for n in ("TaiKhoan", "ThucDon", "DeXuatMon", "PhienBanMon", "MonAn")
    ]
    counts = dict(CHO_DUYET=0, CONG_KHAI=0, TU_CHOI=0, NGUNG_PHUC_VU=0)
    for row in cn.execute(
        sa.select(proposal.c.trangThaiDuyet, dish.c.trangThai).select_from(
            proposal.outerjoin(
                version, version.c.maPhienBan == proposal.c.maPhienBanSauDuyet
            ).outerjoin(dish, dish.c.maMon == version.c.maMon)
        )
    ).mappings():
        state = row["trangThai"] if row["trangThaiDuyet"] == "DA_DUYET" else row["trangThaiDuyet"]
        if state not in counts:
            raise auth.AuthError(409, "REPORT_SOURCE_INVALID", "Dữ liệu đề xuất không hợp lệ.")
        counts[state] += 1

    plan_filters = []
    meal_tbl = t("BuaAn")
    meal_filters = []
    eat_out_tbl = t("BuaAnNgoai")
    eat_out_filters = []
    student_filters = [student.c.vaiTro == auth.STUDENT]
    if start_d is not None and end_d is not None:
        plan_filters.extend([plan.c.ngayBatDauTuan >= start_d, plan.c.ngayBatDauTuan < end_d])
        meal_filters.extend([meal_tbl.c.ngayAn >= start_d, meal_tbl.c.ngayAn < end_d])
        eat_out_filters.extend([eat_out_tbl.c.ngayAn >= start_d, eat_out_tbl.c.ngayAn < end_d])
        start_dt = dt.datetime.combine(start_d, dt.time.min)
        end_dt = dt.datetime.combine(end_d, dt.time.min)
        student_filters.extend([student.c.ngayTao >= start_dt, student.c.ngayTao < end_dt])

    # Real commercial & platform growth metrics computed directly from database
    total_gmv = float(
        cn.scalar(sa.select(sa.func.coalesce(sa.func.sum(plan.c.nganSachChot), 0)).select_from(plan).where(*plan_filters))
        or 0
    )
    if start_d is not None:
        avg_budget = float(
            cn.scalar(sa.select(sa.func.coalesce(sa.func.avg(plan.c.nganSachChot), 0)).select_from(plan).where(*plan_filters))
            or 0
        )
    else:
        avg_budget = float(
            cn.scalar(sa.select(sa.func.coalesce(sa.func.avg(t("HoSoAnUong").c.nganSachTuan), 0)).select_from(t("HoSoAnUong")))
            or 0
        )
    total_meals = int(
        cn.scalar(sa.select(sa.func.count()).select_from(meal_tbl).where(*meal_filters)) or 0
    )
    batch_meals = int(
        cn.scalar(
            sa.select(sa.func.count())
            .select_from(meal_tbl)
            .where(meal_tbl.c.heSoNauGop > 1, *meal_filters)
        )
        or 0
    )
    eat_out_meals = int(
        cn.scalar(sa.select(sa.func.count()).select_from(eat_out_tbl).where(*eat_out_filters)) or 0
    )
    eat_out_gmv = float(
        cn.scalar(
            sa.select(sa.func.coalesce(sa.func.sum(eat_out_tbl.c.chiPhi), 0))
            .select_from(eat_out_tbl)
            .where(*eat_out_filters)
        )
        or 0
    )
    active_dishes = int(cn.scalar(sa.select(sa.func.count()).select_from(dish).where(dish.c.trangThai == "CONG_KHAI")) or 0)
    rice_cooker_dishes = int(
        cn.scalar(
            sa.select(sa.func.count(sa.distinct(dish.c.maMon)))
            .select_from(dish.join(version, version.c.maMon == dish.c.maMon))
            .where(
                dish.c.trangThai == "CONG_KHAI",
                version.c.trangThaiPhienBan == "HIEU_LUC",
                version.c.loaiMon.in_(["KHO", "LUOC_HAP", "CANH", "MON_TINH_BOT"]),
            )
        )
        or 0
    )

    # Top ingredients by total planned spending (actual grocery demand aggregation)
    plan_ing = t("NguyenLieuKeHoach")
    ing_stmt = sa.select(
        plan_ing.c.tenNguyenLieuChot,
        plan_ing.c.kyHieuDonViChot,
        sa.func.sum(plan_ing.c.soLuongChot).label("totalQty"),
        sa.func.sum(plan_ing.c.thanhTienChot).label("totalMoney"),
    )
    if meal_filters:
        ing_stmt = ing_stmt.select_from(
            plan_ing.join(meal_tbl, meal_tbl.c.maBuaAn == plan_ing.c.maBuaAn)
        ).where(*meal_filters)
    top_ingredients = [
        dict(
            name=str(r["tenNguyenLieuChot"]),
            unit=str(r["kyHieuDonViChot"]),
            quantity=round(float(r["totalQty"] or 0), 2),
            amount=int(float(r["totalMoney"] or 0)),
        )
        for r in cn.execute(
            ing_stmt.group_by(plan_ing.c.tenNguyenLieuChot, plan_ing.c.kyHieuDonViChot)
            .order_by(sa.desc("totalMoney"))
            .limit(5)
        ).mappings()
    ]

    chart_series = _build_chart_series(cn, plan, eat_out_tbl, period, eff_year, start_d, end_d)
    group_spending = _build_group_spending(cn, plan_ing, meal_tbl, meal_filters)

    # Phase 3: Student-segment & recommendation optimization insights
    prof_t = t("HoSoAnUong")
    prof_rows = cn.execute(
        sa.select(prof_t.c.maHoSo, prof_t.c.nganSachTuan, prof_t.c.cheDoAn, prof_t.c.soNguoiAn)
    ).mappings().all()
    budget_seg = {"< 400k": 0, "400k – 700k": 0, "> 700k": 0, "Chưa thiết lập": 0}
    diet_dist = {"Ăn bình thường": 0, "Ăn chay trường": 0, "Ăn chay linh hoạt": 0, "Chưa thiết lập": 0}
    household_seg = {"1 người (ở riêng)": 0, "2+ người (nấu chung)": 0}
    diet_map = {"AN_MAN": "Ăn bình thường", "CHAY_TRUONG": "Ăn chay trường", "CHAY_LINH_HOAT": "Ăn chay linh hoạt"}
    for pr in prof_rows:
        b = pr["nganSachTuan"]
        if b is None:
            budget_seg["Chưa thiết lập"] += 1
        elif b < 400000:
            budget_seg["< 400k"] += 1
        elif b <= 700000:
            budget_seg["400k – 700k"] += 1
        else:
            budget_seg["> 700k"] += 1
        diet_dist[diet_map.get(pr["cheDoAn"], "Chưa thiết lập")] += 1
        if (pr["soNguoiAn"] or 1) <= 1:
            household_seg["1 người (ở riêng)"] += 1
        else:
            household_seg["2+ người (nấu chung)"] += 1

    hdc, dc = t("HoSoDungCu"), t("DungCu")
    top_tools = [
        {"name": r["tenDungCu"], "count": int(r["cnt"])}
        for r in cn.execute(
            sa.select(dc.c.tenDungCu, sa.func.count().label("cnt"))
            .select_from(hdc.join(dc, dc.c.maDungCu == hdc.c.maDungCu))
            .group_by(dc.c.tenDungCu)
            .order_by(sa.desc("cnt"))
            .limit(5)
        ).mappings().all()
    ]
    tl = t("TuLanhSinhVien")
    nl_t = t("NguyenLieu")
    pantry_users = cn.scalar(sa.select(sa.func.count(sa.distinct(tl.c.maTaiKhoan)))) or 0
    pantry_items_total = cn.scalar(sa.select(sa.func.count()).select_from(tl)) or 0
    top_pantry_ings = [
        {"name": r["tenNguyenLieu"], "count": int(r["cnt"])}
        for r in cn.execute(
            sa.select(nl_t.c.tenNguyenLieu, sa.func.count().label("cnt"))
            .select_from(tl.join(nl_t, nl_t.c.maNguyenLieu == tl.c.maNguyenLieu))
            .group_by(nl_t.c.tenNguyenLieu)
            .order_by(sa.desc("cnt"))
            .limit(5)
        ).mappings().all()
    ]

    myt, ma, pbm = t("MonYeuThich"), t("MonAn"), t("PhienBanMon")
    top_favorites = [
        {"name": r["tenMon"], "count": int(r["cnt"])}
        for r in cn.execute(
            sa.select(pbm.c.tenMon, sa.func.count().label("cnt"))
            .select_from(
                myt.join(ma, ma.c.maMon == myt.c.maMon).join(
                    pbm, sa.and_(pbm.c.maMon == ma.c.maMon, pbm.c.trangThaiPhienBan == "HIEU_LUC")
                )
            )
            .group_by(pbm.c.tenMon)
            .order_by(sa.desc("cnt"))
            .limit(5)
        ).mappings().all()
    ]
    mtb = t("MonTrongBua")
    top_planned = [
        {"name": r["tenMon"], "count": int(r["cnt"])}
        for r in cn.execute(
            sa.select(pbm.c.tenMon, sa.func.count().label("cnt"))
            .select_from(mtb.join(pbm, pbm.c.maPhienBan == mtb.c.maPhienBan))
            .group_by(pbm.c.tenMon)
            .order_by(sa.desc("cnt"))
            .limit(5)
        ).mappings().all()
    ]
    nld, ba, nlk = t("NguyenLieuDot"), t("BuaAn"), t("NguyenLieuKeHoach")
    pantry_saved_items = int(
        cn.scalar(sa.select(sa.func.count()).select_from(nld).where(nld.c.daCoSan == sa.true())) or 0
    )
    pantry_savings_total = int(
        round(
            float(
                cn.scalar(
                    sa.select(sa.func.coalesce(sa.func.sum(nlk.c.thanhTienChot), 0))
                    .select_from(
                        nld.join(ba, ba.c.maDotMua == nld.c.maDotMua).join(
                            nlk,
                            sa.and_(
                                nlk.c.maBuaAn == ba.c.maBuaAn,
                                nlk.c.maNguyenLieu == nld.c.maNguyenLieu,
                            ),
                        )
                    )
                    .where(nld.c.daCoSan == sa.true())
                )
                or 0
            )
        )
    )

    report = dict(
        scope=scope,
        scopeLabel=scope_label,
        period=period,
        year=eff_year,
        month=eff_month,
        generatedAt=dt.datetime.now(dt.timezone.utc).astimezone(VIETNAM_TIMEZONE).isoformat(),
        students=cn.scalar(
            sa.select(sa.func.count()).select_from(student).where(*student_filters)
        ) or 0,
        plans=cn.scalar(sa.select(sa.func.count()).select_from(plan).where(*plan_filters)) or 0,
        proposals=counts,
        proposalTotal=sum(counts.values()),
        commercial=dict(
            totalBudgetGMV=total_gmv,
            avgWeeklyBudget=avg_budget,
            totalMeals=total_meals,
            batchMeals=batch_meals,
            eatOutMeals=eat_out_meals,
            eatOutGMV=eat_out_gmv,
            activeDishes=active_dishes,
            riceCookerDishes=rice_cooker_dishes,
            topIngredients=top_ingredients,
            chart=chart_series,
            groupSpending=group_spending,
        ),
        recommendationInsights=dict(
            budgetSegments=[{"label": k, "count": v} for k, v in budget_seg.items()],
            dietDistribution=[{"label": k, "count": v} for k, v in diet_dist.items()],
            householdSegments=[{"label": k, "count": v} for k, v in household_seg.items()],
            topTools=top_tools,
            pantryUsers=pantry_users,
            pantryItemsTotal=pantry_items_total,
            pantrySavedItems=pantry_saved_items,
            pantrySavingsTotal=pantry_savings_total,
            topPantryIngredients=top_pantry_ings,
            topFavorites=top_favorites,
            topPlannedDishes=top_planned,
        ),
    )
    payload = dict(account=account, report=report)
    body = (
        base64.urlsafe_b64encode(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        )
        .decode()
        .rstrip("=")
    )
    return report | {
        "exportToken": body + "." + hmac.new(KEY, body.encode(), hashlib.sha256).hexdigest()
    }


def export_snapshot(token, account):
    try:
        body, signature = token.split(".")
        if not hmac.compare_digest(
            signature, hmac.new(KEY, body.encode(), hashlib.sha256).hexdigest()
        ):
            raise ValueError
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if payload["account"] != account:
            raise auth.AuthError(
                403, "REPORT_OWNER", "Báo cáo không thuộc tài khoản quản trị hiện tại."
            )
        return payload["report"]
    except (ValueError, KeyError, TypeError, UnicodeError):
        raise auth.AuthError(
            409,
            "REPORT_TOKEN_INVALID",
            "Báo cáo không hợp lệ hoặc ứng dụng đã khởi động lại. Vui lòng xem báo cáo lại.",
        ) from None
