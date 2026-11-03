"""UC3.2 student submissions. Pending recipes never write public catalog/menus."""

import hashlib
import hmac
import json
from decimal import Decimal
from fractions import Fraction

import sqlalchemy as sa

from backend.app.services import auth, menus
from backend.app.services.db_integrity import ingredient_key
from backend.app.services.profile import table as t


def request_hash(payload):
    def decimal(value):
        if isinstance(value, Decimal):
            return format(value.normalize(), "f")
        raise TypeError("Unsupported request value")

    return hashlib.sha256(
        b"proposal-request:v1\n"
        + json.dumps(
            payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=decimal
        ).encode()
    ).digest()


def submit_once(cn, account, key, payload):
    obj = t("DeXuatMon")
    digest = request_hash(payload)
    existing = (
        cn.execute(sa.select(obj).where(obj.c.maNguoiGui == account, obj.c.clientRequestId == key))
        .mappings()
        .one_or_none()
    )
    if existing is not None:
        if not hmac.compare_digest(bytes(existing["requestPayloadHash"]), digest):
            raise auth.AuthError(
                409,
                "REQUEST_CONTENT_CHANGED",
                "Mã yêu cầu này đã được dùng với nội dung khác. Không gửi lại như một yêu cầu mới khi chưa xác nhận.",
            )
        labels = {"CHO_DUYET": "Chờ duyệt", "DA_DUYET": "Đã duyệt", "TU_CHOI": "Từ chối"}
        return dict(
            maDeXuat=existing["maDeXuat"],
            trangThai=existing["trangThaiDuyet"],
            quote=None,
            replayed=True,
            message="Yêu cầu đã được nhận trước đó. Trạng thái hiện tại: "
            + labels.get(existing["trangThaiDuyet"], existing["trangThaiDuyet"])
            + ".",
        )
    result = submit(cn, account, payload)
    cn.execute(
        obj.update()
        .where(obj.c.maDeXuat == result["maDeXuat"])
        .values(clientRequestId=key, requestPayloadHash=digest)
    )
    return result | {"replayed": False}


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
                        t("NguyenLieu").c.tenNguyenLieuChuanHoa == key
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
    return persist, dict(
        tongDuKien=str(total) if total is not None else None,
        complete=complete,
        message=None
        if complete
        else "Chưa đủ dữ liệu để tính tổng chi phí dự kiến. Quản trị viên sẽ chuẩn hóa thông tin khi xét duyệt.",
    )


def submit(cn, account, payload):
    menus.lock_account(cn, account, True)
    name = utf16(payload["tenMon"], 200)
    instructions = payload["huongDanCheBien"].strip()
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
    lines, quote = prepare_lines(cn, payload["ingredients"])
    identity = cn.execute(
        t("DeXuatMon")
        .insert()
        .values(
            maNguoiGui=account,
            maNguoiDuyet=None,
            tenMon=name,
            loaiChayMan=payload["loaiChayMan"],
            huongDanCheBien=instructions,
            trangThaiDuyet="CHO_DUYET",
            ngayGui=auth.utcnow(),
            ngayXuLy=None,
            lyDoTuChoi=None,
            maMonSauDuyet=None,
            maPhienBanSauDuyet=None,
        )
    ).inserted_primary_key[0]
    cn.execute(t("DeXuatThanhPhan").insert(), [dict(maDeXuat=identity, **row) for row in lines])
    cn.execute(
        t("DeXuatDungCu").insert(),
        [dict(maDeXuat=identity, maDungCu=tool) for tool in payload["dungCu"]],
    )
    cn.execute(
        t("DeXuatBua").insert(),
        [dict(maDeXuat=identity, loaiBua=meal) for meal in payload["buaAn"]],
    )
    return dict(
        maDeXuat=identity,
        trangThai="CHO_DUYET",
        quote=quote,
        message="Gửi đề xuất món ăn thành công! Món ăn đang chờ quản trị viên xét duyệt.",
    )
