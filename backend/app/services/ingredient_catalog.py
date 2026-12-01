"""UC7 catalog lifecycle on approved schema, preserving historical snapshots."""

import hashlib
import json

import sqlalchemy as sa

from backend.app.services import auth, proposals
from backend.app.services.db_integrity import ingredient_key
from backend.app.services.profile import table as t


def meta(cn):
    return dict(
        groups=[
            dict(r)
            for r in cn.execute(
                sa.select(t("NhomNguyenLieu").c.maNhom, t("NhomNguyenLieu").c.tenNhom)
            )
            .mappings()
            .all()
        ],
        units=[dict(r) for r in cn.execute(sa.select(t("DonVi"))).mappings().all()],
    )


def detail(cn, identity, write=False):
    obj = t("NguyenLieu")
    stmt = sa.select(obj).where(obj.c.maNguyenLieu == identity)
    if write:
        stmt = stmt.with_hint(obj, "WITH (UPDLOCK,HOLDLOCK)", dialect_name="mssql")
    row = cn.execute(stmt).mappings().one_or_none()
    if row is None:
        raise auth.AuthError(404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu.")
    factors = (
        cn.execute(
            sa.select(t("NguyenLieuDonVi"))
            .where(t("NguyenLieuDonVi").c.maNguyenLieu == identity)
            .order_by(t("NguyenLieuDonVi").c.maDonVi)
            .with_hint(t("NguyenLieuDonVi"), "WITH (HOLDLOCK)", dialect_name="mssql")
        )
        .mappings()
        .all()
    )
    result = dict(row)
    result["factors"] = [
        dict(maDonVi=r["maDonVi"], heSoQuyDoi=str(r["heSoQuyDoi"])) for r in factors
    ]
    if result["giaThamChieu"] is not None:
        result["giaThamChieu"] = str(result["giaThamChieu"])
    result["token"] = hashlib.sha256(
        json.dumps(result, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    return result


def listing(cn, q="", group=None, state=None):
    obj = t("NguyenLieu")
    stmt = sa.select(obj).where(obj.c.trangThai != "RIENG_TU")
    if q.strip():
        try:
            key = ingredient_key(q).replace("[", "[[]")
        except ValueError:
            raise auth.AuthError(422, "INVALID_SEARCH", "Nội dung tìm kiếm không hợp lệ.") from None
        stmt = stmt.where(obj.c.tenNguyenLieu.contains(key, autoescape=True))
    if group is not None:
        stmt = stmt.where(obj.c.maNhom == group)
    if state is not None:
        stmt = stmt.where(obj.c.trangThai == state)
    return [
        dict(r)
        | {"giaThamChieu": str(r["giaThamChieu"]) if r["giaThamChieu"] is not None else None}
        for r in cn.execute(stmt.order_by(obj.c.maNguyenLieu)).mappings().all()
    ]


def duplicate(cn, key, exclude=None):
    obj = t("NguyenLieu")
    stmt = sa.select(obj).where(obj.c.tenNguyenLieu == key, obj.c.trangThai != "RIENG_TU")
    if exclude is not None:
        stmt = stmt.where(obj.c.maNguyenLieu != exclude)
    row = cn.execute(stmt).mappings().one_or_none()
    if row:
        raise auth.AuthError(
            409,
            "DUPLICATE_INGREDIENT",
            f"Nguyên liệu này đã tồn tại trong danh mục: {row['maNguyenLieu']} — "
            + ("Đang sử dụng" if row["trangThai"] == "DANG_SU_DUNG" else "Ngừng sử dụng")
            + ".",
        )


def impact(cn, identity):
    row = detail(cn, identity)
    recipe, ver, dish = t("CongThucNguyenLieu"), t("PhienBanMon"), t("MonAn")
    links = [
        dict(r)
        for r in cn.execute(
            sa.select(
                ver.c.maMon,
                ver.c.tenMon,
                ver.c.trangThaiPhienBan,
                dish.c.trangThai,
            )
            .select_from(
                recipe.join(ver, ver.c.maPhienBan == recipe.c.maPhienBan).join(
                    dish, dish.c.maMon == ver.c.maMon
                )
            )
            .where(recipe.c.maNguyenLieu == identity)
            .order_by(ver.c.maMon, ver.c.maPhienBan)
        )
        .mappings()
        .all()
    ]
    return dict(ingredient=row, recipes=links)


def save(cn, payload, identity=None, *, validate_only=False):
    old = detail(cn, identity, True) if identity else None
    if old and payload["expectedToken"] != old["token"]:
        raise auth.AuthError(
            409, "CATALOG_CHANGED", "Bản ghi đã thay đổi. Vui lòng tải lại danh sách."
        )
    try:
        name = ingredient_key(proposals.utf16(payload["tenNguyenLieu"], 200))
        key = ingredient_key(name)
    except ValueError:
        raise auth.AuthError(422, "INVALID_NAME", "Tên nguyên liệu không hợp lệ.") from None
    duplicate(cn, key, identity)
    standard, priced = payload["maDonViChuan"], payload["maDonViTinhGia"]
    if old and standard != old["maDonViChuan"]:
        if (
            cn.scalar(
                sa.select(t("CongThucNguyenLieu").c.maPhienBan)
                .where(t("CongThucNguyenLieu").c.maNguyenLieu == identity)
                .limit(1)
            )
            is not None
        ):
            raise auth.AuthError(
                422,
                "STANDARD_UNIT_IN_USE",
                "Nguyên liệu đã được sử dụng trong công thức. Vui lòng giữ đơn vị chuẩn và cập nhật thông tin quy đổi.",
            )
        if not {r["maDonVi"] for r in old["factors"]} <= {r["maDonVi"] for r in payload["factors"]}:
            raise auth.AuthError(
                422,
                "CONVERSION_REBASE_INCOMPLETE",
                "Đổi đơn vị chuẩn cần khai báo lại đầy đủ các quy đổi đang có.",
            )
    factors = {r["maDonVi"]: r["heSoQuyDoi"] for r in old["factors"]} if old else {}
    supplied = {}
    for row in payload["factors"]:
        if row["maDonVi"] in supplied and supplied[row["maDonVi"]] != row["heSoQuyDoi"]:
            raise auth.AuthError(
                422, "CONFLICTING_CONVERSION", "Một đơn vị có nhiều hệ số mâu thuẫn."
            )
        supplied[row["maDonVi"]] = row["heSoQuyDoi"]
    factors.update(supplied)
    if standard in supplied and supplied[standard] != 1:
        raise auth.AuthError(
            422, "INVALID_STANDARD_FACTOR", "Một đơn vị chuẩn phải tương đương một đơn vị chuẩn."
        )
    factors[standard] = 1
    if priced not in factors:
        raise auth.AuthError(
            422, "PRICE_CONVERSION_REQUIRED", "Vui lòng nhập hệ số quy đổi cho đơn vị tính giá."
        )
    unit_ids = set(
        cn.execute(
            sa.select(t("DonVi").c.maDonVi).where(t("DonVi").c.maDonVi.in_(list(factors)))
        ).scalars()
    )
    if (
        unit_ids != set(factors)
        or cn.scalar(
            sa.select(t("NhomNguyenLieu").c.maNhom).where(
                t("NhomNguyenLieu").c.maNhom == payload["maNhom"]
            )
        )
        is None
    ):
        raise auth.AuthError(422, "INVALID_CATALOG_REFERENCE", "Nhóm hoặc đơn vị không hợp lệ.")
    values = {k: payload[k] for k in ["maNhom", "maDonViChuan", "maDonViTinhGia", "giaThamChieu"]}
    if "duongDanAnh" in payload:
        values["duongDanAnh"] = payload["duongDanAnh"]
    values.update(tenNguyenLieu=key)
    if validate_only:
        return None
    if old:
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == identity)
            .values(**values)
        )
    else:
        identity = cn.execute(
            t("NguyenLieu").insert().values(**values, trangThai="DANG_SU_DUNG")
        ).inserted_primary_key[0]
    existing = {r["maDonVi"] for r in old["factors"]} if old else set()
    for unit, factor in sorted(factors.items()):
        obj = t("NguyenLieuDonVi")
        values = dict(heSoQuyDoi=factor)
        if unit in existing:
            cn.execute(
                obj.update()
                .where(obj.c.maNguyenLieu == identity, obj.c.maDonVi == unit)
                .values(**values)
            )
        else:
            cn.execute(obj.insert().values(maNguyenLieu=identity, maDonVi=unit, **values))
    return detail(cn, identity)


def stop(cn, identity, token):
    row = detail(cn, identity, True)
    if row["token"] != token or row["trangThai"] != "DANG_SU_DUNG":
        raise auth.AuthError(
            409,
            "CATALOG_CHANGED",
            "Bản ghi hoặc trạng thái đã thay đổi. Vui lòng tải lại danh sách.",
        )
    cn.execute(
        t("NguyenLieu")
        .update()
        .where(t("NguyenLieu").c.maNguyenLieu == identity)
        .values(trangThai="NGUNG_SU_DUNG")
    )
    return detail(cn, identity)
