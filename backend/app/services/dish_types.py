"""One principal serving/preparation category per immutable recipe version."""

from decimal import Decimal
from functools import lru_cache

TYPES = {
    "CANH": "Canh",
    "KHO": "Kho",
    "XAO": "Xào",
    "CHIEN_RAN": "Chiên/rán",
    "LUOC_HAP": "Luộc/hấp",
    "MON_NUOC": "Món nước",
    "MON_TINH_BOT": "Cơm/bún/mì",
    "KHAC": "Khác",
}


def matches(templates, meal):
    versions = meal["versions"]
    wanted = meal.get("types") or [None] * meal["count"]
    if len(wanted) != meal["count"] or len(versions) != meal["count"]:
        return False
    kinds = [templates[v].get("loaiMon") for v in versions]
    if any(w is not None and w != kind for w, kind in zip(wanted, kinds)):
        return False
    return len(kinds) == 1 or (all(kinds) and len(set(kinds)) == len(kinds))


def choose(pool, meal, limit, used, deadline_check):
    """Exact slot/group matching; cost bounds never relax the requested category."""
    count = meal["count"]
    wanted = meal.get("types") or [None] * count
    if len(wanted) != count or any(w is not None and w not in TYPES for w in wanted):
        return None
    groups = {}
    for v in pool:
        kind = v.get("loaiMon")
        if kind is None and count > 1:
            continue
        groups.setdefault(kind, []).append(v)
    if count > len(groups):
        return None
    kinds = list(groups)
    bit = {kind: 1 << i for i, kind in enumerate(kinds)}
    costs = {kind: min(v["cost"] for v in group) for kind, group in groups.items()}
    infinity = Decimal("Infinity")

    @lru_cache(None)
    def lower(slot, mask):
        deadline_check()
        if slot == count:
            return Decimal(0)
        return min(
            (
                costs[kind] + lower(slot + 1, mask | bit[kind])
                for kind in kinds
                if not mask & bit[kind] and (wanted[slot] is None or wanted[slot] == kind)
            ),
            default=infinity,
        )

    if lower(0, 0) > limit:
        return None
    result, mask, spent = [], 0, Decimal(0)
    for slot in range(count):
        for v in sorted(pool, key=lambda v: (used[v["maMon"]], v["cost"], v["maMon"])):
            deadline_check()
            kind = v.get("loaiMon")
            if (
                kind not in bit
                or mask & bit[kind]
                or (wanted[slot] is not None and wanted[slot] != kind)
            ):
                continue
            if spent + v["cost"] + lower(slot + 1, mask | bit[kind]) <= limit:
                result.append(v)
                mask |= bit[kind]
                spent += v["cost"]
                break
        else:
            return None
    return result
