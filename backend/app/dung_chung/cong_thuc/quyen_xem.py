"""Visibility is independent of moderation status; never trust a client owner ID."""

import sqlalchemy as sa

from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo


class QuyenXemMonAn:
    """Nhóm xử lý cong thuc.

    Các method không giữ trạng thái giữa request. Kết nối SQL được truyền rõ
    ràng từ transaction của router; hàm tính toán thuần không tự ghi Database."""

    @staticmethod
    def dieu_kien_duoc_xem(mon_an, ma_tai_khoan):
        nguon = DichVuHoSo.lay_bang("DeXuatMon")
        own = sa.exists(
            sa.select(nguon.c.maDeXuat).where(
                nguon.c.maDeXuat == mon_an.c.maDeXuatNguon, nguon.c.maNguoiGui == ma_tai_khoan
            )
        )
        return sa.or_(
            mon_an.c.trangThai == "CONG_KHAI", sa.and_(mon_an.c.trangThai == "RIENG_TU", own)
        )
