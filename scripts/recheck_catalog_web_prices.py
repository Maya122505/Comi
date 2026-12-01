"""Fresh public-price recheck for prepared mappings; never update catalog prices."""

import hashlib
import json
import re
import time
import urllib.request
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    prices = json.loads((ROOT / "docs/05-data/recipe-price-candidates-20261106.json").read_text(encoding="utf8"))
    mappings = json.loads((ROOT / "docs/05-data/recipe-reviewed-price-bindings-20261106.json").read_text(encoding="utf8"))["mappings"]
    selected = {m["sku"]: m for m in mappings}
    results, receipts, errors = [], [], []
    for receipt in prices["receipts"]:
        url = receipt["url"]
        try:
            with urllib.request.urlopen(url, timeout=25) as response:
                raw = response.read()
            match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', raw.decode("utf8"), re.S)
            page = json.loads(match[1])["props"]["pageProps"]
            products = {p["sku"]: p for p in page.get("serverProducts", [])}
            receipts.append({"url": url, "checked_at_utc": datetime.now(UTC).isoformat(), "sha256": hashlib.sha256(raw).hexdigest(), "product_count": len(products)})
            for sku, m in selected.items():
                if m["listing_url"] != url:
                    continue
                current = products.get(sku)
                if current is None:
                    results.append({"sku": sku, "ingredient": m["ingredient_reference"], "status": "NOT_ON_FIRST_PAGE_NOW", "old_price": m["source_price_vnd"]})
                    continue
                value = current.get("price", {}).get("latestPrice")
                same = value is not None and Decimal(str(value)) == Decimal(m["source_price_vnd"])
                results.append({"sku": sku, "ingredient": m["ingredient_reference"], "status": "PRICE_MATCH" if same else "PRICE_CHANGED_OR_UNAVAILABLE", "old_price": m["source_price_vnd"], "fresh_price": str(value), "fresh_name": current["name"], "stock_quantity": current.get("stockQuantity"), "name_match": current["name"] == m["source_product"], "source_url": url})
            print(f"Fresh check {url}: {len(products)} products", flush=True)
        except Exception as exc:
            errors.append({"url": url, "error": f"{type(exc).__name__}: {exc}"})
        time.sleep(0.5)
    matched = sum(r["status"] == "PRICE_MATCH" and r.get("name_match") for r in results)
    summary = {"fresh_pages": len(receipts), "page_errors": len(errors), "reference_mappings": len(mappings), "mapping_results": len(results), "same_sku_name_price": matched, "unresolved_or_changed": len(mappings) - matched, "database_writes": 0, "scope": "Website default region, first page only; not Central Vietnam delivery prices or cooking-unit conversion certification"}
    out = ROOT / "docs/04-testing/catalog-all-requirements-20261106-r2/fresh-web-prices.json"
    assert not out.exists(), "Do not overwrite prior audit evidence"
    out.write_text(json.dumps({"summary": summary, "receipts": receipts, "results": results, "errors": errors}, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
