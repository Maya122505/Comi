"""Reconcile visible publisher HTML and exact quantities; never seed or write SQL."""

import hashlib
import html
import json
import re
import unicodedata
from fractions import Fraction
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class Node:
    def __init__(self, tag="root", attrs=()):
        self.tag, self.attrs, self.children = tag, dict(attrs), []

    def text(self):
        if self.tag in {"script", "style", "noscript"}:
            return ""
        return " ".join(c.text() if isinstance(c, Node) else c for c in self.children)

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def clean(text):
    return " ".join(unicodedata.normalize("NFC", html.unescape(text)).split())


def key(text):
    return clean(text).casefold()


NUMBER = r"(?:\d+\s+\d+\s*/\s*\d+|\d+\s*/\s*\d+|\d+(?:[.,]\d+)?)"
UNIT = r"(?:muỗng cà phê|muỗng canh|muỗng cafe|muỗng|thìa cà phê|thìa canh|kg|ml|gam|gram|lít|quả|trái|miếng|chén|bát|củ|tép|bó|con|gói|cọng|nhánh|lá|lát|g|l|M|m)"
AMOUNT = re.compile(r"(?<![\w/.,])(?P<n>" + NUMBER + r")\s*(?P<u>" + UNIT + r")(?![\w])")
VAGUE = re.compile(r"(?:\b(?:một|1)\s+(?:ít|chút|xíu)\b|\bvừa đủ\b|\bnêm (?:nếm )?vừa\b)", re.I)


def rational(text):
    text = re.sub(r"\s*/\s*", "/", text.strip()).replace(",", ".")
    if " " in text:
        whole, part = text.split()
        return Fraction(whole) + Fraction(part)
    return Fraction(text)


def scan(text, servings):
    result = []
    for match in AMOUNT.finditer(text):
        amount = rational(match["n"])
        each = amount / servings if servings else None
        result.append({
            "literal": match.group(),
            "unit": match["u"],
            "source_amount_exact": str(amount),
            "single_serving_exact": str(each) if each is not None else None,
            "fits_decimal_18_3_in_same_unit": bool(each is not None and each > 0 and (each * 1000).denominator == 1 and each < 10**15),
            "context": text[max(0, match.start() - 65):match.end() + 85],
        })
    return result


def main():
    data = json.loads((ROOT / "docs/05-data/recipe-expansion-71-research.json").read_text(encoding="utf8"))
    reviewed = []
    existing = {key(r["tenMon"]) for r in data["existing_current_dishes"]}
    seen = set()
    for r in data["recipes"]:
        raw = (ROOT / ".tmp/recipe-expansion-20261106" / (r["page_sha256"] + ".html")).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == r["page_sha256"]
        assert key(r["name"]) not in existing | seen
        seen.add(key(r["name"]))
        page = Page(raw.decode("utf8"))
        nodes = {n.attrs["id"]: n for n in page.root.walk() if "id" in n.attrs}
        sections = {ident: clean(nodes[ident].text()) for ident in ["section-soche", "section-thuchien", "section-howtouse", "section-tips"] if ident in nodes}
        tabs = {}
        for ident in ["tab-muong", "tab-gram"]:
            if ident in nodes:
                tabs[ident] = [clean(n.text()) for n in nodes[ident].walk() if n.tag == "li"]
        source_keys = {key(x) for x in r["source_ingredients"]}
        extra = [x for x in tabs.get("tab-muong", []) if key(x) not in source_keys]
        ym = re.fullmatch(r"([1-9]\d*) người", str(r["source_yield"]))
        servings = int(ym[1]) if ym else None
        method = " ".join(sections.values())
        inputs = [*tabs.get("tab-muong", []), method]
        quantities = [q for text in inputs for q in scan(text, servings)]
        row = {
            "id": r["id"], "name": r["name"], "url": r["url"],
            "source_yield": r["source_yield"], "visible_ingredient_tabs": tabs,
            "visible_sections": sections,
            "visible_ingredient_lines_absent_from_jsonld": extra,
            "gram_tab_differs_from_spoon_tab": tabs.get("tab-muong") != tabs.get("tab-gram"),
            "source_quantity_mentions": quantities,
            "vague_amount_evidence": [m.group() for text in inputs for m in VAGUE.finditer(text)],
            "ingredient_lines_without_explicit_quantity_unit": [x for x in tabs.get("tab-muong", []) if not AMOUNT.search(x)],
            "native_unit_precision_warnings": [q for q in quantities if servings and not q["fits_decimal_18_3_in_same_unit"]],
            "manual_reconciled": False, "ready_to_seed": False,
        }
        assert tabs.get("tab-muong") and "section-thuchien" in sections
        reviewed.append(row)
        print(f"HTML reviewed {r['id']}", flush=True)
    summary = {
        "source_count": len(reviewed),
        "html_sections_and_hash_passed": len(reviewed),
        "unique_new_normalized_names": len(seen),
        "recipes_with_extra_visible_ingredient_lines": sum(bool(x["visible_ingredient_lines_absent_from_jsonld"]) for x in reviewed),
        "recipes_with_different_unit_tabs": sum(x["gram_tab_differs_from_spoon_tab"] for x in reviewed),
        "recipes_with_vague_amount_evidence": sum(bool(x["vague_amount_evidence"]) for x in reviewed),
        "recipes_with_native_unit_precision_warnings": sum(bool(x["native_unit_precision_warnings"]) for x in reviewed),
        "fully_manually_reconciled_in_this_file": 0,
        "cost_certified": 0, "seeded": 0, "database_writes": 0,
        "interpretation": "Machine-assisted screening, not proof of full recipe cost completeness. Quantities in method can be subdivisions/repeated references; never sum automatically. Missing quantity in list may be resolved by method. Native-unit warning does not exclude an evidenced alternate unit.",
    }
    (ROOT / "docs/05-data/recipe-expansion-71-content-recheck.json").write_text(json.dumps({"summary": summary, "recipes": reviewed}, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    (ROOT / "docs/04-testing/recipe-expansion-71-content-recheck-results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
