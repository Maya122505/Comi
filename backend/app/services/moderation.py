"""UC6.3 pending moderation and post-commit in-app result notifications."""

import logging
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.exc import SQLAlchemyError

from backend.app.services import auth, menus, proposals
from backend.app.services.db_integrity import replace_recipe_version
from backend.app.services.profile import table as t
from backend.app.services.recipe_content import fields

logger = logging.getLogger("mamplan")


def pending(cn):
    obj = t("DeXuatMon")
    account = t("TaiKhoan")
    return [
        dict(
            maDeXuat=r["maDeXuat"],
            tenMon=r["tenMon"],
            nguoiGui=r["hoTen"],
            loaiChayMan=r["loaiChayMan"],
            loaiMon=r["loaiMon"],
            duongDanAnh=r["duongDanAnh"],
        )
        for r in cn.execute(
            sa.select(
                obj.c.maDeXuat,
                obj.c.tenMon,
                account.c.hoTen,
                obj.c.loaiChayMan,
                obj.c.loaiMon,
                obj.c.duongDanAnh,
            )
            .join(account, account.c.maTaiKhoan == obj.c.maNguoiGui)
            .where(obj.c.trangThaiDuyet == "CHO_DUYET")
            .order_by(sa.desc(obj.c.maDeXuat))
        )
        .mappings()
        .all()
    ]


def pending_count(cn):
    obj = t("DeXuatMon")
    return {
        "count": cn.scalar(
            sa.select(sa.func.count()).select_from(obj).where(obj.c.trangThaiDuyet == "CHO_DUYET")
        )
    }


