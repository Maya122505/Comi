"""Audit all catalog intake artifacts and capture read-only development DB evidence.

Run before/after separately around tests. Never migrate, seed, clean up, or expose
account contents; data preservation evidence contains counts and hashes only.
"""

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf8"))


def digest(rows):
    serialized = sorted(json.dumps(dict(r), ensure_ascii=False, sort_keys=True, default=str) for r in rows)
    return {"rows": len(serialized), "sha256": hashlib.sha256("\n".join(serialized).encode()).hexdigest()}


def key(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def main():
    import sqlalchemy as sa

    from backend.app.development_db import development_engine
    from backend.app.models import metadata

    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=["before", "after"], required=True)
    parser.add_argument("--evidence-dir", required=True)
    args = parser.parse_args()
    out = Path(args.evidence_dir).resolve()
    assert out.is_relative_to((ROOT / "docs/04-testing").resolve())
    out.mkdir(parents=True, exist_ok=True)
    destination = out / f"{args.phase}.json"
    assert not destination.exists(), "Preserve existing evidence; choose a new run directory"
    engine = development_engine()
    with engine.connect() as cn:
        assert cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() == "Comi_Development"
        revision = cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
        tables = {t.name: digest(cn.execute(sa.select(t)).mappings().all()) for t in metadata.sorted_tables}
        all_columns = cn.exec_driver_sql("SELECT TABLE_NAME,COLUMN_NAME,DATA_TYPE,IS_NULLABLE,NUMERIC_PRECISION,NUMERIC_SCALE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='dbo' AND TABLE_NAME<>'alembic_version' ORDER BY TABLE_NAME,ORDINAL_POSITION").mappings().all()
        business_names = set(tables)
        columns = [r for r in all_columns if r["TABLE_NAME"] in business_names]
        ancillary_columns = [dict(r) for r in all_columns if r["TABLE_NAME"] not in business_names]
        ancillary_hashes = {}
        if any(r["TABLE_NAME"] == "sysdiagrams" for r in ancillary_columns):
            ancillary_hashes["sysdiagrams"] = digest(cn.exec_driver_sql("SELECT * FROM dbo.sysdiagrams").mappings().all())
        checks = cn.exec_driver_sql("SELECT name,definition,is_disabled,is_not_trusted FROM sys.check_constraints ORDER BY name").mappings().all()
        fks = cn.exec_driver_sql("SELECT name,is_disabled,is_not_trusted,delete_referential_action,update_referential_action FROM sys.foreign_keys ORDER BY name").mappings().all()
        indexes = cn.exec_driver_sql("SELECT OBJECT_NAME(object_id) AS table_name,name,type,is_unique,is_primary_key,has_filter,filter_definition FROM sys.indexes WHERE object_id IN(SELECT object_id FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo')) AND name IS NOT NULL ORDER BY table_name,name").mappings().all()
        live_names = cn.exec_driver_sql("SELECT tenMon FROM dbo.PhienBanMon WHERE trangThaiPhienBan=N'HIEU_LUC'").scalars().all()
        live_unclassified = cn.exec_driver_sql("SELECT COUNT(*) FROM dbo.PhienBanMon WHERE trangThaiPhienBan=N'HIEU_LUC' AND loaiMon IS NULL").scalar_one()
    engine.dispose()
    schemas = {"columns": digest(columns), "checks": digest(checks), "foreign_keys": digest(fks), "indexes": digest(indexes)}
    files = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for parent in [ROOT / "alembic/versions", ROOT / "backend/app/models"] for p in parent.rglob("*") if p.is_file() and p.suffix in {".py", ".json"} and "__pycache__" not in p.parts}
    sources = read("docs/05-data/recipe-expansion-71-research.json")
    content = read("docs/05-data/recipe-expansion-71-content-recheck.json")
    extra = read("docs/05-data/recipe-new-source-cookbeo-20261106.json")
    prices = read("docs/05-data/recipe-price-candidates-20261106.json")
    bindings = read("docs/05-data/recipe-reviewed-price-bindings-20261106.json")
    quantities = read("docs/05-data/recipe-quantity-estimates-20261106.json")
    assert len(sources["recipes"]) == len(content["recipes"]) == len(quantities["recipes"])
    source_hashes = 0
    for r in sources["recipes"]:
        raw = (ROOT / ".tmp/recipe-expansion-20261106" / (r["page_sha256"] + ".html")).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == r["page_sha256"]
        source_hashes += 1
    raw_prices = {}
    for receipt in prices["receipts"]:
        raw = (ROOT / ".tmp/recipe-price-sources-20261106" / (receipt["sha256"] + ".html")).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == receipt["sha256"]
        page = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', raw.decode("utf8"), re.S)[1])
        raw_prices[receipt["url"]] = {p["sku"]: p for p in page["props"]["pageProps"]["serverProducts"]}
    by_sku = {p["sku"]: p for p in prices["products"]}
    assert len(by_sku) == len(prices["products"])
    for p in prices["products"]:
        original = raw_prices[p["listing_url"]][p["sku"]]
        assert p["name"] == original["name"] and p["sale_uom"] == original["uom"]
        assert Decimal(p["display_price_vnd"]) == Decimal(str(original["price"]["latestPrice"])) > 0
    for b in bindings["mappings"]:
        p = by_sku[b["sku"]]
        assert b["source_product"] == p["name"] and b["source_product_url"] == p["product_url"]
        assert Decimal(b["source_price_vnd"]) == Decimal(p["display_price_vnd"])
        expected = (Decimal(b["source_price_vnd"]) * 1000 / Decimal(b["pack_quantity_g"])).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
        assert expected == Decimal(b["price_per_kg_reference"])
    all_records = sources["recipes"] + extra["recipes"]
    all_keys = [key(r["name"]) for r in all_records]
    names_live = set(map(key, live_names))
    duplicates_live = [r["name"] for r in all_records if key(r["name"]) in names_live]
    assert len(set(all_keys)) == len(all_keys)
    assert not duplicates_live, "Candidate duplicates a current dish; do not seed duplicate"
    diagnostics = {
        "source_recipe_pages_hash_pass": source_hashes,
        "extra_cookbeo_records": len(extra["recipes"]),
        "unique_candidates": len(all_records),
        "duplicate_candidate_names": len(all_keys) - len(set(all_keys)),
        "duplicates_with_live_dishes": duplicates_live,
        "source_declared_yield_positive": sum(bool(re.fullmatch(r"[1-9]\d* người", str(r["source_yield"]))) for r in sources["recipes"]),
        "extra_yield_missing": [r["id"] for r in extra["recipes"] if not r["source_servings"]],
        "additional_candidates_diet_unclassified": [r["id"] for r in extra["recipes"] if not r["classification_review"].get("loaiChayMan")],
        "source_listed_as_seed_ready": sum(bool(r.get("ready_to_seed")) for r in all_records),
        "source_manual_reconciled_in_screening": sum(bool(r.get("manual_reconciled")) for r in content["recipes"]),
        "retail_pages_hash_pass": len(raw_prices),
        "retail_price_rows_sku_name_uom_price_pass": len(by_sku),
        "price_bindings_price_arithmetic_pass": len(bindings["mappings"]),
        "fully_composed_seed_payloads_in_supplied_research_files": sum(all(k in r for k in ["ingredients", "dungCu", "buaAn", "huongDanCheBien", "loaiChayMan", "loaiMon"]) for r in all_records),
        "quantity_mentions_prepared": quantities["quantity_occurrences_prepared"],
        "quantity_mentions_rounded": quantities["rounded_occurrences"],
        "live_dishes": tables["MonAn"]["rows"],
        "live_current_versions_missing_dish_type": live_unclassified,
        "warning": "Hashes and arithmetic PASS do not certify recipe fidelity, ingredient SKU identity, conversion plausibility, or 71 ready dishes. Manual_reconciled flag excludes separately written narrative reviews.",
    }
    result = {"captured_at_utc": datetime.now(UTC).isoformat(), "database": "Comi_Development", "revision": revision, "business_table_count": len(tables), "business_column_count": len(columns), "ancillary_columns": ancillary_columns, "ancillary_table_hashes": ancillary_hashes, "table_hashes": tables, "schema_hashes": schemas, "frozen_migration_and_model_hashes": files, "disabled_or_untrusted_checks": [r["name"] for r in checks if r["is_disabled"] or r["is_not_trusted"]], "disabled_or_untrusted_foreign_keys": [r["name"] for r in fks if r["is_disabled"] or r["is_not_trusted"]], "intake_audit": diagnostics, "database_writes_by_this_script": 0}
    if args.phase == "after":
        before = json.loads((out / "before.json").read_text(encoding="utf8"))
        result["preservation"] = {"tables_match": before["table_hashes"] == tables, "ancillary_tables_match": before["ancillary_table_hashes"] == ancillary_hashes, "schema_match": before["schema_hashes"] == schemas, "frozen_files_match": before["frozen_migration_and_model_hashes"] == files, "revision_match": before["revision"] == revision, "changed_tables": [name for name in tables if before["table_hashes"][name] != tables[name]]}
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf8")
    print(json.dumps({"phase": args.phase, "revision": revision, "table_count": len(tables), "column_count": len(columns), "intake_audit": diagnostics, "preservation": result.get("preservation")}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
