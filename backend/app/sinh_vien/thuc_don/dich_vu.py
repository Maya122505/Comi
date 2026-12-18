"""UC3.3: read immutable confirmed plans; only operational flags/favorites mutate."""

import datetime as dt
from decimal import ROUND_HALF_UP, Decimal

import sqlalchemy as sa

from backend.app.dung_chung.com_kem import com_kem as rice_side
from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.xac_thuc.dich_vu import ACCOUNT, AuthError
from backend.app.models import metadata

MAX_EAT_OUT_AMOUNT = Decimal("999999999999999999")


class DichVuThucDon:
    """Xử lý DichVuThucDon.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    @staticmethod
    def lay_bang(ten):
        return metadata.tables["dbo." + ten]

    def khoa_tai_khoan(self, ma_tai_khoan, write=False):
        ket_noi = self.ket_noi
        ket_noi.execute(
            sa.select(ACCOUNT.c.maTaiKhoan)
            .where(ACCOUNT.c.maTaiKhoan == ma_tai_khoan)
            .with_hint(
                ACCOUNT,
                "WITH (UPDLOCK, HOLDLOCK)" if write else "WITH (HOLDLOCK)",
                dialect_name="mssql",
            )
        ).one()

    @staticmethod
    def dau_tuan(ngay=None):
        ngay = ngay or dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()
        monday = ngay - dt.timedelta(days=ngay.weekday())
        try:
            monday + dt.timedelta(days=6)
        except OverflowError:
            raise AuthError(422, "DATE_RANGE", "Tuần vượt miền ngày được hỗ trợ.") from None
        return monday

    @staticmethod
    def kiem_tra_tuan_chua_khoa(ngay):
        """Block writes to a week after the Vietnam calendar moves to the next week."""
        if isinstance(ngay, str):
            try:
                ngay = dt.date.fromisoformat(ngay)
            except ValueError:
                raise AuthError(422, "DATE_RANGE", "Ngày không hợp lệ.") from None
        elif isinstance(ngay, dt.datetime):
            ngay = ngay.date()
        if not isinstance(ngay, dt.date):
            raise AuthError(422, "DATE_RANGE", "Ngày không hợp lệ.")
        if DichVuThucDon.dau_tuan(ngay) < DichVuThucDon.dau_tuan():
            raise AuthError(
                409,
                "WEEK_LOCKED",
                "Tuần này đã kết thúc và được khóa. Không thể sửa dữ liệu lịch sử.",
            )

    def doc_tuan(self, ma_tai_khoan, ngay_bat_dau):
        ket_noi = self.ket_noi
        self.khoa_tai_khoan(ma_tai_khoan)
        thuc_don = DichVuThucDon.lay_bang("ThucDon")
        dong = (
            ket_noi.execute(
                sa.select(thuc_don).where(
                    thuc_don.c.maTaiKhoan == ma_tai_khoan, thuc_don.c.ngayBatDauTuan == ngay_bat_dau
                )
            )
            .mappings()
            .one_or_none()
        )
        from backend.app.sinh_vien.ho_so import dich_vu as ho_so

        prof = ho_so.DichVuHoSo(ket_noi).lay_hien_tai(ma_tai_khoan)
        end_date = ngay_bat_dau + dt.timedelta(days=6)
        cac_ngay = []
        for i in range(7):
            d = ngay_bat_dau + dt.timedelta(days=i)
            day_diet = None
            if prof.get("cheDoAn"):
                try:
                    day_diet = "CHAY" if ho_so.DichVuHoSo.la_ngay_an_chay(prof, d) else "MAN"
                except AuthError:
                    day_diet = None
            cac_ngay.append(
                {
                    "date": d.isoformat(),
                    "dayDiet": day_diet,
                    "meals": [],
                    "nutrition": {"calo": 0, "dam": 0.0, "tinhBot": 0.0, "chatBeo": 0.0},
                }
            )
        eat_out_tbl = DichVuThucDon.lay_bang("BuaAnNgoai")
        ket_qua = {
            "start": ngay_bat_dau.isoformat(),
            "end": end_date.isoformat(),
            "mucTieuCaloNgay": prof.get("mucTieuCaloNgay"),
            "plan": None,
            "days": cac_ngay,
            "eatOutMeals": [
                {
                    "ngayAn": str(r["ngayAn"]),
                    "loaiBua": r["loaiBua"],
                    "chiPhi": str(r["chiPhi"]),
                    "ghiChu": r["ghiChu"],
                }
                for r in ket_noi.execute(
                    sa.select(eat_out_tbl).where(
                        eat_out_tbl.c.maTaiKhoan == ma_tai_khoan,
                        eat_out_tbl.c.ngayAn >= ngay_bat_dau,
                        eat_out_tbl.c.ngayAn <= end_date,
                    )
                ).mappings()
            ],
            "reusedMeals": [],
        }
        if dong is None:
            return ket_qua
        bua_an, muc, phien_ban = (
            DichVuThucDon.lay_bang("BuaAn"),
            DichVuThucDon.lay_bang("MonTrongBua"),
            DichVuThucDon.lay_bang("PhienBanMon"),
        )
        all_meals = (
            ket_noi.execute(
                sa.select(bua_an)
                .where(bua_an.c.maThucDon == dong["maThucDon"])
                .order_by(bua_an.c.ngayAn, bua_an.c.maBuaAn)
            )
            .mappings()
            .all()
        )
        purchased_meal_ids = set()
        batch_meals = [m for m in all_meals if m.get("maDotMua") is not None]
        if batch_meals:
            dot_item_tbl, leaf_tbl = (
                DichVuThucDon.lay_bang("NguyenLieuDot"),
                DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
            )
            purchased_meal_ids = set(
                ket_noi.execute(
                    sa.select(bua_an.c.maBuaAn)
                    .distinct()
                    .select_from(
                        bua_an.join(leaf_tbl, leaf_tbl.c.maBuaAn == bua_an.c.maBuaAn).join(
                            dot_item_tbl,
                            sa.and_(
                                dot_item_tbl.c.maDotMua == bua_an.c.maDotMua,
                                dot_item_tbl.c.maNguyenLieu == leaf_tbl.c.maNguyenLieu,
                            ),
                        )
                    )
                    .where(
                        bua_an.c.maThucDon == dong["maThucDon"],
                        bua_an.c.maDotMua.is_not(None),
                        dot_item_tbl.c.daMua == sa.true(),
                    )
                )
                .scalars()
                .all()
            )
        snapshots = DichVuThucDon.lay_bang("NguyenLieuKeHoach")
        tong = 0
        for one in all_meals:
            cac_mon_an = []
            truy_van = (
                sa.select(
                    muc.c.maPhienBan,
                    phien_ban.c.maMon,
                    phien_ban.c.tenMon,
                    phien_ban.c.loaiChayMan,
                    phien_ban.c.loaiMon,
                    phien_ban.c.duongDanAnh,
                    phien_ban.c.calo,
                    phien_ban.c.dam,
                    phien_ban.c.tinhBot,
                    phien_ban.c.chatBeo,
                )
                .join(phien_ban, muc.c.maPhienBan == phien_ban.c.maPhienBan)
                .where(muc.c.maBuaAn == one["maBuaAn"])
                .order_by(muc.c.maPhienBan)
            )
            for mon_an in ket_noi.execute(truy_van).mappings().all():
                leaf = (
                    ket_noi.execute(
                        sa.select(snapshots.c.thanhTienChot).where(
                            snapshots.c.maBuaAn == one["maBuaAn"],
                            snapshots.c.maPhienBan == mon_an["maPhienBan"],
                        )
                    )
                    .scalars()
                    .all()
                )
                if not leaf:
                    raise AuthError(
                        409,
                        "INCOMPLETE_PLAN_SNAPSHOT",
                        "Thực đơn đã lưu thiếu dữ liệu dự toán. Vui lòng liên hệ quản trị viên.",
                    )
                chi_phi = sum(leaf)
                tong += chi_phi
                rice = rice_side.ComKem.la_mon_com(mon_an["maMon"])
                rice_amount = None
                if rice:
                    grams = ket_noi.execute(
                        sa.select(snapshots.c.soLuongChot).where(
                            snapshots.c.maBuaAn == one["maBuaAn"],
                            snapshots.c.maPhienBan == mon_an["maPhienBan"],
                        )
                    ).scalar_one()
                    rice_amount = {
                        "grams": format(grams.normalize(), "f"),
                        "tins": format((grams / 250).normalize(), "f"),
                    }
                cac_mon_an.append(
                    {
                        "maPhienBan": mon_an["maPhienBan"],
                        "maMon": mon_an["maMon"],
                        "tenMon": f"Cơm trắng ({rice_amount['tins']} lon)"
                        if rice
                        else mon_an["tenMon"],
                        "loaiChayMan": mon_an["loaiChayMan"],
                        "loaiMon": mon_an["loaiMon"],
                        "duongDanAnh": mon_an["duongDanAnh"],
                        "calo": mon_an["calo"],
                        "dam": float(mon_an["dam"]) if mon_an["dam"] is not None else None,
                        "tinhBot": float(mon_an["tinhBot"])
                        if mon_an["tinhBot"] is not None
                        else None,
                        "chatBeo": float(mon_an["chatBeo"])
                        if mon_an["chatBeo"] is not None
                        else None,
                        "chiPhiChot": str(chi_phi),
                        "isRice": rice,
                        "rice": rice_amount,
                    }
                )
            vi_tri = (one["ngayAn"] - ngay_bat_dau).days
            if not 0 <= vi_tri < 7:
                raise AuthError(
                    409, "PLAN_DATE_MISMATCH", "Thực đơn đã lưu có ngày không thuộc tuần."
                )
            if not cac_mon_an:
                raise AuthError(409, "INCOMPLETE_PLAN_SNAPSHOT", "Bữa đã lưu thiếu món ăn.")
            day_nut = cac_ngay[vi_tri]["nutrition"]
            for m_item in cac_mon_an:
                day_nut["calo"] += int(m_item["calo"] or 0)
                day_nut["dam"] = round(day_nut["dam"] + float(m_item["dam"] or 0), 1)
                day_nut["tinhBot"] = round(day_nut["tinhBot"] + float(m_item["tinhBot"] or 0), 1)
                day_nut["chatBeo"] = round(day_nut["chatBeo"] + float(m_item["chatBeo"] or 0), 1)
            cac_ngay[vi_tri]["meals"].append(
                {
                    "maBuaAn": one["maBuaAn"],
                    "loaiBua": one["loaiBua"],
                    "daNau": one["daNau"],
                    "daMuaNguyenLieu": one["maBuaAn"] in purchased_meal_ids,
                    "heSoNauGop": one.get("heSoNauGop", 1),
                    "dishes": cac_mon_an,
                }
            )
        if not all_meals:
            raise AuthError(409, "INCOMPLETE_PLAN_SNAPSHOT", "Thực đơn đã lưu thiếu bữa ăn.")
        ket_qua["plan"] = {
            "maThucDon": dong["maThucDon"],
            "nganSachChot": str(dong["nganSachChot"]),
            "tongDuToan": str(tong),
            "chenhLech": str(dong["nganSachChot"] - tong),
        }
        eat_out_tbl, reused_tbl = (
            DichVuThucDon.lay_bang("BuaAnNgoai"),
            DichVuThucDon.lay_bang("BuaDungLai"),
        )
        ket_qua["eatOutMeals"] = [
            {
                "ngayAn": str(r["ngayAn"]),
                "loaiBua": r["loaiBua"],
                "chiPhi": str(r["chiPhi"]),
                "ghiChu": r["ghiChu"],
            }
            for r in ket_noi.execute(
                sa.select(eat_out_tbl).where(
                    eat_out_tbl.c.maTaiKhoan == ma_tai_khoan,
                    eat_out_tbl.c.ngayAn >= ngay_bat_dau,
                    eat_out_tbl.c.ngayAn <= end_date,
                )
            ).mappings()
        ]
        ket_qua["reusedMeals"] = [
            {
                "ngayAn": str(r["ngayAn"]),
                "loaiBua": r["loaiBua"],
                "maBuaAnNguon": r["maBuaAnNguon"],
                "sourceDate": str(r["sourceDate"]),
                "sourceKind": r["sourceKind"],
            }
            for r in ket_noi.execute(
                sa.select(
                    reused_tbl.c.ngayAn,
                    reused_tbl.c.loaiBua,
                    reused_tbl.c.maBuaAnNguon,
                    bua_an.c.ngayAn.label("sourceDate"),
                    bua_an.c.loaiBua.label("sourceKind"),
                )
                .join(bua_an, bua_an.c.maBuaAn == reused_tbl.c.maBuaAnNguon)
                .where(
                    reused_tbl.c.maTaiKhoan == ma_tai_khoan,
                    reused_tbl.c.ngayAn >= ngay_bat_dau,
                    reused_tbl.c.ngayAn <= end_date,
                )
            ).mappings()
        ]
        return ket_qua

    def lay_cong_thuc(self, ma_tai_khoan, ma_bua_an, ma_phien_ban):
        ket_noi = self.ket_noi
        self.khoa_tai_khoan(ma_tai_khoan)
        muc, bua_an, thuc_don, phien_ban = (
            DichVuThucDon.lay_bang("MonTrongBua"),
            DichVuThucDon.lay_bang("BuaAn"),
            DichVuThucDon.lay_bang("ThucDon"),
            DichVuThucDon.lay_bang("PhienBanMon"),
        )
        dong = (
            ket_noi.execute(
                sa.select(phien_ban)
                .join(muc, muc.c.maPhienBan == phien_ban.c.maPhienBan)
                .join(bua_an, bua_an.c.maBuaAn == muc.c.maBuaAn)
                .join(thuc_don, thuc_don.c.maThucDon == bua_an.c.maThucDon)
                .where(
                    muc.c.maBuaAn == ma_bua_an,
                    muc.c.maPhienBan == ma_phien_ban,
                    thuc_don.c.maTaiKhoan == ma_tai_khoan,
                )
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise AuthError(
                404, "RECIPE_NOT_FOUND", "Không tìm thấy công thức trong thực đơn của bạn."
            )
        leaf = DichVuThucDon.lay_bang("NguyenLieuKeHoach")
        cac_nguyen_lieu = [
            {
                "tenNguyenLieu": r["tenNguyenLieuChot"],
                "soLuong": str(r["soLuongChot"]),
                "donVi": r["kyHieuDonViChot"],
            }
            for r in ket_noi.execute(
                sa.select(leaf)
                .where(leaf.c.maBuaAn == ma_bua_an, leaf.c.maPhienBan == ma_phien_ban)
                .order_by(leaf.c.maNguyenLieu)
            ).mappings()
        ]
        cac_dung_cu = (
            ket_noi.execute(
                sa.select(DichVuThucDon.lay_bang("MonDungCu").c.tenDungCuChot).where(
                    DichVuThucDon.lay_bang("MonDungCu").c.maPhienBan == dong["maPhienBan"]
                )
            )
            .scalars()
            .all()
        )
        if not cac_nguyen_lieu or not cac_dung_cu:
            raise AuthError(
                409, "INCOMPLETE_PLAN_SNAPSHOT", "Công thức đã lưu thiếu dữ liệu lịch sử."
            )
        return {
            "tenMon": dong["tenMon"],
            "loaiChayMan": dong["loaiChayMan"],
            "loaiMon": dong["loaiMon"],
            "duongDanAnh": dong["duongDanAnh"],
            **NoiDungCongThuc.cac_truong(dong),
            "ingredients": cac_nguyen_lieu,
            "tools": cac_dung_cu,
        }

    def danh_dau_da_nau(self, ma_tai_khoan, ma_bua_an, gia_tri):
        ket_noi = self.ket_noi
        self.khoa_tai_khoan(ma_tai_khoan, True)
        bua_an, thuc_don = (DichVuThucDon.lay_bang("BuaAn"), DichVuThucDon.lay_bang("ThucDon"))
        own = (
            ket_noi.execute(
                sa.select(bua_an.c.maBuaAn, bua_an.c.ngayAn)
                .join(thuc_don, thuc_don.c.maThucDon == bua_an.c.maThucDon)
                .where(bua_an.c.maBuaAn == ma_bua_an, thuc_don.c.maTaiKhoan == ma_tai_khoan)
            )
            .mappings()
            .first()
        )
        if own is None:
            raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
        self.kiem_tra_tuan_chua_khoa(own["ngayAn"])
        ket_noi.execute(bua_an.update().where(bua_an.c.maBuaAn == ma_bua_an).values(daNau=gia_tri))
        return {"maBuaAn": ma_bua_an, "daNau": gia_tri}

    def _kiem_tra_bua_chua_mua(self, dong_bua_an, nhan_thao_tac="đổi món"):
        """Block modifying a meal whose DotMua already has purchased (daMua=True) ingredients for it."""
        ket_noi = self.ket_noi
        ma_dot_mua = dong_bua_an.get("maDotMua")
        if ma_dot_mua is None:
            return
        dot_item, leaf_tbl = (
            DichVuThucDon.lay_bang("NguyenLieuDot"),
            DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
        )
        hit = ket_noi.execute(
            sa.select(dot_item.c.maNguyenLieu)
            .join(leaf_tbl, leaf_tbl.c.maNguyenLieu == dot_item.c.maNguyenLieu)
            .where(
                dot_item.c.maDotMua == ma_dot_mua,
                dot_item.c.daMua == sa.true(),
                leaf_tbl.c.maBuaAn == dong_bua_an["maBuaAn"],
            )
            .limit(1)
        ).first()
        if hit is not None:
            raise AuthError(
                409,
                "MEAL_INGREDIENTS_PURCHASED",
                f"Bữa ăn thuộc đợt mua đã có nguyên liệu được đánh dấu Đã mua, không thể {nhan_thao_tac}.",
            )

    def _dong_bo_dot_mua(self, ma_dot_mua, tu_khoa_san_co=()):
        """Keep DotMua / NguyenLieuDot consistent with NguyenLieuKeHoach after meal skip/replace."""
        ket_noi = self.ket_noi
        meal_tbl, leaf_tbl, dot_tbl, item_tbl = (
            DichVuThucDon.lay_bang("BuaAn"),
            DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
            DichVuThucDon.lay_bang("DotMua"),
            DichVuThucDon.lay_bang("NguyenLieuDot"),
        )
        remaining_ids = set(
            ket_noi.execute(
                sa.select(leaf_tbl.c.maNguyenLieu)
                .join(meal_tbl, meal_tbl.c.maBuaAn == leaf_tbl.c.maBuaAn)
                .where(meal_tbl.c.maDotMua == ma_dot_mua)
            )
            .scalars()
            .all()
        )
        batch_row = (
            ket_noi.execute(sa.select(dot_tbl).where(dot_tbl.c.maDotMua == ma_dot_mua))
            .mappings()
            .first()
        )
        if not remaining_ids:
            if batch_row and batch_row["tongThucChi"] is not None:
                raise AuthError(
                    409,
                    "BATCH_ALREADY_PAID",
                    "Đợt mua chứa bữa này đã ghi nhận tổng thực chi, không thể hủy bữa.",
                )
            da_mua = ket_noi.execute(
                sa.select(item_tbl.c.maNguyenLieu).where(
                    item_tbl.c.maDotMua == ma_dot_mua, item_tbl.c.daMua == sa.true()
                )
            ).first()
            if da_mua:
                raise AuthError(
                    409, "BATCH_HAS_PURCHASED_ITEMS", "Đợt mua đã có nguyên liệu đánh dấu Đã mua."
                )
            ket_noi.execute(item_tbl.delete().where(item_tbl.c.maDotMua == ma_dot_mua))
            ket_noi.execute(dot_tbl.delete().where(dot_tbl.c.maDotMua == ma_dot_mua))
            return
        existing_rows = (
            ket_noi.execute(sa.select(item_tbl).where(item_tbl.c.maDotMua == ma_dot_mua))
            .mappings()
            .all()
        )
        existing_ids = {r["maNguyenLieu"] for r in existing_rows}
        for dong in existing_rows:
            if dong["maNguyenLieu"] not in remaining_ids:
                if dong["daMua"]:
                    raise AuthError(
                        409,
                        "INGREDIENT_ALREADY_PURCHASED",
                        "Nguyên liệu của bữa này đã đánh dấu Đã mua ở Đi chợ, nên tiền chợ đã chi rồi.",
                    )
                ket_noi.execute(
                    item_tbl.delete().where(
                        item_tbl.c.maDotMua == ma_dot_mua,
                        item_tbl.c.maNguyenLieu == dong["maNguyenLieu"],
                    )
                )
        kw_lower = [k.strip().lower() for k in tu_khoa_san_co or () if k and k.strip()]
        ing_names = {}
        if kw_lower:
            ing_tbl = DichVuThucDon.lay_bang("NguyenLieu")
            ing_names = {
                r["maNguyenLieu"]: r["tenNguyenLieu"]
                for r in ket_noi.execute(
                    sa.select(ing_tbl.c.maNguyenLieu, ing_tbl.c.tenNguyenLieu).where(
                        ing_tbl.c.maNguyenLieu.in_(remaining_ids)
                    )
                ).mappings()
            }
        for ing_id in sorted(remaining_ids - existing_ids):
            name_l = ing_names.get(ing_id, "").lower()
            is_avail = any((kw in name_l for kw in kw_lower))
            ket_noi.execute(
                item_tbl.insert().values(
                    maDotMua=ma_dot_mua, maNguyenLieu=ing_id, daMua=False, daCoSan=is_avail
                )
            )
        if kw_lower:
            for ing_id in remaining_ids & existing_ids:
                name_l = ing_names.get(ing_id, "").lower()
                if any((kw in name_l for kw in kw_lower)):
                    ket_noi.execute(
                        item_tbl.update()
                        .where(
                            item_tbl.c.maDotMua == ma_dot_mua,
                            item_tbl.c.maNguyenLieu == ing_id,
                            item_tbl.c.daMua == sa.false(),
                        )
                        .values(daCoSan=True)
                    )

    def bo_bua(self, ma_tai_khoan, ma_bua_an):
        ket_noi = self.ket_noi
        self.khoa_tai_khoan(ma_tai_khoan, True)
        meal_tbl, plan_tbl, item_tbl, leaf_tbl = (
            DichVuThucDon.lay_bang("BuaAn"),
            DichVuThucDon.lay_bang("ThucDon"),
            DichVuThucDon.lay_bang("MonTrongBua"),
            DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
        )
        dong = (
            ket_noi.execute(
                sa.select(meal_tbl)
                .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
                .where(meal_tbl.c.maBuaAn == ma_bua_an, plan_tbl.c.maTaiKhoan == ma_tai_khoan)
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
        self.kiem_tra_tuan_chua_khoa(dong["ngayAn"])
        if dong["daNau"]:
            raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu, không thể hủy.")
        self._kiem_tra_bua_chua_mua(dong, "hủy bữa")
        ma_dot_mua = dong["maDotMua"]
        reused_tbl = DichVuThucDon.lay_bang("BuaDungLai")
        ket_noi.execute(reused_tbl.delete().where(reused_tbl.c.maBuaAnNguon == ma_bua_an))
        ket_noi.execute(leaf_tbl.delete().where(leaf_tbl.c.maBuaAn == ma_bua_an))
        ket_noi.execute(item_tbl.delete().where(item_tbl.c.maBuaAn == ma_bua_an))
        ket_noi.execute(meal_tbl.delete().where(meal_tbl.c.maBuaAn == ma_bua_an))
        if ma_dot_mua is not None:
            self._dong_bo_dot_mua(ma_dot_mua)
        return {
            "maBuaAn": ma_bua_an,
            "skipped": True,
            "date": str(dong["ngayAn"]),
            "loaiBua": dong["loaiBua"],
        }

    def doi_mon_theo_kho(self, ma_tai_khoan, ma_bua_an, ma_mon_an, tu_khoa_san_co=()):
        ket_noi = self.ket_noi
        import time

        from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning

        self.khoa_tai_khoan(ma_tai_khoan, True)
        meal_tbl, plan_tbl, item_tbl, leaf_tbl = (
            DichVuThucDon.lay_bang("BuaAn"),
            DichVuThucDon.lay_bang("ThucDon"),
            DichVuThucDon.lay_bang("MonTrongBua"),
            DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
        )
        dong = (
            ket_noi.execute(
                sa.select(meal_tbl)
                .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
                .where(meal_tbl.c.maBuaAn == ma_bua_an, plan_tbl.c.maTaiKhoan == ma_tai_khoan)
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
        self.kiem_tra_tuan_chua_khoa(dong["ngayAn"])
        self._kiem_tra_bua_chua_mua(dong, "đổi món")
        ngu_canh = planning.DichVuLapThucDon(ket_noi).tao_ngu_canh(
            ma_tai_khoan, time.monotonic() + 5
        )
        ngu_canh["budget"] = self._ngan_sach_da_chot(ma_tai_khoan, dong["maThucDon"])
        tpl = next((v for v in ngu_canh["templates"].values() if v["maMon"] == ma_mon_an), None)
        if tpl is None:
            raise AuthError(
                409,
                "DISH_NOT_ELIGIBLE",
                "Món này không phù hợp với dụng cụ, chế độ ăn hoặc nguyên liệu cần tránh trong hồ sơ.",
            )
        ma_dot_mua = dong["maDotMua"]
        reused_tbl = DichVuThucDon.lay_bang("BuaDungLai")
        ket_noi.execute(reused_tbl.delete().where(reused_tbl.c.maBuaAnNguon == ma_bua_an))
        ket_noi.execute(leaf_tbl.delete().where(leaf_tbl.c.maBuaAn == ma_bua_an))
        ket_noi.execute(item_tbl.delete().where(item_tbl.c.maBuaAn == ma_bua_an))
        vid = tpl["maPhienBan"]
        ket_noi.execute(item_tbl.insert().values(maBuaAn=ma_bua_an, maPhienBan=vid))
        for leaf in tpl["leaves"]:
            frozen = {
                k: leaf[k]
                for k in (
                    "maNguyenLieu",
                    "tenNguyenLieuChot",
                    "soLuongChot",
                    "kyHieuDonViChot",
                    "thanhTienChot",
                )
            }
            ket_noi.execute(leaf_tbl.insert().values(maBuaAn=ma_bua_an, maPhienBan=vid, **frozen))
        self._kiem_tra_ngan_sach_thuc_don(ma_tai_khoan, dong["ngayAn"], ngu_canh["budget"])
        if ma_dot_mua is not None:
            self._dong_bo_dot_mua(ma_dot_mua, tu_khoa_san_co)
        return {"maBuaAn": ma_bua_an, "maMon": ma_mon_an, "tenMon": tpl["tenMon"]}

    @staticmethod
    def _cac_bua_chinh_tiep_theo(ngay_bat_dau, loai_bua_bat_dau, so_bua_them):
        slots = []
        cur_date = ngay_bat_dau
        cur_kind = loai_bua_bat_dau
        for _ in range(so_bua_them):
            if cur_kind == "SANG":
                cur_kind = "TRUA"
            elif cur_kind == "TRUA":
                cur_kind = "TOI"
            else:
                cur_date = cur_date + dt.timedelta(days=1)
                cur_kind = "TRUA"
            slots.append((cur_date, cur_kind))
        return slots

    def nau_gop(self, ma_tai_khoan, ma_bua_an, he_so=2, he_so_truoc=1):
        ket_noi = self.ket_noi

        self.khoa_tai_khoan(ma_tai_khoan, True)
        if he_so < 1 or he_so > 4 or he_so_truoc < 1 or (he_so_truoc > 4):
            raise AuthError(422, "INVALID_MULTIPLIER", "Hệ số nấu gộp phải từ 1 đến 4 bữa.")
        meal_tbl, plan_tbl, item_tbl, leaf_tbl = (
            DichVuThucDon.lay_bang("BuaAn"),
            DichVuThucDon.lay_bang("ThucDon"),
            DichVuThucDon.lay_bang("MonTrongBua"),
            DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
        )
        dong = (
            ket_noi.execute(
                sa.select(meal_tbl)
                .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
                .where(meal_tbl.c.maBuaAn == ma_bua_an, plan_tbl.c.maTaiKhoan == ma_tai_khoan)
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
        self.kiem_tra_tuan_chua_khoa(dong["ngayAn"])
        if dong["loaiBua"] not in ("SANG", "TRUA", "TOI"):
            raise AuthError(422, "INVALID_MEAL_KIND", "Loại bữa ăn không hợp lệ để nấu gộp.")
        if dong["loaiBua"] == "SANG" and he_so > 3:
            raise AuthError(
                422,
                "INVALID_MULTIPLIER",
                "Bữa sáng chỉ hỗ trợ nấu gộp tối đa 3 bữa trong ngày (Sáng, Trưa, Tối).",
            )
        stored_multiplier = int(dong["heSoNauGop"] or 1)
        target_slots = (
            DichVuThucDon._cac_bua_chinh_tiep_theo(dong["ngayAn"], dong["loaiBua"], he_so - 1)
            if he_so > 1
            else []
        )
        ket_qua = {
            "maBuaAn": ma_bua_an,
            "multiplier": he_so,
            "date": str(dong["ngayAn"]),
            "loaiBua": dong["loaiBua"],
            "targets": [{"date": str(d), "loaiBua": k} for d, k in target_slots],
        }
        if he_so == stored_multiplier:
            return ket_qua
        if he_so_truoc != stored_multiplier:
            raise AuthError(
                409, "STALE_MEAL", "Bữa nấu gộp đã thay đổi. Vui lòng tải lại thực đơn."
            )
        if dong["daNau"]:
            raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu.")
        affected_batches = {dong["maDotMua"]} if dong["maDotMua"] is not None else set()
        eat_tbl, reused_tbl = (
            DichVuThucDon.lay_bang("BuaAnNgoai"),
            DichVuThucDon.lay_bang("BuaDungLai"),
        )
        for t_date, t_kind in target_slots:
            if (
                ket_noi.scalar(
                    sa.select(eat_tbl.c.maBuaAnNgoai).where(
                        eat_tbl.c.maTaiKhoan == ma_tai_khoan,
                        eat_tbl.c.ngayAn == t_date,
                        eat_tbl.c.loaiBua == t_kind,
                    )
                )
                is not None
                or ket_noi.scalar(
                    sa.select(reused_tbl.c.maBuaAnNguon).where(
                        reused_tbl.c.maTaiKhoan == ma_tai_khoan,
                        reused_tbl.c.ngayAn == t_date,
                        reused_tbl.c.loaiBua == t_kind,
                        reused_tbl.c.maBuaAnNguon != ma_bua_an,
                    )
                )
                is not None
            ):
                raise AuthError(
                    409, "MEAL_MODE_CONFLICT", "Bữa đích đã ghi ăn ngoài hoặc dùng lại từ bữa khác."
                )
            target_meal = (
                ket_noi.execute(
                    sa.select(meal_tbl)
                    .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
                    .where(
                        plan_tbl.c.maTaiKhoan == ma_tai_khoan,
                        meal_tbl.c.ngayAn == t_date,
                        meal_tbl.c.loaiBua == t_kind,
                    )
                )
                .mappings()
                .one_or_none()
            )
            if target_meal is not None:
                if target_meal["maThucDon"] != dong["maThucDon"]:
                    raise AuthError(409, "MEAL_MODE_CONFLICT", "Bữa đích thuộc thực đơn tuần khác.")
                if target_meal["daNau"]:
                    raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa đích đã hoàn thành nấu.")
                self._kiem_tra_bua_chua_mua(target_meal, "nấu gộp")
                target_id = target_meal["maBuaAn"]
                if (
                    ket_noi.scalar(
                        sa.select(reused_tbl.c.maBuaAnNguon)
                        .where(reused_tbl.c.maBuaAnNguon == target_id)
                        .limit(1)
                    )
                    is not None
                ):
                    raise AuthError(
                        409, "MEAL_MODE_CONFLICT", "Bữa đích đang là nguồn nấu gộp của bữa khác."
                    )
                ket_noi.execute(leaf_tbl.delete().where(leaf_tbl.c.maBuaAn == target_id))
                ket_noi.execute(item_tbl.delete().where(item_tbl.c.maBuaAn == target_id))
                ket_noi.execute(meal_tbl.delete().where(meal_tbl.c.maBuaAn == target_id))
                if target_meal["maDotMua"] is not None:
                    affected_batches.add(target_meal["maDotMua"])
        if he_so != stored_multiplier:
            factor = Decimal(he_so) / Decimal(stored_multiplier)
            leaves = (
                ket_noi.execute(
                    sa.select(
                        leaf_tbl.c.maPhienBan,
                        leaf_tbl.c.maNguyenLieu,
                        leaf_tbl.c.soLuongChot,
                        leaf_tbl.c.thanhTienChot,
                    ).where(leaf_tbl.c.maBuaAn == ma_bua_an)
                )
                .mappings()
                .all()
            )
            for lf in leaves:
                new_qty = max(
                    Decimal("0.001"), (lf["soLuongChot"] * factor).quantize(Decimal("0.001"))
                )
                new_cost = (lf["thanhTienChot"] * factor).quantize(Decimal("1"))
                ket_noi.execute(
                    leaf_tbl.update()
                    .where(
                        leaf_tbl.c.maBuaAn == ma_bua_an,
                        leaf_tbl.c.maPhienBan == lf["maPhienBan"],
                        leaf_tbl.c.maNguyenLieu == lf["maNguyenLieu"],
                    )
                    .values(soLuongChot=new_qty, thanhTienChot=new_cost)
                )
        ket_noi.execute(
            meal_tbl.update().where(meal_tbl.c.maBuaAn == ma_bua_an).values(heSoNauGop=he_so)
        )
        reused_tbl = DichVuThucDon.lay_bang("BuaDungLai")
        ket_noi.execute(reused_tbl.delete().where(reused_tbl.c.maBuaAnNguon == ma_bua_an))
        for t_date, t_kind in target_slots:
            ket_noi.execute(
                reused_tbl.delete().where(
                    reused_tbl.c.maTaiKhoan == ma_tai_khoan,
                    reused_tbl.c.ngayAn == t_date,
                    reused_tbl.c.loaiBua == t_kind,
                )
            )
            ket_noi.execute(
                reused_tbl.insert().values(
                    maTaiKhoan=ma_tai_khoan, maBuaAnNguon=ma_bua_an, ngayAn=t_date, loaiBua=t_kind
                )
            )
        self._kiem_tra_ngan_sach_thuc_don(
            ma_tai_khoan, dong["ngayAn"], self._ngan_sach_da_chot(ma_tai_khoan, dong["maThucDon"])
        )
        for ma_dot_mua in sorted(affected_batches):
            self._dong_bo_dot_mua(ma_dot_mua)
        return ket_qua

    def luu_an_ngoai(
        self, ma_tai_khoan, ngay_an, loai_bua, chi_phi, ghi_chu=None, confirm_over_budget=True
    ):
        ket_noi = self.ket_noi

        try:
            chi_phi = Decimal(str(chi_phi))
        except (TypeError, ValueError):
            raise AuthError(422, "INVALID_EATOUT_AMOUNT", "Tiền ăn ngoài phải là số nguyên hợp lệ.") from None
        if (
            not chi_phi.is_finite()
            or chi_phi < 0
            or chi_phi != chi_phi.to_integral_value()
            or chi_phi > MAX_EAT_OUT_AMOUNT
        ):
            raise AuthError(
                422,
                "INVALID_EATOUT_AMOUNT",
                "Tiền ăn ngoài phải là số nguyên từ 0 đến 999.999.999.999.999.999 VNĐ.",
            )
        chi_phi = chi_phi.to_integral_value()

        self.khoa_tai_khoan(ma_tai_khoan, True)
        self.kiem_tra_tuan_chua_khoa(ngay_an)
        tbl = DichVuThucDon.lay_bang("BuaAnNgoai")
        if not confirm_over_budget and chi_phi > 0:
            from backend.app.sinh_vien.lap_thuc_don.dich_vu import DichVuLapThucDon

            ngan_sach_tuan = self._ngan_sach_cho_ngay(ma_tai_khoan, ngay_an)
            if ngan_sach_tuan is not None:
                day_limit = DichVuLapThucDon.ngan_sach_ngay(ngan_sach_tuan)
                day_total, week_total = self._tong_ngan_sach_thuc_don(
                    ma_tai_khoan, ngay_an, exclude_eatout_meal=loai_bua
                )
                day_total += Decimal(chi_phi)
                week_total += Decimal(chi_phi)
                over_day = day_total > day_limit
                over_week = week_total > ngan_sach_tuan
                if over_day or over_week:

                    def fmt(v):
                        return f"{int(v):,} VNĐ".replace(",", ".")

                    cac_phan = []
                    if over_day:
                        cac_phan.append(
                            f"tổng hôm nay lên {fmt(day_total)} (vượt hạn mức ngày {fmt(day_limit)})"
                        )
                    if over_week:
                        cac_phan.append(
                            f"tổng tuần lên {fmt(week_total)} (vượt ngân sách tuần {fmt(ngan_sach_tuan)})"
                        )
                    raise AuthError(
                        409,
                        "EATOUT_BUDGET_EXCEEDED",
                        f"Khoản ăn ngoài này làm {' và '.join(cac_phan)}.",
                    )
        hien_co = ket_noi.execute(
            sa.select(tbl.c.maBuaAnNgoai).where(
                tbl.c.maTaiKhoan == ma_tai_khoan, tbl.c.ngayAn == ngay_an, tbl.c.loaiBua == loai_bua
            )
        ).first()
        if hien_co:
            ket_noi.execute(
                tbl.update()
                .where(tbl.c.maBuaAnNgoai == hien_co[0])
                .values(chiPhi=chi_phi, ghiChu=ghi_chu)
            )
        else:
            ket_noi.execute(
                tbl.insert().values(
                    maTaiKhoan=ma_tai_khoan,
                    ngayAn=ngay_an,
                    loaiBua=loai_bua,
                    chiPhi=chi_phi,
                    ghiChu=ghi_chu,
                )
            )
        return {"ngayAn": str(ngay_an), "loaiBua": loai_bua, "chiPhi": str(chi_phi)}

    def xoa_an_ngoai(self, ma_tai_khoan, ngay_an, loai_bua):
        ket_noi = self.ket_noi
        self.khoa_tai_khoan(ma_tai_khoan, True)
        self.kiem_tra_tuan_chua_khoa(ngay_an)
        tbl = DichVuThucDon.lay_bang("BuaAnNgoai")
        ket_noi.execute(
            tbl.delete().where(
                tbl.c.maTaiKhoan == ma_tai_khoan, tbl.c.ngayAn == ngay_an, tbl.c.loaiBua == loai_bua
            )
        )
        return {"ngayAn": str(ngay_an), "loaiBua": loai_bua, "deleted": True}

    def _tong_ngan_sach_thuc_don(self, ma_tai_khoan, ngay_an, exclude_eatout_meal=None):
        ket_noi = self.ket_noi
        plan_tbl, meal_tbl, leaf_tbl, eat_tbl = (
            DichVuThucDon.lay_bang("ThucDon"),
            DichVuThucDon.lay_bang("BuaAn"),
            DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
            DichVuThucDon.lay_bang("BuaAnNgoai"),
        )
        w_start = DichVuThucDon.dau_tuan(ngay_an)
        w_end = w_start + dt.timedelta(days=6)
        day_cook = ket_noi.execute(
            sa.select(sa.func.coalesce(sa.func.sum(leaf_tbl.c.thanhTienChot), 0))
            .select_from(
                leaf_tbl.join(meal_tbl, meal_tbl.c.maBuaAn == leaf_tbl.c.maBuaAn).join(
                    plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon
                )
            )
            .where(plan_tbl.c.maTaiKhoan == ma_tai_khoan, meal_tbl.c.ngayAn == ngay_an)
        ).scalar_one()
        day_eat_q = sa.select(sa.func.coalesce(sa.func.sum(eat_tbl.c.chiPhi), 0)).where(
            eat_tbl.c.maTaiKhoan == ma_tai_khoan, eat_tbl.c.ngayAn == ngay_an
        )
        if exclude_eatout_meal:
            day_eat_q = day_eat_q.where(eat_tbl.c.loaiBua != exclude_eatout_meal)
        day_eat = ket_noi.execute(day_eat_q).scalar_one()
        week_cook = ket_noi.execute(
            sa.select(sa.func.coalesce(sa.func.sum(leaf_tbl.c.thanhTienChot), 0))
            .select_from(
                leaf_tbl.join(meal_tbl, meal_tbl.c.maBuaAn == leaf_tbl.c.maBuaAn).join(
                    plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon
                )
            )
            .where(
                plan_tbl.c.maTaiKhoan == ma_tai_khoan,
                meal_tbl.c.ngayAn >= w_start,
                meal_tbl.c.ngayAn <= w_end,
            )
        ).scalar_one()
        week_eat = ket_noi.execute(
            sa.select(sa.func.coalesce(sa.func.sum(eat_tbl.c.chiPhi), 0)).where(
                eat_tbl.c.maTaiKhoan == ma_tai_khoan,
                eat_tbl.c.ngayAn >= w_start,
                eat_tbl.c.ngayAn <= w_end,
            )
        ).scalar_one()
        if exclude_eatout_meal:
            replaced_eat = ket_noi.execute(
                sa.select(sa.func.coalesce(sa.func.sum(eat_tbl.c.chiPhi), 0)).where(
                    eat_tbl.c.maTaiKhoan == ma_tai_khoan,
                    eat_tbl.c.ngayAn == ngay_an,
                    eat_tbl.c.loaiBua == exclude_eatout_meal,
                )
            ).scalar_one()
            week_eat = Decimal(week_eat) - Decimal(replaced_eat)
        return (Decimal(day_cook) + Decimal(day_eat), Decimal(week_cook) + Decimal(week_eat))

    def _ngan_sach_tuan_hien_tai(self, ma_tai_khoan):
        ket_noi = self.ket_noi
        household = DichVuThucDon.lay_bang("HoSoAnUong")
        gia_tri = ket_noi.scalar(
            sa.select(household.c.nganSachTuan).where(household.c.maTaiKhoan == ma_tai_khoan)
        )
        return Decimal(gia_tri) if gia_tri is not None else None

    def _ngan_sach_da_chot(self, ma_tai_khoan, ma_thuc_don):
        plan_tbl = DichVuThucDon.lay_bang("ThucDon")
        gia_tri = self.ket_noi.scalar(
            sa.select(plan_tbl.c.nganSachChot).where(
                plan_tbl.c.maThucDon == ma_thuc_don,
                plan_tbl.c.maTaiKhoan == ma_tai_khoan,
            )
        )
        if gia_tri is None:
            raise AuthError(404, "PLAN_NOT_FOUND", "Không tìm thấy thực đơn.")
        return Decimal(gia_tri)

    def _ngan_sach_cho_ngay(self, ma_tai_khoan, ngay):
        plan_tbl = DichVuThucDon.lay_bang("ThucDon")
        gia_tri = self.ket_noi.scalar(
            sa.select(plan_tbl.c.nganSachChot).where(
                plan_tbl.c.maTaiKhoan == ma_tai_khoan,
                plan_tbl.c.ngayBatDauTuan == DichVuThucDon.dau_tuan(ngay),
            )
        )
        return (
            Decimal(gia_tri)
            if gia_tri is not None
            else self._ngan_sach_tuan_hien_tai(ma_tai_khoan)
        )

    def _kiem_tra_ngan_sach_thuc_don(self, ma_tai_khoan, ngay, ngan_sach_tuan):
        from backend.app.sinh_vien.lap_thuc_don.dich_vu import DichVuLapThucDon

        if ngan_sach_tuan is None:
            return
        day_total, week_total = self._tong_ngan_sach_thuc_don(ma_tai_khoan, ngay)
        if day_total > DichVuLapThucDon.ngan_sach_ngay(ngan_sach_tuan):
            raise AuthError(
                409, "DAILY_BUDGET_EXCEEDED", "Tổng chi phí tự nấu và ăn ngoài vượt ngân sách ngày."
            )
        if week_total > ngan_sach_tuan:
            raise AuthError(
                409,
                "WEEKLY_BUDGET_EXCEEDED",
                "Tổng chi phí tự nấu và ăn ngoài vượt ngân sách tuần.",
            )

    def mon_thay_the_trong_bua(self, ma_tai_khoan, ma_bua_an, ma_phien_ban):
        ket_noi = self.ket_noi
        import time

        from backend.app.sinh_vien.ho_so import dich_vu as ho_so
        from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning

        meal_tbl, plan_tbl, item_tbl, ver_tbl, leaf_tbl = (
            DichVuThucDon.lay_bang("BuaAn"),
            DichVuThucDon.lay_bang("ThucDon"),
            DichVuThucDon.lay_bang("MonTrongBua"),
            DichVuThucDon.lay_bang("PhienBanMon"),
            DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
        )
        dong = (
            ket_noi.execute(
                sa.select(meal_tbl)
                .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
                .where(meal_tbl.c.maBuaAn == ma_bua_an, plan_tbl.c.maTaiKhoan == ma_tai_khoan)
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
        if dong["daNau"]:
            raise AuthError(
                409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu, không thể đổi món."
            )
        self._kiem_tra_bua_chua_mua(dong, "đổi món")
        hien_co = (
            ket_noi.execute(
                sa.select(item_tbl.c.maPhienBan, ver_tbl.c.maMon, ver_tbl.c.loaiMon)
                .join(ver_tbl, ver_tbl.c.maPhienBan == item_tbl.c.maPhienBan)
                .where(item_tbl.c.maBuaAn == ma_bua_an)
            )
            .mappings()
            .all()
        )
        if not any((x["maPhienBan"] == ma_phien_ban for x in hien_co)):
            raise AuthError(404, "MEAL_DISH_NOT_FOUND", "Không tìm thấy món ăn này trong bữa ăn.")
        existing_dish_ids = {x["maMon"] for x in hien_co}
        rice_ids = {r["maMon"] for r in rice_side.ComKem.danh_sach_ma()}
        other_dishes = [
            x for x in hien_co if x["maPhienBan"] != ma_phien_ban and x["maMon"] not in rice_ids
        ]
        other_types = {x["loaiMon"] for x in other_dishes if x["loaiMon"]}
        has_staple = bool(other_types & rice_side.STAPLE_TYPES)
        old_cost = Decimal(
            ket_noi.execute(
                sa.select(sa.func.coalesce(sa.func.sum(leaf_tbl.c.thanhTienChot), 0)).where(
                    leaf_tbl.c.maBuaAn == ma_bua_an, leaf_tbl.c.maPhienBan == ma_phien_ban
                )
            ).scalar_one()
        )
        ngu_canh = planning.DichVuLapThucDon(ket_noi).tao_ngu_canh(
            ma_tai_khoan, time.monotonic() + 5
        )
        ngu_canh["budget"] = self._ngan_sach_da_chot(ma_tai_khoan, dong["maThucDon"])
        is_veg = ho_so.DichVuHoSo.la_ngay_an_chay(ngu_canh["profile"], dong["ngayAn"])
        ngan_sach_tuan = ngu_canh["budget"]
        daily_limit = planning.DichVuLapThucDon.ngan_sach_ngay(ngan_sach_tuan)
        day_total, week_total = self._tong_ngan_sach_thuc_don(ma_tai_khoan, dong["ngayAn"])
        cur_tpl = ngu_canh["templates"].get(ma_phien_ban)
        cur_cost = cur_tpl["cost"] if cur_tpl else 0
        mult = int(dong["heSoNauGop"] or 1)
        current_rice, possible_rice = self._du_toan_com_kem(
            ngu_canh, dong["maThucDon"], ma_bua_an, hien_co, mult, excluded_version=ma_phien_ban
        )
        cac_ung_vien = []
        for tpl in ngu_canh["templates"].values():
            if tpl["maMon"] in existing_dish_ids:
                continue
            if dong["loaiBua"] not in tpl["meals"]:
                continue
            if is_veg and tpl["loaiChayMan"] != "CHAY":
                continue
            if tpl["loaiMon"] and tpl["loaiMon"] in other_types:
                continue
            if daily_limit is not None:
                rice_cost = (
                    0 if has_staple or tpl["loaiMon"] in rice_side.STAPLE_TYPES else possible_rice
                )
                delta = Decimal(tpl["cost"] * mult) - old_cost + rice_cost - current_rice
                if day_total + delta > daily_limit or week_total + delta > ngan_sach_tuan:
                    continue
            cac_ung_vien.append(tpl)
        cac_ung_vien.sort(key=lambda tpl: (abs(tpl["cost"] - cur_cost), tpl["cost"], tpl["tenMon"]))
        return {
            "maBuaAn": ma_bua_an,
            "maPhienBan": ma_phien_ban,
            "heSoNauGop": mult,
            "items": [
                {
                    "maPhienBan": tpl["maPhienBan"],
                    "maMon": tpl["maMon"],
                    "tenMon": tpl["tenMon"],
                    "loaiMon": tpl["loaiMon"],
                    "loaiChayMan": tpl["loaiChayMan"],
                    "duongDanAnh": tpl.get("duongDanAnh"),
                    "cost": str(tpl["cost"] * mult),
                }
                for tpl in cac_ung_vien[:30]
            ],
        }

    def _dong_bo_com_kem(self, ngu_canh, ma_thuc_don, ma_bua_an, mult):
        ket_noi = self.ket_noi
        item_tbl, ver_tbl, leaf_tbl = (
            DichVuThucDon.lay_bang("MonTrongBua"),
            DichVuThucDon.lay_bang("PhienBanMon"),
            DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
        )
        cac_dong = (
            ket_noi.execute(
                sa.select(item_tbl.c.maPhienBan, ver_tbl.c.maMon, ver_tbl.c.loaiMon)
                .join(ver_tbl, ver_tbl.c.maPhienBan == item_tbl.c.maPhienBan)
                .where(item_tbl.c.maBuaAn == ma_bua_an)
            )
            .mappings()
            .all()
        )
        rice_ids = {r["maMon"] for r in rice_side.ComKem.danh_sach_ma()}
        rice_vids = [r["maPhienBan"] for r in cac_dong if r["maMon"] in rice_ids]
        non_rice = [r for r in cac_dong if r["maMon"] not in rice_ids]
        has_staple = any((r["loaiMon"] in rice_side.STAPLE_TYPES for r in non_rice))
        if has_staple or not non_rice:
            for r_vid in rice_vids:
                ket_noi.execute(
                    leaf_tbl.delete().where(
                        leaf_tbl.c.maBuaAn == ma_bua_an, leaf_tbl.c.maPhienBan == r_vid
                    )
                )
                ket_noi.execute(
                    item_tbl.delete().where(
                        item_tbl.c.maBuaAn == ma_bua_an, item_tbl.c.maPhienBan == r_vid
                    )
                )
            return
        if rice_vids:
            return
        rice_tpl = self._com_kem_da_luu(ngu_canh, ma_thuc_don)
        if rice_tpl is None:
            return
        ket_noi.execute(
            item_tbl.insert().values(maBuaAn=ma_bua_an, maPhienBan=rice_tpl["maPhienBan"])
        )
        for leaf in rice_tpl["leaves"]:
            frozen = {
                k: leaf[k] * mult if k in ("soLuongChot", "thanhTienChot") else leaf[k]
                for k in (
                    "maNguyenLieu",
                    "tenNguyenLieuChot",
                    "soLuongChot",
                    "kyHieuDonViChot",
                    "thanhTienChot",
                )
            }
            ket_noi.execute(
                leaf_tbl.insert().values(
                    maBuaAn=ma_bua_an, maPhienBan=rice_tpl["maPhienBan"], **frozen
                )
            )

    def _com_kem_da_luu(self, ngu_canh, ma_thuc_don):
        ket_noi = self.ket_noi
        meal_tbl, item_tbl, ver_tbl, leaf_tbl = (
            DichVuThucDon.lay_bang("BuaAn"),
            DichVuThucDon.lay_bang("MonTrongBua"),
            DichVuThucDon.lay_bang("PhienBanMon"),
            DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
        )
        rice_ids = {r["maMon"] for r in rice_side.ComKem.danh_sach_ma()}
        san_co = {v["maMon"]: vid for vid, v in ngu_canh.get("riceTemplates", {}).items()}
        preferred = next(
            (san_co[r["maMon"]] for r in rice_side.ComKem.danh_sach_ma() if r["maMon"] in san_co),
            None,
        )
        if preferred is None:
            return
        existing_grams = ket_noi.execute(
            sa.select(leaf_tbl.c.soLuongChot / meal_tbl.c.heSoNauGop)
            .select_from(
                leaf_tbl.join(meal_tbl, meal_tbl.c.maBuaAn == leaf_tbl.c.maBuaAn)
                .join(
                    item_tbl,
                    sa.and_(
                        item_tbl.c.maBuaAn == leaf_tbl.c.maBuaAn,
                        item_tbl.c.maPhienBan == leaf_tbl.c.maPhienBan,
                    ),
                )
                .join(ver_tbl, ver_tbl.c.maPhienBan == item_tbl.c.maPhienBan)
            )
            .where(meal_tbl.c.maThucDon == ma_thuc_don, ver_tbl.c.maMon.in_(rice_ids))
            .limit(1)
        ).scalar_one_or_none()
        tins = (
            format((Decimal(existing_grams) / Decimal(250)).normalize(), "f")
            if existing_grams and existing_grams > 0
            else "1"
        )
        return rice_side.ComKem.thanh_phan(
            ngu_canh, {"riceTins": tins, "riceVersion": preferred, "versions": []}
        )

    def _du_toan_com_kem(
        self, ngu_canh, ma_thuc_don, ma_bua_an, hien_co, mult, excluded_version=None
    ):
        ket_noi = self.ket_noi
        rice_ids = {r["maMon"] for r in rice_side.ComKem.danh_sach_ma()}
        rice_versions = [dong["maPhienBan"] for dong in hien_co if dong["maMon"] in rice_ids]
        if excluded_version in rice_versions:
            rice_versions.remove(excluded_version)
        if rice_versions:
            leaves = DichVuThucDon.lay_bang("NguyenLieuKeHoach")
            hien_tai = Decimal(
                ket_noi.scalar(
                    sa.select(sa.func.coalesce(sa.func.sum(leaves.c.thanhTienChot), 0)).where(
                        leaves.c.maBuaAn == ma_bua_an, leaves.c.maPhienBan.in_(rice_versions)
                    )
                )
            )
            return (hien_tai, hien_tai)
        if any(
            (
                dong["loaiMon"] in rice_side.STAPLE_TYPES and dong["maPhienBan"] != excluded_version
                for dong in hien_co
            )
        ):
            return (Decimal(0), Decimal(0))
        component = self._com_kem_da_luu(ngu_canh, ma_thuc_don)
        return (Decimal(0), Decimal(component["cost"] * mult if component else 0))

    def _kiem_tra_mon_cho_bua(
        self, ngu_canh, ngay_an, loai_bua, tpl, ma_bua_an=None, exclude_version_id=None
    ):
        ket_noi = self.ket_noi
        from backend.app.sinh_vien.ho_so import dich_vu as ho_so

        if loai_bua not in tpl["meals"]:
            raise AuthError(409, "DISH_NOT_ELIGIBLE", "Món ăn không phù hợp với bữa ăn này.")
        if (
            ho_so.DichVuHoSo.la_ngay_an_chay(ngu_canh["profile"], ngay_an)
            and tpl.get("loaiChayMan") != "CHAY"
        ):
            raise AuthError(409, "DISH_NOT_ELIGIBLE", "Ngày này đang áp dụng chế độ ăn chay.")
        if ma_bua_an is not None and tpl.get("loaiMon"):
            item_tbl, ver_tbl = (
                DichVuThucDon.lay_bang("MonTrongBua"),
                DichVuThucDon.lay_bang("PhienBanMon"),
            )
            rice_ids = [r["maMon"] for r in rice_side.ComKem.danh_sach_ma()]
            other_types = (
                ket_noi.execute(
                    sa.select(ver_tbl.c.loaiMon)
                    .select_from(
                        item_tbl.join(ver_tbl, ver_tbl.c.maPhienBan == item_tbl.c.maPhienBan)
                    )
                    .where(
                        item_tbl.c.maBuaAn == ma_bua_an,
                        item_tbl.c.maPhienBan != exclude_version_id
                        if exclude_version_id
                        else sa.true(),
                        ver_tbl.c.maMon.notin_(rice_ids) if rice_ids else sa.true(),
                    )
                )
                .scalars()
                .all()
            )
            if tpl["loaiMon"] in other_types:
                raise AuthError(
                    409,
                    "DUPLICATE_DISH_TYPE",
                    "Không thể chọn hai món cùng phân loại trong một bữa.",
                )

    def doi_mon_trong_bua(self, ma_tai_khoan, ma_bua_an, ma_phien_ban, ma_phien_ban_moi):
        ket_noi = self.ket_noi
        import time

        from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning

        self.khoa_tai_khoan(ma_tai_khoan, True)
        meal_tbl, plan_tbl, item_tbl, leaf_tbl = (
            DichVuThucDon.lay_bang("BuaAn"),
            DichVuThucDon.lay_bang("ThucDon"),
            DichVuThucDon.lay_bang("MonTrongBua"),
            DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
        )
        dong = (
            ket_noi.execute(
                sa.select(meal_tbl)
                .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
                .where(meal_tbl.c.maBuaAn == ma_bua_an, plan_tbl.c.maTaiKhoan == ma_tai_khoan)
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
        self.kiem_tra_tuan_chua_khoa(dong["ngayAn"])
        if dong["daNau"]:
            raise AuthError(
                409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu, không thể đổi món."
            )
        self._kiem_tra_bua_chua_mua(dong, "đổi món")
        hien_co = (
            ket_noi.execute(sa.select(item_tbl.c.maPhienBan).where(item_tbl.c.maBuaAn == ma_bua_an))
            .scalars()
            .all()
        )
        if ma_phien_ban not in hien_co:
            raise AuthError(404, "MEAL_DISH_NOT_FOUND", "Không tìm thấy món ăn này trong bữa ăn.")
        if ma_phien_ban_moi == ma_phien_ban:
            return {"maBuaAn": ma_bua_an, "maPhienBanMoi": ma_phien_ban}
        if ma_phien_ban_moi in hien_co:
            raise AuthError(409, "DUPLICATE_DISH", "Món này đã có trong bữa ăn.")
        ngu_canh = planning.DichVuLapThucDon(ket_noi).tao_ngu_canh(
            ma_tai_khoan, time.monotonic() + 5
        )
        ngu_canh["budget"] = self._ngan_sach_da_chot(ma_tai_khoan, dong["maThucDon"])
        tpl = ngu_canh["templates"].get(ma_phien_ban_moi)
        if tpl is None:
            raise AuthError(
                409,
                "DISH_NOT_ELIGIBLE",
                "Món này không phù hợp với dụng cụ, chế độ ăn hoặc nguyên liệu cần tránh trong hồ sơ.",
            )
        mult = int(dong["heSoNauGop"] or 1)
        self._kiem_tra_mon_cho_bua(
            ngu_canh,
            dong["ngayAn"],
            dong["loaiBua"],
            tpl,
            ma_bua_an=ma_bua_an,
            exclude_version_id=ma_phien_ban,
        )
        ket_noi.execute(
            leaf_tbl.delete().where(
                leaf_tbl.c.maBuaAn == ma_bua_an, leaf_tbl.c.maPhienBan == ma_phien_ban
            )
        )
        ket_noi.execute(
            item_tbl.delete().where(
                item_tbl.c.maBuaAn == ma_bua_an, item_tbl.c.maPhienBan == ma_phien_ban
            )
        )
        ket_noi.execute(item_tbl.insert().values(maBuaAn=ma_bua_an, maPhienBan=ma_phien_ban_moi))
        for leaf in tpl["leaves"]:
            frozen = {
                k: leaf[k] * mult if k in ("soLuongChot", "thanhTienChot") else leaf[k]
                for k in (
                    "maNguyenLieu",
                    "tenNguyenLieuChot",
                    "soLuongChot",
                    "kyHieuDonViChot",
                    "thanhTienChot",
                )
            }
            ket_noi.execute(
                leaf_tbl.insert().values(maBuaAn=ma_bua_an, maPhienBan=ma_phien_ban_moi, **frozen)
            )
        self._dong_bo_com_kem(ngu_canh, dong["maThucDon"], ma_bua_an, mult)
        self._kiem_tra_ngan_sach_thuc_don(ma_tai_khoan, dong["ngayAn"], ngu_canh["budget"])
        if dong["maDotMua"] is not None:
            self._dong_bo_dot_mua(dong["maDotMua"])
        return {
            "maBuaAn": ma_bua_an,
            "maPhienBanCu": ma_phien_ban,
            "maPhienBanMoi": ma_phien_ban_moi,
            "maMon": tpl["maMon"],
            "tenMon": tpl["tenMon"],
        }

    def bo_mon_trong_bua(self, ma_tai_khoan, ma_bua_an, ma_phien_ban):
        ket_noi = self.ket_noi
        self.khoa_tai_khoan(ma_tai_khoan, True)
        meal_tbl, plan_tbl, item_tbl, leaf_tbl = (
            DichVuThucDon.lay_bang("BuaAn"),
            DichVuThucDon.lay_bang("ThucDon"),
            DichVuThucDon.lay_bang("MonTrongBua"),
            DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
        )
        dong = (
            ket_noi.execute(
                sa.select(meal_tbl)
                .join(plan_tbl, plan_tbl.c.maThucDon == meal_tbl.c.maThucDon)
                .where(meal_tbl.c.maBuaAn == ma_bua_an, plan_tbl.c.maTaiKhoan == ma_tai_khoan)
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
        self.kiem_tra_tuan_chua_khoa(dong["ngayAn"])
        if dong["daNau"]:
            raise AuthError(
                409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu, không thể bỏ món."
            )
        self._kiem_tra_bua_chua_mua(dong, "bỏ món")
        hien_co = (
            ket_noi.execute(sa.select(item_tbl.c.maPhienBan).where(item_tbl.c.maBuaAn == ma_bua_an))
            .scalars()
            .all()
        )
        if ma_phien_ban not in hien_co:
            raise AuthError(404, "MEAL_DISH_NOT_FOUND", "Không tìm thấy món ăn này trong bữa ăn.")
        if len(hien_co) <= 1:
            raise AuthError(
                409,
                "LAST_DISH_IN_MEAL",
                "Bữa ăn chỉ còn 1 món. Hãy chọn Không nấu nếu muốn bỏ cả bữa.",
            )
        ket_noi.execute(
            leaf_tbl.delete().where(
                leaf_tbl.c.maBuaAn == ma_bua_an, leaf_tbl.c.maPhienBan == ma_phien_ban
            )
        )
        ket_noi.execute(
            item_tbl.delete().where(
                item_tbl.c.maBuaAn == ma_bua_an, item_tbl.c.maPhienBan == ma_phien_ban
            )
        )
        if dong["maDotMua"] is not None:
            self._dong_bo_dot_mua(dong["maDotMua"])
        return {"maBuaAn": ma_bua_an, "maPhienBan": ma_phien_ban, "removed": True}

    def mon_hop_le_cho_thuc_don(self, ma_tai_khoan, ma_thuc_don, ngay_an=None, loai_bua=None):
        ket_noi = self.ket_noi
        import time

        from backend.app.sinh_vien.ho_so import dich_vu as ho_so
        from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning

        plan_tbl = DichVuThucDon.lay_bang("ThucDon")
        thuc_don = (
            ket_noi.execute(
                sa.select(plan_tbl.c.maThucDon, plan_tbl.c.nganSachChot).where(
                    plan_tbl.c.maThucDon == ma_thuc_don, plan_tbl.c.maTaiKhoan == ma_tai_khoan
                )
            )
            .mappings()
            .first()
        )
        if thuc_don is None:
            raise AuthError(404, "PLAN_NOT_FOUND", "Không tìm thấy thực đơn.")
        ngu_canh = planning.DichVuLapThucDon(ket_noi).tao_ngu_canh(
            ma_tai_khoan, time.monotonic() + 5
        )
        ngu_canh["budget"] = Decimal(thuc_don["nganSachChot"])
        is_veg = (
            ho_so.DichVuHoSo.la_ngay_an_chay(ngu_canh["profile"], ngay_an) if ngay_an else False
        )
        ngan_sach_tuan = ngu_canh["budget"]
        daily_limit = planning.DichVuLapThucDon.ngan_sach_ngay(ngan_sach_tuan) if ngay_an else None
        day_total, week_total = (
            self._tong_ngan_sach_thuc_don(ma_tai_khoan, ngay_an, exclude_eatout_meal=loai_bua)
            if daily_limit is not None
            else (Decimal(0), Decimal(0))
        )
        hien_co = []
        ma_bua_an, mult = (None, 1)
        if ngay_an and loai_bua:
            meal_tbl, item_tbl, ver_tbl = (
                DichVuThucDon.lay_bang("BuaAn"),
                DichVuThucDon.lay_bang("MonTrongBua"),
                DichVuThucDon.lay_bang("PhienBanMon"),
            )
            bua_an = (
                ket_noi.execute(
                    sa.select(meal_tbl).where(
                        meal_tbl.c.maThucDon == ma_thuc_don,
                        meal_tbl.c.ngayAn == ngay_an,
                        meal_tbl.c.loaiBua == loai_bua,
                    )
                )
                .mappings()
                .one_or_none()
            )
            if bua_an is not None:
                ma_bua_an, mult = (bua_an["maBuaAn"], int(bua_an["heSoNauGop"] or 1))
                hien_co = (
                    ket_noi.execute(
                        sa.select(item_tbl.c.maPhienBan, ver_tbl.c.maMon, ver_tbl.c.loaiMon)
                        .join(ver_tbl, ver_tbl.c.maPhienBan == item_tbl.c.maPhienBan)
                        .where(item_tbl.c.maBuaAn == ma_bua_an)
                    )
                    .mappings()
                    .all()
                )
        rice_ids = {r["maMon"] for r in rice_side.ComKem.danh_sach_ma()}
        existing_types = {
            dong["loaiMon"] for dong in hien_co if dong["maMon"] not in rice_ids and dong["loaiMon"]
        }
        existing_ids = {dong["maMon"] for dong in hien_co}
        current_rice, possible_rice = (Decimal(0), Decimal(0))
        if daily_limit is not None and loai_bua:
            current_rice, possible_rice = self._du_toan_com_kem(
                ngu_canh, ma_thuc_don, ma_bua_an, hien_co, mult
            )
        cac_ung_vien = []
        for tpl in ngu_canh["templates"].values():
            if loai_bua and loai_bua not in tpl["meals"]:
                continue
            if ngay_an and is_veg and (tpl["loaiChayMan"] != "CHAY"):
                continue
            if tpl["maMon"] in existing_ids or tpl["loaiMon"] in existing_types:
                continue
            if daily_limit is not None:
                has_staple = (
                    bool(existing_types & rice_side.STAPLE_TYPES)
                    or tpl["loaiMon"] in rice_side.STAPLE_TYPES
                )
                rice_cost = 0 if has_staple else possible_rice
                chi_phi = Decimal(tpl["cost"] * mult) + rice_cost - current_rice
                if day_total + chi_phi > daily_limit or week_total + chi_phi > ngan_sach_tuan:
                    continue
            cac_ung_vien.append(tpl)
        cac_ung_vien.sort(key=lambda tpl: (tpl["cost"], tpl["tenMon"]))
        return {
            "maThucDon": ma_thuc_don,
            "items": [
                {
                    "maPhienBan": tpl["maPhienBan"],
                    "maMon": tpl["maMon"],
                    "tenMon": tpl["tenMon"],
                    "loaiMon": tpl["loaiMon"],
                    "loaiChayMan": tpl["loaiChayMan"],
                    "duongDanAnh": tpl.get("duongDanAnh"),
                    "cost": str(tpl["cost"]),
                }
                for tpl in cac_ung_vien[:40]
            ],
        }

    def them_mon_vao_bua(self, ma_tai_khoan, ma_thuc_don, ngay_an, loai_bua, ma_phien_ban):
        ket_noi = self.ket_noi
        import time

        from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning

        self.khoa_tai_khoan(ma_tai_khoan, True)
        plan_tbl, meal_tbl, item_tbl, leaf_tbl = (
            DichVuThucDon.lay_bang("ThucDon"),
            DichVuThucDon.lay_bang("BuaAn"),
            DichVuThucDon.lay_bang("MonTrongBua"),
            DichVuThucDon.lay_bang("NguyenLieuKeHoach"),
        )
        thuc_don = (
            ket_noi.execute(
                sa.select(plan_tbl).where(
                    plan_tbl.c.maThucDon == ma_thuc_don, plan_tbl.c.maTaiKhoan == ma_tai_khoan
                )
            )
            .mappings()
            .one_or_none()
        )
        if thuc_don is None:
            raise AuthError(404, "PLAN_NOT_FOUND", "Không tìm thấy thực đơn.")
        w_start = thuc_don["ngayBatDauTuan"]
        self.kiem_tra_tuan_chua_khoa(w_start)
        if ngay_an < w_start or ngay_an > w_start + dt.timedelta(days=6):
            raise AuthError(422, "DATE_OUT_OF_PLAN", "Ngày không nằm trong tuần của thực đơn.")
        ngu_canh = planning.DichVuLapThucDon(ket_noi).tao_ngu_canh(
            ma_tai_khoan, time.monotonic() + 5
        )
        ngu_canh["budget"] = self._ngan_sach_da_chot(ma_tai_khoan, ma_thuc_don)
        tpl = ngu_canh["templates"].get(ma_phien_ban)
        if tpl is None:
            raise AuthError(
                409,
                "DISH_NOT_ELIGIBLE",
                "Món này không phù hợp với dụng cụ, chế độ ăn hoặc nguyên liệu cần tránh trong hồ sơ.",
            )
        dong_bua_an = (
            ket_noi.execute(
                sa.select(meal_tbl).where(
                    meal_tbl.c.maThucDon == ma_thuc_don,
                    meal_tbl.c.ngayAn == ngay_an,
                    meal_tbl.c.loaiBua == loai_bua,
                )
            )
            .mappings()
            .one_or_none()
        )
        if dong_bua_an is None:
            ma_bua_an = ket_noi.execute(
                meal_tbl.insert()
                .returning(meal_tbl.c.maBuaAn)
                .values(
                    maThucDon=ma_thuc_don,
                    ngayAn=ngay_an,
                    loaiBua=loai_bua,
                    daNau=False,
                    heSoNauGop=1,
                )
            ).scalar_one()
            mult = 1
            ma_dot_mua = None
        else:
            if dong_bua_an["daNau"]:
                raise AuthError(409, "MEAL_ALREADY_COOKED", "Bữa ăn đã hoàn thành nấu.")
            self._kiem_tra_bua_chua_mua(dong_bua_an, "thêm món")
            ma_bua_an = dong_bua_an["maBuaAn"]
            mult = int(dong_bua_an["heSoNauGop"] or 1)
            ma_dot_mua = dong_bua_an["maDotMua"]
            hien_co = (
                ket_noi.execute(
                    sa.select(item_tbl.c.maPhienBan).where(item_tbl.c.maBuaAn == ma_bua_an)
                )
                .scalars()
                .all()
            )
            if ma_phien_ban in hien_co:
                raise AuthError(409, "DUPLICATE_DISH", "Món này đã có trong bữa ăn.")
        self._kiem_tra_mon_cho_bua(
            ngu_canh,
            ngay_an,
            loai_bua,
            tpl,
            ma_bua_an=dong_bua_an["maBuaAn"] if dong_bua_an is not None else None,
        )
        ket_noi.execute(
            DichVuThucDon.lay_bang("BuaDungLai")
            .delete()
            .where(
                DichVuThucDon.lay_bang("BuaDungLai").c.maTaiKhoan == ma_tai_khoan,
                DichVuThucDon.lay_bang("BuaDungLai").c.ngayAn == ngay_an,
                DichVuThucDon.lay_bang("BuaDungLai").c.loaiBua == loai_bua,
            )
        )
        ket_noi.execute(
            DichVuThucDon.lay_bang("BuaAnNgoai")
            .delete()
            .where(
                DichVuThucDon.lay_bang("BuaAnNgoai").c.maTaiKhoan == ma_tai_khoan,
                DichVuThucDon.lay_bang("BuaAnNgoai").c.ngayAn == ngay_an,
                DichVuThucDon.lay_bang("BuaAnNgoai").c.loaiBua == loai_bua,
            )
        )
        ket_noi.execute(item_tbl.insert().values(maBuaAn=ma_bua_an, maPhienBan=ma_phien_ban))
        for leaf in tpl["leaves"]:
            frozen = {
                k: leaf[k] * mult if k in ("soLuongChot", "thanhTienChot") else leaf[k]
                for k in (
                    "maNguyenLieu",
                    "tenNguyenLieuChot",
                    "soLuongChot",
                    "kyHieuDonViChot",
                    "thanhTienChot",
                )
            }
            ket_noi.execute(
                leaf_tbl.insert().values(maBuaAn=ma_bua_an, maPhienBan=ma_phien_ban, **frozen)
            )
        self._dong_bo_com_kem(ngu_canh, ma_thuc_don, ma_bua_an, mult)
        self._kiem_tra_ngan_sach_thuc_don(ma_tai_khoan, ngay_an, ngu_canh["budget"])
        if ma_dot_mua is not None:
            self._dong_bo_dot_mua(ma_dot_mua)
        return {"maBuaAn": ma_bua_an, "maMon": tpl["maMon"], "tenMon": tpl["tenMon"]}

    def nhan_ban_tuan(self, ma_tai_khoan, source_start: dt.date, target_start: dt.date):
        ket_noi = self.ket_noi
        self.khoa_tai_khoan(ma_tai_khoan, True)
        src_monday = DichVuThucDon.dau_tuan(source_start)
        dst_monday = DichVuThucDon.dau_tuan(target_start)
        if src_monday == dst_monday:
            raise AuthError(422, "SAME_WEEK", "Tuần nguồn và tuần đích phải khác nhau.")
        self.kiem_tra_tuan_chua_khoa(dst_monday)
        plan_tbl, meal_tbl, item_tbl, leaf_tbl, reused_tbl = (
            DichVuThucDon.lay_bang(n)
            for n in ("ThucDon", "BuaAn", "MonTrongBua", "NguyenLieuKeHoach", "BuaDungLai")
        )
        src_plan = (
            ket_noi.execute(
                sa.select(plan_tbl).where(
                    plan_tbl.c.maTaiKhoan == ma_tai_khoan,
                    plan_tbl.c.ngayBatDauTuan == src_monday,
                )
            )
            .mappings()
            .one_or_none()
        )
        if src_plan is None:
            raise AuthError(
                404, "SOURCE_PLAN_NOT_FOUND", "Không tìm thấy thực đơn ở tuần nguồn để sao chép."
            )
        existing_dst = ket_noi.execute(
            sa.select(plan_tbl.c.maThucDon).where(
                plan_tbl.c.maTaiKhoan == ma_tai_khoan,
                plan_tbl.c.ngayBatDauTuan == dst_monday,
            )
        ).first()
        if existing_dst is not None:
            raise AuthError(
                409,
                "TARGET_PLAN_EXISTS",
                "Tuần đích đã có thực đơn. Vui lòng chọn một tuần chưa lập thực đơn.",
            )
        ngan_sach = self._ngan_sach_tuan_hien_tai(ma_tai_khoan)
        if ngan_sach is None:
            ngan_sach = Decimal(src_plan["nganSachChot"])
        new_plan_id = ket_noi.execute(
            plan_tbl.insert()
            .returning(plan_tbl.c.maThucDon)
            .values(
                maTaiKhoan=ma_tai_khoan,
                ngayBatDauTuan=dst_monday,
                nganSachChot=ngan_sach,
            )
        ).scalar_one()
        day_offset = dst_monday - src_monday
        src_meals = (
            ket_noi.execute(
                sa.select(meal_tbl)
                .where(meal_tbl.c.maThucDon == src_plan["maThucDon"])
                .order_by(meal_tbl.c.ngayAn, meal_tbl.c.loaiBua)
            )
            .mappings()
            .all()
        )
        old_to_new_meal = {}
        for m in src_meals:
            new_date = m["ngayAn"] + day_offset
            new_meal_id = ket_noi.execute(
                meal_tbl.insert()
                .returning(meal_tbl.c.maBuaAn)
                .values(
                    maThucDon=new_plan_id,
                    ngayAn=new_date,
                    loaiBua=m["loaiBua"],
                    daNau=False,
                    maDotMua=None,
                    heSoNauGop=m["heSoNauGop"],
                )
            ).scalar_one()
            old_to_new_meal[m["maBuaAn"]] = new_meal_id
            items = ket_noi.execute(
                sa.select(item_tbl.c.maPhienBan).where(item_tbl.c.maBuaAn == m["maBuaAn"])
            ).scalars().all()
            for vid in items:
                ket_noi.execute(item_tbl.insert().values(maBuaAn=new_meal_id, maPhienBan=vid))
            leaves = (
                ket_noi.execute(sa.select(leaf_tbl).where(leaf_tbl.c.maBuaAn == m["maBuaAn"]))
                .mappings()
                .all()
            )
            for lf in leaves:
                ket_noi.execute(
                    leaf_tbl.insert().values(
                        maBuaAn=new_meal_id,
                        maPhienBan=lf["maPhienBan"],
                        maNguyenLieu=lf["maNguyenLieu"],
                        tenNguyenLieuChot=lf["tenNguyenLieuChot"],
                        soLuongChot=lf["soLuongChot"],
                        kyHieuDonViChot=lf["kyHieuDonViChot"],
                        thanhTienChot=lf["thanhTienChot"],
                    )
                )
        if old_to_new_meal:
            reused_rows = (
                ket_noi.execute(
                    sa.select(reused_tbl).where(
                        reused_tbl.c.maBuaAnNguon.in_(list(old_to_new_meal.keys()))
                    )
                )
                .mappings()
                .all()
            )
            for rr in reused_rows:
                ket_noi.execute(
                    reused_tbl.insert().values(
                        maTaiKhoan=ma_tai_khoan,
                        maBuaAnNguon=old_to_new_meal[rr["maBuaAnNguon"]],
                        ngayAn=rr["ngayAn"] + day_offset,
                        loaiBua=rr["loaiBua"],
                    )
                )
        return {
            "maThucDon": new_plan_id,
            "weekStart": dst_monday.isoformat(),
            "copiedMeals": len(src_meals),
            "message": f"Đã sao chép {len(src_meals)} bữa ăn sang tuần {dst_monday.isoformat()}!",
        }

    def chia_se_thuc_don_cong_dong(
        self,
        ma_tai_khoan: int,
        ma_thuc_don: int,
        tieu_de: str,
        mo_ta: str | None = None,
        muc_tieu: str | None = None,
    ) -> dict:
        ket_noi = self.ket_noi
        self.khoa_tai_khoan(ma_tai_khoan, True)
        plan_tbl = DichVuThucDon.lay_bang("ThucDon")
        meal_tbl = DichVuThucDon.lay_bang("BuaAn")
        leaf_tbl = DichVuThucDon.lay_bang("NguyenLieuKeHoach")
        cd_tbl = DichVuThucDon.lay_bang("ThucDonCongDong")

        src = (
            ket_noi.execute(
                sa.select(plan_tbl).where(
                    plan_tbl.c.maThucDon == ma_thuc_don,
                    plan_tbl.c.maTaiKhoan == ma_tai_khoan,
                )
            )
            .mappings()
            .one_or_none()
        )
        if src is None:
            raise AuthError(404, "PLAN_NOT_FOUND", "Không tìm thấy thực đơn của bạn để chia sẻ.")
        clean_title = (tieu_de or "").strip()[:150]
        if not clean_title:
            raise AuthError(422, "INVALID_TITLE", "Vui lòng nhập tiêu đề cho thực đơn mẫu.")

        meal_ids = (
            ket_noi.execute(
                sa.select(meal_tbl.c.maBuaAn).where(meal_tbl.c.maThucDon == ma_thuc_don)
            )
            .scalars()
            .all()
        )
        if not meal_ids:
            raise AuthError(409, "EMPTY_PLAN", "Thực đơn chưa có bữa nấu nào để chia sẻ.")
        item_tbl = DichVuThucDon.lay_bang("MonTrongBua")
        pb_tbl = DichVuThucDon.lay_bang("PhienBanMon")
        mon_tbl = DichVuThucDon.lay_bang("MonAn")
        non_public = ket_noi.execute(
            sa.select(mon_tbl.c.maMon)
            .select_from(
                item_tbl.join(pb_tbl, pb_tbl.c.maPhienBan == item_tbl.c.maPhienBan).join(
                    mon_tbl, mon_tbl.c.maMon == pb_tbl.c.maMon
                )
            )
            .where(item_tbl.c.maBuaAn.in_(meal_ids), mon_tbl.c.trangThai != "CONG_KHAI")
            .limit(1)
        ).first()
        if non_public is not None:
            raise AuthError(
                409,
                "PRIVATE_DISH_NOT_SHAREABLE",
                "Không thể chia sẻ thực đơn cộng đồng khi có món ăn riêng tư hoặc ngừng phục vụ.",
            )
        tong = Decimal(
            ket_noi.scalar(
                sa.select(sa.func.coalesce(sa.func.sum(leaf_tbl.c.thanhTienChot), 0)).where(
                    leaf_tbl.c.maBuaAn.in_(meal_ids)
                )
            )
            or 0
        )
        now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        ma_mau = ket_noi.execute(
            cd_tbl.insert()
            .returning(cd_tbl.c.maMau)
            .values(
                maTaiKhoan=ma_tai_khoan,
                maThucDonGoc=ma_thuc_don,
                tieuDe=clean_title,
                moTa=(mo_ta or "").strip()[:400] or None,
                mucTieu=muc_tieu if muc_tieu in ("GIAM_CAN", "TANG_CAN", "CAN_BANG", "HEALTHY") else None,
                tongDuToan=tong,
                soBuaNau=len(meal_ids),
                luotApDung=0,
                ngayTao=now,
            )
        ).scalar_one()
        return {
            "maMau": ma_mau,
            "tieuDe": clean_title,
            "tongDuToan": str(tong),
            "soBuaNau": len(meal_ids),
            "message": "Đã chia sẻ thực đơn tuần mẫu tới cộng đồng Comi!",
        }

    def danh_sach_thuc_don_cong_dong(self, muc_tieu: str | None = None) -> dict:
        ket_noi = self.ket_noi
        cd_tbl = DichVuThucDon.lay_bang("ThucDonCongDong")
        tk_tbl = DichVuThucDon.lay_bang("TaiKhoan")
        meal_tbl = DichVuThucDon.lay_bang("BuaAn")
        item_tbl = DichVuThucDon.lay_bang("MonTrongBua")
        pb_tbl = DichVuThucDon.lay_bang("PhienBanMon")

        stmt = (
            sa.select(
                cd_tbl.c.maMau,
                cd_tbl.c.maThucDonGoc,
                cd_tbl.c.tieuDe,
                cd_tbl.c.moTa,
                cd_tbl.c.mucTieu,
                cd_tbl.c.tongDuToan,
                cd_tbl.c.soBuaNau,
                cd_tbl.c.luotApDung,
                cd_tbl.c.ngayTao,
                tk_tbl.c.hoTen.label("tacGia"),
            )
            .join(tk_tbl, tk_tbl.c.maTaiKhoan == cd_tbl.c.maTaiKhoan)
            .order_by(cd_tbl.c.luotApDung.desc(), cd_tbl.c.maMau.desc())
            .limit(40)
        )
        if muc_tieu in ("GIAM_CAN", "TANG_CAN", "CAN_BANG", "HEALTHY"):
            stmt = stmt.where(cd_tbl.c.mucTieu == muc_tieu)
        rows = ket_noi.execute(stmt).mappings().all()

        plan_ids = [r["maThucDonGoc"] for r in rows]
        preview_map: dict[int, list[str]] = {}
        mon_tbl = DichVuThucDon.lay_bang("MonAn")
        if plan_ids:
            dish_rows = (
                ket_noi.execute(
                    sa.select(meal_tbl.c.maThucDon, pb_tbl.c.tenMon)
                    .distinct()
                    .select_from(
                        meal_tbl.join(item_tbl, item_tbl.c.maBuaAn == meal_tbl.c.maBuaAn)
                        .join(pb_tbl, pb_tbl.c.maPhienBan == item_tbl.c.maPhienBan)
                        .join(mon_tbl, mon_tbl.c.maMon == pb_tbl.c.maMon)
                    )
                    .where(meal_tbl.c.maThucDon.in_(plan_ids), mon_tbl.c.trangThai == "CONG_KHAI")
                )
                .mappings()
                .all()
            )
            for dr in dish_rows:
                lst = preview_map.setdefault(dr["maThucDon"], [])
                if len(lst) < 5 and dr["tenMon"] not in lst:
                    lst.append(dr["tenMon"])

        return {
            "items": [
                {
                    "maMau": r["maMau"],
                    "tieuDe": r["tieuDe"],
                    "moTa": r["moTa"],
                    "mucTieu": r["mucTieu"],
                    "tongDuToan": str(r["tongDuToan"]),
                    "soBuaNau": r["soBuaNau"],
                    "luotApDung": r["luotApDung"],
                    "tacGia": r["tacGia"],
                    "ngayTao": str(r["ngayTao"]),
                    "previewDishes": preview_map.get(r["maThucDonGoc"], []),
                }
                for r in rows
            ]
        }

    def ap_dung_thuc_don_cong_dong(
        self, ma_tai_khoan: int, ma_mau: int, target_week_start: dt.date
    ) -> dict:
        ket_noi = self.ket_noi
        self.khoa_tai_khoan(ma_tai_khoan, True)
        dst_monday = DichVuThucDon.dau_tuan(target_week_start)
        DichVuThucDon.kiem_tra_tuan_chua_khoa(dst_monday)

        cd_tbl = DichVuThucDon.lay_bang("ThucDonCongDong")
        plan_tbl = DichVuThucDon.lay_bang("ThucDon")
        meal_tbl = DichVuThucDon.lay_bang("BuaAn")
        item_tbl = DichVuThucDon.lay_bang("MonTrongBua")
        leaf_tbl = DichVuThucDon.lay_bang("NguyenLieuKeHoach")
        pb_tbl = DichVuThucDon.lay_bang("PhienBanMon")
        mon_tbl = DichVuThucDon.lay_bang("MonAn")
        hs_tbl = DichVuThucDon.lay_bang("HoSoAnUong")
        avoid_tbl = DichVuThucDon.lay_bang("NguyenLieuCanTranh")

        mau = (
            ket_noi.execute(sa.select(cd_tbl).where(cd_tbl.c.maMau == ma_mau))
            .mappings()
            .one_or_none()
        )
        if mau is None:
            raise AuthError(404, "TEMPLATE_NOT_FOUND", "Không tìm thấy thực đơn cộng đồng này.")
        src_plan = (
            ket_noi.execute(
                sa.select(plan_tbl).where(plan_tbl.c.maThucDon == mau["maThucDonGoc"])
            )
            .mappings()
            .one_or_none()
        )
        if src_plan is None:
            raise AuthError(404, "SOURCE_PLAN_MISSING", "Thực đơn gốc không còn tồn tại.")
        existing_dst = ket_noi.execute(
            sa.select(plan_tbl.c.maThucDon).where(
                plan_tbl.c.maTaiKhoan == ma_tai_khoan,
                plan_tbl.c.ngayBatDauTuan == dst_monday,
            )
        ).first()
        if existing_dst is not None:
            raise AuthError(
                409,
                "TARGET_PLAN_EXISTS",
                "Tuần đã chọn hiện đã có thực đơn. Vui lòng chọn một tuần trống để áp dụng mẫu này.",
            )

        src_meals = (
            ket_noi.execute(
                sa.select(meal_tbl)
                .where(meal_tbl.c.maThucDon == src_plan["maThucDon"])
                .order_by(meal_tbl.c.ngayAn, meal_tbl.c.loaiBua)
            )
            .mappings()
            .all()
        )
        src_meal_ids = [m["maBuaAn"] for m in src_meals]
        dst_hs = (
            ket_noi.execute(
                sa.select(hs_tbl.c.maHoSo, hs_tbl.c.cheDoAn, hs_tbl.c.soNguoiAn).where(
                    hs_tbl.c.maTaiKhoan == ma_tai_khoan
                )
            )
            .mappings()
            .first()
        )
        src_hs = (
            ket_noi.execute(
                sa.select(hs_tbl.c.soNguoiAn).where(hs_tbl.c.maTaiKhoan == src_plan["maTaiKhoan"])
            )
            .mappings()
            .first()
        )
        dst_people = max(int((dst_hs or {}).get("soNguoiAn") or 1), 1)
        src_people = max(int((src_hs or {}).get("soNguoiAn") or 1), 1)
        scale_ratio = Decimal(dst_people) / Decimal(src_people)

        if src_meal_ids:
            dish_checks = (
                ket_noi.execute(
                    sa.select(mon_tbl.c.trangThai, pb_tbl.c.loaiChayMan, pb_tbl.c.tenMon)
                    .distinct()
                    .select_from(
                        item_tbl.join(pb_tbl, pb_tbl.c.maPhienBan == item_tbl.c.maPhienBan).join(
                            mon_tbl, mon_tbl.c.maMon == pb_tbl.c.maMon
                        )
                    )
                    .where(item_tbl.c.maBuaAn.in_(src_meal_ids))
                )
                .mappings()
                .all()
            )
            for dc in dish_checks:
                if dc["trangThai"] != "CONG_KHAI":
                    raise AuthError(
                        409,
                        "PRIVATE_DISH_NOT_SHAREABLE",
                        "Thực đơn mẫu này chứa món ăn riêng tư hoặc đã ngừng phục vụ.",
                    )
                if (dst_hs or {}).get("cheDoAn") == "CHAY_TRUONG" and dc["loaiChayMan"] != "CHAY":
                    raise AuthError(
                        409,
                        "COMMUNITY_MENU_DIET_CONFLICT",
                        f"Thực đơn mẫu có món mặn ({dc['tenMon']}) không phù hợp với chế độ Ăn chay trường của bạn.",
                    )
            if dst_hs is not None:
                allergy_ids = set(
                    ket_noi.execute(
                        sa.select(avoid_tbl.c.maNguyenLieu).where(
                            avoid_tbl.c.maHoSo == dst_hs["maHoSo"],
                            avoid_tbl.c.loaiCanTranh == "DI_UNG",
                        )
                    )
                    .scalars()
                    .all()
                )
                if allergy_ids:
                    conflict_leaf = (
                        ket_noi.execute(
                            sa.select(leaf_tbl.c.tenNguyenLieuChot)
                            .where(
                                leaf_tbl.c.maBuaAn.in_(src_meal_ids),
                                leaf_tbl.c.maNguyenLieu.in_(allergy_ids),
                            )
                            .limit(1)
                        )
                        .mappings()
                        .first()
                    )
                    if conflict_leaf is not None:
                        raise AuthError(
                            409,
                            "COMMUNITY_MENU_ALLERGY_CONFLICT",
                            f"Thực đơn mẫu có chứa nguyên liệu bạn bị dị ứng ({conflict_leaf['tenNguyenLieuChot']}).",
                        )

        ngan_sach = self._ngan_sach_tuan_hien_tai(ma_tai_khoan) or Decimal(src_plan["nganSachChot"])
        new_plan_id = ket_noi.execute(
            plan_tbl.insert()
            .returning(plan_tbl.c.maThucDon)
            .values(
                maTaiKhoan=ma_tai_khoan,
                ngayBatDauTuan=dst_monday,
                nganSachChot=ngan_sach,
            )
        ).scalar_one()

        day_offset = dst_monday - src_plan["ngayBatDauTuan"]
        for m in src_meals:
            new_meal_id = ket_noi.execute(
                meal_tbl.insert()
                .returning(meal_tbl.c.maBuaAn)
                .values(
                    maThucDon=new_plan_id,
                    ngayAn=m["ngayAn"] + day_offset,
                    loaiBua=m["loaiBua"],
                    daNau=False,
                    maDotMua=None,
                    heSoNauGop=m["heSoNauGop"],
                )
            ).scalar_one()
            items = (
                ket_noi.execute(
                    sa.select(item_tbl.c.maPhienBan).where(item_tbl.c.maBuaAn == m["maBuaAn"])
                )
                .scalars()
                .all()
            )
            for vid in items:
                ket_noi.execute(item_tbl.insert().values(maBuaAn=new_meal_id, maPhienBan=vid))
            leaves = (
                ket_noi.execute(sa.select(leaf_tbl).where(leaf_tbl.c.maBuaAn == m["maBuaAn"]))
                .mappings()
                .all()
            )
            for lf in leaves:
                qty = Decimal(str(lf["soLuongChot"]))
                amt = Decimal(str(lf["thanhTienChot"]))
                if scale_ratio != 1:
                    qty = (qty * scale_ratio).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
                    amt = (amt * scale_ratio).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
                ket_noi.execute(
                    leaf_tbl.insert().values(
                        maBuaAn=new_meal_id,
                        maPhienBan=lf["maPhienBan"],
                        maNguyenLieu=lf["maNguyenLieu"],
                        tenNguyenLieuChot=lf["tenNguyenLieuChot"],
                        soLuongChot=qty,
                        kyHieuDonViChot=lf["kyHieuDonViChot"],
                        thanhTienChot=amt,
                    )
                )
        ket_noi.execute(
            cd_tbl.update()
            .where(cd_tbl.c.maMau == ma_mau)
            .values(luotApDung=cd_tbl.c.luotApDung + 1)
        )
        return {
            "maThucDon": new_plan_id,
            "weekStart": dst_monday.isoformat(),
            "copiedMeals": len(src_meals),
            "message": f"Đã áp dụng thực đơn mẫu \"{mau['tieuDe']}\" cho tuần {dst_monday.isoformat()}!",
        }
