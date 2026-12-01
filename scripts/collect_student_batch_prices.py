"""Public retail evidence for a student recipe batch; never touches SQL Server."""

import argparse
import hashlib
import json
import re
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URLS = [
    "https://cooponline.vn/c/rau-cu",
    "https://cooponline.vn/c/cu",
    "https://cooponline.vn/c/rau-nem-rau-thom",
    "https://cooponline.vn/c/do-chua-kim-chi-tau-hu",
    "https://cooponline.vn/c/nep-dau",
    "https://cooponline.vn/c/dau-an",
    "https://cooponline.vn/c/nuoc-mam",
    "https://cooponline.vn/c/tuong-nuoc-cham",
    "https://cooponline.vn/c/gia-vi",
    "https://cooponline.vn/c/gia-vi-nem-gia-vi-gao-thuc-pham-kho-nhan-hang-coop",
    "https://cooponline.vn/c/thit-trung-hai-san",
    "https://cooponline.vn/c/thit",
    "https://cooponline.vn/c/nuoc-suoi-nuoc-khoang",
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--supplement", action="store_true")
    args = parser.parse_args()
    suffix = "-supplement" if args.supplement else ""
    out = ROOT / f"docs/05-data/student-batch-prices-20261106{suffix}.json"
    if out.exists():
        raise RuntimeError("Preserve price evidence; do not overwrite")
    cache = ROOT / ".tmp/student-batch-prices-20261106"
    cache.mkdir(parents=True, exist_ok=True)
    records, receipts, errors = {}, [], []
    urls = [
        "https://cooponline.vn/c/nuoc-tuong-nuoc-cham",
        "https://cooponline.vn/c/gia-vi-khac",
        "https://cooponline.vn/c/rau-cu?page=2",
        "https://cooponline.vn/c/rau-cu?page=3",
        "https://cooponline.vn/c/cu?page=2",
        "https://cooponline.vn/c/rau-nem-rau-thom?page=2",
    ] if args.supplement else URLS
    for url in urls:
        try:
            with urllib.request.urlopen(url, timeout=20) as response:
                raw = response.read()
            digest = hashlib.sha256(raw).hexdigest()
            (cache / f"{digest}.html").write_bytes(raw)
            match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', raw.decode(), re.S)
            if not match:
                raise ValueError("Missing public server product data")
            products = json.loads(match[1])["props"]["pageProps"]["serverProducts"]
            for p in products:
                price = p.get("price", {}).get("latestPrice")
                if price and float(price) > 0:
                    records[str(p["sku"])] = {
                        "sku": str(p["sku"]), "name": p["name"],
                        "price_vnd": str(price), "sale_uom": p["uom"],
                        "product_url": "https://cooponline.vn" + p["link"]["as"]["pathname"],
                        "stock_quantity": p.get("stockQuantity"), "listing_url": url,
                    }
            receipts.append({"url": url, "sha256": digest, "products": len(products)})
            print("Fetched", url, len(products), flush=True)
        except Exception as error:
            errors.append({"url": url, "error": str(error)})
            print("FAILED", url, str(error), flush=True)
    out.write_text(json.dumps({
        "retrieved_utc": datetime.now(UTC).isoformat(),
        "limitations": "Public default region, first page; reference prices, not Central Vietnam quote",
        "database_writes": 0, "receipts": receipts, "errors": errors,
        "products": list(records.values()),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("Unique positive price rows:", len(records))


if __name__ == "__main__":
    main()
