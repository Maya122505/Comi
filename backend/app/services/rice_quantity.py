"""Approved display convention: one level condensed-milk tin is estimated at 250g."""

from decimal import Decimal, InvalidOperation, localcontext

GRAMS_PER_TIN = Decimal("250")
TIN_HINT = "1 lon sữa đặc Ông Thọ loại 380g, đong ngang miệng ≈ 250g gạo."


def grams_for_meal(tins):
    """Total rice for the meal/group; do not multiply again by people count."""
    if isinstance(tins, (bool, float)):
        raise ValueError("Rice quantity must be an exact decimal")
    try:
        value = Decimal(tins)
        if not value.is_finite() or value <= 0 or value >= Decimal("1000000000000"):
            raise ValueError("Invalid rice quantity")
        with localcontext() as ctx:
            ctx.prec = 38
            grams = value * GRAMS_PER_TIN
            if grams >= Decimal("1000000000000000") or grams != grams.quantize(Decimal("0.001")):
                raise ValueError("Rice quantity cannot be stored exactly")
            return grams
    except (InvalidOperation, TypeError) as error:
        raise ValueError("Invalid rice quantity") from error
