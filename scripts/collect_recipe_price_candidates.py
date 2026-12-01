"""Collect public retail listing prices, not verified ingredient mappings or DB writes."""

import hashlib
import json
import re
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URLS = [
    "https://cooponline.vn/c/rau-cu",
    "https://cooponline.vn/c/thit",
    "https://cooponline.vn/c/dau-an",
    "https://cooponline.vn/c/nuoc-mam",
    "https://cooponline.vn/c/duong",
    "https://cooponline.vn/c/gia-vi-nem-gia-vi-gao-thuc-pham-kho-nhan-hang-coop",
    "https://cooponline.vn/c/bo-va-thit-cac-loai",
    "https://cooponline.vn/c/rau-nem-rau-thom",
    "https://cooponline.vn/c/thit-trung-hai-san",
    "https://cooponline.vn/c/thit-hai-san-dong-lanh",
    "https://cooponline.vn/c/lau-rau-cu-dong-lanh",
    "https://cooponline.vn/c/ga",
    "https://cooponline.vn/c/gao",
]


def main():
    cache = ROOT / ".tmp/recipe-price-sources-20261106"
    cache.mkdir(parents=True, exist_ok=True)
    rows, receipts, errors = {}, [], []
    for url in URLS:
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                raw = response.read()
            digest = hashlib.sha256(raw).hexdigest()
            (cache / (digest + ".html")).write_bytes(raw)
            match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', raw.decode("utf8"), re.S)
            if not match:
                raise ValueError("No public server-rendered product data")
            props = json.loads(match[1])["props"]["pageProps"]
            products = props.get("serverProducts", [])
            if not products:
                raise ValueError("No product listing; never infer a price")
            fetched = datetime.now(UTC).isoformat()
            for product in products:
                price = product.get("price", {}).get("latestPrice")
                if not isinstance(price, (int, float)) or price <= 0:
                    continue
                sku = product["sku"]
                row = {
                    "sku": sku, "seller_sku": product.get("sellerSku"),
                    "name": product["name"], "display_price_vnd": str(price),
                    "sale_uom": product.get("uom"), "stock_quantity_at_fetch": product.get("stockQuantity"),
                    "product_url": "https://cooponline.vn" + product["link"]["as"]["pathname"],
                    "listing_url": url, "fetched_at_utc": fetched,
                    "listing_sha256": digest,
                    "price_mapping_status": "UNREVIEWED_SKU; DO_NOT_AUTO_APPLY_TO_INGREDIENT",
                }
                if sku not in rows:
                    rows[sku] = row
            receipts.append({"url": url, "sha256": digest, "fetched_at_utc": fetched, "returned_products": len(products), "pagination_reported": props.get("serverPagination")})
            print(f"{url}: {len(products)} products; {len(rows)} unique positive-price SKUs", flush=True)
        except Exception as exc:
            errors.append({"url": url, "error": f"{type(exc).__name__}: {exc}"})
            print(f"FAILED {url}: {exc}", flush=True)
        time.sleep(0.5)
    result = {
        "purpose": "Public web price candidates; not a validated seed catalog",
        "region": "Website default view; NOT verified delivery pricing in Central Vietnam",
        "pagination_scope": "First server-rendered page only; no claim of all retailer products",
        "database_writes": 0,
        "positive_price_sku_count": len(rows), "receipts": receipts, "errors": errors,
        "products": list(rows.values()),
    }
    (ROOT / "docs/05-data/recipe-price-candidates-20261106.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    assert rows and len(receipts) >= 10
    print(f"DONE {len(rows)} unique web price candidates; no ingredient mappings or DB writes")


if __name__ == "__main__":
    main()
