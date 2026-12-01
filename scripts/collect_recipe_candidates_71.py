"""Collect public source facts, never publish recipes or write to SQL Server.

This is a research inventory, not a seed file. In particular JSON-LD ingredient
lists can omit ingredients that occur in the method. Cost readiness is NEVER
inferred from the presence of schema.org metadata.
"""

import hashlib
import html
import json
import re
import sys
import time
import unicodedata
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def name_key(value):
    return " ".join(unicodedata.normalize("NFC", html.unescape(value)).casefold().split())


def recipe_nodes(node):
    if isinstance(node, list):
        for child in node:
            yield from recipe_nodes(child)
    elif isinstance(node, dict):
        types = node.get("@type", [])
        if types == "Recipe" or isinstance(types, list) and "Recipe" in types:
            yield node
        if "@graph" in node:
            yield from recipe_nodes(node["@graph"])


def extract_recipe(page):
    found = []
    errors = 0
    for block in re.findall(
        r'<script[^>]+type=["\x27]application/ld\+json["\x27][^>]*>(.*?)</script>',
        page,
        re.S | re.I,
    ):
        try:
            found.extend(recipe_nodes(json.loads(block, strict=False)))
        except json.JSONDecodeError:
            errors += 1
    if len(found) != 1:
        raise ValueError(f"Expected one Recipe node, found {len(found)}; JSON errors={errors}")
    return found[0]


def main():
    from backend.app.development_db import development_engine

    engine = development_engine()
    with engine.connect() as cn:
        assert cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() == "Comi_Development"
        before = [
            dict(row)
            for row in cn.exec_driver_sql(
                "SELECT maMon,tenMon FROM dbo.PhienBanMon "
                "WHERE trangThaiPhienBan=N'HIEU_LUC' ORDER BY maMon"
            ).mappings()
        ]
        revision = cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
    engine.dispose()
    existing = {name_key(row["tenMon"]) for row in before}
    source = json.loads((ROOT / ".tmp/catalog-sources/recipes.json").read_text(encoding="utf8"))
    directory = ROOT / ".tmp/recipe-expansion-20261106"
    directory.mkdir(parents=True, exist_ok=True)
    output = ROOT / "docs/05-data/recipe-expansion-71-research.json"
    records, failed, seen = [], [], set(existing)
    for entry in source:
        url = entry["url"]
        if name_key(entry["recipe"]["name"]) in seen:
            continue
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "MamPlan-RecipeResearch/1.0"})
            with urllib.request.urlopen(request, timeout=25) as response:
                if response.geturl().split("/")[2] != "monngonmoingay.com":
                    raise ValueError("Unexpected publisher redirect")
                raw = response.read()
            recipe = extract_recipe(raw.decode("utf8"))
            key = name_key(recipe["name"])
            if key in seen:
                continue
            if not recipe.get("recipeIngredient") or not recipe.get("recipeInstructions"):
                raise ValueError("Missing ingredients or method")
            seen.add(key)
            digest = hashlib.sha256(raw).hexdigest()
            (directory / f"{digest}.html").write_bytes(raw)
            ingredients = [html.unescape(x).strip() for x in recipe["recipeIngredient"]]
            method = [
                {"section": html.unescape(x.get("name", "")), "text": html.unescape(x["text"])}
                for x in recipe["recipeInstructions"] if isinstance(x, dict) and x.get("text")
            ]
            records.append({
                "id": f"RC-{len(records) + 1:03d}",
                "name": html.unescape(recipe["name"]),
                "url": url,
                "fetched_at_utc": datetime.now(UTC).isoformat(),
                "page_sha256": digest,
                "source_yield": recipe.get("recipeYield"),
                "source_ingredients": ingredients,
                "source_method": method,
                "source_video": recipe.get("video", {}).get("contentUrl"),
                "ingredient_lines_without_numeric_amount": [x for x in ingredients if not re.search(r"\d", x)],
                "fraction_tokens_in_method": sorted(set(re.findall(r"\d+\s*/\s*\d+", " ".join(x["text"] for x in method)))),
                "status": "SOURCE_COLLECTED_NOT_COST_VERIFIED",
                "ready_to_seed": False,
                "required_review": [
                    "Reconcile ingredients appearing only in cooking steps",
                    "Verify source yield and exact single-serving representability",
                    "Find web price per actual ingredient/pack unit",
                    "Verify every unit conversion without generic g=ml assumptions",
                    "Review dish type, vegetarian classification and required tools",
                ],
            })
            print(f"{len(records)} source OK: {recipe['name']}", flush=True)
        except Exception as exc:
            failed.append({"url": url, "error": f"{type(exc).__name__}: {exc}"})
            print(f"source FAILED: {url}: {exc}", flush=True)
        output.write_text(json.dumps({
            "purpose": "Research only; not an importable recipe catalog",
            "database_writes": 0,
            "database_revision_observed": revision,
            "existing_current_dishes": before,
            "count": len(records),
            "ready_to_seed_count": 0,
            "recipes": records,
            "failed_fetches": failed,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        time.sleep(0.5)
    assert len(records) >= 71, f"Only {len(records)} successfully collected sources"
    assert len({name_key(r['name']) for r in records}) == len(records)
    assert not existing.intersection(name_key(r['name']) for r in records)
    print(f"DONE {len(records)} sources; 0 database writes; 0 cost-certified recipes")


if __name__ == "__main__":
    main()
