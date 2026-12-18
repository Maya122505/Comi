"""Student persistent pantry inventory (TuLanhSinhVien) and favorite dishes (MonYeuThich)."""

import datetime as dt
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction

import sqlalchemy as sa

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.models import metadata
from backend.app.sinh_vien.thuc_don import dich_vu as menus

BASIC_PANTRY_NAMES = frozenset(
    {
        "gạo",
        "gạo tẻ",
        "dầu ăn",
        "dầu thực vật",
        "muối",
        "đường",
        "bột ngọt",
        "mì chính",
        "bột canh",
        "hạt nêm",
        "hạt nêm heo",
        "hạt nêm chay",
        "nước mắm",
        "nước mắm chay",
        "nước tương",
        "dầu hào",
        "dầu hào chay",
        "tương ớt",
        "tương cà",
        "tiêu",
        "tiêu xay",
        "giấm",
        "giấm gạo",
        "tỏi",
        "hành tím",
        "hành lá",
    }
)
# Giữ tên cũ để không phá tương thích nếu có test/module khác import.
BASIC_PANTRY_KEYWORDS = tuple(sorted(BASIC_PANTRY_NAMES))


class DichVuKhoNguyenLieu:
    """Xử lý DichVuKhoNguyenLieu.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    @staticmethod
    def lay_bang(ten: str):
        return metadata.tables["dbo." + ten]

    def lay_kho(self, ma_tai_khoan: int) -> list[dict]:
        ket_noi = self.ket_noi
        p, ing, u, grp = (
            DichVuKhoNguyenLieu.lay_bang("TuLanhSinhVien"),
            DichVuKhoNguyenLieu.lay_bang("NguyenLieu"),
            DichVuKhoNguyenLieu.lay_bang("DonVi"),
            DichVuKhoNguyenLieu.lay_bang("NhomNguyenLieu"),
        )
        cac_dong = (
            ket_noi.execute(
                sa.select(
                    p.c.maNguyenLieu,
                    ing.c.tenNguyenLieu,
                    grp.c.tenNhom,
                    p.c.soLuong,
                    p.c.maDonVi,
                    u.c.kyHieu,
                    p.c.ghiChu,
                    p.c.hanSuDung,
                    p.c.ngayCapNhat,
                )
                .select_from(
                    p.join(ing, ing.c.maNguyenLieu == p.c.maNguyenLieu)
                    .outerjoin(grp, grp.c.maNhom == ing.c.maNhom)
                    .outerjoin(u, u.c.maDonVi == p.c.maDonVi)
                )
                .where(p.c.maTaiKhoan == ma_tai_khoan)
                .order_by(p.c.ngayCapNhat.desc(), ing.c.tenNguyenLieu)
            )
            .mappings()
            .all()
        )
        cac_ma = [r["maNguyenLieu"] for r in cac_dong]
        units_by_ing = defaultdict(list)
        if cac_ma:
            nldv = DichVuKhoNguyenLieu.lay_bang("NguyenLieuDonVi")
            for ur in (
                ket_noi.execute(
                    sa.select(nldv.c.maNguyenLieu, u.c.maDonVi, u.c.kyHieu)
                    .select_from(nldv.join(u, u.c.maDonVi == nldv.c.maDonVi))
                    .where(nldv.c.maNguyenLieu.in_(cac_ma))
                    .order_by(u.c.maDonVi)
                )
                .mappings()
                .all()
            ):
                units_by_ing[ur["maNguyenLieu"]].append(
                    {"maDonVi": ur["maDonVi"], "kyHieu": ur["kyHieu"]}
                )
        today = dt.datetime.now(dt.timezone.utc).date()

        def _expiry_state(d):
            if d is None:
                return None
            days = (d - today).days
            if days < 0:
                return "HET_HAN"
            if days <= 3:
                return "SAP_HET_HAN"
            return "CON_HAN"

        return [
            {
                "maNguyenLieu": r["maNguyenLieu"],
                "tenNguyenLieu": r["tenNguyenLieu"],
                "tenNhom": r["tenNhom"] or "Khác",
                "soLuong": str(r["soLuong"]) if r["soLuong"] is not None else None,
                "maDonVi": r["maDonVi"],
                "kyHieu": r["kyHieu"],
                "ghiChu": r["ghiChu"],
                "hanSuDung": r["hanSuDung"].isoformat() if r.get("hanSuDung") else None,
                "trangThaiHan": _expiry_state(r.get("hanSuDung")),
                "units": units_by_ing.get(r["maNguyenLieu"], []),
            }
            for r in cac_dong
        ]

    def luu_nguyen_lieu(
        self,
        ma_tai_khoan: int,
        ma_nguyen_lieu: str,
        so_luong: Decimal | None = None,
        ma_don_vi: int | None = None,
        ghi_chu: str | None = None,
        han_su_dung: dt.date | None = None,
    ) -> dict:
        ket_noi = self.ket_noi
        ing = (
            ket_noi.execute(
                sa.select(
                    DichVuKhoNguyenLieu.lay_bang("NguyenLieu").c.maNguyenLieu,
                    DichVuKhoNguyenLieu.lay_bang("NguyenLieu").c.maDonViChuan,
                ).where(DichVuKhoNguyenLieu.lay_bang("NguyenLieu").c.maNguyenLieu == ma_nguyen_lieu)
            )
            .mappings()
            .one_or_none()
        )
        if ing is None:
            raise auth.AuthError(
                404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu trong danh mục."
            )
        if ma_don_vi is None and so_luong is not None:
            ma_don_vi = ing["maDonViChuan"]
        elif ma_don_vi is not None:
            unit_exists = ket_noi.execute(
                sa.select(DichVuKhoNguyenLieu.lay_bang("DonVi").c.maDonVi).where(
                    DichVuKhoNguyenLieu.lay_bang("DonVi").c.maDonVi == ma_don_vi
                )
            ).one_or_none()
            if unit_exists is None:
                raise auth.AuthError(422, "INVALID_UNIT", "Đơn vị không hợp lệ.")
        p = DichVuKhoNguyenLieu.lay_bang("TuLanhSinhVien")
        hien_co = ket_noi.execute(
            sa.select(p.c.maNguyenLieu).where(
                p.c.maTaiKhoan == ma_tai_khoan, p.c.maNguyenLieu == ma_nguyen_lieu
            )
        ).one_or_none()
        thoi_diem_hien_tai = auth.DichVuXacThuc.gio_utc()
        clean_note = ghi_chu.strip()[:120] if ghi_chu else None
        if hien_co is None:
            ket_noi.execute(
                p.insert().values(
                    maTaiKhoan=ma_tai_khoan,
                    maNguyenLieu=ma_nguyen_lieu,
                    soLuong=so_luong,
                    maDonVi=ma_don_vi,
                    ghiChu=clean_note,
                    hanSuDung=han_su_dung,
                    ngayCapNhat=thoi_diem_hien_tai,
                )
            )
        else:
            ket_noi.execute(
                p.update()
                .where(p.c.maTaiKhoan == ma_tai_khoan, p.c.maNguyenLieu == ma_nguyen_lieu)
                .values(
                    soLuong=so_luong,
                    maDonVi=ma_don_vi,
                    ghiChu=clean_note,
                    hanSuDung=han_su_dung,
                    ngayCapNhat=thoi_diem_hien_tai,
                )
            )
        return {"items": self.lay_kho(ma_tai_khoan), "message": "Đã lưu nguyên liệu vào Tủ lạnh!"}

    def xoa_nguyen_lieu(self, ma_tai_khoan: int, ma_nguyen_lieu: str) -> dict:
        ket_noi = self.ket_noi
        p = DichVuKhoNguyenLieu.lay_bang("TuLanhSinhVien")
        ket_noi.execute(
            p.delete().where(p.c.maTaiKhoan == ma_tai_khoan, p.c.maNguyenLieu == ma_nguyen_lieu)
        )
        return {"items": self.lay_kho(ma_tai_khoan), "message": "Đã xóa nguyên liệu khỏi Tủ lạnh."}

    def ma_nguyen_lieu_trong_kho(self, ma_tai_khoan: int) -> set[str]:
        ket_noi = self.ket_noi
        p = DichVuKhoNguyenLieu.lay_bang("TuLanhSinhVien")
        return set(
            ket_noi.execute(
                sa.select(p.c.maNguyenLieu).where(p.c.maTaiKhoan == ma_tai_khoan)
            ).scalars()
        )

    def lay_mon_yeu_thich(self, ma_tai_khoan: int) -> list[int]:
        ket_noi = self.ket_noi
        f = DichVuKhoNguyenLieu.lay_bang("MonYeuThich")
        return list(
            ket_noi.execute(
                sa.select(f.c.maMon)
                .where(f.c.maTaiKhoan == ma_tai_khoan)
                .order_by(f.c.ngayTao.desc())
            ).scalars()
        )

    def doi_yeu_thich(self, ma_tai_khoan: int, ma_mon: int) -> dict:
        ket_noi = self.ket_noi
        mon_an = ket_noi.execute(
            sa.select(DichVuKhoNguyenLieu.lay_bang("MonAn").c.maMon).where(
                DichVuKhoNguyenLieu.lay_bang("MonAn").c.maMon == ma_mon
            )
        ).one_or_none()
        if mon_an is None:
            raise auth.AuthError(404, "DISH_NOT_FOUND", "Không tìm thấy món ăn.")
        f = DichVuKhoNguyenLieu.lay_bang("MonYeuThich")
        hien_co = ket_noi.execute(
            sa.select(f.c.maMon).where(f.c.maTaiKhoan == ma_tai_khoan, f.c.maMon == ma_mon)
        ).one_or_none()
        if hien_co is None:
            ket_noi.execute(
                f.insert().values(
                    maTaiKhoan=ma_tai_khoan, maMon=ma_mon, ngayTao=auth.DichVuXacThuc.gio_utc()
                )
            )
            added = True
            msg = "Đã thêm vào món yêu thích!"
        else:
            ket_noi.execute(f.delete().where(f.c.maTaiKhoan == ma_tai_khoan, f.c.maMon == ma_mon))
            added = False
            msg = "Đã bỏ khỏi món yêu thích."
        return {
            "maMon": ma_mon,
            "favorite": added,
            "favorites": self.lay_mon_yeu_thich(ma_tai_khoan),
            "message": msg,
        }

    def lay_mon_khong_thich(self, ma_tai_khoan: int) -> list[int]:
        ket_noi = self.ket_noi
        b = DichVuKhoNguyenLieu.lay_bang("MonKhongThich")
        return list(
            ket_noi.execute(
                sa.select(b.c.maMon)
                .where(b.c.maTaiKhoan == ma_tai_khoan)
                .order_by(b.c.ngayTao.desc())
            ).scalars()
        )

    def doi_chan_mon(self, ma_tai_khoan: int, ma_mon: int) -> dict:
        ket_noi = self.ket_noi
        mon_an = ket_noi.execute(
            sa.select(DichVuKhoNguyenLieu.lay_bang("MonAn").c.maMon).where(
                DichVuKhoNguyenLieu.lay_bang("MonAn").c.maMon == ma_mon
            )
        ).one_or_none()
        if mon_an is None:
            raise auth.AuthError(404, "DISH_NOT_FOUND", "Không tìm thấy món ăn.")
        b = DichVuKhoNguyenLieu.lay_bang("MonKhongThich")
        hien_co = ket_noi.execute(
            sa.select(b.c.maMon).where(b.c.maTaiKhoan == ma_tai_khoan, b.c.maMon == ma_mon)
        ).one_or_none()
        if hien_co is None:
            ket_noi.execute(
                b.insert().values(
                    maTaiKhoan=ma_tai_khoan, maMon=ma_mon, ngayTao=auth.DichVuXacThuc.gio_utc()
                )
            )
            f = DichVuKhoNguyenLieu.lay_bang("MonYeuThich")
            ket_noi.execute(f.delete().where(f.c.maTaiKhoan == ma_tai_khoan, f.c.maMon == ma_mon))
            blocked = True
            msg = "Đã chặn món này — Comi sẽ không gợi ý lại khi lập thực đơn."
        else:
            ket_noi.execute(b.delete().where(b.c.maTaiKhoan == ma_tai_khoan, b.c.maMon == ma_mon))
            blocked = False
            msg = "Đã bỏ chặn món này."
        return {
            "maMon": ma_mon,
            "blocked": blocked,
            "blockedDishes": self.lay_mon_khong_thich(ma_tai_khoan),
            "message": msg,
        }

    def tru_kho_theo_bua(self, ma_tai_khoan: int, dish_ids: list[int], servings: int = 1) -> dict:
        """Deduct ingredients of cooked dishes from student's TuLanhSinhVien inventory."""
        ket_noi = self.ket_noi
        clean_ids = [int(d) for d in dish_ids if d]
        if not clean_ids:
            return {
                "consumedCount": 0,
                "consumedNames": [],
                "items": self.lay_kho(ma_tai_khoan),
                "message": "Bữa ăn chưa có món để trừ nguyên liệu trong tủ lạnh.",
            }
        p, pbm, tp, nl = (
            DichVuKhoNguyenLieu.lay_bang("TuLanhSinhVien"),
            DichVuKhoNguyenLieu.lay_bang("PhienBanMon"),
            DichVuKhoNguyenLieu.lay_bang("CongThucNguyenLieu"),
            DichVuKhoNguyenLieu.lay_bang("NguyenLieu"),
        )
        pantry_rows = (
            ket_noi.execute(
                sa.select(
                    p.c.maNguyenLieu,
                    p.c.soLuong,
                    p.c.maDonVi,
                    nl.c.tenNguyenLieu,
                    nl.c.maDonViChuan,
                )
                .select_from(p.join(nl, nl.c.maNguyenLieu == p.c.maNguyenLieu))
                .where(p.c.maTaiKhoan == ma_tai_khoan)
            )
            .mappings()
            .all()
        )
        if not pantry_rows:
            return {
                "consumedCount": 0,
                "consumedNames": [],
                "items": [],
                "message": "Tủ lạnh đang trống, không có nguyên liệu cần trừ.",
            }
        pantry_map = {r["maNguyenLieu"]: r for r in pantry_rows}
        ing_rows = (
            ket_noi.execute(
                sa.select(tp.c.maNguyenLieu, sa.func.sum(tp.c.soLuong).label("tongLuong"))
                .select_from(tp.join(pbm, pbm.c.maPhienBan == tp.c.maPhienBan))
                .where(pbm.c.maMon.in_(clean_ids), pbm.c.trangThaiPhienBan == "HIEU_LUC")
                .group_by(tp.c.maNguyenLieu)
            )
            .mappings()
            .all()
        )
        consumed_names: list[str] = []
        thoi_diem_hien_tai = auth.DichVuXacThuc.gio_utc()
        mult = Decimal(max(1, int(servings or 1)))
        for ir in ing_rows:
            mid = ir["maNguyenLieu"]
            pr = pantry_map.get(mid)
            if not pr:
                continue
            consumed_names.append(pr["tenNguyenLieu"])
            if pr["soLuong"] is None:
                # No explicit quantity tracked; remove item after cooking so it doesn't stay stale
                ket_noi.execute(
                    p.delete().where(p.c.maTaiKhoan == ma_tai_khoan, p.c.maNguyenLieu == mid)
                )
            else:
                used = Decimal(str(ir["tongLuong"] or 0)) * mult
                rem = Decimal(str(pr["soLuong"])) - used
                if rem <= Decimal("0.001"):
                    ket_noi.execute(
                        p.delete().where(p.c.maTaiKhoan == ma_tai_khoan, p.c.maNguyenLieu == mid)
                    )
                else:
                    ket_noi.execute(
                        p.update()
                        .where(p.c.maTaiKhoan == ma_tai_khoan, p.c.maNguyenLieu == mid)
                        .values(soLuong=rem, ngayCapNhat=thoi_diem_hien_tai)
                    )
        cac_muc = self.lay_kho(ma_tai_khoan)
        if not consumed_names:
            return {
                "consumedCount": 0,
                "consumedNames": [],
                "items": cac_muc,
                "message": "Các món trong bữa này không trùng nguyên liệu nào đang có trong tủ lạnh.",
            }
        return {
            "consumedCount": len(consumed_names),
            "consumedNames": consumed_names,
            "items": cac_muc,
            "message": f"Đã trừ {len(consumed_names)} nguyên liệu khỏi tủ lạnh ({', '.join(consumed_names[:3])}{('…' if len(consumed_names) > 3 else '')}).",
        }

    def nguyen_lieu_trong_kho_cua_bua(self, ma_tai_khoan, ma_bua_an):
        ket_noi = self.ket_noi
        bua_an, thuc_don, leaf = (
            DichVuKhoNguyenLieu.lay_bang(ten) for ten in ("BuaAn", "ThucDon", "NguyenLieuKeHoach")
        )
        da_luu = ket_noi.execute(
            sa.select(bua_an.c.daNau)
            .join(thuc_don, thuc_don.c.maThucDon == bua_an.c.maThucDon)
            .where(bua_an.c.maBuaAn == ma_bua_an, thuc_don.c.maTaiKhoan == ma_tai_khoan)
        ).first()
        if da_luu is None:
            raise auth.AuthError(
                404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn."
            )
        if not da_luu.daNau:
            raise auth.AuthError(
                409, "MEAL_NOT_COOKED", "Hãy đánh dấu bữa đã nấu trước khi ghi đồ đã hết."
            )
        codes = set(
            ket_noi.execute(
                sa.select(leaf.c.maNguyenLieu).where(leaf.c.maBuaAn == ma_bua_an)
            ).scalars()
        )
        return [
            {khoa: muc[khoa] for khoa in ("maNguyenLieu", "tenNguyenLieu")}
            for muc in self.lay_kho(ma_tai_khoan)
            if muc["maNguyenLieu"] in codes
        ]

    def danh_dau_nguyen_lieu_het(self, ma_tai_khoan, ma_bua_an, ingredient_codes):
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        bua_an, thuc_don = (
            DichVuKhoNguyenLieu.lay_bang("BuaAn"),
            DichVuKhoNguyenLieu.lay_bang("ThucDon"),
        )
        meal = (
            ket_noi.execute(
                sa.select(bua_an.c.ngayAn)
                .join(thuc_don, thuc_don.c.maThucDon == bua_an.c.maThucDon)
                .where(bua_an.c.maBuaAn == ma_bua_an, thuc_don.c.maTaiKhoan == ma_tai_khoan)
            )
            .mappings()
            .first()
        )
        if meal is None:
            raise auth.AuthError(404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn.")
        menus.DichVuThucDon.kiem_tra_tuan_chua_khoa(meal["ngayAn"])
        duoc_phep = {
            muc["maNguyenLieu"]
            for muc in self.nguyen_lieu_trong_kho_cua_bua(ma_tai_khoan, ma_bua_an)
        }
        da_chon = duoc_phep.intersection(ingredient_codes)
        stock = DichVuKhoNguyenLieu.lay_bang("TuLanhSinhVien")
        if da_chon:
            ket_noi.execute(
                stock.delete().where(
                    stock.c.maTaiKhoan == ma_tai_khoan, stock.c.maNguyenLieu.in_(da_chon)
                )
            )
        return {
            "removedCount": len(da_chon),
            "message": f"Đã đánh dấu hết {len(da_chon)} nguyên liệu."
            if da_chon
            else "Không còn nguyên liệu đã chọn trong tủ lạnh.",
        }

    @staticmethod
    def luong_dung_da_chot(cac_thanh_phan, stock_unit, stock_symbol, conversions):
        tong = Fraction()
        for thanh_phan in cac_thanh_phan:
            source_symbol = thanh_phan["kyHieuDonViChot"]
            so_tien = Fraction(thanh_phan["soLuongChot"])
            if source_symbol != stock_symbol:
                factors = {factor for _, symbol, factor in conversions if symbol == source_symbol}
                target = next(
                    (factor for don_vi, _, factor in conversions if don_vi == stock_unit), None
                )
                if len(factors) != 1 or target is None or target <= 0 or (min(factors) <= 0):
                    return None
                so_tien *= Fraction(factors.pop()) / Fraction(target)
            tong += so_tien
        return tong

    def tru_kho_bua_da_luu(self, ma_tai_khoan, ma_bua_an):
        """Set cooked and deduct the saved meal once in the caller's transaction."""
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        bua_an, thuc_don, leaf = (
            DichVuKhoNguyenLieu.lay_bang(ten) for ten in ("BuaAn", "ThucDon", "NguyenLieuKeHoach")
        )
        da_luu = (
            ket_noi.execute(
                sa.select(bua_an.c.daNau, bua_an.c.ngayAn)
                .join(thuc_don, thuc_don.c.maThucDon == bua_an.c.maThucDon)
                .where(bua_an.c.maBuaAn == ma_bua_an, thuc_don.c.maTaiKhoan == ma_tai_khoan)
            )
            .mappings()
            .first()
        )
        if da_luu is None:
            raise auth.AuthError(
                404, "MEAL_NOT_FOUND", "Không tìm thấy bữa ăn trong thực đơn của bạn."
            )
        menus.DichVuThucDon.kiem_tra_tuan_chua_khoa(da_luu["ngayAn"])
        if da_luu["daNau"]:
            return {
                "consumedCount": 0,
                "skipped": [],
                "message": "Bữa này đã được đánh dấu đã nấu.",
            }
        by_ingredient = defaultdict(list)
        for dong in ket_noi.execute(sa.select(leaf).where(leaf.c.maBuaAn == ma_bua_an)).mappings():
            by_ingredient[dong["maNguyenLieu"]].append(dong)
        if not by_ingredient:
            raise auth.AuthError(
                409, "INCOMPLETE_PLAN_SNAPSHOT", "Bữa đã lưu thiếu định lượng nguyên liệu."
            )
        pantry, don_vi, nguyen_lieu, conversion = (
            DichVuKhoNguyenLieu.lay_bang(ten)
            for ten in ("TuLanhSinhVien", "DonVi", "NguyenLieu", "NguyenLieuDonVi")
        )
        stock = (
            ket_noi.execute(
                sa.select(pantry, don_vi.c.kyHieu, nguyen_lieu.c.tenNguyenLieu)
                .select_from(
                    pantry.join(
                        nguyen_lieu, nguyen_lieu.c.maNguyenLieu == pantry.c.maNguyenLieu
                    ).outerjoin(don_vi, don_vi.c.maDonVi == pantry.c.maDonVi)
                )
                .where(
                    pantry.c.maTaiKhoan == ma_tai_khoan, pantry.c.maNguyenLieu.in_(by_ingredient)
                )
                .with_hint(pantry, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
            )
            .mappings()
            .all()
        )
        factors = defaultdict(list)
        for code, unit_id, symbol, factor in ket_noi.execute(
            sa.select(
                conversion.c.maNguyenLieu,
                conversion.c.maDonVi,
                don_vi.c.kyHieu,
                conversion.c.heSoQuyDoi,
            )
            .join(don_vi, don_vi.c.maDonVi == conversion.c.maDonVi)
            .where(conversion.c.maNguyenLieu.in_(by_ingredient))
        ):
            factors[code].append((unit_id, symbol, factor))
        consumed = 0
        skipped = []
        for muc in stock:
            code = muc["maNguyenLieu"]
            ten = muc["tenNguyenLieu"]
            if muc["soLuong"] is None or muc["maDonVi"] is None:
                skipped.append({"name": ten, "reason": "Chưa có số lượng hoặc đơn vị tồn"})
                continue
            used = DichVuKhoNguyenLieu.luong_dung_da_chot(
                by_ingredient[code], muc["maDonVi"], muc["kyHieu"], factors[code]
            )
            if used is None:
                skipped.append({"name": ten, "reason": "Thiếu hệ số quy đổi đáng tin cậy"})
                continue
            remainder = Fraction(muc["soLuong"]) - used
            milli = remainder * 1000
            if remainder > 0 and milli.denominator != 1:
                skipped.append(
                    {"name": ten, "reason": "Số lượng còn lại vượt độ chính xác lưu kho"}
                )
                continue
            khoa = (pantry.c.maTaiKhoan == ma_tai_khoan, pantry.c.maNguyenLieu == code)
            if remainder <= 0:
                ket_noi.execute(pantry.delete().where(*khoa))
            else:
                ket_noi.execute(
                    pantry.update()
                    .where(*khoa)
                    .values(
                        soLuong=Decimal(milli.numerator) / 1000,
                        ngayCapNhat=auth.DichVuXacThuc.gio_utc(),
                    )
                )
            consumed += 1
        ket_noi.execute(bua_an.update().where(bua_an.c.maBuaAn == ma_bua_an).values(daNau=True))
        thong_bao = f"Đã đánh dấu đã nấu và cập nhật {consumed} nguyên liệu trong tủ lạnh."
        if skipped:
            thong_bao += (
                " Giữ nguyên: "
                + "; ".join((f"{muc['name']} ({muc['reason']})" for muc in skipped))
                + "."
            )
        return {"consumedCount": consumed, "skipped": skipped, "message": thong_bao}

    def them_gia_vi_co_ban(self, ma_tai_khoan: int) -> dict:
        """One-tap add common household staples/seasonings to student's TuLanhSinhVien."""
        ket_noi = self.ket_noi
        nl, p = (
            DichVuKhoNguyenLieu.lay_bang("NguyenLieu"),
            DichVuKhoNguyenLieu.lay_bang("TuLanhSinhVien"),
        )
        hien_co = set(
            ket_noi.execute(
                sa.select(p.c.maNguyenLieu).where(p.c.maTaiKhoan == ma_tai_khoan)
            ).scalars()
        )
        all_ings = (
            ket_noi.execute(
                sa.select(nl.c.maNguyenLieu, nl.c.tenNguyenLieu).where(
                    nl.c.trangThai == "DANG_SU_DUNG"
                )
            )
            .mappings()
            .all()
        )
        thoi_diem_hien_tai = auth.DichVuXacThuc.gio_utc()
        added_names: list[str] = []
        for ing in all_ings:
            mid = ing["maNguyenLieu"]
            if mid in hien_co:
                continue
            name_l = " ".join((ing["tenNguyenLieu"] or "").lower().split())
            if name_l in BASIC_PANTRY_NAMES:
                ket_noi.execute(
                    p.insert().values(
                        maTaiKhoan=ma_tai_khoan,
                        maNguyenLieu=mid,
                        soLuong=None,
                        maDonVi=None,
                        ghiChu="Gia vị & đồ cơ bản sẵn có",
                        ngayCapNhat=thoi_diem_hien_tai,
                    )
                )
                added_names.append(ing["tenNguyenLieu"])
                hien_co.add(mid)
        return {
            "addedCount": len(added_names),
            "addedNames": added_names,
            "items": self.lay_kho(ma_tai_khoan),
            "message": f"Đã đánh dấu sẵn {len(added_names)} gia vị & gạo cơ bản trong tủ lạnh!"
            if added_names
            else "Các gia vị & gạo cơ bản đều đã có sẵn trong tủ lạnh của bạn.",
        }

    def goi_y_mon_tu_tu_lanh(self, ma_tai_khoan: int) -> dict:
        """Zero-Waste Cooking: suggest dishes cookable right now or missing only 1-2 main ingredients,
        prioritizing recipes that rescue expiring pantry items."""
        from backend.app.dung_chung.com_kem import com_kem as rice_side
        from backend.app.dung_chung.cong_thuc import quyen_xem as private_recipes

        ket_noi = self.ket_noi
        pantry_items = self.lay_kho(ma_tai_khoan)
        if not pantry_items:
            return {"pantryCount": 0, "expiringCount": 0, "readyNow": [], "almostReady": []}

        pantry_codes = {it["maNguyenLieu"] for it in pantry_items}
        expiring_map = {
            it["maNguyenLieu"]: it["tenNguyenLieu"]
            for it in pantry_items
            if it.get("trangThaiHan") in ("SAP_HET_HAN", "HET_HAN")
        }

        ho_so_tbl = DichVuKhoNguyenLieu.lay_bang("HoSoAnUong")
        avoid_tbl = DichVuKhoNguyenLieu.lay_bang("NguyenLieuCanTranh")
        avoid_codes = set(
            ket_noi.execute(
                sa.select(avoid_tbl.c.maNguyenLieu)
                .join(ho_so_tbl, ho_so_tbl.c.maHoSo == avoid_tbl.c.maHoSo)
                .where(ho_so_tbl.c.maTaiKhoan == ma_tai_khoan)
            ).scalars()
        )
        blocked_dishes = set(self.lay_mon_khong_thich(ma_tai_khoan))

        nhom_tbl = DichVuKhoNguyenLieu.lay_bang("NhomNguyenLieu")
        seasoning_groups = set(
            ket_noi.execute(
                sa.select(nhom_tbl.c.maNhom).where(nhom_tbl.c.tenNhom == "Gia vị")
            ).scalars()
        )

        mon_tbl = DichVuKhoNguyenLieu.lay_bang("MonAn")
        pb_tbl = DichVuKhoNguyenLieu.lay_bang("PhienBanMon")
        ct_tbl = DichVuKhoNguyenLieu.lay_bang("CongThucNguyenLieu")
        nl_tbl = DichVuKhoNguyenLieu.lay_bang("NguyenLieu")
        rice_ids = {r["maMon"] for r in rice_side.ComKem.danh_sach_ma()}

        dishes = (
            ket_noi.execute(
                sa.select(
                    mon_tbl.c.maMon,
                    pb_tbl.c.maPhienBan,
                    pb_tbl.c.tenMon,
                    pb_tbl.c.loaiChayMan,
                    pb_tbl.c.loaiMon,
                    pb_tbl.c.duongDanAnh,
                    pb_tbl.c.calo,
                    pb_tbl.c.thoiGianNau,
                )
                .join(pb_tbl, pb_tbl.c.maMon == mon_tbl.c.maMon)
                .where(
                    private_recipes.QuyenXemMonAn.dieu_kien_duoc_xem(mon_tbl, ma_tai_khoan),
                    pb_tbl.c.trangThaiPhienBan == "HIEU_LUC",
                )
            )
            .mappings()
            .all()
        )
        pb_ids = [
            d["maPhienBan"]
            for d in dishes
            if d["maMon"] not in rice_ids and d["maMon"] not in blocked_dishes
        ]
        if not pb_ids:
            return {
                "pantryCount": len(pantry_items),
                "expiringCount": len(expiring_map),
                "readyNow": [],
                "almostReady": [],
            }

        recipe_rows = (
            ket_noi.execute(
                sa.select(
                    ct_tbl.c.maPhienBan,
                    ct_tbl.c.maNguyenLieu,
                    nl_tbl.c.tenNguyenLieu,
                    nl_tbl.c.maNhom,
                )
                .join(nl_tbl, nl_tbl.c.maNguyenLieu == ct_tbl.c.maNguyenLieu)
                .where(ct_tbl.c.maPhienBan.in_(pb_ids))
            )
            .mappings()
            .all()
        )
        by_pb: dict[int, list] = {}
        for r in recipe_rows:
            by_pb.setdefault(r["maPhienBan"], []).append(r)

        ready_now = []
        almost_ready = []
        for d in dishes:
            if d["maMon"] in rice_ids or d["maMon"] in blocked_dishes:
                continue
            ings = by_pb.get(d["maPhienBan"], [])
            if not ings:
                continue
            if any(r["maNguyenLieu"] in avoid_codes for r in ings):
                continue

            main_ings = [
                r
                for r in ings
                if r["maNhom"] not in seasoning_groups
                and (r["tenNguyenLieu"] or "").strip().lower() != "nước lọc"
            ]
            if not main_ings:
                continue

            have_names = []
            missing_names = []
            rescued_names = []
            for r in main_ings:
                code = r["maNguyenLieu"]
                if code in pantry_codes:
                    have_names.append(r["tenNguyenLieu"])
                    if code in expiring_map:
                        rescued_names.append(r["tenNguyenLieu"])
                else:
                    missing_names.append(r["tenNguyenLieu"])

            if not have_names:
                continue

            card = {
                "maMon": d["maMon"],
                "tenMon": d["tenMon"],
                "loaiChayMan": d["loaiChayMan"],
                "loaiMon": d["loaiMon"],
                "duongDanAnh": d["duongDanAnh"],
                "calo": d["calo"],
                "thoiGianNau": d["thoiGianNau"],
                "soDaCo": len(have_names),
                "tongChinh": len(main_ings),
                "daCo": have_names,
                "conThieu": missing_names,
                "giaiCuuSapHetHan": rescued_names,
            }
            if len(missing_names) == 0:
                ready_now.append(card)
            elif len(missing_names) <= 2:
                almost_ready.append(card)

        ready_now.sort(key=lambda x: (-len(x["giaiCuuSapHetHan"]), -x["soDaCo"], x["tenMon"]))
        almost_ready.sort(
            key=lambda x: (
                -len(x["giaiCuuSapHetHan"]),
                len(x["conThieu"]),
                -x["soDaCo"],
                x["tenMon"],
            )
        )
        return {
            "pantryCount": len(pantry_items),
            "expiringCount": len(expiring_map),
            "readyNow": ready_now[:12],
            "almostReady": almost_ready[:12],
        }
