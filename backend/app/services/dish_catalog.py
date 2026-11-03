"""UC6.1/6.2/6.4: immutable recipe versions, separate dish availability."""

import hashlib
import json
import unicodedata

import sqlalchemy as sa

from backend.app.services import auth, proposals
from backend.app.services.db_integrity import replace_recipe_version
from backend.app.services.profile import table as t


def listing(cn, q="", state=None):
    dish, ver = t("MonAn"), t("PhienBanMon")
    stmt = (
        sa.select(dish.c.maMon, dish.c.trangThai, ver.c.maPhienBan, ver.c.tenMon, ver.c.soPhienBan)
        .join(ver, ver.c.maMon == dish.c.maMon)
        .where(ver.c.trangThaiPhienBan == "HIEU_LUC")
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
    if row is None:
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
    ingredients = [
        dict(r) | {"soLuong": str(r["soLuong"])}
        for r in cn.execute(
            sa.select(t("CongThucNguyenLieu"))
            .where(t("CongThucNguyenLieu").c.maPhienBan == version)
            .order_by(t("CongThucNguyenLieu").c.maNguyenLieu)
        ).mappings()
    ]
    for r in ingredients:
        r.pop("maPhienBan")
    result = dict(
        maMon=identity,
        trangThai=row["trangThai"],
        maPhienBan=version,
        soPhienBan=current["soPhienBan"],
        tenMon=current["tenMon"],
        huongDanCheBien=current["huongDanCheBien"],
        loaiChayMan=current["loaiChayMan"],
        moTa=current["moTa"],
        ingredients=ingredients,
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
        + str(row["ngayCapNhat"]).encode()
    ).hexdigest()
    return result


def validate(cn, payload, lock=False):
    name = proposals.utf16(payload["tenMon"], 200)
    instructions = payload["huongDanCheBien"].strip()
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
            t("MonAn").insert().values(trangThai="CONG_KHAI", ngayTao=now, ngayCapNhat=now)
        ).inserted_primary_key[0]
    else:
        cn.execute(
            t("MonAn").update().where(t("MonAn").c.maMon == identity).values(ngayCapNhat=now)
        )
    replace_recipe_version(
        cn,
        identity,
        dict(
            tenMon=name,
            loaiChayMan=payload["loaiChayMan"],
            huongDanCheBien=instructions,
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
        .values(trangThai="CONG_KHAI" if activate else "NGUNG_PHUC_VU", ngayCapNhat=auth.utcnow())
    )
    return detail(cn, identity) | {
        "quote": quote,
        "message": "Đã kích hoạt lại món ăn" if activate else "Đã ngừng phục vụ món ăn",
    }
