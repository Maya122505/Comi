"""Rice accompaniment identities and per-meal snapshots, without schema changes."""

import copy
import json
from decimal import Decimal, localcontext
from pathlib import Path

from backend.app.dung_chung.chon_mon import thoi_gian as meal_time
from backend.app.dung_chung.com_kem.dinh_luong import DinhLuongCom
from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.xac_thuc import dich_vu as auth

CONFIG = Path(__file__).resolve().parents[2] / "data" / "rice-side.json"
STAPLE_TYPES = {"MON_TINH_BOT", "MON_NUOC"}


class ComKem:
    """Nhóm xử lý com kem.

    Các method không giữ trạng thái giữa request. Kết nối SQL được truyền rõ
    ràng từ transaction của router; hàm tính toán thuần không tự ghi Database."""

    @staticmethod
    def co_mon_tinh_bot(ngu_canh, bua_an):
        return any(
            (
                ngu_canh["templates"][vid].get("loaiMon") in STAPLE_TYPES
                for vid in bua_an.get("versions", [])
            )
        )

    @staticmethod
    def danh_sach_ma():
        if not CONFIG.exists():
            return []
        return json.loads(CONFIG.read_text(encoding="utf8"))["dishes"]

    @staticmethod
    def la_mon_com(identity):
        return identity in {r["maMon"] for r in ComKem.danh_sach_ma()}

    @staticmethod
    def so_luong(gia_tri):
        if gia_tri is None:
            return None
        try:
            DinhLuongCom.so_gam_cho_bua(gia_tri)
            return str(Decimal(gia_tri))
        except (ValueError, TypeError, ArithmeticError):
            raise auth.AuthError(
                422,
                "INVALID_RICE_AMOUNT",
                "Vui lòng nhập số lon gạo lớn hơn 0, tối đa 3 chữ số thập phân cho lượng gam quy đổi.",
            ) from None

    @staticmethod
    def thanh_phan(ngu_canh, bua_an):
        tins = bua_an.get("riceTins")
        if tins is None or ComKem.co_mon_tinh_bot(ngu_canh, bua_an):
            return None
        tins = Decimal(tins)
        grams = DinhLuongCom.so_gam_cho_bua(tins)
        cac_lua_chon = ngu_canh.get("riceTemplates", {})
        vid = bua_an.get("riceVersion")
        if vid not in cac_lua_chon:
            raise auth.AuthError(
                409,
                "RICE_UNAVAILABLE",
                "Chưa đủ dữ liệu gạo hoặc dụng cụ nấu cơm. Cần nồi cơm điện, hoặc nồi và bếp; vui lòng kiểm tra hồ sơ.",
            )
        template = copy.deepcopy(cac_lua_chon[vid])
        if len(template["leaves"]) != 1:
            raise auth.AuthError(
                409,
                "RICE_UNAVAILABLE",
                "Công thức cơm kèm chưa hợp lệ. Vui lòng liên hệ quản trị viên.",
            )
        leaf = template["leaves"][0]
        try:
            with localcontext() as precision:
                precision.prec = 38
                leaf["soLuongChot"] = grams
                chi_phi = QuyTacCongThuc.tinh_tien_dong_da_chot(
                    grams * leaf["heSoNguon"], leaf["donGiaChot"], leaf["heSoQuyDoiChot"]
                )
                leaf["thanhTienChot"] = (
                    Decimal(0)
                    if leaf["maNguyenLieu"] in ngu_canh.get("pantryIngredients", ())
                    else chi_phi
                )
        except (ValueError, ArithmeticError):
            raise auth.AuthError(
                422,
                "RICE_COST_RANGE",
                "Lượng gạo hoặc chi phí vượt miền lưu trữ. Vui lòng giảm số lon.",
            ) from None
        template["cost"] = leaf["thanhTienChot"]
        template["tins"] = format(tins.normalize(), "f")
        template["grams"] = format(grams.normalize(), "f")
        return template

    @staticmethod
    def cac_thanh_phan(ngu_canh, bua_an):
        ket_qua = [ngu_canh["templates"][v] for v in bua_an["versions"]]
        rice = ComKem.thanh_phan(ngu_canh, bua_an)
        return ket_qua + ([rice] if rice else [])

    @staticmethod
    def chi_phi(ngu_canh, bua_an):
        rice = ComKem.thanh_phan(ngu_canh, bua_an)
        return rice["cost"] if rice else Decimal(0)

    @staticmethod
    def chon(ngu_canh, pool, bua_an, gioi_han, used, deadline_check):
        """Compare complete meal costs, including conditional rice, before reserving budget."""
        max_minutes = bua_an.get("maxMinutes")
        so_phut = ngu_canh.get("recipeMinutes", {})
        if bua_an.get("riceTins") is None:
            return meal_time.ThoiGianNau.chon(
                pool, bua_an, gioi_han, used, deadline_check, so_phut, max_minutes
            )
        cac_ung_vien = []
        wanted = bua_an.get("types") or [None] * bua_an["count"]
        san_co = {v.get("loaiMon") for v in pool} & STAPLE_TYPES
        for vi_tri_mon, request in enumerate(wanted):
            for loai in sorted(san_co):
                deadline_check()
                if request is not None and request != loai:
                    continue
                types = list(wanted)
                types[vi_tri_mon] = loai
                ket_qua = meal_time.ThoiGianNau.chon(
                    pool,
                    bua_an | {"types": types},
                    gioi_han,
                    used,
                    deadline_check,
                    so_phut,
                    max_minutes,
                )
                if ket_qua is not None:
                    cac_ung_vien.append(ket_qua)
        loi = None
        try:
            rice_cost = ComKem.chi_phi(ngu_canh, bua_an | {"versions": []})
            rice_minutes = so_phut.get(bua_an.get("riceVersion"))
            if max_minutes is None or rice_minutes is not None:
                ket_qua = meal_time.ThoiGianNau.chon(
                    [v for v in pool if v.get("loaiMon") not in STAPLE_TYPES],
                    bua_an,
                    gioi_han - rice_cost,
                    used,
                    deadline_check,
                    so_phut,
                    None if max_minutes is None else max_minutes - rice_minutes,
                )
            else:
                ket_qua = None
            if ket_qua is not None:
                cac_ung_vien.append(ket_qua)
        except auth.AuthError as e:
            if e.code not in {"RICE_UNAVAILABLE", "RICE_COST_RANGE"}:
                raise
            loi = e
        if not cac_ung_vien:
            if loi:
                raise loi
            return None
        return min(
            cac_ung_vien,
            key=lambda da_chon: (
                sum((used[v["maMon"]] for v in da_chon)) if max_minutes is None else 0,
                sum((v["cost"] for v in da_chon))
                + ComKem.chi_phi(
                    ngu_canh, bua_an | {"versions": [v["maPhienBan"] for v in da_chon]}
                ),
                tuple((v["maMon"] for v in da_chon)),
            ),
        )
