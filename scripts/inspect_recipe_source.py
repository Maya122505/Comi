"""Read public recipe metadata for the user-authorized development catalog."""

import json
import re
import sys
import urllib.request
from pathlib import Path

url = sys.argv[1] if len(sys.argv) > 1 else "https://monngonmoingay.com/"
with urllib.request.urlopen(url, timeout=30) as response:
    page = response.read().decode("utf-8")
Path(".tmp/recipe-source.html").write_text(page, encoding="utf-8")
blocks = re.findall(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', page, re.S
)
for block in blocks:
    print(json.dumps(json.loads(block), ensure_ascii=False)[:16000])
if not blocks or url.endswith(".com/"):
    print(
        "\n".join(
            dict.fromkeys(re.findall(r'href=["\'](https://monngonmoingay.com/[^"\']+)', page))
        )[:12000]
    )
