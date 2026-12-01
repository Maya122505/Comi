"""Rice accompaniment identities and per-meal snapshots, without schema changes."""

import copy
import json
from decimal import Decimal, localcontext
from pathlib import Path

from backend.app.services import auth, meal_time
from backend.app.services.db_integrity import frozen_line_cost
from backend.app.services.rice_quantity import grams_for_meal

CONFIG = Path(__file__).resolve().parents[1] / "data" / "rice-side.json"
STAPLE_TYPES = {"MON_TINH_BOT", "MON_NUOC"}


def has_staple(ctx, meal):
    return any(
        ctx["templates"][vid].get("loaiMon") in STAPLE_TYPES for vid in meal.get("versions", [])
    )


def identities():
    if not CONFIG.exists():
        return []
    return json.loads(CONFIG.read_text(encoding="utf8"))["dishes"]


def is_dish(identity):
    return identity in {r["maMon"] for r in identities()}


def amount(value):
    if value is None:
        return None
    try:
        grams_for_meal(value)
        return str(Decimal(value))
    except (ValueError, TypeError, ArithmeticError):
        raise auth.AuthError(
            422,
            "INVALID_RICE_AMOUNT",
            "Vui lòng nhập số lon gạo lớn hơn 0, tối đa 3 chữ số thập phân cho lượng gam quy đổi.",
        ) from None


def component(ctx, meal):
    tins = meal.get("riceTins")
    if tins is None or has_staple(ctx, meal):
        return None
    tins = Decimal(tins)
    grams = grams_for_meal(tins)
    choices = ctx.get("riceTemplates", {})
    vid = meal.get("riceVersion")
    if vid not in choices:
        raise auth.AuthError(
            409,
            "RICE_UNAVAILABLE",
            "Chưa đủ dữ liệu gạo hoặc dụng cụ nấu cơm. Cần nồi cơm điện, hoặc nồi và bếp; vui lòng kiểm tra hồ sơ.",
        )
    template = copy.deepcopy(choices[vid])
    if len(template["leaves"]) != 1:
        raise auth.AuthError(
            409,
            "RICE_UNAVAILABLE",
            "Công thức cơm kèm chưa hợp lệ. Vui lòng liên hệ quản trị viên.",
        )
    leaf = template["leaves"][0]
    try:
        with localcontext() as precision:
            precision.prec = 38
            leaf["soLuongChot"] = grams
            cost = frozen_line_cost(
                grams * leaf["heSoNguon"], leaf["donGiaChot"], leaf["heSoQuyDoiChot"]
            )
            leaf["thanhTienChot"] = Decimal(0) if leaf["maNguyenLieu"] in ctx.get("pantryIngredients", ()) else cost
    except (ValueError, ArithmeticError):
        raise auth.AuthError(
            422,
            "RICE_COST_RANGE",
            "Lượng gạo hoặc chi phí vượt miền lưu trữ. Vui lòng giảm số lon.",
        ) from None
    template["cost"] = leaf["thanhTienChot"]
    template["tins"] = format(tins.normalize(), "f")
    template["grams"] = format(grams.normalize(), "f")
    return template


def components(ctx, meal):
    result = [ctx["templates"][v] for v in meal["versions"]]
    rice = component(ctx, meal)
    return result + ([rice] if rice else [])


def cost(ctx, meal):
    rice = component(ctx, meal)
    return rice["cost"] if rice else Decimal(0)


def choose(ctx, pool, meal, limit, used, deadline_check):
    """Compare complete meal costs, including conditional rice, before reserving budget."""
    max_minutes = meal.get("maxMinutes")
    minutes = ctx.get("recipeMinutes", {})
    if meal.get("riceTins") is None:
        return meal_time.choose(pool, meal, limit, used, deadline_check, minutes, max_minutes)
    candidates = []
    wanted = meal.get("types") or [None] * meal["count"]
    available = {v.get("loaiMon") for v in pool} & STAPLE_TYPES
    for slot, request in enumerate(wanted):
        for kind in sorted(available):
            deadline_check()
            if request is not None and request != kind:
                continue
            types = list(wanted)
            types[slot] = kind
            result = meal_time.choose(
                pool, meal | {"types": types}, limit, used, deadline_check, minutes, max_minutes
            )
            if result is not None:
                candidates.append(result)
    error = None
    try:
        rice_cost = cost(ctx, meal | {"versions": []})
        rice_minutes = minutes.get(meal.get("riceVersion"))
        if max_minutes is None or rice_minutes is not None:
            result = meal_time.choose(
                [v for v in pool if v.get("loaiMon") not in STAPLE_TYPES],
                meal,
                limit - rice_cost,
                used,
                deadline_check,
                minutes,
                None if max_minutes is None else max_minutes - rice_minutes,
            )
        else:
            result = None
        if result is not None:
            candidates.append(result)
    except auth.AuthError as e:
        if e.code not in {"RICE_UNAVAILABLE", "RICE_COST_RANGE"}:
            raise
        error = e
    if not candidates:
        if error:
            raise error
        return None
    return min(
        candidates,
        key=lambda selected: (
            sum(used[v["maMon"]] for v in selected) if max_minutes is None else 0,
            sum(v["cost"] for v in selected)
            + cost(ctx, meal | {"versions": [v["maPhienBan"] for v in selected]}),
            tuple(v["maMon"] for v in selected),
        ),
    )
