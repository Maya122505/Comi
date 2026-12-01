"""Estimated preparation and cooking time for an optional preview constraint."""

import re
from functools import lru_cache

from backend.app.services import dish_types

_METADATA = re.compile(r"\[([^\[\]]+)\]")
_TIME = re.compile(r"(CHUẨN BỊ|NẤU|THỜI GIAN)\s*:\s*([0-9]{1,9})\s*phút", re.I)


def recipe_minutes(instructions):
    for block in _METADATA.findall(instructions or ""):
        values = {}
        for field in block.split("|"):
            match = _TIME.fullmatch(field.strip())
            if match:
                label, minutes = match.groups()
                key = "prep" if label.upper() == "CHUẨN BỊ" else "cook"
                values[key] = int(minutes)
        if len(values) == 2:
            return sum(values.values())
    return None


def estimate(minutes, versions):
    values = [minutes.get(v) for v in versions]
    return None if None in values else sum(values)


def choose(pool, meal, cost_limit, used, deadline_check, minutes, time_limit):
    """Find the cheapest distinct-category combination within the time limit."""
    if time_limit is None:
        return dish_types.choose(pool, meal, cost_limit, used, deadline_check)
    if time_limit < 0:
        return None
    count = meal["count"]
    wanted = meal.get("types") or [None] * count
    groups = {}
    for dish in pool:
        duration = minutes.get(dish["maPhienBan"])
        kind = dish.get("loaiMon")
        if duration is None or duration > time_limit or (kind is None and count > 1):
            continue
        groups.setdefault(kind, []).append((duration, dish))
    if count > len(groups) or len(wanted) != count:
        return None
    bits = {kind: 1 << i for i, kind in enumerate(groups)}

    @lru_cache(None)
    def best(slot, mask, remaining):
        deadline_check()
        if slot == count:
            return 0, 0, ()
        result = None
        for kind, options in groups.items():
            if mask & bits[kind] or (wanted[slot] is not None and wanted[slot] != kind):
                continue
            for duration, dish in options:
                if duration > remaining:
                    continue
                tail = best(slot + 1, mask | bits[kind], remaining - duration)
                if tail is not None:
                    candidate = (
                        dish["cost"] + tail[0],
                        used[dish["maMon"]] + tail[1],
                        (dish["maPhienBan"], *tail[2]),
                    )
                    if result is None or candidate < result:
                        result = candidate
        return result

    result = best(0, 0, time_limit)
    if result is None or result[0] > cost_limit:
        return None
    by_version = {dish["maPhienBan"]: dish for dish in pool}
    return [by_version[version] for version in result[2]]
