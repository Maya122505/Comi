"""Đọc và lưu đánh giá; router chịu trách nhiệm kiểm tra phiên và vai trò."""

import datetime as dt

import sqlalchemy as sa

from backend.app.models import metadata
from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon

BANG_DANH_GIA = metadata.tables["dbo.DanhGiaUngDung"]


class DichVuDanhGia:
    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    def lay_cua_tai_khoan(self, ma_tai_khoan):
        truy_van = sa.select(BANG_DANH_GIA.c.soSao, BANG_DANH_GIA.c.noiDung).where(
            BANG_DANH_GIA.c.maTaiKhoan == ma_tai_khoan
        )
        dong = self.ket_noi.execute(truy_van).mappings().one_or_none()
        return {"review": dict(dong) if dong else None}

    def luu(self, ma_tai_khoan, so_sao, noi_dung):
        # Khóa cùng tài khoản để hai lần lưu đồng thời không cùng tạo bản ghi mới.
        DichVuThucDon(self.ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        danh_gia = {"soSao": so_sao, "noiDung": (noi_dung or "").strip() or None}
        gia_tri = danh_gia | {"ngayCapNhat": dt.datetime.now(dt.UTC).replace(tzinfo=None)}
        da_co = self.ket_noi.scalar(
            sa.select(BANG_DANH_GIA.c.maTaiKhoan).where(BANG_DANH_GIA.c.maTaiKhoan == ma_tai_khoan)
        )
        if da_co is None:
            lenh_luu = BANG_DANH_GIA.insert().values(maTaiKhoan=ma_tai_khoan, **gia_tri)
        else:
            lenh_luu = (
                BANG_DANH_GIA.update()
                .where(BANG_DANH_GIA.c.maTaiKhoan == ma_tai_khoan)
                .values(**gia_tri)
            )
        self.ket_noi.execute(lenh_luu)
        return {"review": danh_gia}

    def lay_danh_sach(self, vi_tri_bat_dau):
        # Lấy thêm một dòng để xác định có trang sau, không lộ mã người đánh giá.
        truy_van = (
            sa.select(BANG_DANH_GIA.c.soSao, BANG_DANH_GIA.c.noiDung, BANG_DANH_GIA.c.ngayCapNhat)
            .order_by(BANG_DANH_GIA.c.ngayCapNhat.desc(), BANG_DANH_GIA.c.maTaiKhoan.desc())
            .offset(vi_tri_bat_dau)
            .limit(26)
        )
        cac_dong = self.ket_noi.execute(truy_van).mappings().all()
        cac_danh_gia = [
            dict(dong) | {"ngayCapNhat": dong.ngayCapNhat.replace(tzinfo=dt.UTC).isoformat()}
            for dong in cac_dong[:25]
        ]
        return {
            "items": cac_danh_gia,
            "nextOffset": vi_tri_bat_dau + 25 if len(cac_dong) > 25 else None,
        }
