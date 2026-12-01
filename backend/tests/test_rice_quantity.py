from decimal import Decimal

import pytest

from backend.app.services.db_integrity import frozen_line_cost
from backend.app.services.rice_quantity import grams_for_meal


@pytest.mark.parametrize(("tins", "grams"), [("0.5", "125"), ("1", "250"), ("1.5", "375")])
def test_group_amount_is_not_multiplied(tins, grams):
    assert grams_for_meal(tins) == Decimal(grams)


@pytest.mark.parametrize(
    "value", [True, False, 0, -1, "NaN", "Infinity", "", None, 0.5, "0.0000001", "1000000000000"]
)
def test_invalid_or_unrepresentable_amount(value):
    with pytest.raises(ValueError):
        grams_for_meal(value)


def test_cost_uses_existing_line_rounding():
    # Synthetic price used only in this unit test, not a catalog price.
    assert frozen_line_cost(grams_for_meal("0.5"), Decimal("20000"), Decimal("1000")) == 2500
