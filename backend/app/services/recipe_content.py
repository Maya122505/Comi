"""Structured recipe fields with compatibility for older embedded tags."""

import re

FIELDS = ("moTaNgan", "thoiGianChuanBi", "thoiGianNau", "doKho", "meoNau")
LABELS = {
    "MÔ TẢ": "moTaNgan", "CHUẨN BỊ": "thoiGianChuanBi",
    "NẤU": "thoiGianNau", "THỜI GIAN": "thoiGianNau", "ĐỘ KHÓ": "doKho", "MẸO": "meoNau",
}


def fields(content):
    text = content.get("huongDanCheBien") or ""
    result = dict.fromkeys(FIELDS)

    def extract(match):
        values = {}
        for part in match.group(1).split("|"):
            label, sep, value = part.partition(":")
            key = LABELS.get(label.strip().upper())
            if not sep or not key or not value.strip():
                return match.group(0)
            value = value.strip()
            if key in ("thoiGianChuanBi", "thoiGianNau"):
                minutes = re.fullmatch(r"([0-9]{1,9})\s*(?:phút)?", value, re.I)
                if not minutes:
                    return match.group(0)
                value = int(minutes[1])
            values[key] = value
        result.update(values)
        return ""

    plain = re.sub(r"\[([^\[\]]+)\]", extract, text)
    for key in FIELDS:
        if key in content and content[key] is not None:
            result[key] = content[key]
    return {"huongDanCheBien": plain.strip(), **result}


def minutes(content):
    data = fields(content)
    prep, cook = data["thoiGianChuanBi"], data["thoiGianNau"]
    return None if prep is None or cook is None else prep + cook


