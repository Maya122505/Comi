"""UC4 snapshots/allocation/checklist persistence. No current-price repricing."""

import datetime as dt
from decimal import Decimal

import sqlalchemy as sa

from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo
from backend.app.sinh_vien.thuc_don import dich_vu as menus

AGGREGATE_LABEL = "Nguyên liệu có nhiều tên trong thực đơn"
# Current Vietnamese civil time (UTC+07:00), independent of the host timezone.
VIETNAM_TIMEZONE = dt.timezone(dt.timedelta(hours=7), "Asia/Ho_Chi_Minh")


class DichVuDiCho:
    """Xử lý DichVuDiCho.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    @staticmethod
    def kiem_tra_ngay_mua(gia_tri, *, thuc_te=False, thoi_diem_hien_tai=None):
        """OQ-10: calendar date only; actual purchase cannot be after Vietnam today."""
        if isinstance(gia_tri, dt.datetime):
            raise auth.AuthError(422, "INVALID_PURCHASE_DATE", "Ngày mua phải là ngày lịch hợp lệ.")
        if isinstance(gia_tri, str):
            try:
                parsed = dt.date.fromisoformat(gia_tri)
                if parsed.isoformat() != gia_tri:
                    raise ValueError
                gia_tri = parsed
            except ValueError:
                raise auth.AuthError(
                    422, "INVALID_PURCHASE_DATE", "Ngày mua phải có dạng YYYY-MM-DD hợp lệ."
                ) from None
        if not isinstance(gia_tri, dt.date):
            raise auth.AuthError(422, "INVALID_PURCHASE_DATE", "Ngày mua phải là ngày lịch hợp lệ.")
        instant = (
            thoi_diem_hien_tai
            if thoi_diem_hien_tai is not None
            else dt.datetime.now(dt.timezone.utc)
        )
        if instant.tzinfo is None or instant.utcoffset() is None:
            raise ValueError("The validation clock must be timezone-aware")
        if thuc_te and gia_tri > instant.astimezone(VIETNAM_TIMEZONE).date():
            raise auth.AuthError(
                422,
                "INVALID_ACTUAL_DATE",
                "Ngày mua thực tế không được sau ngày hôm nay tại Việt Nam.",
            )
        return gia_tri

    def thuc_don_cua_tai_khoan(self, ma_tai_khoan, ma_thuc_don):
        ket_noi = self.ket_noi
        dong = (
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("ThucDon")).where(
                    DichVuHoSo.lay_bang("ThucDon").c.maThucDon == ma_thuc_don,
                    DichVuHoSo.lay_bang("ThucDon").c.maTaiKhoan == ma_tai_khoan,
                )
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise auth.AuthError(
                404, "PLAN_NOT_FOUND", "Không tìm thấy kế hoạch đã xác nhận của bạn."
            )
        return dong

    def dot_mua_cua_tai_khoan(self, ma_tai_khoan, ma_dot_mua):
        ket_noi = self.ket_noi
        obj = DichVuHoSo.lay_bang("DotMua")
        thuc_don = DichVuHoSo.lay_bang("ThucDon")
        dong = (
            ket_noi.execute(
                sa.select(obj)
                .join(thuc_don, thuc_don.c.maThucDon == obj.c.maThucDon)
                .where(obj.c.maDotMua == ma_dot_mua, thuc_don.c.maTaiKhoan == ma_tai_khoan)
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise auth.AuthError(404, "BATCH_NOT_FOUND", "Không tìm thấy đợt mua của bạn.")
        return dong

    @staticmethod
    def tong_hop_so_luong(cac_dong):
        """Lean snapshots retain final units, not historical conversion operands."""
        if not cac_dong or len({r["kyHieuDonViChot"] for r in cac_dong}) != 1:
            return None
        tong = sum((Decimal(r["soLuongChot"]) for r in cac_dong), Decimal(0))
        if tong <= 0 or tong >= Decimal("1000000000000000"):
            return None
        return {"donVi": cac_dong[0]["kyHieuDonViChot"], "soLuong": str(tong)}

    def doc_nguon(self, cac_ma_bua_an):
        ket_noi = self.ket_noi
        leaf, bua_an, phien_ban = (
            DichVuHoSo.lay_bang("NguyenLieuKeHoach"),
            DichVuHoSo.lay_bang("BuaAn"),
            DichVuHoSo.lay_bang("PhienBanMon"),
        )
        return (
            ket_noi.execute(
                sa.select(
                    leaf, bua_an.c.ngayAn, bua_an.c.loaiBua, bua_an.c.heSoNauGop, phien_ban.c.tenMon
                )
                .select_from(
                    leaf.join(bua_an, bua_an.c.maBuaAn == leaf.c.maBuaAn).join(
                        phien_ban, phien_ban.c.maPhienBan == leaf.c.maPhienBan
                    )
                )
                .where(bua_an.c.maBuaAn.in_(cac_ma_bua_an))
                .order_by(leaf.c.maBuaAn, leaf.c.maPhienBan, leaf.c.maNguyenLieu)
            )
            .mappings()
            .all()
        )

    @staticmethod
    def gom_nhom_nguon(cac_dong):
        cac_nhom = {}
        for r in cac_dong:
            if (
                not r["tenNguyenLieuChot"].strip()
                or not r["kyHieuDonViChot"].strip()
                or r["soLuongChot"] <= 0
                or (r["thanhTienChot"] < 0)
                or (r["thanhTienChot"] != r["thanhTienChot"].to_integral_value())
            ):
                raise auth.AuthError(
                    409, "INCOMPLETE_SHOPPING_SOURCE", "Dữ liệu nguyên liệu đã chốt không hợp lệ."
                )
            cac_nhom.setdefault(r["maNguyenLieu"], []).append(r)
        return cac_nhom

    def nguon_dot_mua(self, ma_dot_mua):
        ket_noi = self.ket_noi
        ids = list(
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("BuaAn").c.maBuaAn).where(
                    DichVuHoSo.lay_bang("BuaAn").c.maDotMua == ma_dot_mua
                )
            ).scalars()
        )
        return self.doc_nguon(ids)

    def du_toan_dot_mua(self, ma_dot_mua):
        cac_dong = self.nguon_dot_mua(ma_dot_mua)
        if not cac_dong:
            raise auth.AuthError(
                409, "INCOMPLETE_SHOPPING_SOURCE", "Đợt mua thiếu nguồn nguyên liệu."
            )
        return sum((r["thanhTienChot"] for r in cac_dong), Decimal(0))

    def theo_tuan(self, ma_tai_khoan, ngay_bat_dau):
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        thuc_don = (
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("ThucDon")).where(
                    DichVuHoSo.lay_bang("ThucDon").c.maTaiKhoan == ma_tai_khoan,
                    DichVuHoSo.lay_bang("ThucDon").c.ngayBatDauTuan == ngay_bat_dau,
                )
            )
            .mappings()
            .one_or_none()
        )
        eat_out_tbl = DichVuHoSo.lay_bang("BuaAnNgoai")
        eat_out_total = ket_noi.scalar(
            sa.select(sa.func.coalesce(sa.func.sum(eat_out_tbl.c.chiPhi), 0)).where(
                eat_out_tbl.c.maTaiKhoan == ma_tai_khoan,
                eat_out_tbl.c.ngayAn >= ngay_bat_dau,
                eat_out_tbl.c.ngayAn <= ngay_bat_dau + dt.timedelta(days=6),
            )
        )
        ket_qua = {
            "start": str(ngay_bat_dau),
            "plan": None,
            "batches": [],
            "unallocatedMeals": [],
            "eatOutTotal": str(int(eat_out_total or 0)),
        }
        if thuc_don is None:
            return ket_qua
        ket_qua["plan"] = {
            "maThucDon": thuc_don["maThucDon"],
            "nganSachChot": str(thuc_don["nganSachChot"]),
        }
        cac_bua_an = (
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("BuaAn"))
                .where(DichVuHoSo.lay_bang("BuaAn").c.maThucDon == thuc_don["maThucDon"])
                .order_by(
                    DichVuHoSo.lay_bang("BuaAn").c.ngayAn, DichVuHoSo.lay_bang("BuaAn").c.maBuaAn
                )
            )
            .mappings()
            .all()
        )
        for dong in cac_bua_an:
            if dong["maDotMua"] is None:
                names = list(
                    ket_noi.execute(
                        sa.select(DichVuHoSo.lay_bang("PhienBanMon").c.tenMon)
                        .join(
                            DichVuHoSo.lay_bang("MonTrongBua"),
                            DichVuHoSo.lay_bang("MonTrongBua").c.maPhienBan
                            == DichVuHoSo.lay_bang("PhienBanMon").c.maPhienBan,
                        )
                        .where(DichVuHoSo.lay_bang("MonTrongBua").c.maBuaAn == dong["maBuaAn"])
                    ).scalars()
                )
                ket_qua["unallocatedMeals"].append(
                    {
                        "maBuaAn": dong["maBuaAn"],
                        "date": str(dong["ngayAn"]),
                        "loaiBua": dong["loaiBua"],
                        "dishes": names,
                    }
                )
        for dong in (
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("DotMua"))
                .where(DichVuHoSo.lay_bang("DotMua").c.maThucDon == thuc_don["maThucDon"])
                .order_by(DichVuHoSo.lay_bang("DotMua").c.maDotMua)
            )
            .mappings()
            .all()
        ):
            ket_qua["batches"].append(
                {
                    "maDotMua": dong["maDotMua"],
                    "tenDot": dong["tenDot"],
                    "tongDuToan": str(self.du_toan_dot_mua(dong["maDotMua"])),
                    "tongThucChi": str(dong["tongThucChi"])
                    if dong["tongThucChi"] is not None
                    else None,
                }
            )
        return ket_qua

    def tong_hop(self, cac_ma_bua_an):
        ket_noi = self.ket_noi
        cac_muc = (
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("MonTrongBua")).where(
                    DichVuHoSo.lay_bang("MonTrongBua").c.maBuaAn.in_(cac_ma_bua_an)
                )
            )
            .mappings()
            .all()
        )
        cac_dong = self.doc_nguon(cac_ma_bua_an)
        if {r["maBuaAn"] for r in cac_muc} != set(cac_ma_bua_an) or {
            (r["maBuaAn"], r["maPhienBan"]) for r in cac_dong
        } != {(r["maBuaAn"], r["maPhienBan"]) for r in cac_muc}:
            raise auth.AuthError(
                409, "INCOMPLETE_SHOPPING_SOURCE", "Bữa đã chọn thiếu dữ liệu món/nguyên liệu."
            )
        return [
            {"maNguyenLieu": khoa, "daMua": False} for khoa in DichVuDiCho.gom_nhom_nguon(cac_dong)
        ]

    def tao(self, ma_tai_khoan, ma_thuc_don, ten, cac_ma_bua_an):
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        thuc_don = self.thuc_don_cua_tai_khoan(ma_tai_khoan, ma_thuc_don)
        if ten is None:
            ngay_bat_dau = thuc_don["ngayBatDauTuan"]
            ngay_ket_thuc = ngay_bat_dau + dt.timedelta(days=6)
            number = (
                ket_noi.execute(
                    sa.select(sa.func.count())
                    .select_from(DichVuHoSo.lay_bang("DotMua"))
                    .where(DichVuHoSo.lay_bang("DotMua").c.maThucDon == ma_thuc_don)
                ).scalar_one()
                + 1
            )
            ten = f"Đợt {number} ({ngay_bat_dau:%d/%m/%Y} - {ngay_ket_thuc:%d/%m/%Y})"
        if not cac_ma_bua_an or len(set(cac_ma_bua_an)) != len(cac_ma_bua_an):
            raise auth.AuthError(422, "INVALID_MEALS", "Vui lòng chọn bữa không trùng nhau.")
        cac_dong = (
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("BuaAn")).where(
                    DichVuHoSo.lay_bang("BuaAn").c.maBuaAn.in_(cac_ma_bua_an)
                )
            )
            .mappings()
            .all()
        )
        if len(cac_dong) != len(cac_ma_bua_an) or any(
            (r["maThucDon"] != ma_thuc_don or r["maDotMua"] is not None for r in cac_dong)
        ):
            raise auth.AuthError(
                409,
                "MEAL_ALLOCATION_CONFLICT",
                "Có bữa đã phân bổ hoặc không thuộc kế hoạch. Vui lòng tải lại danh sách bữa.",
            )
        cac_nguyen_lieu = self.tong_hop(cac_ma_bua_an)
        dot_mua = ket_noi.execute(
            DichVuHoSo.lay_bang("DotMua")
            .insert()
            .values(maThucDon=ma_thuc_don, tenDot=ten, ngayMuaThucTe=None, tongThucChi=None)
        ).inserted_primary_key[0]
        ket_noi.execute(
            DichVuHoSo.lay_bang("BuaAn")
            .update()
            .where(DichVuHoSo.lay_bang("BuaAn").c.maBuaAn.in_(cac_ma_bua_an))
            .values(maDotMua=dot_mua)
        )
        pantry_set = self._tap_tu_lanh(ma_tai_khoan)
        for dong in cac_nguyen_lieu:
            ket_noi.execute(
                DichVuHoSo.lay_bang("NguyenLieuDot")
                .insert()
                .values(maDotMua=dot_mua, daCoSan=dong["maNguyenLieu"] in pantry_set, **dong)
            )
        return {"maDotMua": dot_mua, "message": "Tạo đợt mua thành công!"}

    def _bang_gia_tham_chieu(self, ma_cac_nguyen_lieu):
        if not ma_cac_nguyen_lieu:
            return {}, {}, {}
        ket_noi = self.ket_noi
        ing_tbl = DichVuHoSo.lay_bang("NguyenLieu")
        unit_tbl = DichVuHoSo.lay_bang("DonVi")
        conv_tbl = DichVuHoSo.lay_bang("NguyenLieuDonVi")
        ings = {
            r["maNguyenLieu"]: r
            for r in ket_noi.execute(
                sa.select(
                    ing_tbl.c.maNguyenLieu,
                    ing_tbl.c.giaThamChieu,
                    ing_tbl.c.maDonViTinhGia,
                ).where(ing_tbl.c.maNguyenLieu.in_(ma_cac_nguyen_lieu))
            )
            .mappings()
            .all()
        }
        units = {
            r["kyHieu"]: r["maDonVi"]
            for r in ket_noi.execute(sa.select(unit_tbl.c.maDonVi, unit_tbl.c.kyHieu))
            .mappings()
            .all()
        }
        factors = {
            (r["maNguyenLieu"], r["maDonVi"]): r["heSoQuyDoi"]
            for r in ket_noi.execute(
                sa.select(
                    conv_tbl.c.maNguyenLieu,
                    conv_tbl.c.maDonVi,
                    conv_tbl.c.heSoQuyDoi,
                ).where(conv_tbl.c.maNguyenLieu.in_(ma_cac_nguyen_lieu))
            )
            .mappings()
            .all()
        }
        return ings, units, factors

    @staticmethod
    def _gia_goc_nguon(nguon, ings, units, factors):
        da_chot = nguon["thanhTienChot"]
        if da_chot > 0:
            return da_chot
        ing = ings.get(nguon["maNguyenLieu"])
        source_unit = units.get(nguon["kyHieuDonViChot"])
        if not ing or source_unit is None:
            return Decimal(0)
        source_factor = factors.get((nguon["maNguyenLieu"], source_unit))
        price_factor = factors.get((nguon["maNguyenLieu"], ing["maDonViTinhGia"]))
        if not source_factor or not price_factor or source_factor <= 0 or price_factor <= 0:
            return Decimal(0)
        return QuyTacCongThuc.tinh_tien_dong_da_chot(
            nguon["soLuongChot"] * source_factor,
            ing["giaThamChieu"],
            price_factor,
        )

    def _tap_tu_lanh(self, ma_tai_khoan):
        tu_lanh_tbl = DichVuHoSo.lay_bang("TuLanhSinhVien")
        return set(
            self.ket_noi.execute(
                sa.select(tu_lanh_tbl.c.maNguyenLieu).where(
                    tu_lanh_tbl.c.maTaiKhoan == ma_tai_khoan
                )
            ).scalars()
        )

    def lay_chi_tiet(self, ma_tai_khoan, ma_dot_mua):
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        dong = self.dot_mua_cua_tai_khoan(ma_tai_khoan, ma_dot_mua)
        checklist = (
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("NguyenLieuDot"))
                .where(DichVuHoSo.lay_bang("NguyenLieuDot").c.maDotMua == ma_dot_mua)
                .order_by(DichVuHoSo.lay_bang("NguyenLieuDot").c.maNguyenLieu)
            )
            .mappings()
            .all()
        )
        cac_nhom = DichVuDiCho.gom_nhom_nguon(self.nguon_dot_mua(ma_dot_mua))
        if not cac_nhom or set(cac_nhom) != {r["maNguyenLieu"] for r in checklist}:
            raise auth.AuthError(
                409, "SHOPPING_HISTORY_MISMATCH", "Checklist không khớp nguồn nguyên liệu đã chốt."
            )
        zero_ids = {
            r["maNguyenLieu"]
            for cac_dong in cac_nhom.values()
            for r in cac_dong
            if r["thanhTienChot"] == 0
        }
        ings, units, factors = self._bang_gia_tham_chieu(zero_ids)
        du_lieu = {
            "maDotMua": ma_dot_mua,
            "tenDot": dong["tenDot"],
            "ngayMuaThucTe": str(dong["ngayMuaThucTe"]) if dong["ngayMuaThucTe"] else None,
            "tongThucChi": str(dong["tongThucChi"]) if dong["tongThucChi"] is not None else None,
            "tongDuToan": str(
                sum(
                    (
                        DichVuDiCho._gia_goc_nguon(s, ings, units, factors)
                        for cac_dong in cac_nhom.values()
                        for s in cac_dong
                    ),
                    Decimal(0),
                )
            ),
            "done": sum((bool(r["daMua"]) for r in checklist)),
            "available": sum((bool(r["daCoSan"]) for r in checklist)),
            "needed": sum((not r["daMua"] and (not r["daCoSan"]) for r in checklist)),
            "tongCanChiDuKien": str(
                sum(
                    (
                        DichVuDiCho._gia_goc_nguon(s, ings, units, factors)
                        for r in checklist
                        if not r["daCoSan"]
                        for s in cac_nhom[r["maNguyenLieu"]]
                    ),
                    Decimal(0),
                )
            ),
            "total": len(checklist),
            "meals": [
                {"date": str(r["ngayAn"]), "loaiBua": r["loaiBua"]}
                for r in ket_noi.execute(
                    sa.select(DichVuHoSo.lay_bang("BuaAn")).where(
                        DichVuHoSo.lay_bang("BuaAn").c.maDotMua == ma_dot_mua
                    )
                ).mappings()
            ],
            "ingredients": [],
        }
        ingredient_table, group_table = (
            DichVuHoSo.lay_bang("NguyenLieu"),
            DichVuHoSo.lay_bang("NhomNguyenLieu"),
        )
        cac_nhan = {
            muc["maNguyenLieu"]: (muc["maNhom"], muc["tenNhom"])
            for muc in ket_noi.execute(
                sa.select(
                    ingredient_table.c.maNguyenLieu, group_table.c.maNhom, group_table.c.tenNhom
                )
                .select_from(
                    ingredient_table.join(
                        group_table, ingredient_table.c.maNhom == group_table.c.maNhom
                    )
                )
                .where(ingredient_table.c.maNguyenLieu.in_(cac_nhom))
            )
            .mappings()
            .all()
        }
        pantry_set = self._tap_tu_lanh(ma_tai_khoan)
        for r in checklist:
            cac_nguon = cac_nhom[r["maNguyenLieu"]]
            names = {s["tenNguyenLieuChot"] for s in cac_nguon}
            nhan = next(iter(names)) if len(names) == 1 else AGGREGATE_LABEL
            du_lieu["ingredients"].append(
                {
                    "maNguyenLieu": r["maNguyenLieu"],
                    "displayLabel": nhan,
                    "group": {
                        "id": cac_nhan[r["maNguyenLieu"]][0],
                        "name": cac_nhan[r["maNguyenLieu"]][1],
                    },
                    "isAggregateLabel": len(names) > 1,
                    "quantitySummary": DichVuDiCho.tong_hop_so_luong(cac_nguon),
                    "thanhTienDuKien": str(
                        sum((DichVuDiCho._gia_goc_nguon(s, ings, units, factors) for s in cac_nguon))
                    ),
                    "daMua": r["daMua"],
                    "daCoSan": r["daCoSan"],
                    "trongTuLanh": r["maNguyenLieu"] in pantry_set,
                    "sources": [
                        {
                            k: str(v) if isinstance(v, (Decimal, dt.date)) else v
                            for k, v in s.items()
                        }
                        for s in cac_nguon
                    ],
                }
            )
        return du_lieu

    def cap_nhat_trang_thai_mua(self, ma_tai_khoan, ma_dot_mua, nguyen_lieu, gia_tri, san_co=False):
        ket_noi = self.ket_noi
        if gia_tri and san_co:
            raise auth.AuthError(
                422, "INVALID_STATE", "Nguyên liệu không thể vừa Đã có vừa Đã mua."
            )
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        self.dot_mua_cua_tai_khoan(ma_tai_khoan, ma_dot_mua)
        obj = DichVuHoSo.lay_bang("NguyenLieuDot")
        ket_qua = ket_noi.execute(
            obj.update()
            .where(obj.c.maDotMua == ma_dot_mua, obj.c.maNguyenLieu == nguyen_lieu)
            .values(daMua=gia_tri, daCoSan=san_co)
        )
        if ket_qua.rowcount != 1:
            raise auth.AuthError(
                404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu trong đợt mua."
            )
        return {"maNguyenLieu": nguyen_lieu, "daMua": gia_tri, "daCoSan": san_co}

    def ghi_thuc_chi(self, ma_tai_khoan, ma_dot_mua, so_tien, ngay):
        ket_noi = self.ket_noi
        ngay = DichVuDiCho.kiem_tra_ngay_mua(ngay, thuc_te=True)
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        self.dot_mua_cua_tai_khoan(ma_tai_khoan, ma_dot_mua)
        ket_noi.execute(
            DichVuHoSo.lay_bang("DotMua")
            .update()
            .where(DichVuHoSo.lay_bang("DotMua").c.maDotMua == ma_dot_mua)
            .values(tongThucChi=so_tien, ngayMuaThucTe=ngay)
        )
        return {"maDotMua": ma_dot_mua, "tongThucChi": str(so_tien), "ngayMuaThucTe": str(ngay)}
