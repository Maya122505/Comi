"""Free 0đ offline receipt OCR (RapidOCR) and multi-format Vietnamese receipt parser."""

import io
import re
import threading
import unicodedata

from backend.app.dung_chung.xac_thuc.dich_vu import AuthError

_OCR_ENGINE = None
_OCR_LOCK = threading.Lock()

NOISE_TOKENS = {
    "goi",
    "hop",
    "khay",
    "tui",
    "vi",
    "chai",
    "lon",
    "tuoi",
    "huu",
    "co",
    "loai",
    "dong",
    "lanh",
    "sach",
    "vietgap",
    "globalgap",
    "cp",
    "vfood",
    "meatdeli",
    "winmart",
    "bhx",
    "coop",
    "ngon",
    "dac",
    "biet",
    "kg",
    "g",
    "gr",
    "gam",
    "ml",
    "l",
    "lit",
    "cai",
    "qua",
    "trai",
    "bo",
    "cu",
    "mieng",
}

GENERIC_PREFIX_TOKENS = {"thit", "rau", "ca", "cu", "qua", "hat", "bot", "nuoc", "dau", "tuong"}

IGNORE_TOTAL_KEYWORDS = (
    "tien mat",
    "khach dua",
    "tien khach",
    "tien thua",
    "tien thoi",
    "tra lai",
    "giam gia",
    "chiet khau",
    "khuyen mai",
    "voucher",
    "vat",
    "thue",
    "diem",
    "tich luy",
    "so hd",
    "ma hd",
    "hoa don",
    "sdt",
    "tel",
    "hotline",
    "mst",
)

TOTAL_PRIORITY_PATTERNS = [
    (3, ("tong thanh toan", "phai thanh toan", "so tien phai tra", "phai tra", "grand total")),
    (2, ("tong cong", "thanh toan", "tong tien", "cong tien hang", "total")),
    (1, ("tong", "cong:")),
]


def _get_ocr_engine():
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        try:
            from rapidocr import RapidOCR
        except ImportError as exc:
            raise AuthError(
                503,
                "OCR_UNAVAILABLE",
                "Máy chủ chưa cài đặt thư viện OCR offline (RapidOCR và ONNX Runtime).",
            ) from exc
        _OCR_ENGINE = RapidOCR(params={
            "EngineConfig.onnxruntime.intra_op_num_threads": 1,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
            "Global.log_level": "warn",
        })
    return _OCR_ENGINE


def doc_chu_tu_anh(image_bytes: bytes) -> str:
    """Run offline RapidOCR on receipt image bytes and group boxes into reading lines."""
    if not image_bytes:
        raise AuthError(422, "EMPTY_IMAGE", "Vui lòng chọn ảnh hóa đơn hợp lệ.")
    try:
        import warnings

        from PIL import Image

        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(image_bytes)) as opened:
                if opened.width * opened.height > 25_000_000:
                    raise ValueError("Image exceeds max pixel count")
                img = opened.convert("RGB")
        # Resize very large phone photos to keep OCR fast (< 1.5s) while preserving text sharpness
        max_side = 1800
        if max(img.size) > max_side:
            img.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        prepared = buf.getvalue()
    except Exception as exc:
        raise AuthError(422, "INVALID_IMAGE", "Tệp tải lên không phải ảnh hợp lệ.") from exc

    # Share a single CPU inference engine and avoid concurrent model allocations.
    with _OCR_LOCK:
        result = _get_ocr_engine()(prepared)
    if result.boxes is None or not result.txts:
        return ""

    # Group OCR boxes into horizontal lines by Y center so multi-column receipts stay aligned
    boxes = []
    for pts, recognized in zip(result.boxes, result.txts, strict=True):
        text = (recognized or "").strip()
        if not text:
            continue
        ys = [p[1] for p in pts]
        xs = [p[0] for p in pts]
        y_center = (min(ys) + max(ys)) / 2.0
        height = max(12.0, max(ys) - min(ys))
        boxes.append((y_center, min(xs), height, text))
    boxes.sort(key=lambda b: (b[0], b[1]))

    lines = []
    for y_c, x_l, h, text in boxes:
        placed = False
        for line in lines:
            if abs(y_c - line["y"]) <= max(line["h"], h) * 0.65:
                line["items"].append((x_l, text))
                line["y"] = (line["y"] * line["n"] + y_c) / (line["n"] + 1)
                line["n"] += 1
                placed = True
                break
        if not placed:
            lines.append({"y": y_c, "h": h, "n": 1, "items": [(x_l, text)]})

    output_lines = []
    for line in sorted(lines, key=lambda ln: ln["y"]):
        line["items"].sort(key=lambda t: t[0])
        output_lines.append("  ".join(t[1] for t in line["items"]))
    return "\n".join(output_lines)


