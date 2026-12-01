"""UC3.2 student submissions. Pending recipes never write public catalog/menus."""

from decimal import Decimal
from fractions import Fraction

import sqlalchemy as sa

from backend.app.services import auth, dish_types, menus
from backend.app.services.db_integrity import ingredient_key, replace_recipe_version
from backend.app.services.profile import table as t
from backend.app.services.recipe_content import FIELDS, fields


def history(cn, account, before=None):
    proposal = t("DeXuatMon")
    statement = sa.select(
        proposal.c.maDeXuat,
        proposal.c.tenMon,
        proposal.c.trangThaiDuyet,
        proposal.c.lyDoTuChoi,
        proposal.c.loaiMon,
        proposal.c.loaiChayMan,
        proposal.c.huongDanCheBien,
        proposal.c.duongDanAnh,
        *(proposal.c[key] for key in FIELDS),
    ).where(proposal.c.maNguoiGui == account)
    if before is not None:
        statement = statement.where(proposal.c.maDeXuat < before)
    rows = cn.execute(statement.order_by(proposal.c.maDeXuat.desc()).limit(21)).mappings().all()

    items = []
    for row in rows[:20]:
        item = dict(row)
        item.update(fields(row))
        item["maDeXuat"] = str(row["maDeXuat"])
        lines = cn.execute(
            sa.select(
                t("DeXuatThanhPhan").c.soDong,
                t("DeXuatThanhPhan").c.tenNguyenLieuDeXuat,
                t("DeXuatThanhPhan").c.soLuong,
                t("DeXuatThanhPhan").c.donViDeXuat,
                t("DeXuatThanhPhan").c.giaUocTinh,
                t("DeXuatThanhPhan").c.duongDanAnh,
            )
            .where(t("DeXuatThanhPhan").c.maDeXuat == row["maDeXuat"])
            .order_by(t("DeXuatThanhPhan").c.soDong)
        ).mappings().all()
        item["ingredients"] = [
            dict(
                tenNguyenLieu=line["tenNguyenLieuDeXuat"],
                soLuong=str(line["soLuong"]).rstrip("0").rstrip(".") if line["soLuong"] is not None else "",
                donVi=line["donViDeXuat"] or "",
                giaUocTinh=str(line["giaUocTinh"]) if line["giaUocTinh"] is not None else "",
                duongDanAnh=line["duongDanAnh"],
            )
            for line in lines
        ]
        tools = list(
            cn.execute(
                sa.select(t("DungCu").c.tenDungCu)
                .select_from(
                    t("DeXuatDungCu").join(
                        t("DungCu"), t("DeXuatDungCu").c.maDungCu == t("DungCu").c.maDungCu
                    )
                )
                .where(t("DeXuatDungCu").c.maDeXuat == row["maDeXuat"])
            ).scalars().all()
        )
        try:
            tools.extend(
                cn.execute(
                    sa.select(t("DeXuatDungCuMoi").c.tenDungCu).where(
                        t("DeXuatDungCuMoi").c.maDeXuat == row["maDeXuat"]
                    )
                ).scalars().all()
            )
        except Exception:
            pass
        item["tools"] = tools
        item["meals"] = list(
            cn.execute(
                sa.select(t("DeXuatBua").c.loaiBua).where(
                    t("DeXuatBua").c.maDeXuat == row["maDeXuat"]
                )
            ).scalars().all()
        )
        costs = []
        for line in lines:
            if line["giaUocTinh"] is not None and line["soLuong"] is not None:
                costs.append(Fraction(line["soLuong"]) * Fraction(line["giaUocTinh"]))
        item["tongTienUocTinh"] = (
            str((2 * sum(costs).numerator + sum(costs).denominator) // (2 * sum(costs).denominator))
            if costs
            else None
        )
        items.append(item)

    return {
        "items": items,
        "nextBefore": str(rows[19]["maDeXuat"]) if len(rows) > 20 else None,
    }


def options(cn):
    units = {r["maDonVi"]: r for r in cn.execute(sa.select(t("DonVi"))).mappings().all()}
    factors = cn.execute(sa.select(t("NguyenLieuDonVi"))).mappings().all()
    ingredients = []
    for row in (
        cn.execute(
            sa.select(t("NguyenLieu"))
            .where(t("NguyenLieu").c.trangThai == "DANG_SU_DUNG")
            .order_by(t("NguyenLieu").c.maNguyenLieu)
        )
        .mappings()
        .all()
    ):
        ingredients.append(
            dict(
                maNguyenLieu=row["maNguyenLieu"],
                tenNguyenLieu=row["tenNguyenLieu"],
                duongDanAnh=row["duongDanAnh"],
                units=[
                    dict(maDonVi=f["maDonVi"], kyHieu=units[f["maDonVi"]]["kyHieu"])
                    for f in factors
                    if f["maNguyenLieu"] == row["maNguyenLieu"]
                ],
            )
        )
    tools = [
        dict(maDungCu=r["maDungCu"], tenDungCu=r["tenDungCu"])
        for r in cn.execute(
            sa.select(t("DungCu"))
            .where(t("DungCu").c.trangThai == "DANG_SU_DUNG")
            .order_by(t("DungCu").c.maDungCu)
        )
        .mappings()
        .all()
    ]
    return dict(ingredients=ingredients, tools=tools)


def utf16(value, limit):
    value = value.strip()
    if not value or len(value.encode("utf-16-le")) // 2 > limit:
        raise auth.AuthError(
            422, "INVALID_PROPOSAL_TEXT", "Tên hoặc đơn vị còn thiếu hoặc vượt độ dài cho phép."
        )
    return value


def prepare_lines(cn, lines):
    seen = set()
    persist = []
    costs = []
    complete = True
    for row in lines:
        quantity = row["soLuong"]
        if row.get("maNguyenLieu") is not None:
            identity = row["maNguyenLieu"]
            if identity in seen:
                raise auth.AuthError(
                    422,
                    "DUPLICATE_INGREDIENT",
                    "Vui lòng gộp nguyên liệu có sẵn bị trùng vào một dòng; không tự cộng khác đơn vị.",
                )
            seen.add(identity)
            ingredient = (
                cn.execute(
                    sa.select(t("NguyenLieu")).where(
                        t("NguyenLieu").c.maNguyenLieu == identity,
                        t("NguyenLieu").c.trangThai == "DANG_SU_DUNG",
                    )
                )
                .mappings()
                .one_or_none()
            )
            factor = (
                cn.execute(
                    sa.select(t("NguyenLieuDonVi")).where(
                        t("NguyenLieuDonVi").c.maNguyenLieu == identity,
                        t("NguyenLieuDonVi").c.maDonVi == row["maDonVi"],
                    )
                )
                .mappings()
                .one_or_none()
            )
            if ingredient is None or factor is None:
                raise auth.AuthError(
                    422,
                    "INVALID_INGREDIENT_UNIT",
                    "Nguyên liệu hoặc đơn vị không còn hợp lệ trong danh mục.",
                )
            unit = (
                cn.execute(sa.select(t("DonVi")).where(t("DonVi").c.maDonVi == row["maDonVi"]))
                .mappings()
                .one()
            )
            persist.append(
                dict(
                    maNguyenLieuDaChon=identity,
                    maDonViDaChon=row["maDonVi"],
                    kyHieuDonViDaChon=unit["kyHieu"],
                    soLuong=quantity,
                    tenNguyenLieuMoi=None,
                    tenDonViDeXuat=None,
                    giaUocTinh=None,
                    maNguyenLieuSauDuyet=None,
                )
            )
            price_factor = cn.scalar(
                sa.select(t("NguyenLieuDonVi").c.heSoQuyDoi).where(
                    t("NguyenLieuDonVi").c.maNguyenLieu == identity,
                    t("NguyenLieuDonVi").c.maDonVi == ingredient["maDonViTinhGia"],
                )
            )
            price = ingredient["giaThamChieu"]
            standard_factor = cn.scalar(
                sa.select(t("NguyenLieuDonVi").c.heSoQuyDoi).where(
                    t("NguyenLieuDonVi").c.maNguyenLieu == identity,
                    t("NguyenLieuDonVi").c.maDonVi == ingredient["maDonViChuan"],
                )
            )
            if (
                price is None
                or price_factor is None
                or standard_factor != 1
                or price <= 0
                or price_factor <= 0
                or factor["heSoQuyDoi"] <= 0
            ):
                complete = False
                continue
            raw = (
                Fraction(quantity)
                * Fraction(factor["heSoQuyDoi"])
                * Fraction(price)
                / Fraction(price_factor)
            )
        else:
            name = utf16(row["tenNguyenLieuMoi"], 200)
            unit = utf16(row["tenDonViDeXuat"], 200)
            try:
                key = ingredient_key(name)
            except ValueError:
                raise auth.AuthError(
                    422, "INVALID_NEW_INGREDIENT", "Tên nguyên liệu mới không hợp lệ."
                ) from None
            if (
                cn.scalar(
                    sa.select(t("NguyenLieu").c.maNguyenLieu).where(
                        t("NguyenLieu").c.tenNguyenLieu == key,
                        t("NguyenLieu").c.trangThai != "RIENG_TU",
                    )
                )
                is not None
            ):
                raise auth.AuthError(
                    422,
                    "EXISTING_INGREDIENT_REQUIRED",
                    "Nguyên liệu đã có trong danh mục. Vui lòng chọn từ danh mục thay vì nhập tên mới.",
                )
            persist.append(
                dict(
                    maNguyenLieuDaChon=None,
                    maDonViDaChon=None,
                    kyHieuDonViDaChon=None,
                    soLuong=quantity,
                    tenNguyenLieuMoi=name,
                    tenDonViDeXuat=unit,
                    giaUocTinh=row["giaUocTinh"],
                    maNguyenLieuSauDuyet=None,
                )
            )
            raw = Fraction(quantity) * Fraction(row["giaUocTinh"])
        costs.append((2 * raw.numerator + raw.denominator) // (2 * raw.denominator))
    total = sum(costs) if complete else None
    raw_lines = []
    for index, row in enumerate(persist, 1):
        selected = row["maNguyenLieuDaChon"]
        label = (
            cn.scalar(
                sa.select(t("NguyenLieu").c.tenNguyenLieu).where(
                    t("NguyenLieu").c.maNguyenLieu == selected
                )
            )
            if selected is not None
            else row["tenNguyenLieuMoi"]
        )
        raw_lines.append(
            dict(
                soDong=index,
                tenNguyenLieuDeXuat=label,
                soLuong=row["soLuong"],
                donViDeXuat=row["kyHieuDonViDaChon"]
                if selected is not None
                else row["tenDonViDeXuat"],
                giaUocTinh=row["giaUocTinh"],
            )
        )
    return raw_lines, dict(
        tongDuKien=str(total) if total is not None else None,
        complete=complete,
        message=None
        if complete
        else "Chưa đủ dữ liệu để tính tổng chi phí dự kiến. Quản trị viên sẽ chuẩn hóa thông tin khi xét duyệt.",
    )


def per_person_lines(lines, people=1):
    """Normalize once at the request boundary; never round user quantities silently."""
    if type(people) is not int or people < 1 or people > 9223372036854775807:
        raise auth.AuthError(
            422, "INVALID_RECIPE_PEOPLE", "Số người của công thức phải là số nguyên từ 1 trở lên."
        )
    normalized = []
    for index, row in enumerate(lines, 1):
        scaled = Fraction(row["soLuong"]) * 1000 / people
        if scaled.denominator != 1 or scaled.numerator < 1:
            raise auth.AuthError(
                422,
                "RECIPE_QUANTITY_PRECISION",
                f"Nguyên liệu dòng {index}: chia cho {people} người chưa biểu diễn được chính xác đến 0,001 đơn vị/người. Hãy điều chỉnh lượng hoặc chọn đơn vị nhỏ hơn; hệ thống không tự làm tròn.",
            )
        if scaled.numerator >= 10**18:
            raise auth.AuthError(
                422, "RECIPE_QUANTITY_OVERFLOW", f"Định lượng dòng {index} vượt khả năng lưu trữ."
            )
        normalized.append(row | {"soLuong": Decimal(scaled.numerator) / 1000})
    return normalized


def recipe_quote(cn, lines, people=1):
    result = prepare_lines(cn, per_person_lines(lines, people))[1]
    whole = prepare_lines(cn, lines)[1]
    return result | {
        "soNguoiCongThuc": people,
        "donViKhauPhan": "1 người",
        "tongCaCongThuc": whole["tongDuKien"],
    }


def _resolve_private_unit(cn, unit_label):
    key = ingredient_key(unit_label)
    rows = cn.execute(sa.select(t("DonVi"))).mappings().all()
    for row in rows:
        if ingredient_key(row["kyHieu"]) == key or ingredient_key(row["tenDonVi"]) == key:
            return row["maDonVi"]
    return cn.execute(
        t("DonVi")
        .insert()
        .values(tenDonVi=utf16(unit_label, 200), kyHieu=utf16(unit_label, 30), nhomDoLuong="KHAC")
    ).inserted_primary_key[0]


def _default_ingredient_group(cn):
    rows = cn.execute(sa.select(t("NhomNguyenLieu")).order_by(t("NhomNguyenLieu").c.maNhom)).mappings().all()
    for row in rows:
        if "khác" in row["tenNhom"].casefold():
            return row["maNhom"]
    return rows[0]["maNhom"]


def submit(cn, account, payload):
    payload = payload | {
        "ingredients": per_person_lines(payload["ingredients"], payload.get("soNguoiCongThuc", 1))
    }
    menus.lock_account(cn, account, True)
    kind = payload.get("loaiMon")
    if kind is not None and kind not in dish_types.TYPES:
        raise auth.AuthError(422, "INVALID_DISH_TYPE", "Loại món không hợp lệ.")
    name = utf16(payload["tenMon"], 200)
    instructions = fields(payload)["huongDanCheBien"]
    if not instructions:
        raise auth.AuthError(422, "MISSING_INSTRUCTIONS", "Vui lòng bổ sung các bước chế biến.")
    if len(set(payload["dungCu"])) != len(payload["dungCu"]) or len(set(payload["buaAn"])) != len(
        payload["buaAn"]
    ):
        raise auth.AuthError(422, "DUPLICATE_OPTIONS", "Lựa chọn bữa hoặc dụng cụ bị trùng.")
    tools = set(
        cn.execute(
            sa.select(t("DungCu").c.maDungCu).where(
                t("DungCu").c.maDungCu.in_(payload["dungCu"]),
                t("DungCu").c.trangThai == "DANG_SU_DUNG",
            )
        ).scalars()
    )
    if tools != set(payload["dungCu"]):
        raise auth.AuthError(422, "INVALID_TOOLS", "Dụng cụ không còn hợp lệ. Vui lòng chọn lại.")
    new_tools = [utf16(name, 200) for name in payload.get("dungCuMoi", [])]
    if not tools and not new_tools:
        raise auth.AuthError(422, "TOOL_REQUIRED", "Vui lòng chọn hoặc đề xuất ít nhất một dụng cụ.")
    keys = {ingredient_key(name) for name in new_tools}
    if len(keys) != len(new_tools):
        raise auth.AuthError(422, "DUPLICATE_NEW_TOOLS", "Tên dụng cụ đề xuất bị trùng.")
    lines, quote = prepare_lines(cn, payload["ingredients"])
    for line, source in zip(lines, payload["ingredients"]):
        line["duongDanAnh"] = source.get("duongDanAnh")
    identity = cn.execute(
        t("DeXuatMon")
        .insert()
        .values(
            loaiMon=kind,
            maNguoiGui=account,
            maNguoiDuyet=None,
            tenMon=name,
            loaiChayMan=payload["loaiChayMan"],
            huongDanCheBien=instructions,
            **{key: value for key, value in fields(payload).items() if key != "huongDanCheBien"},
            duongDanAnh=payload.get("duongDanAnh"),
            trangThaiDuyet="CHO_DUYET",
            lyDoTuChoi=None,
            maPhienBanSauDuyet=None,
        )
    ).inserted_primary_key[0]
    cn.execute(t("DeXuatThanhPhan").insert(), [dict(maDeXuat=identity, **row) for row in lines])
    if tools:
        cn.execute(t("DeXuatDungCu").insert(), [
            dict(maDeXuat=identity, maDungCu=tool) for tool in payload["dungCu"]
        ])
    if new_tools:
        cn.execute(t("DeXuatDungCuMoi").insert(), [
            dict(maDeXuat=identity, tenDungCu=tool) for tool in new_tools
        ])
    cn.execute(
        t("DeXuatBua").insert(),
        [dict(maDeXuat=identity, loaiBua=meal) for meal in payload["buaAn"]],
    )
    private_dish = None
    ready = bool(kind and quote["complete"])
    if ready:
        resolved_ingredients = []
        default_group = None
        for r in payload["ingredients"]:
            if r.get("maNguyenLieu") is not None:
                resolved_ingredients.append(
                    {k: r[k] for k in ("maNguyenLieu", "maDonVi", "soLuong")}
                )
                continue
            if default_group is None:
                default_group = _default_ingredient_group(cn)
            unit_id = _resolve_private_unit(cn, r["tenDonViDeXuat"])
            nl_code = cn.execute(
                t("NguyenLieu")
                .insert()
                .values(
                    maNhom=default_group,
                    maDonViChuan=unit_id,
                    maDonViTinhGia=unit_id,
                    tenNguyenLieu=utf16(r["tenNguyenLieuMoi"], 200),
                    giaThamChieu=r["giaUocTinh"],
                    trangThai="RIENG_TU",
                    duongDanAnh=r.get("duongDanAnh"),
                    maDeXuatNguon=identity,
                )
            ).inserted_primary_key[0]
            cn.execute(
                t("NguyenLieuDonVi").insert().values(
                    maNguyenLieu=nl_code, maDonVi=unit_id, heSoQuyDoi=1
                )
            )
            resolved_ingredients.append(
                dict(maNguyenLieu=nl_code, maDonVi=unit_id, soLuong=r["soLuong"])
            )
        private_tool_ids = [
            cn.execute(
                t("DungCu")
                .insert()
                .values(tenDungCu=tool_name, trangThai="RIENG_TU", maDeXuatNguon=identity)
            ).inserted_primary_key[0]
            for tool_name in new_tools
        ]
        private_dish = cn.execute(
            t("MonAn").insert().values(trangThai="RIENG_TU", maDeXuatNguon=identity)
        ).inserted_primary_key[0]
        replace_recipe_version(
            cn,
            private_dish,
            dict(
                tenMon=name,
                loaiChayMan=payload["loaiChayMan"],
                loaiMon=kind,
                huongDanCheBien=instructions,
                **{key: value for key, value in fields(payload).items() if key != "huongDanCheBien"},
                duongDanAnh=payload.get("duongDanAnh"),
                ngayTao=auth.utcnow(),
            ),
            resolved_ingredients,
            list(payload["dungCu"]) + private_tool_ids,
            payload["buaAn"],
        )
    return dict(
        privateReady=ready,
        maMonRieng=private_dish,
        privateMessage="Món đã có thể được gợi ý riêng cho bạn khi phù hợp hồ sơ."
        if ready
        else "Món chưa được gợi ý riêng: cần loại món và nguyên liệu có giá, quy đổi hợp lệ.",
        maDeXuat=identity,
        trangThai="CHO_DUYET",
        quote=quote,
        message="Gửi đề xuất thành công! Đang chờ duyệt công khai. "
        + (
            "Món có thể được gợi ý riêng cho bạn khi phù hợp hồ sơ."
            if ready
            else "Chưa dùng riêng được: cần loại món và nguyên liệu đủ giá, quy đổi."
        ),
    )
