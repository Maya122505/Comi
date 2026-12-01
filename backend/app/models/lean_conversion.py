"""Pure, loss-aware conversion from approved 0006 to user-approved lean 0007."""

import unicodedata
from collections import defaultdict
from decimal import Decimal


def canonical_name(value):
    return unicodedata.normalize(
        "NFC", " ".join(unicodedata.normalize("NFC", value).split()).casefold()
    )


def convert_records(old, manifest):
    codes = {r["maNguyenLieu"]: r["maNghiepVu"] for r in old["NguyenLieu"]}
    if len(set(codes.values())) != len(codes):
        raise ValueError("Ingredient code mapping is not unique")
    ingredients = {r["maNguyenLieu"]: r for r in old["NguyenLieu"]}
    allocation = {r["maBuaAn"]: r for r in old["BuaTrongDot"]}
    items = {r["maMonTrongBua"]: r for r in old["MonTrongBua"]}
    if any(r["soLuongPhan"] != 1 for r in items.values()):
        raise ValueError("Non-single-portion history requires review")
    if len({(r["maBuaAn"], r["maPhienBan"]) for r in items.values()}) != len(items):
        raise ValueError("Duplicate meal/version links require review")
    source_costs = defaultdict(Decimal)
    for leaf in old["NguyenLieuKeHoach"]:
        item = items[leaf["maMonTrongBua"]]
        if item["maBuaAn"] in allocation:
            source_costs[(allocation[item["maBuaAn"]]["maDotMua"], leaf["maNguyenLieu"])] += leaf[
                "thanhTienChot"
            ]
    if set(source_costs) != {(r["maDotMua"], r["maNguyenLieu"]) for r in old["NguyenLieuDot"]}:
        raise ValueError("Checklist/source membership mismatch")
    if any(
        source_costs[(r["maDotMua"], r["maNguyenLieu"])] != r["thanhTienDuKien"]
        for r in old["NguyenLieuDot"]
    ):
        raise ValueError("Frozen batch costs do not match source lines")
    result = {}
    for spec in manifest["tables"]:
        name = spec["name"]
        rows = []
        line_numbers = defaultdict(int)
        original = old[name]
        if name == "DeXuatThanhPhan":
            original = sorted(original, key=lambda r: (r["maDeXuat"], r["maThanhPhanDX"]))
        for source in original:
            row = dict(source)
            if name == "TaiKhoan":
                row["email"] = row["email"].strip().lower()
            if name == "NguyenLieu":
                row["maNguyenLieu"] = codes[source["maNguyenLieu"]]
                row["tenNguyenLieu"] = canonical_name(row["tenNguyenLieu"])
            elif "maNguyenLieu" in row:
                row["maNguyenLieu"] = codes[row["maNguyenLieu"]]
            if name == "BuaAn":
                link = allocation.get(row["maBuaAn"])
                if link and link["maThucDon"] != row["maThucDon"]:
                    raise ValueError("Cross-plan allocation")
                row["maDotMua"] = link["maDotMua"] if link else None
            if name == "NguyenLieuKeHoach":
                item = items[row["maMonTrongBua"]]
                row["maBuaAn"], row["maPhienBan"] = item["maBuaAn"], item["maPhienBan"]
            if name == "DeXuatThanhPhan":
                line_numbers[row["maDeXuat"]] += 1
                row["soDong"] = line_numbers[row["maDeXuat"]]
                selected = row["maNguyenLieuDaChon"]
                row["tenNguyenLieuDeXuat"] = (
                    ingredients[selected]["tenNguyenLieu"]
                    if selected is not None
                    else row["tenNguyenLieuMoi"]
                )
                row["donViDeXuat"] = (
                    row["kyHieuDonViDaChon"] if selected is not None else row["tenDonViDeXuat"]
                )
                if not row["tenNguyenLieuDeXuat"] or not row["donViDeXuat"]:
                    raise ValueError("Incomplete raw proposal source")
            rows.append({c["name"]: row[c["name"]] for c in spec["columns"]})
        result[name] = rows
    for name, key in [("TaiKhoan", "email"), ("NguyenLieu", "tenNguyenLieu")]:
        if len({r[key] for r in result[name]}) != len(result[name]):
            raise ValueError("Canonical duplicate requires review: " + name)
    if sum(r["thanhTienChot"] for r in old["NguyenLieuKeHoach"]) != sum(
        r["thanhTienChot"] for r in result["NguyenLieuKeHoach"]
    ):
        raise ValueError("Historical cost changed")
    return result
