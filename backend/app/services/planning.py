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

from backend.app.services import auth, menus, profile
from backend.app.services.db_integrity import frozen_line_cost

KEY = os.getenv("MAMPLAN_PREVIEW_SECRET", "").encode() or secrets.token_bytes(32)
ORDER = {"SANG": 0, "TRUA": 1, "TOI": 2}
SEARCH_SECONDS = 8.0  # Technical deadline; never a business dish-count cap.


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
    tools = {v["maDungCu"] for v in p["dungCu"]}
    avoid = {v["maNguyenLieu"] for v in p["diUng"] + p["khongMuonAn"]}
    catalog = {
        name: rows(cn, name)
        for name in (
            "MonAn",
            "PhienBanMon",
            "DonVi",
            "NguyenLieu",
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
    factors = {
        (v["maNguyenLieu"], v["maDonVi"]): v["heSoQuyDoi"] for v in catalog["NguyenLieuDonVi"]
    }
    templates = {}
    for version in catalog["PhienBanMon"]:
        deadline_check(deadline)
        vid = version["maPhienBan"]
        if (
            version["trangThaiPhienBan"] != "HIEU_LUC"
            or dishes[version["maMon"]]["trangThai"] != "CONG_KHAI"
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
                    q = line["soLuong"] * source_factor
                    if (
                        q <= 0
                        or q >= Decimal("1000000000000000")
                        or q.quantize(Decimal(".001")) != q
                    ):
                        raise ValueError()
                    q = q.quantize(Decimal(".001"))
                    cost = frozen_line_cost(q, ing["giaThamChieu"], factor)
                leaves.append(
                    {
                        "maNguyenLieu": ing["maNguyenLieu"],
                        "tenNguyenLieuChot": ing["tenNguyenLieu"],
                        "maDonViSoLuongChot": standard,
                        "kyHieuDonViChot": units[standard]["kyHieu"],
                        "maDonViTinhGiaChot": priced,
                        "soLuongChot": q,
                        "donGiaChot": ing["giaThamChieu"],
                        "heSoQuyDoiChot": factor,
                        "kyHieuDonViTinhGiaChot": units[priced]["kyHieu"],
                        "thanhTienChot": cost,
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
            "leaves": leaves,
            "cost": sum(v["thanhTienChot"] for v in leaves),
            "toolSnapshots": [(v["maDungCu"], v["tenDungCuChot"]) for v in required],
        }
    profile_basis = {
        "budget": p["nganSachTuan"],
        "diet": p["cheDoAn"],
        "days": p["ngayAnChay"],
        "tools": sorted(tools),
        "avoid": sorted(avoid),
    }
    return {
        "profile": p,
        "profileBasis": profile_basis,
        "budget": Decimal(p["nganSachTuan"]),
        "templates": templates,
    }


def eligible(ctx, meal):
    vegetarian = ctx["profile"]["cheDoAn"] == "CHAY_TRUONG" or (
        ctx["profile"]["cheDoAn"] == "CHAY_LINH_HOAT"
        and meal["date"] in ctx["profile"]["ngayAnChay"]
    )
    return sorted(
        (
            v
            for v in ctx["templates"].values()
            if meal["loaiBua"] in v["meals"] and (not vegetarian or v["loaiChayMan"] == "CHAY")
        ),
        key=lambda v: (v["cost"], v["maMon"]),
    )


def basis(ctx, meals):
    ids = sorted({vid for meal in meals for vid in meal["versions"]})
    return digest(
        {"profile": ctx["profileBasis"], "recipes": [ctx["templates"][vid] for vid in ids]}
    )


def public_preview(ctx, account, start, meals):
    result = []
    total = Decimal(0)
    for meal in meals:
        dishes = []
        for vid in meal["versions"]:
            v = ctx["templates"][vid]
            total += v["cost"]
            dishes.append(
                {k: v[k] for k in ("maPhienBan", "maMon", "tenMon", "loaiChayMan")}
                | {"chiPhi": str(v["cost"])}
            )
        result.append({k: meal[k] for k in ("date", "loaiBua", "count")} | {"dishes": dishes})
    claims = {
        "account": account,
        "start": start.isoformat(),
        "meals": meals,
        "basis": basis(ctx, meals),
    }
    return {
        "start": start.isoformat(),
        "meals": result,
        "nganSach": str(ctx["budget"]),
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
        edge(source, indices[vid], 1, int(variants[vid]["cost"]))
    assignments = []
    for i, pool in enumerate(pools):
        for v in pool:
            assignments.append(
                (i, v["maPhienBan"], edge(indices[v["maPhienBan"]], meal_offset + i, 1, 0))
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


def preview(cn, account, start, requested):
    deadline = time.monotonic() + SEARCH_SECONDS
    start = check_start(start)
    menus.lock_account(cn, account)
    ctx = context(cn, account, deadline)
    meals = []
    seen = set()
    for request in requested:
        day = request["date"]
        kind = request["loaiBua"]
        count = request["count"]
        if day < start or day > start + dt.timedelta(days=6) or (day, kind) in seen:
            raise auth.AuthError(
                422,
                "INVALID_MEALS",
                "Mỗi bữa phải thuộc tuần đã chọn và không được lặp ô ngày/bữa.",
            )
        seen.add((day, kind))
        meals.append({"date": day.isoformat(), "loaiBua": kind, "count": count, "versions": []})
    meals.sort(key=lambda m: (m["date"], ORDER[m["loaiBua"]]))
    pools = [eligible(ctx, m) for m in meals]
    minima = []
    for meal, pool in zip(meals, pools):
        if len(pool) < meal["count"]:
            raise auth.AuthError(
                409,
                "NO_FEASIBLE_MENU",
                "Chưa đủ món khác nhau đáp ứng điều kiện cho số món đã chọn. Vui lòng điều chỉnh số món, bữa hoặc hồ sơ.",
            )
        minima.append(sum(v["cost"] for v in pool[: meal["count"]]))
    if sum(minima) > ctx["budget"]:
        raise auth.AuthError(
            409,
            "NO_FEASIBLE_MENU",
            "Chưa tìm được thực đơn trong ngân sách với số món đã chọn. Vui lòng điều chỉnh điều kiện.",
        )
    nonrepeating = unique_week(pools, [m["count"] for m in meals], ctx["budget"], deadline)
    if nonrepeating is not None:
        for meal, versions in zip(meals, nonrepeating):
            meal["versions"] = versions
        return public_preview(ctx, account, start, meals)
    spent = Decimal(0)
    used = Counter()
    for index, (meal, pool) in enumerate(zip(meals, pools)):
        reserved = sum(minima[index + 1 :])
        chosen = []
        while len(chosen) < meal["count"]:
            deadline_check(deadline)
            selected = None
            for candidate in sorted(pool, key=lambda v: (used[v["maMon"]], v["cost"], v["maMon"])):
                if candidate["maMon"] in {v["maMon"] for v in chosen}:
                    continue
                remaining = meal["count"] - len(chosen) - 1
                available = [
                    v
                    for v in pool
                    if v["maMon"] not in {x["maMon"] for x in chosen}
                    and v["maMon"] != candidate["maMon"]
                ]
                lower = sum(v["cost"] for v in available[:remaining])
                if spent + candidate["cost"] + lower + reserved <= ctx["budget"]:
                    selected = candidate
                    break
            if selected is None:
                raise auth.AuthError(
                    409, "NO_FEASIBLE_MENU", "Chưa tìm được phương án đáp ứng điều kiện đã chọn."
                )
            chosen.append(selected)
            spent += selected["cost"]
            used[selected["maMon"]] += 1
        meal["versions"] = [v["maPhienBan"] for v in chosen]
    return public_preview(ctx, account, start, meals)


def validated(cn, account, proof, write=False):
    deadline = time.monotonic() + SEARCH_SECONDS
    claims = decode(proof, account)
    start = check_start(dt.date.fromisoformat(claims["start"]))
    menus.lock_account(cn, account, write)
    ctx = context(cn, account, deadline)
    total = Decimal(0)
    try:
        for meal in claims["meals"]:
            pool = {v["maPhienBan"]: v for v in eligible(ctx, meal)}
            if (
                len(meal["versions"]) != meal["count"]
                or len({pool[v]["maMon"] for v in meal["versions"]}) != meal["count"]
            ):
                raise ValueError()
            total += sum(pool[v]["cost"] for v in meal["versions"])
        if basis(ctx, claims["meals"]) != claims["basis"] or total > ctx["budget"]:
            raise ValueError()
    except (KeyError, ValueError):
        raise auth.AuthError(
            409,
            "STALE_PREVIEW",
            "Hồ sơ hoặc dữ liệu công thức/giá đã thay đổi. Vui lòng tạo lại bản xem trước trước khi xác nhận.",
        ) from None
    return ctx, start, copy.deepcopy(claims["meals"])


def alternatives(cn, account, proof, meal_index, slot):
    ctx, start, meals = validated(cn, account, proof)
    if meal_index >= len(meals) or slot >= len(meals[meal_index]["versions"]):
        raise auth.AuthError(422, "INVALID_SLOT", "Vị trí đổi món không hợp lệ.")
    meal = meals[meal_index]
    old = meal["versions"][slot]
    others = {ctx["templates"][v]["maMon"] for i, v in enumerate(meal["versions"]) if i != slot}
    total = sum(ctx["templates"][v]["cost"] for m in meals for v in m["versions"])
    choices = [
        v
        for v in eligible(ctx, meal)
        if v["maPhienBan"] != old
        and v["maMon"] not in others
        and total - ctx["templates"][old]["cost"] + v["cost"] <= ctx["budget"]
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
            plan.c.trangThai == "DA_XAC_NHAN",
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
            ngayXacNhan=auth.utcnow(),
            trangThai="DA_XAC_NHAN",
        )
    ).inserted_primary_key[0]
    for meal in meals:
        meal_id = cn.execute(
            t("BuaAn")
            .insert()
            .values(
                maThucDon=key,
                ngayAn=dt.date.fromisoformat(meal["date"]),
                loaiBua=meal["loaiBua"],
                daNau=False,
            )
        ).inserted_primary_key[0]
        for vid in meal["versions"]:
            item = cn.execute(
                t("MonTrongBua").insert().values(maBuaAn=meal_id, maPhienBan=vid, soLuongPhan=1)
            ).inserted_primary_key[0]
            for leaf in ctx["templates"][vid]["leaves"]:
                cn.execute(t("NguyenLieuKeHoach").insert().values(maMonTrongBua=item, **leaf))
    return {
        "maThucDon": key,
        "start": start.isoformat(),
        "message": "Lưu thực đơn tuần thành công!",
    }
