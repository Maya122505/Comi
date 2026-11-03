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
    batch, plan, ing = (t(n) for n in ("DotMua", "ThucDon", "NguyenLieuDot"))
    cost = (
        sa.select(sa.func.sum(ing.c.thanhTienDuKien))
        .where(ing.c.maDotMua == batch.c.maDotMua)
        .correlate(batch)
        .scalar_subquery()
    )
    stmt = (
        sa.select(batch, cost.label("estimate"))
        .join(plan, plan.c.maThucDon == batch.c.maThucDon)
        .where(plan.c.maTaiKhoan == account, plan.c.trangThai == "DA_XAC_NHAN")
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
                t("ThucDon").c.trangThai == "DA_XAC_NHAN",
            )
        )
        .mappings()
        .one_or_none()
    )
    result = dict(
        mode="week",
        start=str(start),
        end=str(start + dt.timedelta(days=6)),
        plan=None,
        batches=[],
        tongThucChi=None,
        chenhLech=None,
        recordedBatches=0,
        totalBatches=0,
        unallocatedMeals=0,
    )
    if plan is None:
        return result
    leaf, item, meal = (t(n) for n in ("NguyenLieuKeHoach", "MonTrongBua", "BuaAn"))
    estimate = cn.scalar(
        sa.select(sa.func.sum(leaf.c.thanhTienChot))
        .select_from(
            leaf.join(item, item.c.maMonTrongBua == leaf.c.maMonTrongBua).join(
                meal, meal.c.maBuaAn == item.c.maBuaAn
            )
        )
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
            ~sa.exists(sa.select(1).where(t("BuaTrongDot").c.maBuaAn == meal.c.maBuaAn)),
        )
    )
    result.update(
        plan=dict(
            maThucDon=plan["maThucDon"],
            nganSachChot=money(plan["nganSachChot"]),
            tongDuToan=money(estimate),
        ),
        batches=rows,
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
    return dict(
        mode="month",
        month=selected,
        tongThucChi=money(recorded_total(rows)),
        batches=rows,
        days=[dict(date=day, tongThucChi=money(amount)) for day, amount in sorted(days.items())],
    )
