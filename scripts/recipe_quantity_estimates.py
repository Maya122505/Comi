"""Approximate quantities for catalog preparation, never modify live recipes.

User approved approximate conversion on 2026-11-06. Missing amounts remain
missing. This module does not infer a spoon's mass or invent recipe amounts.
"""

from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction


def estimate_quantity(amount: str, servings: int, factor: str = "1", *, factor_is_estimate=False) -> dict:
    if type(servings) is not int or servings < 1:
        raise ValueError("A positive source serving count is required")
    if not isinstance(amount, str) or not isinstance(factor, str):
        raise ValueError("Use decimal/fraction strings, never binary float inputs")
    try:
        source = Fraction(amount)
        conversion = Fraction(factor)
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("A numeric amount and an explicit factor are required") from exc
    exact = source * conversion / servings
    if source <= 0 or conversion <= 0:
        raise ValueError("Amount and conversion factor must be positive")
    with localcontext() as ctx:
        ctx.prec = 80
        numeric = Decimal(exact.numerator) / Decimal(exact.denominator)
        if numeric >= Decimal("1000000000000000"):
            raise ValueError("Quantity exceeds NUMERIC(18,3)")
        rounded = numeric.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        if rounded == 0 or rounded >= Decimal("1000000000000000"):
            raise ValueError("Rounded quantity cannot be stored; do not replace by zero or clamp")
        delta = Fraction(rounded) - exact
        return {
            "source_amount_exact": str(source),
            "source_servings": servings,
            "conversion_factor": str(conversion),
            "single_serving_exact": str(exact),
            "quantity_for_storage": format(rounded, ".3f"),
            "approximate": delta != 0 or factor_is_estimate,
            "rounding_delta_exact": str(delta),
            "rounding_relative_percent": str(Decimal(delta.numerator) / Decimal(delta.denominator) / numeric * 100),
            "rounding": "HALF_UP_0.001_FOR_CATALOG_PREPARATION",
            "scope": "Preparation only; factor evidence and ingredient mapping require review",
        }
