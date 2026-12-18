"""Personal ingredient price overrides and regional/market price multiplier per student."""

import datetime as dt
import unicodedata
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import sqlalchemy as sa

from backend.app.dung_chung.xac_thuc.dich_vu import ACCOUNT, AuthError
from backend.app.models import metadata

PERSONAL_PRICE = metadata.tables["dbo.GiaNguyenLieuCaNhan"]
INGREDIENT = metadata.tables["dbo.NguyenLieu"]
UNIT = metadata.tables["dbo.DonVi"]
GROUP = metadata.tables["dbo.NhomNguyenLieu"]
PROFILE = metadata.tables["dbo.HoSoAnUong"]

MIN_REGION_FACTOR = Decimal("0.50")
MAX_REGION_FACTOR = Decimal("2.00")
MAX_PERSONAL_PRICE = Decimal("999999999999")

REGION_PRESETS = [
    {"key": "CHO_BINH_DAN", "label": "Chợ bình dân / tỉnh lẻ (-15%)", "heSo": "0.85"},
    {"key": "TIEU_CHUAN", "label": "Mặt bằng tiêu chuẩn (0%)", "heSo": "1.00"},
    {"key": "SIEU_THI", "label": "Siêu thị / TP lớn (+20%)", "heSo": "1.20"},
]


