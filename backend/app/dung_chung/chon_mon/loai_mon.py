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


class BoChonLoaiMon:
    """Nhóm xử lý chon mon.

    Các method không giữ trạng thái giữa request. Kết nối SQL được truyền rõ
    ràng từ transaction của router; hàm tính toán thuần không tự ghi Database."""

    @staticmethod
    def khop_yeu_cau(templates, bua_an):
        cac_phien_ban = bua_an["versions"]
        wanted = bua_an.get("types") or [None] * bua_an["count"]
        if len(wanted) != bua_an["count"] or len(cac_phien_ban) != bua_an["count"]:
            return False
        kinds = [templates[v].get("loaiMon") for v in cac_phien_ban]
        if any((w is not None and w != loai for w, loai in zip(wanted, kinds))):
            return False
        return len(kinds) == 1 or (all(kinds) and len(set(kinds)) == len(kinds))

    @staticmethod
    def chon(pool, bua_an, gioi_han, used, deadline_check):
        """Exact slot/group matching; cost bounds never relax the requested category."""
        so_luong = bua_an["count"]
        wanted = bua_an.get("types") or [None] * so_luong
        if len(wanted) != so_luong or any((w is not None and w not in TYPES for w in wanted)):
            return None
        cac_nhom = {}
        for v in pool:
            loai = v.get("loaiMon")
            if loai is None and so_luong > 1:
                continue
            cac_nhom.setdefault(loai, []).append(v)
        if so_luong > len(cac_nhom):
            return None
        kinds = list(cac_nhom)
        bit = {loai: 1 << i for i, loai in enumerate(kinds)}
        cac_chi_phi = {loai: min((v["cost"] for v in nhom)) for loai, nhom in cac_nhom.items()}
        infinity = Decimal("Infinity")

        @lru_cache(None)
        def lower(vi_tri_mon, mask):
            deadline_check()
            if vi_tri_mon == so_luong:
                return Decimal(0)
            return min(
                (
                    cac_chi_phi[loai] + lower(vi_tri_mon + 1, mask | bit[loai])
                    for loai in kinds
                    if not mask & bit[loai]
                    and (wanted[vi_tri_mon] is None or wanted[vi_tri_mon] == loai)
                ),
                default=infinity,
            )

        if lower(0, 0) > gioi_han:
            return None
        ket_qua, mask, spent = ([], 0, Decimal(0))
        for vi_tri_mon in range(so_luong):
            for v in sorted(pool, key=lambda v: (used[v["maMon"]], v["cost"], v["maMon"])):
                deadline_check()
                loai = v.get("loaiMon")
                if (
                    loai not in bit
                    or mask & bit[loai]
                    or (wanted[vi_tri_mon] is not None and wanted[vi_tri_mon] != loai)
                ):
                    continue
                if spent + v["cost"] + lower(vi_tri_mon + 1, mask | bit[loai]) <= gioi_han:
                    ket_qua.append(v)
                    mask |= bit[loai]
                    spent += v["cost"]
                    break
            else:
                return None
        return ket_qua