def proposal(cn, identity, write=False):
    stmt = sa.select(t("DeXuatMon")).where(t("DeXuatMon").c.maDeXuat == identity)
    if write:
        stmt = stmt.with_hint(t("DeXuatMon"), "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
    row = cn.execute(stmt).mappings().one_or_none()
    if row is None:
        raise auth.AuthError(404, "PROPOSAL_NOT_FOUND", "Không tìm thấy đề xuất.")
    if row["trangThaiDuyet"] != "CHO_DUYET":
        raise auth.AuthError(
            409,
            "PROPOSAL_ALREADY_PROCESSED",
            "Đề xuất đã được xử lý ("
            + {"DA_DUYET": "Đã duyệt", "TU_CHOI": "Từ chối"}.get(
                row["trangThaiDuyet"], "Không còn chờ duyệt"
            )
            + "). Vui lòng tải lại danh sách.",
        )
    return row


def detail(cn, identity):
    row = proposal(cn, identity)
    sender = cn.scalar(
        sa.select(t("TaiKhoan").c.hoTen).where(t("TaiKhoan").c.maTaiKhoan == row["maNguoiGui"])
    )
    lines = [
        dict(r)
        for r in cn.execute(
            sa.select(t("DeXuatThanhPhan"))
            .where(t("DeXuatThanhPhan").c.maDeXuat == identity)
            .order_by(t("DeXuatThanhPhan").c.soDong)
        )
        .mappings()
        .all()
    ]
    dish, version, recipe, unit = (t(name) for name in (
        "MonAn", "PhienBanMon", "CongThucNguyenLieu", "DonVi"
    ))
    source_version = (
        sa.select(sa.func.min(version.c.maPhienBan))
        .join(dish, dish.c.maMon == version.c.maMon)
        .where(dish.c.maDeXuatNguon == identity, dish.c.trangThai == "RIENG_TU")
        .scalar_subquery()
    )
    candidates = cn.execute(
        sa.select(recipe.c.maNguyenLieu, recipe.c.maDonVi, recipe.c.soLuong, unit.c.kyHieu)
        .join(unit, unit.c.maDonVi == recipe.c.maDonVi)
        .where(recipe.c.maPhienBan == source_version)
    ).all()
    # The source rows lack catalog IDs. Recover only unambiguous pairs from the
    # private recipe created in the same submission transaction.
    if len(candidates) == len(lines):
        for line in lines:
            key = (line["soLuong"], line["donViDeXuat"])
            matches = [r for r in candidates if (r.soLuong, r.kyHieu) == key]
            if len(matches) == 1 and sum(
                (r["soLuong"], r["donViDeXuat"]) == key for r in lines
            ) == 1:
                line["maNguyenLieuGoiY"] = matches[0].maNguyenLieu
                line["maDonViGoiY"] = matches[0].maDonVi
    for line in lines:
        for key, value in list(line.items()):
            if isinstance(value, Decimal):
                line[key] = str(value)
    return dict(
        maDeXuat=identity,
        tenMon=row["tenMon"],
        loaiChayMan=row["loaiChayMan"],
        loaiMon=row["loaiMon"],
        duongDanAnh=row["duongDanAnh"],
        **fields(row),
        nguoiGui=sender,
        ingredients=lines,
        dungCuMoi=proposed_tools(cn, identity),
        dungCu=cn.execute(
            sa.select(t("DeXuatDungCu").c.maDungCu).where(t("DeXuatDungCu").c.maDeXuat == identity)
        )
        .scalars()
        .all(),
        buaAn=cn.execute(
            sa.select(t("DeXuatBua").c.loaiBua).where(t("DeXuatBua").c.maDeXuat == identity)
        )
        .scalars()
        .all(),
    )


def proposed_tools(cn, identity):
    source = t("DeXuatDungCuMoi")
    return cn.scalars(
        sa.select(source.c.tenDungCu)
        .where(source.c.maDeXuat == identity)
        .order_by(source.c.tenDungCu)
    ).all()


def reject(cn, account, identity, reason):
    menus.lock_account(cn, account, True)
    row = proposal(cn, identity, True)
    reason = reason.strip()
    if not reason:
        raise auth.AuthError(422, "REJECTION_REASON_REQUIRED", "Vui lòng nhập lý do từ chối.")
    cn.execute(
        t("DeXuatMon")
        .update()
        .where(t("DeXuatMon").c.maDeXuat == identity)
        .values(
            trangThaiDuyet="TU_CHOI",
            maNguoiDuyet=account,
            lyDoTuChoi=reason,
        )
    )
    return dict(
        maDeXuat=identity,
        maNguoiGui=row["maNguoiGui"],
        message="Đã từ chối đề xuất món ăn",
        notification=f"Đề xuất “{row['tenMon']}” đã bị từ chối. Lý do: {reason}",
    )


def approve(cn, account, identity, payload):
    menus.lock_account(cn, account, True)
    row = proposal(cn, identity, True)
    tool_mapping = payload.get("toolMapping", {})
    if set(tool_mapping) != set(proposed_tools(cn, identity)) or not set(
        tool_mapping.values()
    ).issubset(payload["dungCu"]):
        raise auth.AuthError(422, "INVALID_TOOL_MAPPING", "Vui lòng liên kết tất cả dụng cụ mới.")
    source = (
        cn.execute(
            sa.select(t("DeXuatThanhPhan")).where(t("DeXuatThanhPhan").c.maDeXuat == identity)
        )
        .mappings()
        .all()
    )
    mapping = payload["mapping"]
    targets = {r["maNguyenLieu"] for r in payload["ingredients"]}
    if (
        len(mapping) != len(source)
        or {m["soDong"] for m in mapping} != {r["soDong"] for r in source}
        or {m["maNguyenLieu"] for m in mapping} != targets
    ):
        raise auth.AuthError(
            422,
            "INVALID_SOURCE_MAPPING",
            "Mọi dòng nguồn phải được liên kết đúng một lần với thành phần đã chuẩn hóa.",
        )
    if any(r["maNguyenLieu"] is None for r in payload["ingredients"]):
        raise auth.AuthError(
            422,
            "UNNORMALIZED_INGREDIENT",
            "Vui lòng chọn nguyên liệu đang sử dụng trong danh mục trước khi phê duyệt.",
        )
    name = proposals.utf16(payload["tenMon"], 200)
    instructions = fields(payload)["huongDanCheBien"]
    if (
        not instructions
        or len(set(payload["buaAn"])) != len(payload["buaAn"])
        or len(set(payload["dungCu"])) != len(payload["dungCu"])
    ):
        raise auth.AuthError(
            422, "INVALID_APPROVAL", "Vui lòng bổ sung hướng dẫn và kiểm tra lựa chọn bữa/dụng cụ."
        )
    for identity_ing in sorted(targets):
        for obj, condition in [
            (t("NguyenLieu"), t("NguyenLieu").c.maNguyenLieu == identity_ing),
            (t("NguyenLieuDonVi"), t("NguyenLieuDonVi").c.maNguyenLieu == identity_ing),
        ]:
            cn.execute(
                sa.select(obj)
                .where(condition)
                .with_hint(obj, "WITH (HOLDLOCK)", dialect_name="mssql")
            ).all()
    tools = set(
        cn.execute(
            sa.select(t("DungCu").c.maDungCu)
            .where(
                t("DungCu").c.maDungCu.in_(payload["dungCu"]),
                t("DungCu").c.trangThai == "DANG_SU_DUNG",
            )
            .with_hint(t("DungCu"), "WITH (HOLDLOCK)", dialect_name="mssql")
        ).scalars()
    )
    if tools != set(payload["dungCu"]):
        raise auth.AuthError(422, "INVALID_TOOLS", "Dụng cụ không còn hợp lệ.")
    _, quote = proposals.prepare_lines(cn, payload["ingredients"])
    if not quote["complete"]:
        raise auth.AuthError(
            422,
            "APPROVAL_COST_INCOMPLETE",
            "Chưa đủ giá hoặc quy đổi hợp lệ để phê duyệt. Vui lòng chuẩn hóa danh mục trước.",
        )
    now = auth.utcnow()
    linked = (
        cn.execute(
            sa.select(t("MonAn"))
            .where(t("MonAn").c.maDeXuatNguon == identity)
            .with_hint(t("MonAn"), "WITH (UPDLOCK,HOLDLOCK)", dialect_name="mssql")
        )
        .mappings()
        .one_or_none()
    )
    if linked:
        dish = linked["maMon"]
        if linked["trangThai"] != "RIENG_TU":
            raise auth.AuthError(
                409, "PRIVATE_RECIPE_CHANGED", "Món không còn ở trạng thái riêng tư."
            )
        cn.execute(
            t("MonAn").update().where(t("MonAn").c.maMon == dish).values(trangThai="CONG_KHAI")
        )
    else:
        dish = cn.execute(
            t("MonAn").insert().values(trangThai="CONG_KHAI", maDeXuatNguon=identity)
        ).inserted_primary_key[0]
    version = None
    if linked:
        from backend.app.services import dish_catalog

        current = dish_catalog.detail(cn, dish)

        def recipe_key(rows):
            return sorted(
                (r["maNguyenLieu"], r["maDonVi"], Decimal(str(r["soLuong"]))) for r in rows
            )

        if (
            current["tenMon"] == name
            and current["loaiChayMan"] == payload["loaiChayMan"]
            and all(current.get(key) == value for key, value in fields(payload).items())
            and current["loaiMon"] == (payload.get("loaiMon") or row["loaiMon"])
            and current.get("duongDanAnh") == payload.get("duongDanAnh", row.get("duongDanAnh"))
            and set(current["dungCu"]) == set(payload["dungCu"])
            and set(current["buaAn"]) == set(payload["buaAn"])
            and recipe_key(current["ingredients"]) == recipe_key(payload["ingredients"])
        ):
            version = current["maPhienBan"]
    if version is None:
        version = replace_recipe_version(
            cn,
            dish,
            dict(
                loaiMon=payload.get("loaiMon") or row["loaiMon"],
                tenMon=name,
                loaiChayMan=payload["loaiChayMan"],
                **fields(payload),
                duongDanAnh=payload.get("duongDanAnh", row.get("duongDanAnh")),
                ngayTao=now,
            ),
            [
                dict(maNguyenLieu=r["maNguyenLieu"], maDonVi=r["maDonVi"], soLuong=r["soLuong"])
                for r in payload["ingredients"]
            ],
            payload["dungCu"],
            payload["buaAn"],
        )
    cn.execute(
        t("DeXuatMon")
        .update()
        .where(t("DeXuatMon").c.maDeXuat == row["maDeXuat"])
        .values(
            trangThaiDuyet="DA_DUYET",
            maNguoiDuyet=account,
            lyDoTuChoi=None,
            maPhienBanSauDuyet=version,
        )
    )
    return dict(
        maDeXuat=row["maDeXuat"],
        maMon=dish,
        maPhienBan=version,
        maNguoiGui=row["maNguoiGui"],
        message="Phê duyệt và công khai món ăn thành công",
        notification=f"Đề xuất “{row['tenMon']}” đã được phê duyệt và công khai.",
    )


def notify_after_commit(engine, result):
    try:
        with engine.begin() as cn:
            cn.execute(
                t("ThongBao")
                .insert()
                .values(
                    maTaiKhoan=result["maNguoiGui"],
                    maDeXuat=result["maDeXuat"],
                    noiDung=result["notification"],
                    daDoc=False,
                )
            )
        sent = True
    except SQLAlchemyError:
        logger.error(
            "Proposal result committed; in-app notification failed for proposal %s",
            result["maDeXuat"],
        )
        sent = False
    return {k: v for k, v in result.items() if k not in {"notification", "maNguoiGui"}} | {
        "notificationSaved": sent
    }
