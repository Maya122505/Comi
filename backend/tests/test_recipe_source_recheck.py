"""Protect research screening against quantity and metadata false positives."""

from fractions import Fraction

from scripts.recheck_recipe_source_content import VAGUE, Page, key, rational, scan


def test_one_twelfth_is_not_representable_without_rounding():
    q = scan("1/3 muỗng cà phê tiêu", 4)[0]
    assert q["single_serving_exact"] == "1/12"
    assert not q["fits_decimal_18_3_in_same_unit"]


def test_quarter_teaspoon_for_four_is_also_not_exact_at_scale_three():
    q = scan("1/4 muỗng cà phê bột ngọt", 4)[0]
    assert q["single_serving_exact"] == "1/16"
    assert not q["fits_decimal_18_3_in_same_unit"]


def test_half_tablespoon_for_four_fits_exactly():
    q = scan("1/2 muỗng canh nước mắm", 4)[0]
    assert q["single_serving_exact"] == "1/8"
    assert q["fits_decimal_18_3_in_same_unit"]


def test_decimal_comma_is_not_truncated():
    q = scan("1,2 lít nước", 4)[0]
    assert q["single_serving_exact"] == "3/10"
    assert q["fits_decimal_18_3_in_same_unit"]


def test_non_quantities_are_not_ingredient_measurements():
    assert not scan("rượu vang 1 ít; 4cm; 2 phút; 1/2 thịt cua", 4)
    assert VAGUE.search("rượu vang 1 ít")


def test_publisher_spoon_symbols_keep_case():
    q = scan("1M dầu và 2m đường", 4)
    assert [x["unit"] for x in q] == ["M", "m"]
    assert [x["single_serving_exact"] for x in q] == ["1/4", "1/2"]


def test_source_mass_equivalence_is_not_a_universal_spoon_conversion():
    q = scan("Nước mắm 3g (1m)", 4)
    assert [x["unit"] for x in q] == ["g", "m"]
    assert [x["single_serving_exact"] for x in q] == ["3/4", "1/4"]
    # Scanner exposes both source statements, never writes a global factor.
    assert all("conversion_factor" not in x for x in q)


def test_unknown_yield_never_passes_precision_check():
    q = scan("100g thịt", None)[0]
    assert q["single_serving_exact"] is None
    assert not q["fits_decimal_18_3_in_same_unit"]


def test_bound_of_numeric_18_3_is_exclusive():
    assert not scan("1000000000000000g", 1)[0]["fits_decimal_18_3_in_same_unit"]


def test_mixed_fraction_is_exact():
    assert rational("1 1/2") == Fraction(3, 2)
    assert scan("1 1/2 chén", 2)[0]["single_serving_exact"] == "3/4"


def test_visible_product_line_is_retained_and_script_is_excluded():
    page = Page(
        '<script>fake sugar</script><div id="tab-muong"><ul><li>Tôm 200g</li><li class="giavi"><a>Bột ngọt</a></li></ul><input></div>'
    )
    node = next(n for n in page.root.walk() if n.attrs.get("id") == "tab-muong")
    assert "Bột ngọt" in node.text()
    assert "fake sugar" not in page.root.text()


def test_normalization_preserves_vietnamese_accents():
    assert key("  MỒNG\tTƠI ") == key("Mồng tơi")
    assert key("Cá") != key("Ca")
