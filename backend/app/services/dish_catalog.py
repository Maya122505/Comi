"""UC6.1/6.2/6.4: immutable recipe versions, separate dish availability."""

import hashlib
import json
import unicodedata
from decimal import Decimal, InvalidOperation

import sqlalchemy as sa

from backend.app.services import auth, proposals
from backend.app.services.db_integrity import replace_recipe_version
from backend.app.services.profile import table as t
from backend.app.services.recipe_content import fields


def listing(cn, q="", state=None):
    dish, ver = t("MonAn"), t("PhienBanMon")
    stmt = (
        sa.select(
            dish.c.maMon,
            dish.c.trangThai,
            ver.c.maPhienBan,
            ver.c.tenMon,
            ver.c.loaiChayMan,
            ver.c.loaiMon,
            ver.c.duongDanAnh,
        )
        .join(ver, ver.c.maMon == dish.c.maMon)
        .where(ver.c.trangThaiPhienBan == "HIEU_LUC", dish.c.trangThai != "RIENG_TU")
    )
    if state:
        stmt = stmt.where(dish.c.trangThai == state)
    key = unicodedata.normalize("NFC", q).casefold().strip()
    return [
        dict(r)
        for r in cn.execute(stmt.order_by(dish.c.maMon)).mappings()
        if key in unicodedata.normalize("NFC", r["tenMon"]).casefold()
    ]


