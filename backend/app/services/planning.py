"""UC3.1 stateless signed previews, exact counts and atomic RC1 confirmation."""

import base64
import copy
import datetime as dt
import hashlib
import hmac
import json
import os
import secrets
import time
from collections import Counter
from decimal import Decimal, localcontext

import sqlalchemy as sa

from backend.app.services import (
    auth,
    dish_types,
    meal_time,
    menus,
    profile,
    recipe_content,
    rice_side,
)
from backend.app.services.db_integrity import frozen_line_cost

KEY = (os.getenv("COMI_PREVIEW_SECRET") or os.getenv("MAMPLAN_PREVIEW_SECRET", "")).encode() or secrets.token_bytes(32)
ORDER = {"SANG": 0, "TRUA": 1, "TOI": 2}
SEARCH_SECONDS = 8.0  # Technical deadline; never a business dish-count cap.
MEAL_LABELS = {"SANG": "sáng", "TRUA": "trưa", "TOI": "tối"}


def display_money(value):
    return f"{value:,.0f}".replace(",", ".") + "đ"


def meal_label(meal):
    date = dt.date.fromisoformat(str(meal["date"]))
    return f"Bữa {MEAL_LABELS[meal['loaiBua']]} ngày {date:%d/%m/%Y}"


def t(n):
    return profile.table(n)


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str
        ).encode()
    ).hexdigest()


