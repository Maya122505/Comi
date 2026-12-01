"""UC5 read-only totals; frozen plan estimates and current recorded batch actuals."""

import calendar
import datetime as dt
from decimal import Decimal

import sqlalchemy as sa

from backend.app.services import auth, menus
from backend.app.services.profile import table as t


def money(value):
    return str(value) if value is not None else None


def batches(cn, account, *, plan_id=None, first=None, last=None):
    batch, plan, ing = (t(n) for n in ("DotMua", "ThucDon", "NguyenLieuKeHoach"))
    cost = (
        sa.select(sa.func.sum(ing.c.thanhTienChot))
        .select_from(ing.join(t("BuaAn"), t("BuaAn").c.maBuaAn == ing.c.maBuaAn))
        .where(t("BuaAn").c.maDotMua == batch.c.maDotMua)
        .correlate(batch)
        .scalar_subquery()
    )
    stmt = (
        sa.select(batch, cost.label("estimate"))
        .join(plan, plan.c.maThucDon == batch.c.maThucDon)
        .where(plan.c.maTaiKhoan == account)
    )
    if plan_id is not None:
        stmt = stmt.where(batch.c.maThucDon == plan_id)
    else:
        stmt = stmt.where(
            batch.c.tongThucChi.is_not(None),
            batch.c.ngayMuaThucTe >= first,
            batch.c.ngayMuaThucTe <= last,
        )
    rows = cn.execute(stmt.order_by(batch.c.ngayMuaThucTe, batch.c.maDotMua)).mappings().all()
    if any(r["estimate"] is None for r in rows):
        raise auth.AuthError(
            409, "STATISTICS_SOURCE_MISSING", "Đợt mua thiếu dữ liệu dự toán lịch sử."
        )
    return [
        dict(
            maDotMua=r["maDotMua"],
            tenDot=r["tenDot"],
            ngayMuaThucTe=str(r["ngayMuaThucTe"]) if r["ngayMuaThucTe"] else None,
            tongDuToan=money(r["estimate"]),
            tongThucChi=money(r["tongThucChi"]),
        )
        for r in rows
    ]


def recorded_total(rows):
    amounts = [Decimal(r["tongThucChi"]) for r in rows if r["tongThucChi"] is not None]
    return sum(amounts, Decimal(0)) if amounts else None


def week(cn, account, start):
    menus.lock_account(cn, account)
    start = menus.week_start(start)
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
    end = start + dt.timedelta(days=6)
    eat_out_tbl = t("BuaAnNgoai")
    eat_out_rows = (
        cn.execute(
            sa.select(eat_out_tbl)
            .where(
                eat_out_tbl.c.maTaiKhoan == account,
                eat_out_tbl.c.ngayAn >= start,
                eat_out_tbl.c.ngayAn <= end,
            )
            .order_by(eat_out_tbl.c.ngayAn, eat_out_tbl.c.loaiBua)
        )
        .mappings()
        .all()
    )
    eat_out_total = sum((Decimal(r["chiPhi"]) for r in eat_out_rows), Decimal(0))
    eat_out_list = [
        dict(
            ngayAn=str(r["ngayAn"]),
            loaiBua=r["loaiBua"],
            chiPhi=money(r["chiPhi"]),
            ghiChu=r["ghiChu"],
        )
        for r in eat_out_rows
    ]
    result = dict(
        mode="week",
        start=str(start),
        end=str(end),
        plan=None,
        batches=[],
        eatOutMeals=eat_out_list,
        cookedMeals=0,
        tongThucChi=None,
        tongAnNgoai=money(eat_out_total),
        chenhLech=None,
        recordedBatches=0,
        totalBatches=0,
        unallocatedMeals=0,
    )
    if plan is None:
        return result
    leaf, meal = (t(n) for n in ("NguyenLieuKeHoach", "BuaAn"))
    estimate = cn.scalar(
        sa.select(sa.func.sum(leaf.c.thanhTienChot))
        .select_from(leaf.join(meal, meal.c.maBuaAn == leaf.c.maBuaAn))
        .where(meal.c.maThucDon == plan["maThucDon"])
    )
    if estimate is None:
        raise auth.AuthError(
            409, "STATISTICS_SOURCE_MISSING", "Kế hoạch thiếu dữ liệu dự toán lịch sử."
        )
    rows = batches(cn, account, plan_id=plan["maThucDon"])
    total = recorded_total(rows)
    unallocated = cn.scalar(
        sa.select(sa.func.count())
        .select_from(meal)
        .where(
            meal.c.maThucDon == plan["maThucDon"],
            meal.c.maDotMua.is_(None),
        )
    )
    cooked_count = cn.scalar(
        sa.select(sa.func.count())
        .select_from(meal)
        .where(meal.c.maThucDon == plan["maThucDon"])
    )
    result.update(
        plan=dict(
            maThucDon=plan["maThucDon"],
            nganSachChot=money(plan["nganSachChot"]),
            tongDuToan=money(estimate),
        ),
        batches=rows,
        cookedMeals=cooked_count or 0,
        tongThucChi=money(total),
        chenhLech=money(plan["nganSachChot"] - total) if total is not None else None,
        recordedBatches=sum(r["tongThucChi"] is not None for r in rows),
        totalBatches=len(rows),
        unallocatedMeals=unallocated,
    )
    return result


def month(cn, account, selected=None):
    menus.lock_account(cn, account)
    selected = (
        selected or dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date().isoformat()[:7]
    )
    try:
        first = dt.date.fromisoformat(selected + "-01")
        if first.isoformat()[:7] != selected:
            raise ValueError
        last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
    except (ValueError, TypeError):
        raise auth.AuthError(422, "INVALID_MONTH", "Tháng phải có dạng YYYY-MM hợp lệ.") from None
    rows = batches(cn, account, first=first, last=last)
    days = {}
    for row in rows:
        days[row["ngayMuaThucTe"]] = days.get(row["ngayMuaThucTe"], Decimal(0)) + Decimal(
            row["tongThucChi"]
        )
    eat_out_tbl = t("BuaAnNgoai")
    eat_out_rows = (
        cn.execute(
            sa.select(eat_out_tbl)
            .where(
                eat_out_tbl.c.maTaiKhoan == account,
                eat_out_tbl.c.ngayAn >= first,
                eat_out_tbl.c.ngayAn <= last,
            )
            .order_by(eat_out_tbl.c.ngayAn, eat_out_tbl.c.loaiBua)
        )
        .mappings()
        .all()
    )
    eat_out_total = sum((Decimal(r["chiPhi"]) for r in eat_out_rows), Decimal(0))
    return dict(
        mode="month",
        month=selected,
        tongThucChi=money(recorded_total(rows)),
        tongAnNgoai=money(eat_out_total),
        eatOutMeals=[
            dict(
                ngayAn=str(r["ngayAn"]),
                loaiBua=r["loaiBua"],
                chiPhi=money(r["chiPhi"]),
                ghiChu=r["ghiChu"],
            )
            for r in eat_out_rows
        ],
        batches=rows,
        days=[dict(date=day, tongThucChi=money(amount)) for day, amount in sorted(days.items())],
    )
