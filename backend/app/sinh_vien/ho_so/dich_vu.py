"""UC2 independent profile updates; same approved RC1, no DDL."""

import datetime as dt

import sqlalchemy as sa

from backend.app.dung_chung.xac_thuc.dich_vu import ACCOUNT, STUDENT, AuthError
from backend.app.models import metadata

PROFILE = metadata.tables["dbo." + "HoSoAnUong"]
TOOLS = metadata.tables["dbo." + "HoSoDungCu"]
DAYS = metadata.tables["dbo." + "NgayAnChay"]
AVOID = metadata.tables["dbo." + "NguyenLieuCanTranh"]


class DichVuHoSo:
    """Xử lý DichVuHoSo.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    @staticmethod
    def lay_bang(ten):
        return metadata.tables["dbo." + ten]

    @staticmethod
    def yeu_cau_sinh_vien(phien):
        if phien["vaiTro"] != STUDENT:
            raise AuthError(403, "STUDENT_REQUIRED", "Chức năng này dành cho tài khoản Sinh viên.")

    @staticmethod
    def la_ngay_an_chay(ho_so, ngay):
        """Saved date choice wins over the lunar default, in Vietnam civil time."""
        diet = ho_so["cheDoAn"]
        if diet == "CHAY_TRUONG":
            return True
        if diet != "CHAY_LINH_HOAT":
            return False
        khoa = ngay.isoformat() if isinstance(ngay, dt.date) else ngay
        if khoa in ho_so.get("ngayKhongAnChay", []):
            return False
        if khoa in ho_so.get("ngayAnChay", []):
            return True
        solar = dt.date.fromisoformat(khoa)
        if not 1900 <= solar.year <= 2100:
            raise AuthError(
                409,
                "LUNAR_RANGE",
                "Ngày ngoài miền lịch âm hỗ trợ. Vui lòng chọn rõ ngày ăn chay hoặc không ăn chay trước khi lập thực đơn.",
            )
        from lunar_vn import solar_to_lunar

        return solar_to_lunar(solar, time_zone=7).day in (1, 15)

    def lay_hien_tai(self, ma_tai_khoan):
        ket_noi = self.ket_noi
        # Keep parent and child reads coherent with account-serialized writers until transaction ends.
        ket_noi.execute(
            sa.select(ACCOUNT.c.maTaiKhoan)
            .where(ACCOUNT.c.maTaiKhoan == ma_tai_khoan)
            .with_hint(ACCOUNT, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        ).one()
        ho_so = (
            ket_noi.execute(sa.select(PROFILE).where(PROFILE.c.maTaiKhoan == ma_tai_khoan))
            .mappings()
            .one_or_none()
        )
        ket_qua = {
            "nganSachTuan": None,
            "soNguoiAn": 1,
            "cheDoAn": None,
            "mucTieuDinhDuong": None,
            "mucTieuCaloNgay": None,
            "doiTuongSuDung": "SINH_VIEN",
            "cheDoSucKhoe": "BINH_THUONG",
            "heSoGiaKhuVuc": "1.00",
            "ngayAnChay": [],
            "ngayKhongAnChay": [],
            "dungCu": [],
            "diUng": [],
            "khongMuonAn": [],
            "complete": False,
        }
        if ho_so is None:
            return ket_qua
        ket_qua.update(
            nganSachTuan=str(ho_so["nganSachTuan"]) if ho_so["nganSachTuan"] is not None else None,
            cheDoAn=ho_so["cheDoAn"],
            soNguoiAn=ho_so["soNguoiAn"],
            mucTieuDinhDuong=ho_so.get("mucTieuDinhDuong"),
            mucTieuCaloNgay=ho_so.get("mucTieuCaloNgay"),
            doiTuongSuDung=ho_so.get("doiTuongSuDung") or "SINH_VIEN",
            cheDoSucKhoe=ho_so.get("cheDoSucKhoe") or "BINH_THUONG",
            heSoGiaKhuVuc=f"{ho_so['heSoGiaKhuVuc']:.2f}"
            if ho_so.get("heSoGiaKhuVuc") is not None
            else "1.00",
        )
        khoa = ho_so["maHoSo"]
        for ngay in (
            ket_noi.execute(
                sa.select(DAYS.c.ngayDuongLich, DAYS.c.anChay)
                .where(DAYS.c.maHoSo == khoa)
                .order_by(DAYS.c.ngayDuongLich)
            )
            .mappings()
            .all()
        ):
            ket_qua["ngayAnChay" if ngay["anChay"] else "ngayKhongAnChay"].append(
                ngay["ngayDuongLich"].isoformat()
            )
        dung_cu = DichVuHoSo.lay_bang("DungCu")
        ket_qua["dungCu"] = [
            dict(r)
            for r in ket_noi.execute(
                sa.select(dung_cu.c.maDungCu, dung_cu.c.tenDungCu)
                .join(TOOLS, TOOLS.c.maDungCu == dung_cu.c.maDungCu)
                .where(TOOLS.c.maHoSo == khoa)
                .order_by(dung_cu.c.maDungCu)
            ).mappings()
        ]
        ing = DichVuHoSo.lay_bang("NguyenLieu")
        for r in ket_noi.execute(
            sa.select(
                ing.c.maNguyenLieu, ing.c.tenNguyenLieu, ing.c.trangThai, AVOID.c.loaiCanTranh
            )
            .join(AVOID, AVOID.c.maNguyenLieu == ing.c.maNguyenLieu)
            .where(AVOID.c.maHoSo == khoa)
            .order_by(ing.c.maNguyenLieu)
        ).mappings():
            ket_qua["diUng" if r["loaiCanTranh"] == "DI_UNG" else "khongMuonAn"].append(
                {k: r[k] for k in ("maNguyenLieu", "tenNguyenLieu", "trangThai")}
            )
        ket_qua["complete"] = bool(
            ket_qua["nganSachTuan"] and ket_qua["cheDoAn"] and ket_qua["dungCu"]
        )
        return ket_qua

    def khoa_ho_so(self, ma_tai_khoan):
        ket_noi = self.ket_noi
        # One account lock serializes first-save creation and per-field writes without overwriting peers.
        ket_noi.execute(
            sa.select(ACCOUNT.c.maTaiKhoan)
            .where(ACCOUNT.c.maTaiKhoan == ma_tai_khoan)
            .with_hint(ACCOUNT, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        ).one()
        khoa = ket_noi.execute(
            sa.select(PROFILE.c.maHoSo).where(PROFILE.c.maTaiKhoan == ma_tai_khoan)
        ).scalar_one_or_none()
        if khoa is None:
            khoa = ket_noi.execute(
                PROFILE.insert().values(maTaiKhoan=ma_tai_khoan, nganSachTuan=None, cheDoAn=None)
            ).inserted_primary_key[0]
        return khoa

    def kiem_tra_danh_sach_ma(self, ten, khoa, ids):
        ket_noi = self.ket_noi
        if len(ids) != len(set(ids)):
            raise AuthError(
                422, "DUPLICATE_SELECTION", "Danh sách có mục trùng lặp. Vui lòng kiểm tra lại."
            )
        if ids:
            obj = DichVuHoSo.lay_bang(ten)
            tim_thay = set(
                ket_noi.execute(sa.select(obj.c[khoa]).where(obj.c[khoa].in_(ids))).scalars()
            )
            if tim_thay != set(ids):
                raise AuthError(
                    422,
                    "INVALID_SELECTION",
                    "Danh sách đã thay đổi hoặc có mục không hợp lệ. Vui lòng tải lại.",
                )

    def luu(self, ma_tai_khoan, loai, du_lieu_gui):
        ket_noi = self.ket_noi
        khoa = self.khoa_ho_so(ma_tai_khoan)
        if loai == "budget":
            cac_gia_tri = {"nganSachTuan": du_lieu_gui["nganSachTuan"]}
            if du_lieu_gui.get("soNguoiAn") is not None:
                cac_gia_tri["soNguoiAn"] = du_lieu_gui["soNguoiAn"]
            ket_noi.execute(PROFILE.update().where(PROFILE.c.maHoSo == khoa).values(**cac_gia_tri))
        elif loai == "tools":
            ids = du_lieu_gui["dungCu"]
            self.kiem_tra_danh_sach_ma("DungCu", "maDungCu", ids)
            ket_noi.execute(TOOLS.delete().where(TOOLS.c.maHoSo == khoa))
            if ids:
                ket_noi.execute(
                    TOOLS.insert().values(
                        [{"maHoSo": khoa, "maDungCu": gia_tri} for gia_tri in ids]
                    )
                )
        elif loai == "diet":
            cac_ngay = (
                du_lieu_gui["ngayAnChay"] if du_lieu_gui["cheDoAn"] == "CHAY_LINH_HOAT" else []
            )
            excluded = (
                du_lieu_gui.get("ngayKhongAnChay", [])
                if du_lieu_gui["cheDoAn"] == "CHAY_LINH_HOAT"
                else []
            )
            if set(cac_ngay) & set(excluded):
                raise AuthError(
                    422, "CONFLICTING_DAYS", "Một ngày không thể vừa chọn vừa bỏ ăn chay."
                )
            ket_noi.execute(
                PROFILE.update()
                .where(PROFILE.c.maHoSo == khoa)
                .values(cheDoAn=du_lieu_gui["cheDoAn"])
            )
            ket_noi.execute(DAYS.delete().where(DAYS.c.maHoSo == khoa))
            day_rows = [
                {"maHoSo": khoa, "ngayDuongLich": ngay, "anChay": True}
                for ngay in sorted(set(cac_ngay))
            ] + [
                {"maHoSo": khoa, "ngayDuongLich": ngay, "anChay": False}
                for ngay in sorted(set(excluded))
            ]
            if day_rows:
                ket_noi.execute(DAYS.insert().values(day_rows))
        elif loai == "avoid":
            for nhom in ("diUng", "khongMuonAn"):
                self.kiem_tra_danh_sach_ma("NguyenLieu", "maNguyenLieu", du_lieu_gui[nhom])
            ket_noi.execute(AVOID.delete().where(AVOID.c.maHoSo == khoa))
            avoid_rows = [
                {"maHoSo": khoa, "maNguyenLieu": gia_tri, "loaiCanTranh": nhan}
                for nhom, nhan in (("diUng", "DI_UNG"), ("khongMuonAn", "KHONG_MUON_AN"))
                for gia_tri in du_lieu_gui[nhom]
            ]
            if avoid_rows:
                ket_noi.execute(AVOID.insert().values(avoid_rows))
        elif loai == "nutrition":
            vals = {
                "mucTieuDinhDuong": du_lieu_gui.get("mucTieuDinhDuong"),
                "mucTieuCaloNgay": du_lieu_gui.get("mucTieuCaloNgay"),
            }
            if du_lieu_gui.get("doiTuongSuDung"):
                vals["doiTuongSuDung"] = du_lieu_gui["doiTuongSuDung"]
            if du_lieu_gui.get("cheDoSucKhoe"):
                vals["cheDoSucKhoe"] = du_lieu_gui["cheDoSucKhoe"]
            ket_noi.execute(
                PROFILE.update().where(PROFILE.c.maHoSo == khoa).values(**vals)
            )
        return self.lay_hien_tai(ma_tai_khoan)