def encode(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    body = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    return body + "." + hmac.new(KEY, body.encode(), hashlib.sha256).hexdigest()


def decode(value, account):
    try:
        body, signature = value.split(".")
        if not hmac.compare_digest(
            signature, hmac.new(KEY, body.encode(), hashlib.sha256).hexdigest()
        ):
            raise ValueError()
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if data["account"] != account:
            raise auth.AuthError(
                403, "PREVIEW_OWNER", "Bản xem trước không thuộc tài khoản của bạn."
            )
        return data
    except (ValueError, KeyError, TypeError, UnicodeError):
        raise auth.AuthError(
            409,
            "INVALID_PREVIEW",
            "Bản xem trước không hợp lệ hoặc ứng dụng đã khởi động lại. Vui lòng tạo lại.",
        ) from None


def deadline_check(deadline):
    if time.monotonic() > deadline:
        raise auth.AuthError(
            503,
            "PLANNING_TIMEOUT",
            "Quá thời gian xử lý thực đơn. Vui lòng thử lại; chưa xác định được phương án phù hợp.",
        )


def check_start(start):
    monday = menus.week_start(start)
    if monday < menus.week_start():
        raise auth.AuthError(
            422,
            "PAST_WEEK",
            "Không thể lập thực đơn lùi tuần. Vui lòng chọn tuần hiện tại hoặc tương lai.",
        )
    return monday


def rows(cn, name):
    obj = t(name)
    return (
        cn.execute(
            sa.select(obj)
            .order_by(*obj.primary_key)
            .with_hint(obj, "WITH (HOLDLOCK)", dialect_name="mssql")
        )
        .mappings()
        .all()
    )


def context(cn, account, deadline):
    p = profile.current(cn, account)
    if not p["complete"] or p["cheDoAn"] not in ("AN_MAN", "CHAY_TRUONG", "CHAY_LINH_HOAT"):
        raise auth.AuthError(
            409,
            "PROFILE_INCOMPLETE",
            "Vui lòng hoàn thiện ngân sách, dụng cụ và chế độ ăn trong Hồ sơ trước khi tạo thực đơn.",
        )
    people = p["soNguoiAn"]
    tools = {v["maDungCu"] for v in p["dungCu"]} | set(
        cn.execute(
            sa.select(t("DungCu").c.maDungCu)
            .join(t("DeXuatMon"), t("DeXuatMon").c.maDeXuat == t("DungCu").c.maDeXuatNguon)
            .where(t("DungCu").c.trangThai == "RIENG_TU", t("DeXuatMon").c.maNguoiGui == account)
        ).scalars()
    )
    avoid = {v["maNguyenLieu"] for v in p["diUng"] + p["khongMuonAn"]}
    pantry_set = set(
        cn.execute(
            sa.select(t("TuLanhSinhVien").c.maNguyenLieu).where(
                t("TuLanhSinhVien").c.maTaiKhoan == account
            )
        ).scalars()
    )
    catalog = {
        name: rows(cn, name)
        for name in (
            "MonAn",
            "PhienBanMon",
            "DonVi",
            "NguyenLieu",
            "NhomNguyenLieu",
            "NguyenLieuDonVi",
            "CongThucNguyenLieu",
            "MonDungCu",
            "BuaPhuHop",
        )
    }
    deadline_check(deadline)
    dishes = {v["maMon"]: v for v in catalog["MonAn"]}
    units = {v["maDonVi"]: v for v in catalog["DonVi"]}
    ingredients = {v["maNguyenLieu"]: v for v in catalog["NguyenLieu"]}
    seasoning_groups = {
        row["maNhom"] for row in catalog["NhomNguyenLieu"] if row["tenNhom"] == "Gia vị"
    }
    reusable = {
        code for code, row in ingredients.items()
        if row["maNhom"] not in seasoning_groups and row["tenNguyenLieu"] != "nước lọc"
    }
    factors = {
        (v["maNguyenLieu"], v["maDonVi"]): v["heSoQuyDoi"] for v in catalog["NguyenLieuDonVi"]
    }
    templates = {}
    rice_templates = {}
    recipe_minutes = {}
    rice_ids = {r["maMon"] for r in rice_side.identities()}
    own_sources = (
        set(
            cn.execute(
                sa.select(t("DeXuatMon").c.maDeXuat).where(t("DeXuatMon").c.maNguoiGui == account)
            ).scalars()
        )
        if any(d.get("maDeXuatNguon") is not None for d in dishes.values())
        else set()
    )
    for version in catalog["PhienBanMon"]:
        deadline_check(deadline)
        vid = version["maPhienBan"]
        if version["trangThaiPhienBan"] != "HIEU_LUC" or not (
            dishes[version["maMon"]]["trangThai"] == "CONG_KHAI"
            or (
                dishes[version["maMon"]]["trangThai"] == "RIENG_TU"
                and dishes[version["maMon"]].get("maDeXuatNguon") in own_sources
            )
        ):
            continue
        if version["loaiChayMan"] not in ("CHAY", "MAN"):
            continue
        required = [v for v in catalog["MonDungCu"] if v["maPhienBan"] == vid]
        suitable = sorted(v["loaiBua"] for v in catalog["BuaPhuHop"] if v["maPhienBan"] == vid)
        recipe = [v for v in catalog["CongThucNguyenLieu"] if v["maPhienBan"] == vid]
        if (
            not required
            or not suitable
            or not recipe
            or not {v["maDungCu"] for v in required} <= tools
        ):
            continue
        leaves = []
        try:
            for line in recipe:
                ing = ingredients[line["maNguyenLieu"]]
                if (
                    ing["maNguyenLieu"] in avoid
                    or ing["trangThai"] != "DANG_SU_DUNG"
                    or ing["giaThamChieu"] is None
                ):
                    raise ValueError()
                standard, priced = ing["maDonViChuan"], ing["maDonViTinhGia"]
                with localcontext() as ctx:
                    ctx.prec = 38
                    factor = factors[(ing["maNguyenLieu"], priced)]
                    source_factor = factors[(ing["maNguyenLieu"], line["maDonVi"])]
                    if (
                        factors[(ing["maNguyenLieu"], standard)] != 1
                        or source_factor <= 0
                        or factor <= 0
                    ):
                        raise ValueError()
                    source_q = line["soLuong"] * (1 if version["maMon"] in rice_ids else people)
                    q = source_q * source_factor
                    if (
                        source_q <= 0
                        or source_q >= Decimal("1000000000000000")
                        or source_q.quantize(Decimal(".001")) != source_q
                        or q <= 0
                        or q >= Decimal("1000000000000000")
                    ):
                        raise ValueError()
                    cost = frozen_line_cost(q, ing["giaThamChieu"], factor)
                leaves.append(
                    {
                        "maNguyenLieu": ing["maNguyenLieu"],
                        "tenNguyenLieuChot": ing["tenNguyenLieu"],
                        "maDonViSoLuongChot": line["maDonVi"],
                        "maDonViChuan": standard,
                        "heSoNguon": source_factor,
                        "kyHieuDonViChot": units[line["maDonVi"]]["kyHieu"],
                        "maDonViTinhGiaChot": priced,
                        "soLuongChot": source_q,
                        "donGiaChot": ing["giaThamChieu"],
                        "heSoQuyDoiChot": factor,
                        "kyHieuDonViTinhGiaChot": units[priced]["kyHieu"],
                        "thanhTienChot": Decimal(0) if ing["maNguyenLieu"] in pantry_set else cost,
                    }
                )
        except (ValueError, KeyError, ArithmeticError):
            continue
        templates[vid] = {
            "maPhienBan": vid,
            "maMon": version["maMon"],
            "tenMon": version["tenMon"],
            "loaiChayMan": version["loaiChayMan"],
            "meals": suitable,
            "loaiMon": version.get("loaiMon"),
            "duongDanAnh": version.get("duongDanAnh"),
            "leaves": leaves,
            "cost": sum(v["thanhTienChot"] for v in leaves),
            "toolSnapshots": [(v["maDungCu"], v["tenDungCuChot"]) for v in required],
        }
        recipe_minutes[vid] = recipe_content.minutes(version)
        if version["maMon"] in rice_ids:
            if (
                len(leaves) == 1
                and leaves[0]["maNguyenLieu"] == "NL1386"
                and leaves[0]["kyHieuDonViChot"] == "g"
                and version["loaiChayMan"] == "CHAY"
            ):
                rice_templates[vid] = templates[vid]
            templates.pop(vid)
    profile_basis = {
        "budget": p["nganSachTuan"],
        "people": people,
        "diet": p["cheDoAn"],
        "days": p["ngayAnChay"],
        "excludedDays": p.get("ngayKhongAnChay", []),
        "lunarPolicy": "lunar-1-15-v1",
        "tools": sorted(tools),
        "avoid": sorted(avoid),
    }
    favorite_set = set(
        cn.execute(
            sa.select(t("MonYeuThich").c.maMon).where(t("MonYeuThich").c.maTaiKhoan == account)
        ).scalars()
    )
    return {
        "profile": p,
        "profileBasis": profile_basis,
        "budget": Decimal(p["nganSachTuan"]),
        "templates": templates,
        "riceTemplates": rice_templates,
        "recipeMinutes": recipe_minutes,
        "reusableIngredients": reusable,
        "pantryIngredients": pantry_set,
        "favoriteDishes": favorite_set,
        "ownRecipeDishes": {
            dish["maMon"] for dish in dishes.values() if dish.get("maDeXuatNguon") in own_sources
        },
    }


def eligible(ctx, meal):
    vegetarian = profile.vegetarian_date(ctx["profile"], meal["date"])
    return sorted(
        (
            ctx["templates"][version]
            for version, v in ctx["templates"].items()
            if meal["loaiBua"] in v["meals"] and (not vegetarian or v["loaiChayMan"] == "CHAY")
        ),
        key=lambda v: (v["cost"], v["maMon"]),
    )


def estimated_minutes(ctx, meal):
    versions = list(meal["versions"])
    if meal.get("riceTins") is not None and not rice_side.has_staple(ctx, meal):
        versions.append(meal.get("riceVersion"))
    return meal_time.estimate(ctx.get("recipeMinutes", {}), versions)


def within_meal_time(ctx, meal):
    maximum = meal.get("maxMinutes")
    if maximum is None:
        return True
    estimate = estimated_minutes(ctx, meal)
    return estimate is not None and estimate <= maximum


def basis(ctx, meals):
    return digest(
        {
            **(
                {"mealMinutes": [estimated_minutes(ctx, meal) for meal in meals if meal.get("maxMinutes") is not None]}
                if any(meal.get("maxMinutes") is not None for meal in meals)
                else {}
            ),
            "profile": ctx["profileBasis"],
            "recipes": [
                ctx["templates"][vid]
                for meal in meals
                for vid in meal["versions"]
            ],
            "rice": [rice_side.component(ctx, m) for m in meals if m.get("riceTins") is not None],
        }
    )


def daily_budget(budget):
    """Approved equal seven-day allocation; unused days/remainder do not transfer."""
    return Decimal(int(Decimal(budget)) // 7)


def meal_multiplier(meal):
    try:
        m = int(meal.get("multiplier", 1))
        return m if 1 <= m <= 4 else 1
    except (TypeError, ValueError):
        return 1


def daily_costs(ctx, meals):
    totals = {}
    for meal in meals:
        mult = meal_multiplier(meal)
        meal_cost = sum(
            (ctx["templates"][vid]["cost"] for vid in meal["versions"]),
            Decimal(0),
        ) + rice_side.cost(ctx, meal)
        totals[meal["date"]] = totals.get(meal["date"], Decimal(0)) + meal_cost * mult
    return totals


def eatout_daily_costs(ctx):
    totals = Counter()
    for row in ctx.get("eatOutMeals", []):
        totals[row["ngayAn"]] += Decimal(row["chiPhi"])
    return totals


def combined_day_limit(ctx):
    return daily_budget(ctx["budget"] + ctx.get("eatOutTotal", Decimal(0)))


def remaining_day_budget(ctx, day):
    return combined_day_limit(ctx) - eatout_daily_costs(ctx)[day]


def within_daily_budget(ctx, meals):
    totals = eatout_daily_costs(ctx)
    totals.update(daily_costs(ctx, meals))
    return all(value <= combined_day_limit(ctx) for value in totals.values())


def public_preview(ctx, account, start, meals):
    result = []
    total = Decimal(0)
    for meal in meals:
        mult = meal_multiplier(meal)
        dishes = []
        rice = rice_side.component(ctx, meal)
        if rice:
            total += rice["cost"] * mult
        for vid in meal["versions"]:
            v = ctx["templates"][vid]
            total += v["cost"] * mult
            pantry_hits = len({r["maNguyenLieu"] for r in v["leaves"]} & ctx.get("pantryIngredients", set()))
            is_fav = v["maMon"] in ctx.get("favoriteDishes", set())
            dishes.append(
                {k: v[k] for k in ("maPhienBan", "maMon", "tenMon", "loaiChayMan", "duongDanAnh") if k in v}
                | {
                    "chiPhi": str(v["cost"] * mult),
                    "loaiMon": v.get("loaiMon"),
                    "pantryCount": pantry_hits,
                    "isFavorite": is_fav,
                }
            )
        result.append(
            {k: meal[k] for k in ("date", "loaiBua", "count")}
            | {
                **(
                    {"maxMinutes": meal["maxMinutes"], "estimatedMinutes": estimated_minutes(ctx, meal)}
                    if meal.get("maxMinutes") is not None
                    else {}
                ),
                "multiplier": mult,
                "dishes": dishes,
                "types": meal.get("types"),
                "rice": {"tins": rice["tins"], "grams": rice["grams"] * mult, "chiPhi": str(rice["cost"] * mult)}
                if rice
                else None,
                "riceSkippedForStaple": meal.get("riceTins") is not None
                and rice_side.has_staple(ctx, meal),
            }
        )
    claims = {
        "account": account,
        "start": start.isoformat(),
        "meals": meals,
        "basis": basis(ctx, meals),
        **(
            {"eatOutDraft": ctx["eatOutDraft"], "eatOutExisting": ctx["eatOutExisting"]}
            if "eatOutDraft" in ctx else {}
        ),
        "eatOutTotal": str(ctx.get("eatOutTotal", Decimal(0))),
    }
    return {
        "start": start.isoformat(),
        "meals": result,
        "nganSach": str(ctx["budget"]),
        **({"eatOutMeals": ctx["eatOutMeals"]} if "eatOutMeals" in ctx else {}),
        "eatOutTotal": str(ctx.get("eatOutTotal", Decimal(0))),
        "soNguoiAn": ctx["profile"].get("soNguoiAn", 1),
        "nganSachNgay": str(combined_day_limit(ctx)),
        "duToanTheoNgay": {day: str(value) for day, value in daily_costs(ctx, meals).items()},
        "tongDuToan": str(total),
        "chenhLech": str(ctx["budget"] - total),
        "proof": encode(claims),
    }


def unique_week(pools, counts, budget, deadline):
    """Min-cost bipartite flow: try avoiding week repetition before the allowed fallback."""
    variants = {v["maPhienBan"]: v for pool in pools for v in pool}
    needed = sum(counts)
    if needed > len(variants):
        return None
    vids = sorted(variants)
    source = 0
    meal_offset = 1 + len(vids)
    sink = meal_offset + len(pools)
    graph = [[] for _ in range(sink + 1)]

    def edge(a, b, capacity, cost):
        forward = [b, len(graph[b]), capacity, cost]
        reverse = [a, len(graph[a]), 0, -cost]
        graph[a].append(forward)
        graph[b].append(reverse)
        return forward

    indices = {vid: 1 + i for i, vid in enumerate(vids)}
    for vid in vids:
        deadline_check(deadline)
        edge(source, indices[vid], 1, 0)
    assignments = []
    for i, pool in enumerate(pools):
        for v in pool:
            assignments.append(
                (
                    i,
                    v["maPhienBan"],
                    edge(indices[v["maPhienBan"]], meal_offset + i, 1, int(v["cost"])),
                )
            )
        edge(meal_offset + i, sink, counts[i], 0)
    cost = 0
    for _ in range(needed):
        deadline_check(deadline)
        distances = [None] * len(graph)
        parents = [None] * len(graph)
        distances[source] = 0
        for _ in range(len(graph) - 1):
            deadline_check(deadline)
            changed = False
            for a, edges in enumerate(graph):
                if distances[a] is None:
                    continue
                for j, e in enumerate(edges):
                    if e[2] and (distances[e[0]] is None or distances[a] + e[3] < distances[e[0]]):
                        distances[e[0]] = distances[a] + e[3]
                        parents[e[0]] = (a, j)
                        changed = True
            if not changed:
                break
        if distances[sink] is None:
            return None
        node = sink
        while node != source:
            a, j = parents[node]
            e = graph[a][j]
            e[2] -= 1
            graph[node][e[1]][2] += 1
            node = a
        cost += distances[sink]
    if cost > budget:
        return None
    result = [[] for _ in pools]
    for i, vid, e in assignments:
        if e[2] == 0:
            result[i].append(vid)
    return result


def prefer_lunch_ingredients(ctx, meals, pools, deadline):
    """Improve an already feasible menu without adding repeated dishes."""
    lunches = {meal["date"]: meal for meal in meals if meal["loaiBua"] == "TRUA"}
    if not lunches or not ctx.get("reusableIngredients"):
        return
    templates = ctx["templates"]
    keys = {
        vid: {row["maNguyenLieu"] for row in dish["leaves"]} & ctx["reusableIngredients"]
        for vid, dish in templates.items()
    }
    costs = daily_costs(ctx, meals)
    total = sum(costs.values())
    used = Counter(vid for meal in meals for vid in meal["versions"])
    for meal, pool in zip(meals, pools):
        day = meal["date"]
        if meal["loaiBua"] != "TOI" or day not in lunches:
            continue
        lunch = set().union(*(keys[vid] for vid in lunches[day]["versions"]))
        if not lunch:
            continue
        for slot, old in enumerate(meal["versions"][:]):
            others = set(meal["versions"]) - {old}
            shared = lunch - set().union(*(keys[vid] for vid in others))
            best_score = len(shared & keys[old])
            old_rice = rice_side.cost(ctx, meal)
            best = None
            for candidate in pool:
                if time.monotonic() >= deadline:
                    return
                vid = candidate["maPhienBan"]
                score = len(shared & keys[vid])
                if score <= best_score or vid in others or used[vid] >= used[old]:
                    continue
                trial = meal | {"versions": meal["versions"][:]}
                trial["versions"][slot] = vid
                if not dish_types.matches(templates, trial) or not within_meal_time(ctx, trial):
                    continue
                try:
                    mult = meal_multiplier(meal)
                    delta = (
                        candidate["cost"]
                        - ctx["templates"][old]["cost"]
                        + rice_side.cost(ctx, trial)
                        - old_rice
                    ) * mult
                except auth.AuthError:
                    continue
                if total + delta <= ctx["budget"] and costs[day] + delta <= remaining_day_budget(ctx, day):
                    best = vid, delta
                    best_score = score
            if best is not None:
                vid, delta = best
                meal["versions"][slot] = vid
                used[old] -= 1
                used[vid] += 1
                total += delta
                costs[day] += delta


def prefer_pantry_and_favorites(
    ctx, meals, pools, deadline, prefer_pantry=True, prefer_favorites=True, priority_order=None,
):
    """Improve eligible meals using the student's selected ranking or legacy scoring."""
    if priority_order == []:
        return
    pantry_ings = ctx.get("pantryIngredients", set()) if prefer_pantry else set()
    favorites = ctx.get("favoriteDishes", set()) if prefer_favorites else set()
    own_recipes = ctx.get("ownRecipeDishes", set())
    if not own_recipes and not pantry_ings and not favorites:
        return
    templates = ctx["templates"]

    def dish_score(vid):
        t_dish = templates[vid]
        ing_hits = len({row["maNguyenLieu"] for row in t_dish["leaves"]} & pantry_ings) if pantry_ings else 0
        fav_hit = 3 if t_dish["maMon"] in favorites else 0
        if priority_order is not None:
            scores = {"OWN": t_dish["maMon"] in own_recipes, "FAVORITES": fav_hit, "PANTRY": ing_hits}
            return tuple(scores[key] for key in priority_order)
        return t_dish["maMon"] in own_recipes, fav_hit + ing_hits * 2

    costs = daily_costs(ctx, meals)
    total = sum(costs.values())
    used = Counter(templates[vid]["maMon"] for meal in meals for vid in meal["versions"])
    for meal, pool in zip(meals, pools):
        day = meal["date"]
        for slot, old in enumerate(meal["versions"][:]):
            old_score = dish_score(old)
            others = set(meal["versions"]) - {old}
            old_rice = rice_side.cost(ctx, meal)
            best = None
            best_score = old_score
            for candidate in pool:
                if time.monotonic() >= deadline:
                    return
                vid = candidate["maPhienBan"]
                score = dish_score(vid)
                if score <= best_score or vid in others:
                    continue
                if candidate["maMon"] != templates[old]["maMon"] and used[candidate["maMon"]] > 0:
                    continue
                trial = meal | {"versions": meal["versions"][:]}
                trial["versions"][slot] = vid
                if not dish_types.matches(templates, trial) or not within_meal_time(ctx, trial):
                    continue
                try:
                    mult = meal_multiplier(meal)
                    delta = (
                        candidate["cost"]
                        - ctx["templates"][old]["cost"]
                        + rice_side.cost(ctx, trial)
                        - old_rice
                    ) * mult
                except auth.AuthError:
                    continue
                if total + delta <= ctx["budget"] and costs[day] + delta <= remaining_day_budget(ctx, day):
                    best = vid, delta
                    best_score = score
            if best is not None:
                vid, delta = best
                meal["versions"][slot] = vid
                used[templates[old]["maMon"]] -= 1
                used[templates[vid]["maMon"]] += 1
                total += delta
                costs[day] += delta


def batch_targets(day, kind, multiplier):
    for _ in range(multiplier - 1):
        if kind == "SANG":
            kind = "TRUA"
        elif kind == "TRUA":
            kind = "TOI"
        else:
            day += dt.timedelta(days=1)
            kind = "TRUA"
        yield day, kind


def draft_eatout(cn, account, start, meals, entries):
    end = start + dt.timedelta(days=6)
    cook = {(dt.date.fromisoformat(m["date"]), m["loaiBua"]) for m in meals}
    reused = set()
    for m in meals:
        targets = set(batch_targets(dt.date.fromisoformat(m["date"]), m["loaiBua"], meal_multiplier(m)))
        if targets & (cook | reused):
            raise auth.AuthError(422, "MEAL_MODE_CONFLICT", "Một bữa đang được chọn tự nấu hoặc dùng lại từ nhiều bữa. Vui lòng chỉnh nấu gộp.")
        reused.update(targets)

    tbl = t("BuaAnNgoai")
    existing = {
        (row.ngayAn, row.loaiBua): (int(row.chiPhi), row.ghiChu)
        for row in cn.execute(
            sa.select(tbl.c.ngayAn, tbl.c.loaiBua, tbl.c.chiPhi, tbl.c.ghiChu)
            .where(tbl.c.maTaiKhoan == account, tbl.c.ngayAn.between(start, max({end, *(d for d, _ in reused)})))
        )
    }
    pending = {}
    for entry in entries:
        day = dt.date.fromisoformat(entry["ngayAn"])
        key = day, entry["loaiBua"]
        if not start <= day <= end or key in pending:
            raise auth.AuthError(422, "INVALID_EATOUT_DRAFT", "Bữa ăn ngoài phải thuộc tuần đã chọn và không được lặp.")
        pending[key] = entry["chiPhi"], entry["ghiChu"]
    effective = existing | pending
    batched = {
        (dt.date.fromisoformat(m["date"]), m["loaiBua"])
        for m in meals
        if meal_multiplier(m) > 1
    }
    cooked = {(dt.date.fromisoformat(m["date"]), m["loaiBua"]) for m in meals}
    if effective.keys() & (cooked | batched | reused):
        raise auth.AuthError(
            409,
            "MEAL_MODE_CONFLICT",
            "Bữa bạn ăn ngoài không thể đồng thời là bữa tự nấu hoặc bữa ăn lại từ ghép.",
        )

    def output(rows):
        return [
            {"ngayAn": day.isoformat(), "loaiBua": kind, "chiPhi": cost, "ghiChu": note}
            for (day, kind), (cost, note) in sorted(rows.items()) if day <= end
        ]

    return output(effective), output(existing)


def preview(
    cn, account, start, requested, eat_out_total=Decimal(0), prefer_pantry=True,
    prefer_favorites=True, eat_out_meals=None, priority_order=None,
):
    deadline = time.monotonic() + SEARCH_SECONDS
    start = check_start(start)
    menus.lock_account(cn, account)
    ctx = context(cn, account, deadline)
    if cn is not None or eat_out_meals is not None:
        draft_entries = eat_out_meals if eat_out_meals is not None else []
        effective, existing = draft_eatout(
            cn, account, start, [m | {"date": m["date"].isoformat()} for m in requested], draft_entries
        )
        ctx.update(eatOutMeals=effective, eatOutDraft=draft_entries, eatOutExisting=existing)
        dated_total = sum(row["chiPhi"] for row in effective)
        eat_out_total = dated_total if eat_out_meals is not None else max(dated_total, eat_out_total or 0)
    eat_out_total = Decimal(eat_out_total or 0)
    if eat_out_total > 0:
        if eat_out_total >= ctx["budget"]:
            raise auth.AuthError(
                422,
                "EATOUT_EXCEEDS_BUDGET",
                f"Tổng tiền ăn ngoài ({display_money(eat_out_total)}) đã chạm hoặc vượt ngân sách tuần ({display_money(ctx['budget'])}). Hãy giảm tiền ăn ngoài hoặc tăng ngân sách trong Hồ sơ.",
            )
        ctx["eatOutTotal"] = eat_out_total
        ctx["budget"] = ctx["budget"] - eat_out_total
    meals = []
    seen = set()
    for request in requested:
        day = request["date"]
        kind = request["loaiBua"]
        count = request["count"]
        mult = meal_multiplier(request)
        if day < start or day > start + dt.timedelta(days=6) or (day, kind) in seen:
            raise auth.AuthError(
                422,
                "INVALID_MEALS",
                "Mỗi bữa phải thuộc tuần đã chọn và không được lặp ô ngày/bữa.",
            )
        seen.add((day, kind))
        wanted = request.get("types")
        if wanted is not None and (
            len(wanted) != count or any(v is not None and v not in dish_types.TYPES for v in wanted)
        ):
            raise auth.AuthError(
                422, "INVALID_DISH_TYPES", "Loại món phải tương ứng với từng vị trí món đã chọn."
            )
        meals.append(
            {
                "date": day.isoformat(),
                "loaiBua": kind,
                "count": count,
                "multiplier": mult,
                "versions": [],
                "types": wanted,
                "riceTins": rice_side.amount(request.get("riceTins")),
                "maxMinutes": request.get("maxMinutes"),
            }
        )
        if meals[-1]["riceTins"] is not None:
            # Prefer the electric-cooker method; otherwise use the pot/stove method.
            available = {v["maMon"]: vid for vid, v in ctx["riceTemplates"].items()}
            preferred = next(
                (available[r["maMon"]] for r in rice_side.identities() if r["maMon"] in available),
                None,
            )
            meals[-1]["riceVersion"] = preferred
    meals.sort(key=lambda m: (m["date"], ORDER[m["loaiBua"]]))
    pools = [eligible(ctx, m) for m in meals]
    minima = []
    for meal, pool in zip(meals, pools):
        if len(pool) < meal["count"]:
            raise auth.AuthError(
                409,
                "NO_FEASIBLE_MENU",
                f"{meal_label(meal)} cần {meal['count']} món khác nhau, nhưng chỉ có {len(pool)} món phù hợp hồ sơ. Giảm số món của bữa này hoặc kiểm tra dụng cụ, lựa chọn ăn uống và nguyên liệu cần tránh.",
            )
        cheapest = rice_side.choose(
            ctx, pool, meal, Decimal("Infinity"), Counter(), lambda: deadline_check(deadline)
        )
        if cheapest is None and meal.get("maxMinutes") is not None:
            minutes = ctx["recipeMinutes"]
            if any(minutes.get(v["maPhienBan"]) is None for v in pool) or (
                meal["riceTins"] is not None and minutes.get(meal.get("riceVersion")) is None
            ):
                raise auth.AuthError(
                    409,
                    "MEAL_TIME_DATA_MISSING",
                    f"{meal_label(meal)} chưa tìm được tổ hợp trong {meal['maxMinutes']} phút. "
                    "Một số công thức phù hợp chưa có đủ thời gian chuẩn bị và nấu. "
                    "Hãy đổi lựa chọn hoặc bỏ giới hạn thời gian cho bữa này.",
                )
            raise auth.AuthError(
                409,
                "MEAL_TIME_UNAVAILABLE",
                f"{meal_label(meal)} chưa tìm được tổ hợp món hoàn thành trong {meal['maxMinutes']} phút. "
                "Hãy tăng thời gian, giảm số món hoặc đổi loại món.",
            )
        if cheapest is None:
            raise auth.AuthError(
                409,
                "NO_MATCHING_DISH_TYPES",
                f"{meal_label(meal)} chưa có đủ {meal['count']} món thuộc các loại khác nhau theo lựa chọn của bạn. Giảm số món hoặc đổi loại món yêu cầu ở bữa này. Hệ thống không tự chọn trùng loại hoặc bỏ điều kiện hồ sơ.",
            )
        minima.append(
            (
                sum(v["cost"] for v in cheapest)
                + rice_side.cost(ctx, meal | {"versions": [v["maPhienBan"] for v in cheapest]})
            )
            * meal_multiplier(meal)
        )
    if sum(minima) > ctx["budget"]:
        raise auth.AuthError(
            409,
            "NO_FEASIBLE_MENU",
            f"Các bữa đã chọn cần ít nhất {display_money(sum(minima))}, vượt ngân sách tuần {display_money(ctx['budget'])} là {display_money(sum(minima) - ctx['budget'])}. Hãy giảm số món hoặc tăng ngân sách trong Hồ sơ. Chi phí đã gồm cơm kèm nếu có.",
        )
    daily_minima = eatout_daily_costs(ctx)
    for meal, minimum in zip(meals, minima):
        daily_minima[meal["date"]] = daily_minima.get(meal["date"], Decimal(0)) + minimum
    limit = combined_day_limit(ctx)
    over_days = [(date, value) for date, value in sorted(daily_minima.items()) if value > limit]
    if over_days:
        details = "\n".join(
            f"Ngày {dt.date.fromisoformat(date):%d/%m/%Y}: cần ít nhất {display_money(value)}, "
            f"vượt {display_money(value - limit)} so với mức {display_money(limit)}/ngày."
            for date, value in over_days
        )
        raise auth.AuthError(
            409,
            "DAILY_BUDGET_EXCEEDED",
            "Chưa đủ ngân sách cho các ngày sau:\n"
            + details
            + "\nChi phí gồm tự nấu cho số người đã cấu hình, cơm kèm và ăn ngoài nếu có. "
            "Hãy giảm số món ở những ngày này hoặc tăng ngân sách tuần trong Hồ sơ.",
        )
    nonrepeating = unique_week(pools, [m["count"] for m in meals], ctx["budget"], deadline)
    if nonrepeating is not None:
        for meal, versions in zip(meals, nonrepeating):
            meal["versions"] = versions
        try:
            if (
                all(dish_types.matches(ctx["templates"], m) and within_meal_time(ctx, m) for m in meals)
                and within_daily_budget(ctx, meals)
                and sum(daily_costs(ctx, meals).values()) <= ctx["budget"]
            ):
                prefer_lunch_ingredients(ctx, meals, pools, deadline)
                prefer_pantry_and_favorites(ctx, meals, pools, deadline, prefer_pantry, prefer_favorites, priority_order)
                return public_preview(ctx, account, start, meals)
        except auth.AuthError:
            pass  # Try the conditional-rice search; never silently drop requested rice.
    spent = Decimal(0)
    spent_days = {}
    used = Counter()
    for index, (meal, pool) in enumerate(zip(meals, pools)):
        reserved = sum(minima[index + 1 :])
        reserved_day = sum(
            minimum
            for later, minimum in zip(meals[index + 1 :], minima[index + 1 :])
            if later["date"] == meal["date"]
        )
        mult = meal_multiplier(meal)
        allowance = min(
            ctx["budget"] - spent - reserved,
            remaining_day_budget(ctx, meal["date"]) - spent_days.get(meal["date"], Decimal(0)) - reserved_day,
        )
        per_unit_allowance = allowance / Decimal(mult) if allowance != Decimal("Infinity") else allowance
        chosen = rice_side.choose(
            ctx, pool, meal, per_unit_allowance, used, lambda: deadline_check(deadline)
        )
        if chosen is None:
            raise auth.AuthError(
                409,
                "NO_FEASIBLE_MENU",
                f"{meal_label(meal)} chưa tìm được cách phối món trong phần ngân sách còn lại {display_money(allowance)}. Hãy điều chỉnh số món, loại món hoặc ngân sách rồi thử lại.",
            )
        meal["versions"] = [v["maPhienBan"] for v in chosen]
        added_rice = rice_side.cost(ctx, meal) * mult
        spent += added_rice
        spent_days[meal["date"]] = spent_days.get(meal["date"], Decimal(0)) + added_rice
        for selected in chosen:
            c = selected["cost"] * mult
            spent += c
            spent_days[meal["date"]] = spent_days.get(meal["date"], Decimal(0)) + c
            used[selected["maMon"]] += 1
    prefer_lunch_ingredients(ctx, meals, pools, deadline)
    prefer_pantry_and_favorites(ctx, meals, pools, deadline, prefer_pantry, prefer_favorites, priority_order)
    return public_preview(ctx, account, start, meals)


def validated(cn, account, proof, write=False):
    deadline = time.monotonic() + SEARCH_SECONDS
    claims = decode(proof, account)
    start = check_start(dt.date.fromisoformat(claims["start"]))
    menus.lock_account(cn, account, write)
    ctx = context(cn, account, deadline)
    eat_out_total = Decimal(claims.get("eatOutTotal", "0"))
    if "eatOutDraft" in claims:
        effective, existing = draft_eatout(cn, account, start, claims["meals"], claims["eatOutDraft"])
        if existing != claims["eatOutExisting"]:
            raise auth.AuthError(409, "STALE_PREVIEW", "Ghi nhận ăn ngoài đã thay đổi. Vui lòng tạo lại bản xem trước.")
        ctx.update(eatOutMeals=effective, eatOutDraft=claims["eatOutDraft"], eatOutExisting=existing)
    if eat_out_total < 0 or eat_out_total >= ctx["budget"]:
        raise auth.AuthError(
            409,
            "STALE_PREVIEW",
            "Hồ sơ hoặc ngân sách đã thay đổi. Vui lòng tạo lại bản xem trước.",
        )
    ctx["eatOutTotal"] = eat_out_total
    ctx["budget"] = ctx["budget"] - eat_out_total
    total = Decimal(0)
    try:
        for meal in claims["meals"]:
            pool = {v["maPhienBan"]: v for v in eligible(ctx, meal)}
            if (
                not dish_types.matches(ctx["templates"], meal)
                or not within_meal_time(ctx, meal)
                or len(meal["versions"]) != meal["count"]
                or len({pool[v]["maMon"] for v in meal["versions"]}) != meal["count"]
            ):
                raise ValueError()
            total += (sum(pool[v]["cost"] for v in meal["versions"]) + rice_side.cost(ctx, meal)) * meal_multiplier(meal)
        if (
            basis(ctx, claims["meals"]) != claims["basis"]
            or total > ctx["budget"]
            or not within_daily_budget(ctx, claims["meals"])
        ):
            raise ValueError()
    except (KeyError, ValueError):
        raise auth.AuthError(
            409,
            "STALE_PREVIEW",
            "Hồ sơ, Tủ lạnh hoặc dữ liệu món ăn đã thay đổi. Vui lòng tạo lại bản xem trước.",
        ) from None
    return ctx, start, copy.deepcopy(claims["meals"])


def alternatives(cn, account, proof, meal_index, slot):
    ctx, start, meals = validated(cn, account, proof)
    if meal_index >= len(meals) or slot >= len(meals[meal_index]["versions"]):
        raise auth.AuthError(422, "INVALID_SLOT", "Vị trí đổi món không hợp lệ.")
    meal = meals[meal_index]
    old = meal["versions"][slot]
    others = {ctx["templates"][v]["maMon"] for i, v in enumerate(meal["versions"]) if i != slot}
    total = sum(daily_costs(ctx, meals).values())
    day_cost = daily_costs(ctx, meals)[meal["date"]]
    old_rice_cost = rice_side.cost(ctx, meal)

    def fits(candidate):
        trial = meal | {
            "versions": [
                candidate["maPhienBan"] if i == slot else vid
                for i, vid in enumerate(meal["versions"])
            ]
        }
        try:
            mult = meal_multiplier(meal)
            delta = (
                candidate["cost"]
                - ctx["templates"][old]["cost"]
                + rice_side.cost(ctx, trial)
                - old_rice_cost
            ) * mult
        except auth.AuthError:
            return False
        return (
            within_meal_time(ctx, trial)
            and total + delta <= ctx["budget"]
            and day_cost + delta <= remaining_day_budget(ctx, meal["date"])
        )

    choices = [
        v
        for v in eligible(ctx, meal)
        if dish_types.matches(
            ctx["templates"],
            meal
            | {
                "versions": [
                    v["maPhienBan"] if i == slot else vid for i, vid in enumerate(meal["versions"])
                ]
            },
        )
        and v["maPhienBan"] != old
        and v["maMon"] not in others
        and fits(v)
    ]
    return ctx, start, meals, choices


def swap(cn, account, proof, meal_index, slot, version):
    ctx, start, meals, choices = alternatives(cn, account, proof, meal_index, slot)
    if version not in {v["maPhienBan"] for v in choices}:
        raise auth.AuthError(
            409, "INVALID_REPLACEMENT", "Món thay thế không đáp ứng điều kiện của kế hoạch."
        )
    meals[meal_index]["versions"][slot] = version
    return public_preview(ctx, account, start, meals)


def confirm(cn, account, proof):
    ctx, start, meals = validated(cn, account, proof, write=True)
    plan = t("ThucDon")
    existing = cn.execute(
        sa.select(plan.c.maThucDon).where(
            plan.c.maTaiKhoan == account,
            plan.c.ngayBatDauTuan == start,
        )
    ).first()
    if existing:
        raise auth.AuthError(
            409,
            "WEEK_ALREADY_CONFIRMED",
            "Tuần này đã có thực đơn xác nhận. Không thể sửa hoặc ghi đè.",
        )
    key = cn.execute(
        plan.insert().values(
            maTaiKhoan=account,
            ngayBatDauTuan=start,
            nganSachChot=ctx["budget"],
        )
    ).inserted_primary_key[0]
    for meal in meals:
        mult = meal_multiplier(meal)
        meal_date = dt.date.fromisoformat(meal["date"])
        meal_id = cn.execute(
            t("BuaAn")
            .insert()
            .values(
                maThucDon=key,
                ngayAn=meal_date,
                loaiBua=meal["loaiBua"],
                daNau=False,
                heSoNauGop=mult,
            )
        ).inserted_primary_key[0]
        if mult > 1:
            for cur_d, cur_k in batch_targets(meal_date, meal["loaiBua"], mult):
                reused_tbl = t("BuaDungLai")
                cn.execute(
                    reused_tbl.delete().where(
                        reused_tbl.c.maTaiKhoan == account,
                        reused_tbl.c.ngayAn == cur_d,
                        reused_tbl.c.loaiBua == cur_k,
                    )
                )
                cn.execute(
                    reused_tbl
                    .insert()
                    .values(
                        maTaiKhoan=account,
                        maBuaAnNguon=meal_id,
                        ngayAn=cur_d,
                        loaiBua=cur_k,
                    )
                )
        components = [ctx["templates"][vid] for vid in meal["versions"]]
        rice = rice_side.component(ctx, meal)
        if rice:
            components.append(rice)
        for component in components:
            vid = component["maPhienBan"]
            cn.execute(t("MonTrongBua").insert().values(maBuaAn=meal_id, maPhienBan=vid))
            for leaf in component["leaves"]:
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
                    t("NguyenLieuKeHoach")
                    .insert()
                    .values(maBuaAn=meal_id, maPhienBan=vid, **frozen)
                )
    for entry in ctx.get("eatOutDraft", []):
        menus.upsert_eat_out(
            cn, account, dt.date.fromisoformat(entry["ngayAn"]), entry["loaiBua"],
            Decimal(entry["chiPhi"]), entry["ghiChu"],
        )
    return {
        "maThucDon": key,
        "start": start.isoformat(),
        "message": "Lưu thực đơn tuần thành công!",
    }
