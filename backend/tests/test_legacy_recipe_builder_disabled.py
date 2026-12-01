import pytest

from scripts import build_reference_catalog


def test_synthetic_recipe_builder_cannot_regenerate_catalog():
    with pytest.raises(RuntimeError, match="Legacy synthetic recipe builder is disabled"):
        build_reference_catalog.main()
