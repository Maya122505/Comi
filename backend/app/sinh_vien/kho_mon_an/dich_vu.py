"""Approved OQ14: browse public/current recipes without personal profile filtering."""

import math
import unicodedata

import sqlalchemy as sa

from backend.app.dung_chung.com_kem import com_kem as rice_side
from backend.app.dung_chung.cong_thuc import quyen_xem as private_recipes
from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo

PAGE_SIZE = 21
SEARCH_SCAN_SIZE = 500


class DichVuKhoMonAn:
    """Xử lý DichVuKhoMonAn.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    def lay_danh_sach(self, ma_tai_khoan, q="", page=1):
        ket_noi = self.ket_noi
        d, v = (DichVuHoSo.lay_bang("MonAn"), DichVuHoSo.lay_bang("PhienBanMon"))
        base = (
            sa.select(
                d.c.maMon,
                v.c.maPhienBan,
                v.c.tenMon,
                v.c.loaiChayMan,
                v.c.loaiMon,
                v.c.duongDanAnh,
                d.c.trangThai,
            )
            .join(v, v.c.maMon == d.c.maMon)
            .where(
                private_recipes.QuyenXemMonAn.dieu_kien_duoc_xem(d, ma_tai_khoan),
                v.c.trangThaiPhienBan == "HIEU_LUC",
            )
        )
        rice_ids = [r["maMon"] for r in rice_side.ComKem.danh_sach_ma()]
        if rice_ids:
            base = base.where(d.c.maMon.not_in(rice_ids))
        khoa = unicodedata.normalize("NFC", q).casefold().strip()
        if not khoa:
            sub = base.subquery()
            tong = ket_noi.execute(sa.select(sa.func.count()).select_from(sub)).scalar() or 0
            cac_dong = (
                ket_noi.execute(
                    base.order_by(d.c.maMon).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE + 1)
                )
                .mappings()
                .all()
            )
            has_more = len(cac_dong) > PAGE_SIZE
            cac_dong = cac_dong[:PAGE_SIZE]
        else:
            all_rows = ket_noi.execute(base.order_by(d.c.maMon)).mappings().all()
            matched = [
                r for r in all_rows if khoa in unicodedata.normalize("NFC", r["tenMon"]).casefold()
            ]
            tong = len(matched)
            ngay_bat_dau = (page - 1) * PAGE_SIZE
            cac_dong = matched[ngay_bat_dau : ngay_bat_dau + PAGE_SIZE]
            has_more = ngay_bat_dau + PAGE_SIZE < tong
        cac_muc = [dict(dong) for dong in cac_dong]
        total_pages = math.ceil(tong / PAGE_SIZE) if tong > 0 else 1
        return dict(
            items=cac_muc,
            page=page,
            pageSize=PAGE_SIZE,
            hasMore=has_more,
            total=tong,
            totalPages=total_pages,
        )

    def lay_chi_tiet(self, ma_tai_khoan, identity):
        ket_noi = self.ket_noi
        if rice_side.ComKem.la_mon_com(identity):
            raise auth.AuthError(
                404, "CATALOG_DISH_UNAVAILABLE", "Phần cơm được chọn tại màn hình lập thực đơn."
            )
        d, v = (DichVuHoSo.lay_bang("MonAn"), DichVuHoSo.lay_bang("PhienBanMon"))
        parent = ket_noi.execute(
            sa.select(d.c.maMon)
            .where(
                d.c.maMon == identity,
                private_recipes.QuyenXemMonAn.dieu_kien_duoc_xem(d, ma_tai_khoan),
            )
            .with_hint(d, "WITH (HOLDLOCK)", dialect_name="mssql")
        ).first()
        if parent is None:
            raise auth.AuthError(
                404,
                "CATALOG_DISH_UNAVAILABLE",
                "Món không còn trong kho đang phục vụ. Vui lòng tải lại danh sách.",
            )
        dong = (
            ket_noi.execute(
                sa.select(v).where(v.c.maMon == identity, v.c.trangThaiPhienBan == "HIEU_LUC")
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise auth.AuthError(
                409,
                "CATALOG_VERSION_MISSING",
                "Món thiếu công thức hiện hành. Vui lòng thử lại sau.",
            )
        cong_thuc, ing, don_vi = (
            DichVuHoSo.lay_bang("CongThucNguyenLieu"),
            DichVuHoSo.lay_bang("NguyenLieu"),
            DichVuHoSo.lay_bang("DonVi"),
        )
        cac_nguyen_lieu = [
            dict(
                tenNguyenLieu=r["tenNguyenLieu"],
                soLuong=str(r["soLuong"]),
                donVi=r["kyHieu"],
                duongDanAnh=r["duongDanAnh"],
            )
            for r in ket_noi.execute(
                sa.select(
                    ing.c.tenNguyenLieu, ing.c.duongDanAnh, cong_thuc.c.soLuong, don_vi.c.kyHieu
                )
                .select_from(
                    cong_thuc.join(ing, ing.c.maNguyenLieu == cong_thuc.c.maNguyenLieu).join(
                        don_vi, don_vi.c.maDonVi == cong_thuc.c.maDonVi
                    )
                )
                .where(cong_thuc.c.maPhienBan == dong["maPhienBan"])
                .order_by(cong_thuc.c.maNguyenLieu)
            ).mappings()
        ]
        cac_dung_cu = list(
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("MonDungCu").c.tenDungCuChot)
                .where(DichVuHoSo.lay_bang("MonDungCu").c.maPhienBan == dong["maPhienBan"])
                .order_by(DichVuHoSo.lay_bang("MonDungCu").c.maDungCu)
            ).scalars()
        )
        cac_bua_an = list(
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("BuaPhuHop").c.loaiBua).where(
                    DichVuHoSo.lay_bang("BuaPhuHop").c.maPhienBan == dong["maPhienBan"]
                )
            ).scalars()
        )
        if not cac_nguyen_lieu or not cac_dung_cu or (not cac_bua_an):
            raise auth.AuthError(
                409,
                "CATALOG_RECIPE_INCOMPLETE",
                "Công thức hiện hành thiếu dữ liệu. Vui lòng thử lại sau.",
            )
        return dict(
            maMon=identity,
            maPhienBan=dong["maPhienBan"],
            tenMon=dong["tenMon"],
            loaiChayMan=dong["loaiChayMan"],
            loaiMon=dong["loaiMon"],
            duongDanAnh=dong["duongDanAnh"],
            **NoiDungCongThuc.cac_truong(dong),
            buaAn=cac_bua_an,
            ingredients=cac_nguyen_lieu,
            tools=cac_dung_cu,
        )
