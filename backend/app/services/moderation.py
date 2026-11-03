"""UC6.3 pending moderation and post-commit in-app result notifications."""

import logging
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.exc import SQLAlchemyError

from backend.app.services import auth, menus, proposals
from backend.app.services.db_integrity import replace_recipe_version
from backend.app.services.profile import table as t

logger = logging.getLogger("mamplan")


def pending(cn):
    obj = t("DeXuatMon")
    account = t("TaiKhoan")
    return [
        dict(
            maDeXuat=r["maDeXuat"],
            tenMon=r["tenMon"],
            nguoiGui=r["hoTen"],
            ngayGui=r["ngayGui"].isoformat() + "Z",
        )
        for r in cn.execute(
            sa.select(obj.c.maDeXuat, obj.c.tenMon, obj.c.ngayGui, account.c.hoTen)
            .join(account, account.c.maTaiKhoan == obj.c.maNguoiGui)
            .where(obj.c.trangThaiDuyet == "CHO_DUYET")
            .order_by(obj.c.ngayGui, obj.c.maDeXuat)
        )
        .mappings()
        .all()
    ]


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
            .order_by(t("DeXuatThanhPhan").c.maThanhPhanDX)
        )
        .mappings()
        .all()
    ]
    for line in lines:
        for key, value in list(line.items()):
            if isinstance(value, Decimal):
                line[key] = str(value)
        if line["maNguyenLieuDaChon"] is not None:
            line["tenNguyenLieuDaChon"] = cn.scalar(
                sa.select(t("NguyenLieu").c.tenNguyenLieu).where(
                    t("NguyenLieu").c.maNguyenLieu == line["maNguyenLieuDaChon"]
                )
            )
    return dict(
        maDeXuat=identity,
        tenMon=row["tenMon"],
        loaiChayMan=row["loaiChayMan"],
        huongDanCheBien=row["huongDanCheBien"],
        nguoiGui=sender,
        ngayGui=row["ngayGui"].isoformat() + "Z",
        ingredients=lines,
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
            ngayXuLy=auth.utcnow(),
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
        or {m["maThanhPhanDX"] for m in mapping} != {r["maThanhPhanDX"] for r in source}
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
    instructions = payload["huongDanCheBien"].strip()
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
    dish = cn.execute(
        t("MonAn").insert().values(trangThai="CONG_KHAI", ngayTao=now, ngayCapNhat=now)
    ).inserted_primary_key[0]
    version = replace_recipe_version(
        cn,
        dish,
        dict(
            tenMon=name,
            loaiChayMan=payload["loaiChayMan"],
            huongDanCheBien=instructions,
            ngayTao=now,
        ),
        [
            dict(maNguyenLieu=r["maNguyenLieu"], maDonVi=r["maDonVi"], soLuong=r["soLuong"])
            for r in payload["ingredients"]
        ],
        payload["dungCu"],
        payload["buaAn"],
    )
    for item in mapping:
        cn.execute(
            t("DeXuatThanhPhan")
            .update()
            .where(t("DeXuatThanhPhan").c.maThanhPhanDX == item["maThanhPhanDX"])
            .values(maNguyenLieuSauDuyet=item["maNguyenLieu"])
        )
    cn.execute(
        t("DeXuatMon")
        .update()
        .where(t("DeXuatMon").c.maDeXuat == row["maDeXuat"])
        .values(
            trangThaiDuyet="DA_DUYET",
            maNguoiDuyet=account,
            ngayXuLy=now,
            lyDoTuChoi=None,
            maMonSauDuyet=dish,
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
                    ngayTao=auth.utcnow(),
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
