"""Structured recipe fields with compatibility for older embedded tags."""

import re

FIELDS = (
    "moTaNgan",
    "thoiGianChuanBi",
    "thoiGianNau",
    "doKho",
    "meoNau",
    "calo",
    "dam",
    "tinhBot",
    "chatBeo",
    "mucTieuDinhDuong",
)
LABELS = {
    "MÔ TẢ": "moTaNgan",
    "CHUẨN BỊ": "thoiGianChuanBi",
    "NẤU": "thoiGianNau",
    "THỜI GIAN": "thoiGianNau",
    "ĐỘ KHÓ": "doKho",
    "MẸO": "meoNau",
}


class NoiDungCongThuc:
    """Nhóm xử lý cong thuc.

    Các method không giữ trạng thái giữa request. Kết nối SQL được truyền rõ
    ràng từ transaction của router; hàm tính toán thuần không tự ghi Database."""

    @staticmethod
    def cac_truong(noi_dung):
        van_ban = noi_dung.get("huongDanCheBien") or ""
        ket_qua = dict.fromkeys(FIELDS)

        def extract(match):
            cac_gia_tri = {}
            for phan in match.group(1).split("|"):
                nhan, sep, gia_tri = phan.partition(":")
                khoa = LABELS.get(nhan.strip().upper())
                if not sep or not khoa or (not gia_tri.strip()):
                    return match.group(0)
                gia_tri = gia_tri.strip()
                if khoa in ("thoiGianChuanBi", "thoiGianNau"):
                    so_phut = re.fullmatch("([0-9]{1,9})\\s*(?:phút)?", gia_tri, re.I)
                    if not so_phut:
                        return match.group(0)
                    gia_tri = int(so_phut[1])
                cac_gia_tri[khoa] = gia_tri
            ket_qua.update(cac_gia_tri)
            return ""

        plain = re.sub("\\[([^\\[\\]]+)\\]", extract, van_ban)
        for khoa in FIELDS:
            if khoa in noi_dung and noi_dung[khoa] is not None:
                ket_qua[khoa] = noi_dung[khoa]
        return {"huongDanCheBien": plain.strip(), **ket_qua}

    @staticmethod
    def so_phut(noi_dung):
        du_lieu = NoiDungCongThuc.cac_truong(noi_dung)
        prep, cook = (du_lieu["thoiGianChuanBi"], du_lieu["thoiGianNau"])
        return None if prep is None or cook is None else prep + cook
