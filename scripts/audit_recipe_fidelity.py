"""Read-only recipe-content audit; does not certify cooking correctness."""

import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def key(value):
    return unicodedata.normalize("NFC", value).casefold().strip()


def main():
    from backend.app.development_db import development_engine
    from scripts.build_reference_catalog import METHODS

    sources = json.loads((ROOT / ".tmp/catalog-sources/recipes.json").read_text(encoding="utf-8"))
    by_url = {row["url"]: row for row in sources}
    seed = json.loads((ROOT / "docs/05-data/reference-catalog.json").read_text(encoding="utf-8"))
    seeded = {key(row["name"]): row for row in seed["recipes"]}
    engine = development_engine()
    with engine.connect() as cn:
        assert cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() == "Comi_Development"
        versions = [
            dict(r)
            for r in cn.exec_driver_sql(
                "SELECT m.maMon,m.trangThai,v.maPhienBan,v.tenMon,v.loaiChayMan,v.loaiMon,v.huongDanCheBien FROM dbo.MonAn m JOIN dbo.PhienBanMon v ON v.maMon=m.maMon WHERE v.trangThaiPhienBan=N'HIEU_LUC' ORDER BY m.maMon"
            )
            .mappings()
            .all()
        ]
        ingredients = [
            dict(r)
            for r in cn.exec_driver_sql(
                "SELECT c.maPhienBan,c.maNguyenLieu,n.tenNguyenLieu,c.soLuong,d.kyHieu FROM dbo.CongThucNguyenLieu c JOIN dbo.NguyenLieu n ON n.maNguyenLieu=c.maNguyenLieu JOIN dbo.DonVi d ON d.maDonVi=c.maDonVi"
            )
            .mappings()
            .all()
        ]
        references = Counter(
            r[0] for r in cn.exec_driver_sql("SELECT maPhienBan FROM dbo.MonTrongBua").all()
        )
        revision = cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
    engine.dispose()
    report = []
    methods = Counter()
    for row in versions:
        text = row.pop("huongDanCheBien")
        row["instructions_sha256"] = hashlib.sha256(text.encode()).hexdigest()
        row["current_instructions"] = text
        row["ingredients"] = [r for r in ingredients if r["maPhienBan"] == row["maPhienBan"]]
        row["historical_meal_links"] = references[row["maPhienBan"]]
        found = [name for name, (_, template) in METHODS.items() if template in text]
        methods.update(found)
        row["generic_template_matches"] = found
        urls = re.findall(r"https?://[^\s]+", text)
        row["source_urls"] = urls
        known = next((by_url[u] for u in urls if u in by_url), None)
        row["cached_source_available"] = known is not None
        if known:
            recipe = known["recipe"]
            row["source_facts"] = {
                "url": known["url"],
                "page_sha256": known["page_sha256"],
                "name": recipe.get("name"),
                "yield": recipe.get("recipeYield"),
                "ingredients": recipe.get("recipeIngredient", []),
                "video": recipe.get("video", {}).get("contentUrl"),
            }
        old = seeded.get(key(row["tenMon"]))
        row["legacy_adaptation"] = old.get("adaptation") if old else None
        row["status"] = "NOT_VERIFIED_FOR_USER_USE" if found or old else "REQUIRES_MANUAL_REVIEW"
        report.append(row)
    result = {
        "revision": revision,
        "read_only": True,
        "current_versions": len(report),
        "generic_template_versions": sum(bool(r["generic_template_matches"]) for r in report),
        "cached_source_versions": sum(r["cached_source_available"] for r in report),
        "historically_referenced_current_versions": sum(
            r["historical_meal_links"] > 0 for r in report
        ),
        "templates": dict(methods),
        "meaning": "Generic templates and generated amounts are not proof of faithful source recipes. Source ingredient comparisons need individual review; no automatic certification.",
        "recipes": report,
    }
    out = ROOT / "docs/05-data/recipe-fidelity-audit-20261106.json"
    out.write_text(json.dumps(result, ensure_ascii=False, default=str, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "recipes"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
