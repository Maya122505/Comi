"""UC5 read-only totals; frozen plan estimates and current recorded batch actuals."""

import calendar
import datetime as dt
from decimal import Decimal

import sqlalchemy as sa

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo
from backend.app.sinh_vien.thuc_don import dich_vu as menus


class DichVuThongKe:
    """Xử lý DichVuThongKe.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    @staticmethod
    def chuoi_tien(gia_tri):
        return str(gia_tri) if gia_tri is not None else None

    def cac_dot_mua(self, ma_tai_khoan, *, ma_thuc_don=None, first=None, last=None):
        ket_noi = self.ket_noi
        dot_mua, thuc_don, ing = (
            DichVuHoSo.lay_bang(n) for n in ("DotMua", "ThucDon", "NguyenLieuKeHoach")
        )
        chi_phi = (
            sa.select(sa.func.sum(ing.c.thanhTienChot))
            .select_from(
                ing.join(
                    DichVuHoSo.lay_bang("BuaAn"),
                    DichVuHoSo.lay_bang("BuaAn").c.maBuaAn == ing.c.maBuaAn,
                )
            )
            .where(DichVuHoSo.lay_bang("BuaAn").c.maDotMua == dot_mua.c.maDotMua)
            .correlate(dot_mua)
            .scalar_subquery()
        )
        stmt = (
            sa.select(dot_mua, chi_phi.label("estimate"))
            .join(thuc_don, thuc_don.c.maThucDon == dot_mua.c.maThucDon)
            .where(thuc_don.c.maTaiKhoan == ma_tai_khoan)
        )
        if ma_thuc_don is not None:
            stmt = stmt.where(dot_mua.c.maThucDon == ma_thuc_don)
        else:
            stmt = stmt.where(
                dot_mua.c.tongThucChi.is_not(None),
                dot_mua.c.ngayMuaThucTe >= first,
                dot_mua.c.ngayMuaThucTe <= last,
            )
        cac_dong = (
            ket_noi.execute(stmt.order_by(dot_mua.c.ngayMuaThucTe, dot_mua.c.maDotMua))
            .mappings()
            .all()
        )
        if any((r["estimate"] is None for r in cac_dong)):
            raise auth.AuthError(
                409, "STATISTICS_SOURCE_MISSING", "Đợt mua thiếu dữ liệu dự toán lịch sử."
            )
        return [
            dict(
                maDotMua=r["maDotMua"],
                tenDot=r["tenDot"],
                ngayMuaThucTe=str(r["ngayMuaThucTe"]) if r["ngayMuaThucTe"] else None,
                tongDuToan=DichVuThongKe.chuoi_tien(r["estimate"]),
                tongThucChi=DichVuThongKe.chuoi_tien(r["tongThucChi"]),
            )
            for r in cac_dong
        ]

    @staticmethod
    def tong_da_ghi(cac_dong):
        amounts = [Decimal(r["tongThucChi"]) for r in cac_dong if r["tongThucChi"] is not None]
        return sum(amounts, Decimal(0)) if amounts else None

    @staticmethod
    def ngan_sach_con_lai(ngan_sach, tong_thuc_chi, tong_an_ngoai):
        """Số ngân sách còn lại sau cả tiền đi chợ và tiền ăn ngoài đã ghi nhận."""
        return Decimal(ngan_sach) - sum(
            (Decimal(tong_thuc_chi or 0), Decimal(tong_an_ngoai or 0)), Decimal(0)
        )

    def theo_tuan(self, ma_tai_khoan, ngay_bat_dau):
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan)
        ngay_bat_dau = menus.DichVuThucDon.dau_tuan(ngay_bat_dau)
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
        ngay_ket_thuc = ngay_bat_dau + dt.timedelta(days=6)
        eat_out_tbl = DichVuHoSo.lay_bang("BuaAnNgoai")
        eat_out_rows = (
            ket_noi.execute(
                sa.select(eat_out_tbl)
                .where(
                    eat_out_tbl.c.maTaiKhoan == ma_tai_khoan,
                    eat_out_tbl.c.ngayAn >= ngay_bat_dau,
                    eat_out_tbl.c.ngayAn <= ngay_ket_thuc,
                )
                .order_by(eat_out_tbl.c.ngayAn, eat_out_tbl.c.loaiBua)
            )
            .mappings()
            .all()
        )
        eat_out_total = sum((Decimal(r["chiPhi"]) for r in eat_out_rows), Decimal(0))
        eat_out_list = [
            dict(
                ngayAn=str(r["ngayAn"]),
                loaiBua=r["loaiBua"],
                chiPhi=DichVuThongKe.chuoi_tien(r["chiPhi"]),
                ghiChu=r["ghiChu"],
            )
            for r in eat_out_rows
        ]
        ket_qua = dict(
            mode="week",
            start=str(ngay_bat_dau),
            end=str(ngay_ket_thuc),
            plan=None,
            batches=[],
            eatOutMeals=eat_out_list,
            cookedMeals=0,
            tongThucChi=None,
            tongAnNgoai=DichVuThongKe.chuoi_tien(eat_out_total),
            chenhLech=None,
            recordedBatches=0,
            totalBatches=0,
            unallocatedMeals=0,
        )
        if thuc_don is None:
            return ket_qua
        leaf, bua_an = (DichVuHoSo.lay_bang(n) for n in ("NguyenLieuKeHoach", "BuaAn"))
        estimate = ket_noi.scalar(
            sa.select(sa.func.sum(leaf.c.thanhTienChot))
            .select_from(leaf.join(bua_an, bua_an.c.maBuaAn == leaf.c.maBuaAn))
            .where(bua_an.c.maThucDon == thuc_don["maThucDon"])
        )
        if estimate is None:
            raise auth.AuthError(
                409, "STATISTICS_SOURCE_MISSING", "Kế hoạch thiếu dữ liệu dự toán lịch sử."
            )
        cac_dong = self.cac_dot_mua(ma_tai_khoan, ma_thuc_don=thuc_don["maThucDon"])
        tong = DichVuThongKe.tong_da_ghi(cac_dong)
        unallocated = ket_noi.scalar(
            sa.select(sa.func.count())
            .select_from(bua_an)
            .where(bua_an.c.maThucDon == thuc_don["maThucDon"], bua_an.c.maDotMua.is_(None))
        )
        cooked_count = ket_noi.scalar(
            sa.select(sa.func.count())
            .select_from(bua_an)
            .where(bua_an.c.maThucDon == thuc_don["maThucDon"])
        )
        ket_qua.update(
            plan=dict(
                maThucDon=thuc_don["maThucDon"],
                nganSachChot=DichVuThongKe.chuoi_tien(thuc_don["nganSachChot"]),
                tongDuToan=DichVuThongKe.chuoi_tien(estimate),
            ),
            batches=cac_dong,
            cookedMeals=cooked_count or 0,
            tongThucChi=DichVuThongKe.chuoi_tien(tong),
            chenhLech=DichVuThongKe.chuoi_tien(
                DichVuThongKe.ngan_sach_con_lai(
                    thuc_don["nganSachChot"], tong, eat_out_total
                )
            ),
            recordedBatches=sum((r["tongThucChi"] is not None for r in cac_dong)),
            totalBatches=len(cac_dong),
            unallocatedMeals=unallocated,
        )
        return ket_qua

    def theo_thang(self, ma_tai_khoan, da_chon=None):
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan)
        da_chon = (
            da_chon or dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date().isoformat()[:7]
        )
        try:
            first = dt.date.fromisoformat(da_chon + "-01")
            if first.isoformat()[:7] != da_chon:
                raise ValueError
            last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
        except (ValueError, TypeError):
            raise auth.AuthError(
                422, "INVALID_MONTH", "Tháng phải có dạng YYYY-MM hợp lệ."
            ) from None
        cac_dong = self.cac_dot_mua(ma_tai_khoan, first=first, last=last)
        cac_ngay = {}
        for dong in cac_dong:
            cac_ngay[dong["ngayMuaThucTe"]] = cac_ngay.get(
                dong["ngayMuaThucTe"], Decimal(0)
            ) + Decimal(dong["tongThucChi"])
        eat_out_tbl = DichVuHoSo.lay_bang("BuaAnNgoai")
        eat_out_rows = (
            ket_noi.execute(
                sa.select(eat_out_tbl)
                .where(
                    eat_out_tbl.c.maTaiKhoan == ma_tai_khoan,
                    eat_out_tbl.c.ngayAn >= first,
                    eat_out_tbl.c.ngayAn <= last,
                )
                .order_by(eat_out_tbl.c.ngayAn, eat_out_tbl.c.loaiBua)
            )
            .mappings()
            .all()
        )
        eat_out_total = sum((Decimal(r["chiPhi"]) for r in eat_out_rows), Decimal(0))
        return dict(
            mode="month",
            month=da_chon,
            tongThucChi=DichVuThongKe.chuoi_tien(DichVuThongKe.tong_da_ghi(cac_dong)),
            tongAnNgoai=DichVuThongKe.chuoi_tien(eat_out_total),
            eatOutMeals=[
                dict(
                    ngayAn=str(r["ngayAn"]),
                    loaiBua=r["loaiBua"],
                    chiPhi=DichVuThongKe.chuoi_tien(r["chiPhi"]),
                    ghiChu=r["ghiChu"],
                )
                for r in eat_out_rows
            ],
            batches=cac_dong,
            days=[
                dict(date=ngay, tongThucChi=DichVuThongKe.chuoi_tien(so_tien))
                for ngay, so_tien in sorted(cac_ngay.items())
            ],
        )