class DichVuGiaCaNhan:
    """Quản lý giá nguyên liệu cá nhân và hệ số mặt bằng giá khu vực của từng sinh viên."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    @staticmethod
    def tinh_gia_hieu_luc(gia_tham_chieu, gia_ca_nhan=None, he_so_khu_vuc=Decimal("1.00")):
        """Business Rule: Personal price override > (Reference price * Regional factor) > Reference price."""
        if gia_ca_nhan is not None:
            return Decimal(str(gia_ca_nhan))
        if gia_tham_chieu is None:
            return None
        base = Decimal(str(gia_tham_chieu))
        factor = Decimal(str(he_so_khu_vuc)) if he_so_khu_vuc is not None else Decimal("1.00")
        if factor == Decimal("1.00"):
            return base
        return (base * factor).quantize(Decimal("1"), rounding=ROUND_HALF_UP)

    @staticmethod
    def parse_he_so(raw):
        try:
            val = Decimal(str(raw).strip())
        except (InvalidOperation, AttributeError):
            raise AuthError(422, "INVALID_REGION_FACTOR", "Hệ số giá khu vực không hợp lệ.") from None
        val = val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if val < MIN_REGION_FACTOR or val > MAX_REGION_FACTOR:
            raise AuthError(
                422,
                "INVALID_REGION_FACTOR",
                "Hệ số giá khu vực phải từ 0.50 đến 2.00.",
            )
        return val

    @staticmethod
    def parse_gia(raw):
        if raw is None or str(raw).strip() == "":
            return None
        try:
            val = Decimal(str(raw).strip())
        except (InvalidOperation, AttributeError):
            raise AuthError(422, "INVALID_PRICE", "Giá nguyên liệu phải là số nguyên không âm.") from None
        if val != val.to_integral_value() or val < 0 or val > MAX_PERSONAL_PRICE:
            raise AuthError(
                422,
                "INVALID_PRICE",
                "Giá nguyên liệu phải là số nguyên từ 0 đến 999.999.999.999 đ.",
            )
        return val

    def _khoa_tai_khoan(self, ma_tai_khoan, write=False):
        self.ket_noi.execute(
            sa.select(ACCOUNT.c.maTaiKhoan)
            .where(ACCOUNT.c.maTaiKhoan == ma_tai_khoan)
            .with_hint(
                ACCOUNT,
                "WITH (UPDLOCK, HOLDLOCK)" if write else "WITH (HOLDLOCK)",
                dialect_name="mssql",
            )
        ).one()

    def lay_he_so_khu_vuc(self, ma_tai_khoan):
        val = self.ket_noi.execute(
            sa.select(PROFILE.c.heSoGiaKhuVuc).where(PROFILE.c.maTaiKhoan == ma_tai_khoan)
        ).scalar_one_or_none()
        if val is None:
            return Decimal("1.00")
        return Decimal(str(val))

    def lay_ban_do_gia_ca_nhan(self, ma_tai_khoan):
        rows = (
            self.ket_noi.execute(
                sa.select(PERSONAL_PRICE.c.maNguyenLieu, PERSONAL_PRICE.c.giaCaNhan).where(
                    PERSONAL_PRICE.c.maTaiKhoan == ma_tai_khoan
                )
            )
            .mappings()
            .all()
        )
        return {r["maNguyenLieu"]: Decimal(str(r["giaCaNhan"])) for r in rows}

    def lay_danh_sach(self, ma_tai_khoan, q=""):
        self._khoa_tai_khoan(ma_tai_khoan, write=False)
        he_so = self.lay_he_so_khu_vuc(ma_tai_khoan)
        overrides = self.lay_ban_do_gia_ca_nhan(ma_tai_khoan)
        rows = (
            self.ket_noi.execute(
                sa.select(
                    INGREDIENT.c.maNguyenLieu,
                    INGREDIENT.c.tenNguyenLieu,
                    INGREDIENT.c.giaThamChieu,
                    INGREDIENT.c.nhomThayThe,
                    UNIT.c.kyHieu.label("donViTinhGia"),
                    GROUP.c.tenNhom.label("tenNhom"),
                )
                .select_from(
                    INGREDIENT.join(UNIT, UNIT.c.maDonVi == INGREDIENT.c.maDonViTinhGia).join(
                        GROUP, GROUP.c.maNhom == INGREDIENT.c.maNhom
                    )
                )
                .where(
                    INGREDIENT.c.trangThai == "DANG_SU_DUNG",
                    INGREDIENT.c.giaThamChieu.is_not(None),
                )
                .order_by(GROUP.c.tenNhom, INGREDIENT.c.tenNguyenLieu)
            )
            .mappings()
            .all()
        )
        key = unicodedata.normalize("NFC", q or "").casefold().strip()
        def _fmt_dec(d):
            return str(d.to_integral_value() if d == d.to_integral_value() else d)

        items = []
        for r in rows:
            if key and key not in unicodedata.normalize("NFC", r["tenNguyenLieu"]).casefold():
                continue
            code = r["maNguyenLieu"]
            gia_ref = Decimal(str(r["giaThamChieu"]))
            gia_own = overrides.get(code)
            gia_eff = self.tinh_gia_hieu_luc(gia_ref, gia_own, he_so)
            items.append(
                {
                    "maNguyenLieu": code,
                    "tenNguyenLieu": r["tenNguyenLieu"],
                    "tenNhom": r["tenNhom"],
                    "donViTinhGia": r["donViTinhGia"],
                    "giaThamChieu": _fmt_dec(gia_ref),
                    "giaCaNhan": _fmt_dec(gia_own) if gia_own is not None else None,
                    "giaHieuLuc": _fmt_dec(gia_eff),
                    "daTuyChinh": gia_own is not None,
                }
            )
        return {
            "heSoGiaKhuVuc": f"{he_so:.2f}",
            "presets": REGION_PRESETS,
            "soLuongDaTuyChinh": len(overrides),
            "items": items,
        }

    def cap_nhat_he_so_khu_vuc(self, ma_tai_khoan, he_so_raw):
        self._khoa_tai_khoan(ma_tai_khoan, write=True)
        he_so = self.parse_he_so(he_so_raw)
        existing = self.ket_noi.execute(
            sa.select(PROFILE.c.maHoSo).where(PROFILE.c.maTaiKhoan == ma_tai_khoan)
        ).scalar_one_or_none()
        if existing is None:
            self.ket_noi.execute(
                PROFILE.insert().values(
                    maTaiKhoan=ma_tai_khoan,
                    soNguoiAn=1,
                    heSoGiaKhuVuc=he_so,
                )
            )
        else:
            self.ket_noi.execute(
                PROFILE.update()
                .where(PROFILE.c.maHoSo == existing)
                .values(heSoGiaKhuVuc=he_so)
            )
        return {
            "heSoGiaKhuVuc": f"{he_so:.2f}",
            "message": "Đã cập nhật mặt bằng giá khu vực cho tài khoản của bạn.",
        }

    def _upsert_gia_don(self, ma_tai_khoan, ma_nguyen_lieu, gia_val):
        ing = (
            self.ket_noi.execute(
                sa.select(INGREDIENT.c.maNguyenLieu, INGREDIENT.c.trangThai).where(
                    INGREDIENT.c.maNguyenLieu == ma_nguyen_lieu
                )
            )
            .mappings()
            .one_or_none()
        )
        if ing is None or ing["trangThai"] == "NGUNG_SU_DUNG":
            raise AuthError(404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu phù hợp.")
        if gia_val is None:
            self.ket_noi.execute(
                PERSONAL_PRICE.delete().where(
                    PERSONAL_PRICE.c.maTaiKhoan == ma_tai_khoan,
                    PERSONAL_PRICE.c.maNguyenLieu == ma_nguyen_lieu,
                )
            )
            return
        now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        updated = self.ket_noi.execute(
            PERSONAL_PRICE.update()
            .where(
                PERSONAL_PRICE.c.maTaiKhoan == ma_tai_khoan,
                PERSONAL_PRICE.c.maNguyenLieu == ma_nguyen_lieu,
            )
            .values(giaCaNhan=gia_val, ngayCapNhat=now)
        ).rowcount
        if not updated:
            self.ket_noi.execute(
                PERSONAL_PRICE.insert().values(
                    maTaiKhoan=ma_tai_khoan,
                    maNguyenLieu=ma_nguyen_lieu,
                    giaCaNhan=gia_val,
                    ngayCapNhat=now,
                )
            )

    def cap_nhat_gia(self, ma_tai_khoan, ma_nguyen_lieu, gia_raw):
        self._khoa_tai_khoan(ma_tai_khoan, write=True)
        gia_val = self.parse_gia(gia_raw)
        self._upsert_gia_don(ma_tai_khoan, ma_nguyen_lieu, gia_val)
        return {
            "maNguyenLieu": ma_nguyen_lieu,
            "giaCaNhan": str(gia_val) if gia_val is not None else None,
            "message": (
                "Đã lưu giá nguyên liệu cá nhân."
                if gia_val is not None
                else "Đã khôi phục về giá tham chiếu hệ thống."
            ),
        }

    def cap_nhat_nhieu_gia(self, ma_tai_khoan, items):
        self._khoa_tai_khoan(ma_tai_khoan, write=True)
        if not items or len(items) > 100:
            raise AuthError(422, "INVALID_BATCH", "Danh sách cập nhật giá phải từ 1 đến 100 nguyên liệu.")
        count = 0
        for item in items:
            code = str(item.get("maNguyenLieu") or "").strip()
            if not code:
                continue
            gia_val = self.parse_gia(item.get("giaCaNhan"))
            if gia_val is None:
                continue
            self._upsert_gia_don(ma_tai_khoan, code, gia_val)
            count += 1
        return {
            "updated": count,
            "message": f"Đã cập nhật giá cá nhân cho {count} nguyên liệu.",
        }

    def xoa_tat_ca_gia_ca_nhan(self, ma_tai_khoan):
        self._khoa_tai_khoan(ma_tai_khoan, write=True)
        deleted = self.ket_noi.execute(
            PERSONAL_PRICE.delete().where(PERSONAL_PRICE.c.maTaiKhoan == ma_tai_khoan)
        ).rowcount
        return {
            "deleted": deleted,
            "message": "Đã khôi phục toàn bộ nguyên liệu về giá tham chiếu hệ thống.",
        }

    def gui_bao_gia(self, ma_tai_khoan, ma_nguyen_lieu, gia_raw, khu_vuc=None, ghi_chu=None):
        self._khoa_tai_khoan(ma_tai_khoan, write=True)
        gia_val = self.parse_gia(gia_raw)
        if gia_val is None:
            raise AuthError(422, "INVALID_PRICE", "Vui lòng nhập giá thị trường đề xuất.")
        ing = (
            self.ket_noi.execute(
                sa.select(INGREDIENT.c.maNguyenLieu, INGREDIENT.c.tenNguyenLieu).where(
                    INGREDIENT.c.maNguyenLieu == ma_nguyen_lieu,
                    INGREDIENT.c.trangThai == "DANG_SU_DUNG",
                )
            )
            .mappings()
            .one_or_none()
        )
        if ing is None:
            raise AuthError(404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu đang sử dụng.")
        bg = metadata.tables["dbo.BaoGiaThiTruong"]
        now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        ma_bg = self.ket_noi.execute(
            bg.insert().values(
                maTaiKhoan=ma_tai_khoan,
                maNguyenLieu=ma_nguyen_lieu,
                giaDeXuat=gia_val,
                khuVuc=(khu_vuc or "").strip()[:120] or None,
                ghiChu=(ghi_chu or "").strip()[:200] or None,
                trangThai="CHO_DUYET",
                ngayTao=now,
            )
        ).inserted_primary_key[0]
        return {
            "maBaoGia": ma_bg,
            "tenNguyenLieu": ing["tenNguyenLieu"],
            "giaDeXuat": str(gia_val),
            "message": f"Đã gửi báo giá chợ thực tế cho {ing['tenNguyenLieu']} để QTV xem xét!",
        }

    def danh_sach_bao_gia_cua_toi(self, ma_tai_khoan):
        self._khoa_tai_khoan(ma_tai_khoan, write=False)
        bg = metadata.tables["dbo.BaoGiaThiTruong"]
        rows = (
            self.ket_noi.execute(
                sa.select(
                    bg.c.maBaoGia,
                    bg.c.maNguyenLieu,
                    INGREDIENT.c.tenNguyenLieu,
                    UNIT.c.kyHieu.label("donViTinhGia"),
                    bg.c.giaDeXuat,
                    bg.c.khuVuc,
                    bg.c.ghiChu,
                    bg.c.trangThai,
                    bg.c.ngayTao,
                )
                .select_from(
                    bg.join(INGREDIENT, INGREDIENT.c.maNguyenLieu == bg.c.maNguyenLieu).join(
                        UNIT, UNIT.c.maDonVi == INGREDIENT.c.maDonViTinhGia
                    )
                )
                .where(bg.c.maTaiKhoan == ma_tai_khoan)
                .order_by(bg.c.maBaoGia.desc())
                .limit(30)
            )
            .mappings()
            .all()
        )
        return {
            "items": [
                {
                    "maBaoGia": r["maBaoGia"],
                    "maNguyenLieu": r["maNguyenLieu"],
                    "tenNguyenLieu": r["tenNguyenLieu"],
                    "donViTinhGia": r["donViTinhGia"],
                    "giaDeXuat": str(r["giaDeXuat"]),
                    "khuVuc": r["khuVuc"],
                    "ghiChu": r["ghiChu"],
                    "trangThai": r["trangThai"],
                    "ngayTao": str(r["ngayTao"]),
                }
                for r in rows
            ]
        }
