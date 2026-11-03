"""Collect public recipe facts; cache source text privately for editorial review."""

import hashlib
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".tmp/catalog-sources"
CACHE.mkdir(exist_ok=True)
BASE = "https://monngonmoingay.com/"


def get(url):
    file = CACHE / (hashlib.sha256(url.encode()).hexdigest() + ".html")
    if file.exists():
        return file.read_text(encoding="utf8")
    time.sleep(0.35)
    with urllib.request.urlopen(url, timeout=25) as response:
        page = response.read().decode("utf8")
    file.write_text(page, encoding="utf8")
    return page


def main():
    urls = []
    for index in (1, 2):
        tree = ET.fromstring(get(BASE + f"monan-sitemap{index}.xml"))
        urls.extend(
            n.text for n in tree.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
        )
    recipes = []
    seen = set()
    for url in urls:
        slug = url.removeprefix(BASE)
        if not any(
            s in slug
            for s in [
                "canh-",
                "-xao-",
                "-kho-",
                "-rim-",
                "com-",
                "chao-",
                "dau-hu-",
                "-hap-",
                "-chien-",
                "-nuong-",
                "-luoc-",
                "mi-",
                "bun-",
                "pho-",
            ]
        ):
            continue
        if any(
            s in slug
            for s in [
                "gyoza",
                "so-diep",
                "hai-sam",
                "da-dieu",
                "lau-",
                "oc-",
                "trung-muoi",
                "pancake",
                "muffin",
                "ngam-nuoc-tuong",
            ]
        ):
            continue
        try:
            page = get(url)
            for block in re.findall(r"<script[^>]*>(.*?)</script>", page, re.S):
                if '"recipeIngredient"' not in block:
                    continue
                data = json.loads(block, strict=False)
                name = data["name"].strip()
                if name.casefold() in seen:
                    continue
                seen.add(name.casefold())
                recipes.append(
                    {
                        "url": url,
                        "page_sha256": hashlib.sha256(page.encode()).hexdigest(),
                        "recipe": data,
                    }
                )
                print(len(recipes), name, flush=True)
        except Exception as e:
            print("SKIP", url, type(e).__name__, flush=True)
        (CACHE / "recipes.json").write_text(
            json.dumps(recipes, ensure_ascii=False, indent=2), encoding="utf8"
        )
        if len(recipes) >= 125:
            break


if __name__ == "__main__":
    main()
