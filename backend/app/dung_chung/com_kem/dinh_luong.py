"""Approved display convention: one level condensed-milk tin is estimated at 250g."""

from decimal import Decimal, InvalidOperation, localcontext

GRAMS_PER_TIN = Decimal("250")
TIN_HINT = "1 lon sữa đặc Ông Thọ loại 380g, đong ngang miệng ≈ 250g gạo."


class DinhLuongCom:
    """Nhóm xử lý com kem.

    Các method không giữ trạng thái giữa request. Kết nối SQL được truyền rõ
    ràng từ transaction của router; hàm tính toán thuần không tự ghi Database."""

    @staticmethod
    def so_gam_cho_bua(tins):
        """Total rice for the meal/group; do not multiply again by people count."""
        if isinstance(tins, (bool, float)):
            raise ValueError("Rice quantity must be an exact decimal")
        try:
            gia_tri = Decimal(tins)
            if not gia_tri.is_finite() or gia_tri <= 0 or gia_tri >= Decimal("1000000000000"):
                raise ValueError("Invalid rice quantity")
            with localcontext() as ngu_canh:
                ngu_canh.prec = 38
                grams = gia_tri * GRAMS_PER_TIN
                if grams >= Decimal("1000000000000000") or grams != grams.quantize(
                    Decimal("0.001")
                ):
                    raise ValueError("Rice quantity cannot be stored exactly")
                return grams
        except (InvalidOperation, TypeError) as loi:
            raise ValueError("Invalid rice quantity") from loi
