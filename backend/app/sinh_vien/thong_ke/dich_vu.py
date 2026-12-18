"""UC5 read-only totals; frozen plan estimates and current recorded batch actuals."""

import calendar
import datetime as dt
from decimal import Decimal

import sqlalchemy as sa

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.di_cho.dich_vu import VIETNAM_TIMEZONE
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

    @staticmethod
    def tinh_chuoi_ngay(cooked_dates: set[dt.date], today: dt.date) -> int:
        if not cooked_dates:
            return 0
        cursor = today if today in cooked_dates else today - dt.timedelta(days=1)
        if cursor not in cooked_dates:
            return 0
        streak = 0
        while cursor in cooked_dates:
            streak += 1
            cursor -= dt.timedelta(days=1)
        return streak

    def gamification(self, ma_tai_khoan: int) -> dict:
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, False)
        today = dt.datetime.now(dt.timezone.utc).astimezone(VIETNAM_TIMEZONE).date()
        week_start = menus.DichVuThucDon.dau_tuan(today)
        week_end = week_start + dt.timedelta(days=6)
        month_start = today.replace(day=1)
        month_end = dt.date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])

        bua_tbl, td_tbl, mtb_tbl, pbm_tbl, nlk_tbl, dot_tbl, pantry_tbl = (
            DichVuHoSo.lay_bang(n)
            for n in (
                "BuaAn",
                "ThucDon",
                "MonTrongBua",
                "PhienBanMon",
                "NguyenLieuKeHoach",
                "DotMua",
                "TuLanhSinhVien",
            )
        )
        cooked_rows = (
            ket_noi.execute(
                sa.select(bua_tbl.c.maBuaAn, bua_tbl.c.ngayAn)
                .join(td_tbl, td_tbl.c.maThucDon == bua_tbl.c.maThucDon)
                .where(td_tbl.c.maTaiKhoan == ma_tai_khoan, bua_tbl.c.daNau == sa.true())
            )
            .mappings()
            .all()
        )
        cooked_dates = {r["ngayAn"] for r in cooked_rows}
        streak = DichVuThongKe.tinh_chuoi_ngay(cooked_dates, today)
        cooked_month_ids = [
            r["maBuaAn"] for r in cooked_rows if month_start <= r["ngayAn"] <= month_end
        ]
        cooked_week_count = sum(1 for r in cooked_rows if week_start <= r["ngayAn"] <= week_end)
        cooked_month_count = len(cooked_month_ids)
        cooked_total_count = len(cooked_rows)

        # Monthly actual shopping cost or planned cost of cooked meals
        actual_month = Decimal(
            ket_noi.scalar(
                sa.select(sa.func.coalesce(sa.func.sum(dot_tbl.c.tongThucChi), 0))
                .join(td_tbl, td_tbl.c.maThucDon == dot_tbl.c.maThucDon)
                .where(
                    td_tbl.c.maTaiKhoan == ma_tai_khoan,
                    dot_tbl.c.tongThucChi.is_not(None),
                    dot_tbl.c.ngayMuaThucTe >= month_start,
                    dot_tbl.c.ngayMuaThucTe <= month_end,
                )
            )
            or 0
        )
        planned_cooked_month = Decimal(0)
        if cooked_month_ids:
            planned_cooked_month = Decimal(
                ket_noi.scalar(
                    sa.select(sa.func.coalesce(sa.func.sum(nlk_tbl.c.thanhTienChot), 0)).where(
                        nlk_tbl.c.maBuaAn.in_(cooked_month_ids)
                    )
                )
                or 0
            )
        spent_month = actual_month if actual_month > 0 else planned_cooked_month
        eat_out_benchmark = Decimal(cooked_month_count * 40000)
        saved_month = max(Decimal(0), eat_out_benchmark - spent_month)

        # Favorite cooked dish of the month
        favorite_dish = None
        if cooked_month_ids:
            top_dish = (
                ket_noi.execute(
                    sa.select(pbm_tbl.c.tenMon, sa.func.count().label("cnt"))
                    .select_from(mtb_tbl.join(pbm_tbl, pbm_tbl.c.maPhienBan == mtb_tbl.c.maPhienBan))
                    .where(mtb_tbl.c.maBuaAn.in_(cooked_month_ids))
                    .group_by(pbm_tbl.c.tenMon)
                    .order_by(sa.desc("cnt"))
                    .limit(1)
                )
                .mappings()
                .first()
            )
            if top_dish:
                favorite_dish = {"tenMon": top_dish["tenMon"], "soLan": int(top_dish["cnt"])}

        pantry_count = int(
            ket_noi.scalar(
                sa.select(sa.func.count())
                .select_from(pantry_tbl)
                .where(pantry_tbl.c.maTaiKhoan == ma_tai_khoan)
            )
            or 0
        )
        week_spent = Decimal(
            ket_noi.scalar(
                sa.select(sa.func.coalesce(sa.func.sum(dot_tbl.c.tongThucChi), 0))
                .join(td_tbl, td_tbl.c.maThucDon == dot_tbl.c.maThucDon)
                .where(
                    td_tbl.c.maTaiKhoan == ma_tai_khoan,
                    td_tbl.c.ngayBatDauTuan == week_start,
                    dot_tbl.c.tongThucChi.is_not(None),
                )
            )
            or 0
        )
        has_week_plan = (
            ket_noi.scalar(
                sa.select(td_tbl.c.maThucDon).where(
                    td_tbl.c.maTaiKhoan == ma_tai_khoan,
                    td_tbl.c.ngayBatDauTuan == week_start,
                )
            )
            is not None
        )

        badges = [
            {
                "id": "first-cook",
                "title": "Đầu bếp phòng trọ",
                "desc": "Hoàn thành bữa tự nấu đầu tiên",
                "unlocked": cooked_total_count >= 1,
            },
            {
                "id": "streak-3",
                "title": "Giữ lửa 3 ngày",
                "desc": "Chuỗi 3 ngày tự nấu liên tiếp",
                "unlocked": streak >= 3,
            },
            {
                "id": "saver-300k",
                "title": "Thánh tiết kiệm",
                "desc": "Tiết kiệm từ 300.000đ/tháng so với ăn quán",
                "unlocked": saved_month >= Decimal(300000),
            },
            {
                "id": "chef-15",
                "title": "Bậc thầy chăm bếp",
                "desc": "Tự nấu từ 15 bữa trong tháng",
                "unlocked": cooked_month_count >= 15,
            },
            {
                "id": "pantry-pro",
                "title": "Chủ tủ lạnh gọn gàng",
                "desc": "Quản lý từ 5 nguyên liệu sẵn có trong Tủ lạnh",
                "unlocked": pantry_count >= 5,
            },
        ]
        challenges = [
            {
                "id": "week-under-300k",
                "title": "7 ngày dưới 300.000đ",
                "progress": int(week_spent),
                "target": 300000,
                "unit": "VNĐ",
                "completed": has_week_plan and cooked_week_count >= 5 and week_spent <= Decimal(300000),
                "statusText": (
                    "Chưa có thực đơn tuần này"
                    if not has_week_plan
                    else f"Đã chi {int(week_spent):,}đ / 300.000đ ({cooked_week_count} bữa đã nấu)".replace(",", ".")
                ),
            },
            {
                "id": "week-10-meals",
                "title": "Tự nấu 10 bữa trong tuần",
                "progress": cooked_week_count,
                "target": 10,
                "unit": "bữa",
                "completed": cooked_week_count >= 10,
                "statusText": f"{cooked_week_count} / 10 bữa đã nấu",
            },
            {
                "id": "pantry-cleanup",
                "title": "Dọn sạch tủ lạnh",
                "progress": min(cooked_week_count, 3),
                "target": 3,
                "unit": "bữa",
                "completed": pantry_count > 0 and cooked_week_count >= 3,
                "statusText": f"Đang lưu {pantry_count} nguyên liệu · {cooked_week_count}/3 bữa tuần này",
            },
        ]
        return {
            "month": today.strftime("%Y-%m"),
            "monthLabel": f"Tháng {today.month:02d}/{today.year}",
            "streakDays": streak,
            "cookedMealsWeek": cooked_week_count,
            "cookedMealsMonth": cooked_month_count,
            "cookedMealsTotal": cooked_total_count,
            "spentMonth": int(spent_month),
            "savedVsEatOutMonth": int(saved_month),
            "eatOutBenchmarkPerMeal": 40000,
            "favoriteCookedDish": favorite_dish,
            "badges": badges,
            "challenges": challenges,
        }

    def lay_chi_tieu_sinh_hoat(self, ma_tai_khoan: int, month: str | None = None) -> dict:
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, False)
        today = dt.datetime.now(dt.timezone.utc).astimezone(VIETNAM_TIMEZONE).date()
        if month:
            try:
                y, m = [int(x) for x in month.split("-", 1)]
                month_start = dt.date(y, m, 1)
            except Exception:
                raise auth.AuthError(422, "INVALID_MONTH", "Tháng phải có dạng YYYY-MM.") from None
        else:
            month_start = today.replace(day=1)
        month_end = dt.date(
            month_start.year,
            month_start.month,
            calendar.monthrange(month_start.year, month_start.month)[1],
        )
        tbl = DichVuHoSo.lay_bang("ChiTieuSinhHoat")
        rows = (
            ket_noi.execute(
                sa.select(tbl)
                .where(
                    tbl.c.maTaiKhoan == ma_tai_khoan,
                    tbl.c.ngayChi >= month_start,
                    tbl.c.ngayChi <= month_end,
                )
                .order_by(tbl.c.ngayChi.desc(), tbl.c.maChiTieu.desc())
            )
            .mappings()
            .all()
        )
        items = []
        cat_totals = {}
        total = 0
        for r in rows:
            amt = int(Decimal(str(r["soTien"])))
            total += amt
            cat_totals[r["danhMuc"]] = cat_totals.get(r["danhMuc"], 0) + amt
            items.append(
                {
                    "maChiTieu": r["maChiTieu"],
                    "danhMuc": r["danhMuc"],
                    "moTa": r["moTa"],
                    "soTien": amt,
                    "ngayChi": str(r["ngayChi"]),
                }
            )
        return {
            "month": month_start.strftime("%Y-%m"),
            "total": total,
            "categoryTotals": cat_totals,
            "items": items,
        }

    def them_chi_tieu_sinh_hoat(
        self,
        ma_tai_khoan: int,
        danh_muc: str,
        mo_ta: str,
        so_tien: int,
        ngay_chi: dt.date | None = None,
    ) -> dict:
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        today = dt.datetime.now(dt.timezone.utc).astimezone(VIETNAM_TIMEZONE).date()
        ngay = ngay_chi or today
        clean_desc = (mo_ta or "").strip()[:200]
        if not clean_desc:
            raise auth.AuthError(422, "INVALID_DESCRIPTION", "Vui lòng nhập nội dung chi tiêu.")
        tbl = DichVuHoSo.lay_bang("ChiTieuSinhHoat")
        ket_noi.execute(
            tbl.insert().values(
                maTaiKhoan=ma_tai_khoan,
                danhMuc=danh_muc,
                moTa=clean_desc,
                soTien=so_tien,
                ngayChi=ngay,
                ngayTao=auth.DichVuXacThuc.gio_utc(),
            )
        )
        res = self.lay_chi_tieu_sinh_hoat(ma_tai_khoan, ngay.strftime("%Y-%m"))
        res["message"] = "Đã ghi khoản chi tiêu sinh hoạt!"
        return res

    def xoa_chi_tieu_sinh_hoat(self, ma_tai_khoan: int, ma_chi_tieu: int) -> dict:
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        tbl = DichVuHoSo.lay_bang("ChiTieuSinhHoat")
        deleted = ket_noi.execute(
            tbl.delete().where(
                tbl.c.maChiTieu == ma_chi_tieu, tbl.c.maTaiKhoan == ma_tai_khoan
            )
        ).rowcount
        if not deleted:
            raise auth.AuthError(404, "EXPENSE_NOT_FOUND", "Không tìm thấy khoản chi tiêu.")
        res = self.lay_chi_tieu_sinh_hoat(ma_tai_khoan)
        res["message"] = "Đã xóa khoản chi tiêu sinh hoạt."
        return res

    def lay_theo_doi_suc_khoe(self, ma_tai_khoan: int) -> dict:
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, False)
        today = dt.datetime.now(dt.timezone.utc).astimezone(VIETNAM_TIMEZONE).date()
        tbl = DichVuHoSo.lay_bang("TheoDoiSucKhoe")
        rows = (
            ket_noi.execute(
                sa.select(tbl)
                .where(tbl.c.maTaiKhoan == ma_tai_khoan)
                .order_by(tbl.c.ngayGhi.desc())
                .limit(14)
            )
            .mappings()
            .all()
        )
        history = [
            {
                "ngayGhi": str(r["ngayGhi"]),
                "canNang": float(r["canNang"]) if r["canNang"] is not None else None,
                "soLyNuoc": int(r["soLyNuoc"] or 0),
                "ghiChu": r["ghiChu"],
            }
            for r in reversed(rows)
        ]
        today_row = next((r for r in rows if r["ngayGhi"] == today), None)
        weights = [h["canNang"] for h in history if h["canNang"] is not None]
        weight_delta = round(weights[-1] - weights[0], 1) if len(weights) >= 2 else None
        return {
            "today": today.isoformat(),
            "todayWater": int(today_row["soLyNuoc"]) if today_row else 0,
            "waterTarget": 8,
            "latestWeight": weights[-1] if weights else None,
            "weightDelta": weight_delta,
            "history": history,
        }

    def cap_nhat_suc_khoe_hom_nay(
        self,
        ma_tai_khoan: int,
        can_nang: Decimal | None = None,
        so_ly_nuoc: int | None = None,
        ghi_chu: str | None = None,
    ) -> dict:
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        today = dt.datetime.now(dt.timezone.utc).astimezone(VIETNAM_TIMEZONE).date()
        tbl = DichVuHoSo.lay_bang("TheoDoiSucKhoe")
        existing = (
            ket_noi.execute(
                sa.select(tbl).where(
                    tbl.c.maTaiKhoan == ma_tai_khoan, tbl.c.ngayGhi == today
                )
            )
            .mappings()
            .one_or_none()
        )
        if existing is None:
            ket_noi.execute(
                tbl.insert().values(
                    maTaiKhoan=ma_tai_khoan,
                    ngayGhi=today,
                    canNang=can_nang,
                    soLyNuoc=so_ly_nuoc if so_ly_nuoc is not None else 0,
                    ghiChu=(ghi_chu or "").strip()[:200] or None,
                )
            )
        else:
            vals = {}
            if can_nang is not None:
                vals["canNang"] = can_nang
            if so_ly_nuoc is not None:
                vals["soLyNuoc"] = so_ly_nuoc
            if ghi_chu is not None:
                vals["ghiChu"] = ghi_chu.strip()[:200] or None
            if vals:
                ket_noi.execute(
                    tbl.update()
                    .where(tbl.c.maTheoDoi == existing["maTheoDoi"])
                    .values(**vals)
                )
        res = self.lay_theo_doi_suc_khoe(ma_tai_khoan)
        res["message"] = "Đã cập nhật nhật ký sức khỏe hôm nay!"
        return res
