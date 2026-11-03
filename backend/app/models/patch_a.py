"""Approved patch A metadata delta. Frozen RC1 manifests remain unchanged."""

from copy import deepcopy

QUANTITY_CHECK = """(maDonViChot IS NULL AND kyHieuDonViChot IS NULL AND soLuongCanMua IS NULL)
OR (maDonViChot IS NOT NULL AND kyHieuDonViChot IS NOT NULL
AND soLuongCanMua IS NOT NULL AND soLuongCanMua > 0)"""
PRICE_CHECK = """donGiaDuKien IS NULL OR
(donGiaDuKien IS NOT NULL AND donGiaDuKien > 0 AND soLuongCanMua IS NOT NULL)"""


def apply_patch_a(baseline):
    result = deepcopy(baseline)
    table = next(t for t in result["tables"] if t["name"] == "NguyenLieuDot")
    for column in table["columns"]:
        if column["name"] in {"maDonViChot", "kyHieuDonViChot", "soLuongCanMua"}:
            column["nullable"] = True
    for check in table["check_constraints_candidate"]:
        if check["name"] == "CK_NLDeMua_Operands":
            check["predicate"] = PRICE_CHECK
    table["check_constraints_candidate"].append(
        {"name": "CK_NLDeMua_QuantitySummary", "predicate": QUANTITY_CHECK}
    )
    return result