def chuan_hoa_khong_dau(text: str) -> str:
    s = (text or "").replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s.lower().strip()


def _tach_tu_khoa(text: str) -> list[str]:
    norm = chuan_hoa_khong_dau(text)
    # Remove weights/quantities like 500g, 1.5kg, v10, x2, numbers
    norm = re.sub(r"\b\d+(?:[.,]\d+)?\s*(?:kg|gr|gam|g|ml|l|lit|k|d|vnd|đ)\b", " ", norm)
    norm = re.sub(r"\bv\d+\b", " ", norm)
    norm = re.sub(r"[^a-z\s]", " ", norm)
    return [t for t in norm.split() if len(t) >= 2 and t not in NOISE_TOKENS]


def _trich_gia_tu_dong(line: str) -> int | None:
    """Extract the most likely VNĐ line-total amount from a receipt line."""
    # Remove dates & times (e.g., 15/12/2026, 13:45:00) and phone numbers (10+ digits)
    cleaned = re.sub(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", " ", line)
    cleaned = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", " ", cleaned)
    cleaned = re.sub(r"\b0\d{8,10}\b", " ", cleaned)
    # Remove explicit weights like 500g, 300gr, 1000ml
    cleaned = re.sub(r"\b\d+(?:[.,]\d+)?\s*(?:kg|gr|gam|g|ml|lit)\b", " ", cleaned, flags=re.I)

    # Support shorthand "45k", "12.5k", "12,5k"
    k_matches = list(re.finditer(r"(\d+(?:[.,]\d+)?)\s*k\b", cleaned, flags=re.I))
    if k_matches:
        raw = k_matches[-1].group(1).replace(",", ".")
        val = int(round(float(raw) * 1000))
        if 500 <= val <= 50_000_000:
            return val

    # Support formatted numbers like 65,000 / 65.000 / 120.500 / 65000
    candidates = []
    for m in re.finditer(r"(?<!\d)(\d{1,3}(?:[.,]\d{3})+|\d{4,8})(?!\d)", cleaned):
        num = int(m.group(1).replace(".", "").replace(",", ""))
        if 500 <= num <= 50_000_000:
            candidates.append(num)
    if not candidates:
        return None
    # On multi-column receipt lines (qty, unit_price, line_total), rightmost number is line total
    return candidates[-1]


def _la_dong_chi_so(line: str) -> bool:
    """True if line is a pure quantity/price continuation line like '0.45 x 145,000  65,250'."""
    letters = _tach_tu_khoa(line)
    return len(letters) == 0 and _trich_gia_tu_dong(line) is not None


def _diem_khop(line_norm: str, line_tokens: set[str], item_norm: str, item_tokens: list[str]) -> float:
    if not item_norm:
        return 0.0
    if item_norm in line_norm:
        return 1.0
    if not item_tokens or not line_tokens:
        return 0.0
    matched = [t for t in item_tokens if t in line_tokens]
    if not matched:
        return 0.0
    # Require at least one non-generic token if the item has distinctive tokens
    distinctive = [t for t in item_tokens if t not in GENERIC_PREFIX_TOKENS]
    if distinctive and not any(t in line_tokens for t in distinctive):
        return 0.0
    ratio_item = len(matched) / len(item_tokens)
    ratio_line = len(matched) / len(line_tokens)
    score = 0.7 * ratio_item + 0.3 * ratio_line
    return score if (ratio_item >= 0.5 and score >= 0.52) else 0.0


def phan_tich_hoa_don(raw_text: str, ingredients: list[dict]) -> dict:
    """Parse multi-format Vietnamese receipts (BHX, WinMart, Coopmart, hand notes) against batch ingredients."""
    raw_lines = []
    for block in (raw_text or "").splitlines():
        block = block.strip()
        if not block:
            continue
        # Support comma/semicolon-separated single-line hand notes like "ba chỉ 45k, rau muống 12k"
        if re.search(r"[,;]", block) and re.search(r"\d+\s*k\b", block, flags=re.I):
            for part in re.split(r"[,;]+", block):
                if part.strip():
                    raw_lines.append(part.strip())
        else:
            raw_lines.append(block)

    # Merge 2-line supermarket items: [product name line without price] + [qty x unit_price total line]
    logical_lines = []
    i = 0
    while i < len(raw_lines):
        cur = raw_lines[i]
        cur_price = _trich_gia_tu_dong(cur)
        if cur_price is None and i + 1 < len(raw_lines) and _la_dong_chi_so(raw_lines[i + 1]):
            logical_lines.append(f"{cur}  {raw_lines[i + 1]}")
            i += 2
            continue
        logical_lines.append(cur)
        i += 1

    # Prepare normalized ingredient metadata
    ing_index = []
    for ing in ingredients or []:
        label = ing.get("displayLabel") or ing.get("tenNguyenLieu") or ""
        ing_index.append(
            {
                "maNguyenLieu": ing["maNguyenLieu"],
                "displayLabel": label,
                "norm": chuan_hoa_khong_dau(label),
                "tokens": _tach_tu_khoa(label),
            }
        )

    best_total = None
    best_total_priority = -1
    matched_by_code = {}
    unmatched_lines = []

    for line in logical_lines:
        price = _trich_gia_tu_dong(line)
        if price is None:
            continue
        norm = chuan_hoa_khong_dau(line)

        # Skip cash tendered, change, discounts, VAT, invoice numbers
        if any(kw in norm for kw in IGNORE_TOTAL_KEYWORDS):
            continue

        # Check if this line is a receipt total
        found_priority = 0
        for prio, kws in TOTAL_PRIORITY_PATTERNS:
            if any(kw in norm for kw in kws):
                found_priority = prio
                break
        if found_priority > 0:
            if found_priority >= best_total_priority:
                best_total_priority = found_priority
                best_total = price
            continue

        # Otherwise try matching to batch ingredients
        line_tokens = set(_tach_tu_khoa(line))
        best_ing = None
        best_score = 0.0
        for ing in ing_index:
            score = _diem_khop(norm, line_tokens, ing["norm"], ing["tokens"])
            if score > best_score:
                best_score = score
                best_ing = ing

        if best_ing is not None:
            code = best_ing["maNguyenLieu"]
            prev = matched_by_code.get(code)
            if prev is None or best_score > prev["doTinCay"]:
                matched_by_code[code] = {
                    "maNguyenLieu": code,
                    "displayLabel": best_ing["displayLabel"],
                    "soTien": price,
                    "nguonDong": line,
                    "doTinCay": round(best_score, 2),
                }
        else:
            unmatched_lines.append({"dong": line, "soTien": price})

    matched_items = list(matched_by_code.values())
    if best_total is None and matched_items:
        best_total = sum(it["soTien"] for it in matched_items)

    return {
        "rawText": raw_text,
        "tongTien": best_total,
        "items": matched_items,
        "unmatchedCount": len(unmatched_lines),
    }
