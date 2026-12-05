"""Approximation policy does not turn absent data into fabricated quantities."""

from decimal import Decimal

import pytest

from scripts.recipe_quantity_estimates import estimate_quantity


@pytest.mark.parametrize(
    "amount,servings,expected",
    [
        ("1/3", 4, "0.083"),
        ("5/4", 4, "0.313"),
        ("1/2", 4, "0.125"),
        ("300", 4, "75.000"),
        ("1/3", 3, "0.111"),
    ],
)
def test_known_amount_can_be_approximated(amount, servings, expected):
    assert estimate_quantity(amount, servings)["quantity_for_storage"] == expected


def test_explicit_liquid_volume_factor_applied_once():
    q = estimate_quantity("1/3", 4, "5")
    assert q["single_serving_exact"] == "5/12"
    assert q["quantity_for_storage"] == "0.417"


@pytest.mark.parametrize(
    "amount",
    [
        "một ít",
        "vừa đủ",
        "",
        "0",
        "-1",
        "1/0",
        "0.0001",
        "999999999999999.9999",
        "1000000000000000",
    ],
)
def test_missing_zero_or_unstorable_amount_is_never_filled_or_clamped(amount):
    with pytest.raises(ValueError):
        estimate_quantity(amount, 1)


@pytest.mark.parametrize("servings", [0, -1, None, True, 1.5, "4"])
def test_yield_not_guessed(servings):
    with pytest.raises(ValueError):
        estimate_quantity("1", servings)


def test_binary_float_input_rejected():
    with pytest.raises(ValueError):
        estimate_quantity(0.1, 1)


def test_rounding_error_is_visible():
    q = estimate_quantity("1/3", 4)
    assert q["approximate"]
    assert q["rounding_delta_exact"] == "-1/3000"
    assert Decimal(q["rounding_relative_percent"]) == Decimal("-0.4")


def test_exact_metric_conversion_is_not_called_approximate():
    assert not estimate_quantity("1", 4, "1000")["approximate"]
    assert estimate_quantity("1", 4, "30", factor_is_estimate=True)["approximate"]
