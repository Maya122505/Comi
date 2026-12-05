"""Estimated preparation and cooking time for an optional preview constraint."""

import re
from functools import lru_cache

from backend.app.dung_chung.chon_mon import loai_mon as dish_types

_METADATA = re.compile("\\[([^\\[\\]]+)\\]")
_TIME = re.compile("(CHUẨN BỊ|NẤU|THỜI GIAN)\\s*:\\s*([0-9]{1,9})\\s*phút", re.I)


class ThoiGianNau:
    """Nhóm xử lý chon mon.

    Các method không giữ trạng thái giữa request. Kết nối SQL được truyền rõ
    ràng từ transaction của router; hàm tính toán thuần không tự ghi Database."""

    @staticmethod
    def so_phut_cong_thuc(instructions):
        for block in _METADATA.findall(instructions or ""):
            cac_gia_tri = {}
            for truong in block.split("|"):
                match = _TIME.fullmatch(truong.strip())
                if match:
                    nhan, so_phut = match.groups()
                    khoa = "prep" if nhan.upper() == "CHUẨN BỊ" else "cook"
                    cac_gia_tri[khoa] = int(so_phut)
            if len(cac_gia_tri) == 2:
                return sum(cac_gia_tri.values())
        return None

    @staticmethod
    def uoc_tinh(so_phut, cac_phien_ban):
        cac_gia_tri = [so_phut.get(v) for v in cac_phien_ban]
        return None if None in cac_gia_tri else sum(cac_gia_tri)

    @staticmethod
    def chon(pool, bua_an, cost_limit, used, deadline_check, so_phut, time_limit):
        """Find the cheapest distinct-category combination within the time limit."""
        if time_limit is None:
            return dish_types.BoChonLoaiMon.chon(pool, bua_an, cost_limit, used, deadline_check)
        if time_limit < 0:
            return None
        so_luong = bua_an["count"]
        wanted = bua_an.get("types") or [None] * so_luong
        cac_nhom = {}
        for mon_an in pool:
            thoi_luong = so_phut.get(mon_an["maPhienBan"])
            loai = mon_an.get("loaiMon")
            if thoi_luong is None or thoi_luong > time_limit or (loai is None and so_luong > 1):
                continue
            cac_nhom.setdefault(loai, []).append((thoi_luong, mon_an))
        if so_luong > len(cac_nhom) or len(wanted) != so_luong:
            return None
        bits = {loai: 1 << i for i, loai in enumerate(cac_nhom)}

        @lru_cache(None)
        def best(vi_tri_mon, mask, con_lai):
            deadline_check()
            if vi_tri_mon == so_luong:
                return (0, 0, ())
            ket_qua = None
            for loai, options in cac_nhom.items():
                if mask & bits[loai] or (
                    wanted[vi_tri_mon] is not None and wanted[vi_tri_mon] != loai
                ):
                    continue
                for thoi_luong, mon_an in options:
                    if thoi_luong > con_lai:
                        continue
                    tail = best(vi_tri_mon + 1, mask | bits[loai], con_lai - thoi_luong)
                    if tail is not None:
                        ung_vien = (
                            mon_an["cost"] + tail[0],
                            used[mon_an["maMon"]] + tail[1],
                            (mon_an["maPhienBan"], *tail[2]),
                        )
                        if ket_qua is None or ung_vien < ket_qua:
                            ket_qua = ung_vien
            return ket_qua

        ket_qua = best(0, 0, time_limit)
        if ket_qua is None or ket_qua[0] > cost_limit:
            return None
        by_version = {mon_an["maPhienBan"]: mon_an for mon_an in pool}
        return [by_version[phien_ban] for phien_ban in ket_qua[2]]