def detail(cn, identity, write=False):
    dish, ver = t("MonAn"), t("PhienBanMon")
    stmt = sa.select(dish).where(dish.c.maMon == identity)
    if write:
        stmt = stmt.with_hint(dish, "WITH (UPDLOCK,HOLDLOCK)", dialect_name="mssql")
    row = cn.execute(stmt).mappings().one_or_none()
    if row is None or row["trangThai"] == "RIENG_TU":
        raise auth.AuthError(
            404, "DISH_NOT_FOUND", "Món ăn không còn tồn tại. Vui lòng tải lại danh sách."
        )
    current = (
        cn.execute(
            sa.select(ver).where(ver.c.maMon == identity, ver.c.trangThaiPhienBan == "HIEU_LUC")
        )
        .mappings()
        .one_or_none()
    )
    if current is None:
        raise auth.AuthError(
            409,
            "DISH_VERSION_MISSING",
            "Không tìm thấy phiên bản hiện hành. Vui lòng tải lại danh sách.",
        )
    version = current["maPhienBan"]
    recipe, ing, unit = t("CongThucNguyenLieu"), t("NguyenLieu"), t("DonVi")
    ingredients = [
        dict(
            maNguyenLieu=r["maNguyenLieu"],
            tenNguyenLieu=r["tenNguyenLieu"],
            soLuong=str(r["soLuong"]),
            maDonVi=r["maDonVi"],
            donVi=r["kyHieu"],
            duongDanAnh=r["duongDanAnh"],
        )
        for r in cn.execute(
            sa.select(
                recipe.c.maNguyenLieu,
                ing.c.tenNguyenLieu,
                ing.c.duongDanAnh,
                recipe.c.soLuong,
                recipe.c.maDonVi,
                unit.c.kyHieu,
            )
            .select_from(
                recipe.join(ing, ing.c.maNguyenLieu == recipe.c.maNguyenLieu).join(
                    unit, unit.c.maDonVi == recipe.c.maDonVi
                )
            )
            .where(recipe.c.maPhienBan == version)
            .order_by(recipe.c.maNguyenLieu)
        ).mappings()
    ]
    tools = list(
        cn.execute(
            sa.select(t("MonDungCu").c.tenDungCuChot)
            .where(t("MonDungCu").c.maPhienBan == version)
            .order_by(t("MonDungCu").c.maDungCu)
        ).scalars()
    )
    result = dict(
        maMon=identity,
        trangThai=row["trangThai"],
        maPhienBan=version,
        tenMon=current["tenMon"],
        **fields(current),
        loaiChayMan=current["loaiChayMan"],
        loaiMon=current["loaiMon"],
        duongDanAnh=current["duongDanAnh"],
        ingredients=ingredients,
        tools=tools,
    )
    for key, name, column in [
        ("dungCu", "MonDungCu", "maDungCu"),
        ("buaAn", "BuaPhuHop", "loaiBua"),
    ]:
        obj = t(name)
        result[key] = list(
            cn.execute(
                sa.select(obj.c[column]).where(obj.c.maPhienBan == version).order_by(obj.c[column])
            ).scalars()
        )
    result["token"] = hashlib.sha256(
        json.dumps(result, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    return result


def validate(cn, payload, lock=False):
    name = proposals.utf16(payload["tenMon"], 200)
    instructions = fields(payload)["huongDanCheBien"]
    if (
        not instructions
        or not payload["ingredients"]
        or not payload["dungCu"]
        or not payload["buaAn"]
        or payload["loaiChayMan"] not in {"CHAY", "MAN"}
        or not set(payload["buaAn"]) <= {"SANG", "TRUA", "TOI"}
        or len(set(payload["buaAn"])) != len(payload["buaAn"])
        or len(set(payload["dungCu"])) != len(payload["dungCu"])
    ):
        raise auth.AuthError(
            422, "INVALID_RECIPE", "Vui lòng bổ sung hướng dẫn và kiểm tra bữa ăn, dụng cụ."
        )
    if any(r.get("maNguyenLieu") is None for r in payload["ingredients"]):
        raise auth.AuthError(
            422,
            "CATALOG_INGREDIENT_REQUIRED",
            "Vui lòng chọn nguyên liệu đang sử dụng trong danh mục.",
        )
    if lock:
        for identity in sorted({r["maNguyenLieu"] for r in payload["ingredients"]}):
            for obj in [t("NguyenLieu"), t("NguyenLieuDonVi")]:
                cn.execute(
                    sa.select(obj)
                    .where(obj.c.maNguyenLieu == identity)
                    .with_hint(obj, "WITH (HOLDLOCK)", dialect_name="mssql")
                ).all()
    tools_stmt = sa.select(t("DungCu").c.maDungCu).where(
        t("DungCu").c.maDungCu.in_(payload["dungCu"]), t("DungCu").c.trangThai == "DANG_SU_DUNG"
    )
    if lock:
        tools_stmt = tools_stmt.with_hint(t("DungCu"), "WITH (HOLDLOCK)", dialect_name="mssql")
    if set(cn.execute(tools_stmt).scalars()) != set(payload["dungCu"]):
        raise auth.AuthError(422, "INVALID_TOOLS", "Vui lòng chọn dụng cụ đang sử dụng.")

    def line_error(index, line, message, code):
        label = cn.scalar(
            sa.select(t("NguyenLieu").c.tenNguyenLieu).where(
                t("NguyenLieu").c.maNguyenLieu == line["maNguyenLieu"]
            )
        )
        return auth.AuthError(
            422,
            code,
            f"Dòng nguyên liệu {index + 1}" + (f" ({label})" if label else "") + ": " + message,
        )

    try:
        _, quote = proposals.prepare_lines(cn, payload["ingredients"])
    except auth.AuthError as error:
        for index, line in enumerate(payload["ingredients"]):
            try:
                proposals.prepare_lines(cn, [line])
            except auth.AuthError as source_error:
                raise line_error(index, line, source_error.message, source_error.code) from None
        raise error
    if not quote["complete"]:
        for index, line in enumerate(payload["ingredients"]):
            if not proposals.prepare_lines(cn, [line])[1]["complete"]:
                raise line_error(
                    index,
                    line,
                    "Chưa đủ dữ liệu tính chi phí. Vui lòng kiểm tra giá tham chiếu và đơn vị quy đổi.",
                    "DISH_COST_INCOMPLETE",
                )
        raise auth.AuthError(
            422,
            "DISH_COST_INCOMPLETE",
            "Chưa đủ dữ liệu tính chi phí. Vui lòng kiểm tra giá tham chiếu và đơn vị quy đổi của nguyên liệu.",
        )
    return name, instructions, quote


def save(cn, payload, identity=None):
    old = detail(cn, identity, True) if identity is not None else None
    if old and payload["expectedToken"] != old["token"]:
        raise auth.AuthError(409, "DISH_CHANGED", "Món ăn đã thay đổi. Vui lòng tải lại danh sách.")
    name, instructions, quote = validate(cn, payload, True)
    now = auth.utcnow()
    if old is None:
        identity = cn.execute(
            t("MonAn").insert().values(trangThai="CONG_KHAI")
        ).inserted_primary_key[0]
    replace_recipe_version(
        cn,
        identity,
        dict(
            tenMon=name,
            loaiChayMan=payload["loaiChayMan"],
            loaiMon=payload.get("loaiMon", old["loaiMon"] if old else None),
            duongDanAnh=payload.get("duongDanAnh", old.get("duongDanAnh") if old else None),
            **fields(payload),
            ngayTao=now,
        ),
        [{k: r[k] for k in ["maNguyenLieu", "maDonVi", "soLuong"]} for r in payload["ingredients"]],
        payload["dungCu"],
        payload["buaAn"],
    )
    return detail(cn, identity) | {
        "quote": quote,
        "message": "Cập nhật thông tin món ăn thành công" if old else "Thêm món ăn thành công!",
    }


def availability(cn, identity, token, activate):
    old = detail(cn, identity, True)
    expected = "NGUNG_PHUC_VU" if activate else "CONG_KHAI"
    if token != old["token"] or old["trangThai"] != expected:
        raise auth.AuthError(
            409, "DISH_CHANGED", "Trạng thái món ăn đã thay đổi. Vui lòng tải lại danh sách."
        )
    quote = None
    if activate:
        _, _, quote = validate(cn, old, True)
    cn.execute(
        t("MonAn")
        .update()
        .where(t("MonAn").c.maMon == identity)
        .values(trangThai="CONG_KHAI" if activate else "NGUNG_PHUC_VU")
    )
    return detail(cn, identity) | {
        "quote": quote,
        "message": "Đã kích hoạt lại món ăn" if activate else "Đã ngừng phục vụ món ăn",
    }


def _parse_int_opt(value, index, field_name):
    if value is None or not str(value).strip():
        return None
    s = str(value).strip()
    if not s.isascii() or not s.isdigit() or int(s) > 2147483647:
        raise auth.AuthError(
            422, "INVALID_RECIPE_TIME", f"Dòng dữ liệu {index}: {field_name} phải là số phút nguyên không âm."
        )
    return int(s)


def _bulk_create_groups(cn, indexed_rows):
    if not indexed_rows:
        return 0

    existing_names = {
        r.strip().casefold()
        for r in cn.execute(
            sa.select(t("PhienBanMon").c.tenMon)
            .join(t("MonAn"), t("MonAn").c.maMon == t("PhienBanMon").c.maMon)
            .where(
                t("PhienBanMon").c.trangThaiPhienBan == "HIEU_LUC",
                t("MonAn").c.trangThai.in_(["CONG_KHAI", "NGUNG_PHUC_VU"]),
            )
        ).scalars()
    }
    nl_by_name = {
        r["tenNguyenLieu"].strip().casefold(): r["maNguyenLieu"]
        for r in cn.execute(
            sa.select(t("NguyenLieu").c.maNguyenLieu, t("NguyenLieu").c.tenNguyenLieu).where(
                t("NguyenLieu").c.trangThai == "DANG_SU_DUNG"
            )
        ).mappings()
    }
    dv_map = {}
    for r in cn.execute(sa.select(t("DonVi").c.maDonVi, t("DonVi").c.kyHieu, t("DonVi").c.tenDonVi)).mappings():
        if r["kyHieu"]:
            dv_map[r["kyHieu"].strip().casefold()] = r["maDonVi"]
        if r["tenDonVi"]:
            dv_map[r["tenDonVi"].strip().casefold()] = r["maDonVi"]
    dc_by_name = {
        r["tenDungCu"].strip().casefold(): r["maDungCu"]
        for r in cn.execute(
            sa.select(t("DungCu").c.maDungCu, t("DungCu").c.tenDungCu).where(
                t("DungCu").c.trangThai == "DANG_SU_DUNG"
            )
        ).mappings()
    }

    meal_aliases = {
        "sang": "SANG", "sáng": "SANG", "bữa sáng": "SANG",
        "trua": "TRUA", "trưa": "TRUA", "bữa trưa": "TRUA",
        "toi": "TOI", "tối": "TOI", "bữa tối": "TOI",
    }

    groups = {}
    for index, row in indexed_rows:
        dish_name = (row.get("tenMon") or "").strip()
        if not dish_name:
            raise auth.AuthError(422, "INVALID_RECIPE", f"Dòng dữ liệu {index}: Món mới cần có tên món (tenMon).")
        groups.setdefault(dish_name.casefold(), []).append((index, dish_name, row))

    created_count = 0
    for norm_name, items in groups.items():
        first_idx, dish_name, _ = items[0]
        if norm_name in existing_names:
            raise auth.AuthError(
                409, "DISH_EXISTS", f"Dòng dữ liệu {first_idx}: Món '{dish_name}' đã tồn tại trong kho."
            )

        def pick(field_name):
            for _, _, r in items:
                val = r.get(field_name)
                if val is not None and str(val).strip():
                    return str(val).strip()
            return None

        loai_mon = pick("loaiMon")
        loai_chay_man = pick("loaiChayMan")
        huong_dan = pick("huongDanCheBien")
        if not loai_mon or not loai_chay_man or not huong_dan:
            raise auth.AuthError(
                422,
                "INVALID_RECIPE",
                f"Món mới '{dish_name}' (dòng {first_idx}): Vui lòng điền đủ loaiMon, loaiChayMan và huongDanCheBien.",
            )

        raw_tools = pick("dungCu")
        if not raw_tools:
            raise auth.AuthError(
                422,
                "INVALID_TOOLS",
                f"Món mới '{dish_name}' (dòng {first_idx}): Thiếu cột dungCu (vd: Nồi, Chảo).",
            )
        dung_cu_ids = []
        for tool_part in raw_tools.split(","):
            t_key = tool_part.strip().casefold()
            if not t_key:
                continue
            tool_id = dc_by_name.get(t_key)
            if tool_id is None:
                raise auth.AuthError(
                    422, "INVALID_TOOLS", f"Món mới '{dish_name}': Không tìm thấy dụng cụ '{tool_part.strip()}'."
                )
            if tool_id not in dung_cu_ids:
                dung_cu_ids.append(tool_id)

        raw_meals = pick("buaPhuHop")
        if raw_meals:
            bua_an = []
            for m_part in raw_meals.split(","):
                m_key = m_part.strip().casefold()
                if not m_key:
                    continue
                mapped = meal_aliases.get(m_key, m_part.strip().upper())
                if mapped not in {"SANG", "TRUA", "TOI"}:
                    raise auth.AuthError(
                        422, "INVALID_RECIPE", f"Món mới '{dish_name}': Bữa phù hợp không hợp lệ ('{m_part.strip()}')."
                    )
                if mapped not in bua_an:
                    bua_an.append(mapped)
        else:
            bua_an = ["TRUA", "TOI"]

        ingredients = []
        for idx, _, r in items:
            ing_name = (r.get("tenNguyenLieu") or "").strip()
            qty_raw = (r.get("soLuong") or "").strip().replace(",", ".")
            unit_raw = (r.get("donVi") or "").strip()
            if not ing_name and not qty_raw and not unit_raw:
                continue
            if not ing_name or not qty_raw or not unit_raw:
                raise auth.AuthError(
                    422,
                    "INVALID_RECIPE",
                    f"Dòng {idx} (món '{dish_name}'): Cần nhập đủ tenNguyenLieu, soLuong và donVi.",
                )
            nl_id = nl_by_name.get(ing_name.casefold())
            if nl_id is None:
                raise auth.AuthError(
                    422,
                    "CATALOG_INGREDIENT_REQUIRED",
                    f"Dòng {idx} (món '{dish_name}'): Nguyên liệu '{ing_name}' chưa có trong kho.",
                )
            dv_id = dv_map.get(unit_raw.casefold())
            if dv_id is None:
                raise auth.AuthError(
                    422,
                    "INVALID_UNIT",
                    f"Dòng {idx} (món '{dish_name}'): Không tìm thấy đơn vị '{unit_raw}'.",
                )
            try:
                qty = Decimal(qty_raw)
            except InvalidOperation:
                raise auth.AuthError(
                    422, "INVALID_QUANTITY", f"Dòng {idx} (món '{dish_name}'): Số lượng '{qty_raw}' không hợp lệ."
                ) from None
            if qty <= 0:
                raise auth.AuthError(
                    422, "INVALID_QUANTITY", f"Dòng {idx} (món '{dish_name}'): Số lượng phải lớn hơn 0."
                )
            ingredients.append({"maNguyenLieu": nl_id, "maDonVi": dv_id, "soLuong": qty})

        if not ingredients:
            raise auth.AuthError(
                422, "INVALID_RECIPE", f"Món mới '{dish_name}' (dòng {first_idx}): Cần ít nhất 1 dòng nguyên liệu."
            )

        payload = {
            "tenMon": dish_name,
            "loaiMon": loai_mon,
            "loaiChayMan": loai_chay_man,
            "moTaNgan": pick("moTaNgan"),
            "thoiGianChuanBi": _parse_int_opt(pick("thoiGianChuanBi"), first_idx, "thoiGianChuanBi"),
            "thoiGianNau": _parse_int_opt(pick("thoiGianNau"), first_idx, "thoiGianNau"),
            "doKho": pick("doKho"),
            "huongDanCheBien": huong_dan,
            "meoNau": pick("meoNau"),
            "duongDanAnh": pick("duongDanAnh"),
            "dungCu": dung_cu_ids,
            "buaAn": bua_an,
            "ingredients": ingredients,
        }
        try:
            created = save(cn, payload, identity=None)
            state = pick("trangThai")
            if state == "NGUNG_PHUC_VU":
                availability(cn, created["maMon"], created["token"], False)
        except auth.AuthError as error:
            raise auth.AuthError(
                error.status, error.code, f"Món mới '{dish_name}' (dòng {first_idx}): {error.message}"
            ) from error

        existing_names.add(norm_name)
        created_count += 1
    return created_count


def bulk_update(cn, rows):
    updated = skipped = 0
    create_rows = []
    for index, row in enumerate(rows, 1):
        identity = row.get("maMon")
        if identity is None:
            create_rows.append((index, row))
            continue
        try:
            old = detail(cn, identity, True)
        except auth.AuthError as error:
            if error.code not in {"DISH_NOT_FOUND", "DISH_VERSION_MISSING"}:
                raise
            skipped += 1
            continue

        changes = {
            key: value
            for key in ("tenMon", "loaiMon", "loaiChayMan")
            if (value := (row.get(key) or "").strip()) and value != old[key]
        }

        for key in ("moTaNgan", "thoiGianChuanBi", "thoiGianNau", "doKho", "huongDanCheBien", "meoNau"):
            value = row.get(key)
            if value is None or not str(value).strip():
                continue
            value = str(value).strip()
            if key in ("thoiGianChuanBi", "thoiGianNau"):
                value = _parse_int_opt(value, index, key)
            if value != old.get(key):
                changes[key] = value

        state = row.get("trangThai")
        change_state = state is not None and state != old["trangThai"]
        try:
            if changes:
                old = save(cn, old | changes | {"expectedToken": old["token"]}, identity)
            if change_state:
                availability(cn, identity, old["token"], state == "CONG_KHAI")
        except auth.AuthError as error:
            raise auth.AuthError(
                error.status, error.code, f"Dòng dữ liệu {index} (món {identity}): {error.message}"
            ) from error

        if changes or change_state:
            updated += 1
        else:
            skipped += 1

    created = _bulk_create_groups(cn, create_rows)
    if created and updated:
        msg = f"Đã thêm {created} món mới, cập nhật {updated} món ăn (bỏ qua {skipped} dòng)."
    elif created:
        msg = f"Đã thêm {created} món ăn mới vào kho."
    else:
        msg = f"Đã cập nhật {updated} món ăn (bỏ qua {skipped} dòng)."
    return {
        "updated": updated,
        "created": created,
        "skipped": skipped,
        "message": msg,
    }


def create_tool(cn, name):
    """Add a catalog tool; serialize duplicate-name checks without schema changes."""
    name = name.strip()
    if not name or len(name.encode("utf-16-le")) // 2 > 200:
        raise auth.AuthError(
            422, "INVALID_TOOL_NAME", "Vui lòng nhập tên dụng cụ từ 1 đến 200 ký tự."
        )
    tools = t("DungCu")
    existing = (
        cn.execute(
            sa.select(tools.c.tenDungCu).with_hint(
                tools, "WITH (TABLOCKX, HOLDLOCK)", dialect_name="mssql"
            )
        )
        .scalars()
        .all()
    )
    if name in existing:
        raise auth.AuthError(
            409, "TOOL_EXISTS", "Dụng cụ đã có trong danh mục. Vui lòng chọn dụng cụ hiện có."
        )
    identity = cn.execute(
        tools.insert().values(tenDungCu=name, trangThai="DANG_SU_DUNG")
    ).inserted_primary_key[0]
    return {"maDungCu": identity, "tenDungCu": name, "trangThai": "DANG_SU_DUNG"}
