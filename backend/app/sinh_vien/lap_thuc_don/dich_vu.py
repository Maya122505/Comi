"""UC3.1 stateless signed previews, exact counts and atomic RC1 confirmation."""

import base64
import copy
import datetime as dt
import hashlib
import hmac
import json
import os
import secrets
import time
from collections import Counter
from decimal import Decimal, localcontext

import sqlalchemy as sa

from backend.app.dung_chung.chon_mon import loai_mon as dish_types
from backend.app.dung_chung.chon_mon import thoi_gian as meal_time
from backend.app.dung_chung.com_kem import com_kem as rice_side
from backend.app.dung_chung.cong_thuc import noi_dung as recipe_content
from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.ho_so import dich_vu as ho_so
from backend.app.sinh_vien.thuc_don import dich_vu as menus

KEY = (
    os.getenv("COMI_PREVIEW_SECRET") or os.getenv("MAMPLAN_PREVIEW_SECRET", "")
).encode() or secrets.token_bytes(32)
ORDER = {"SANG": 0, "TRUA": 1, "TOI": 2}
# Technical deadline; never a business dish-count cap.
SEARCH_SECONDS = 8.0
MEAL_LABELS = {"SANG": "sáng", "TRUA": "trưa", "TOI": "tối"}


class DichVuLapThucDon:
    """Xử lý DichVuLapThucDon.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    @staticmethod
    def hien_thi_tien(gia_tri):
        return f"{gia_tri:,.0f}".replace(",", ".") + "đ"

    @staticmethod
    def tong_tien_an_ngoai(cac_bua_an_ngoai):
        """Derive the summary strictly from detailed eat-out rows."""
        return sum(
            (Decimal(dong["chiPhi"]) for dong in (cac_bua_an_ngoai or [])), Decimal(0)
        )

    @staticmethod
    def xac_nhan_tong_tien_an_ngoai(tong_client, cac_bua_an_ngoai):
        """Reject a summary that is not exactly backed by detail rows."""
        tong_chi_tiet = DichVuLapThucDon.tong_tien_an_ngoai(cac_bua_an_ngoai)
        if Decimal(str(tong_client)) != tong_chi_tiet:
            raise auth.AuthError(
                409,
                "STALE_PREVIEW",
                "Tổng tiền ăn ngoài không khớp các bữa chi tiết. Vui lòng tạo lại bản xem trước.",
            )
        return tong_chi_tiet

    @staticmethod
    def nhan_bua(bua_an):
        ngay = dt.date.fromisoformat(str(bua_an["date"]))
        return f"Bữa {MEAL_LABELS[bua_an['loaiBua']]} ngày {ngay:%d/%m/%Y}"

    @staticmethod
    def lay_bang(n):
        return ho_so.DichVuHoSo.lay_bang(n)

    @staticmethod
    def bam_du_lieu(gia_tri):
        return hashlib.sha256(
            json.dumps(
                gia_tri, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str
            ).encode()
        ).hexdigest()

    @staticmethod
    def ma_hoa(gia_tri):
        du_lieu_goc = json.dumps(
            gia_tri, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
        noi_dung = base64.urlsafe_b64encode(du_lieu_goc).decode().rstrip("=")
        return noi_dung + "." + hmac.new(KEY, noi_dung.encode(), hashlib.sha256).hexdigest()

    @staticmethod
    def giai_ma(gia_tri, ma_tai_khoan):
        try:
            noi_dung, signature = gia_tri.split(".")
            if not hmac.compare_digest(
                signature, hmac.new(KEY, noi_dung.encode(), hashlib.sha256).hexdigest()
            ):
                raise ValueError()
            du_lieu = json.loads(base64.urlsafe_b64decode(noi_dung + "=" * (-len(noi_dung) % 4)))
            if du_lieu["account"] != ma_tai_khoan:
                raise auth.AuthError(
                    403, "PREVIEW_OWNER", "Bản xem trước không thuộc tài khoản của bạn."
                )
            return du_lieu
        except (ValueError, KeyError, TypeError, UnicodeError):
            raise auth.AuthError(
                409,
                "INVALID_PREVIEW",
                "Bản xem trước không hợp lệ hoặc ứng dụng đã khởi động lại. Vui lòng tạo lại.",
            ) from None

    @staticmethod
    def kiem_tra_thoi_han(han_xu_ly):
        if time.monotonic() > han_xu_ly:
            raise auth.AuthError(
                503,
                "PLANNING_TIMEOUT",
                "Quá thời gian xử lý thực đơn. Vui lòng thử lại; chưa xác định được phương án phù hợp.",
            )

    @staticmethod
    def kiem_tra_ngay_bat_dau(ngay_bat_dau):
        monday = menus.DichVuThucDon.dau_tuan(ngay_bat_dau)
        if monday < menus.DichVuThucDon.dau_tuan():
            raise auth.AuthError(
                422,
                "PAST_WEEK",
                "Không thể lập thực đơn lùi tuần. Vui lòng chọn tuần hiện tại hoặc tương lai.",
            )
        return monday

    def doc_cac_dong(self, ten):
        ket_noi = self.ket_noi
        obj = DichVuLapThucDon.lay_bang(ten)
        return (
            ket_noi.execute(
                sa.select(obj)
                .order_by(*obj.primary_key)
                .with_hint(obj, "WITH (HOLDLOCK)", dialect_name="mssql")
            )
            .mappings()
            .all()
        )

    def tao_ngu_canh(self, ma_tai_khoan, han_xu_ly):
        ket_noi = self.ket_noi
        p = ho_so.DichVuHoSo(ket_noi).lay_hien_tai(ma_tai_khoan)
        if not p["complete"] or p["cheDoAn"] not in ("AN_MAN", "CHAY_TRUONG", "CHAY_LINH_HOAT"):
            raise auth.AuthError(
                409,
                "PROFILE_INCOMPLETE",
                "Vui lòng hoàn thiện ngân sách, dụng cụ và chế độ ăn trong Hồ sơ trước khi tạo thực đơn.",
            )
        so_nguoi = p["soNguoiAn"]
        cac_dung_cu = {v["maDungCu"] for v in p["dungCu"]} | set(
            ket_noi.execute(
                sa.select(DichVuLapThucDon.lay_bang("DungCu").c.maDungCu)
                .join(
                    DichVuLapThucDon.lay_bang("DeXuatMon"),
                    DichVuLapThucDon.lay_bang("DeXuatMon").c.maDeXuat
                    == DichVuLapThucDon.lay_bang("DungCu").c.maDeXuatNguon,
                )
                .where(
                    DichVuLapThucDon.lay_bang("DungCu").c.trangThai == "RIENG_TU",
                    DichVuLapThucDon.lay_bang("DeXuatMon").c.maNguoiGui == ma_tai_khoan,
                )
            ).scalars()
        )
        avoid = {v["maNguyenLieu"] for v in p["diUng"] + p["khongMuonAn"]}
        pantry_set = set(
            ket_noi.execute(
                sa.select(DichVuLapThucDon.lay_bang("TuLanhSinhVien").c.maNguyenLieu).where(
                    DichVuLapThucDon.lay_bang("TuLanhSinhVien").c.maTaiKhoan == ma_tai_khoan
                )
            ).scalars()
        )
        from backend.app.sinh_vien.gia_ca_nhan.dich_vu import DichVuGiaCaNhan

        he_so_gia = Decimal(str(p.get("heSoGiaKhuVuc") or "1.00"))
        gia_ca_nhan_map = DichVuGiaCaNhan(ket_noi).lay_ban_do_gia_ca_nhan(ma_tai_khoan)
        catalog = {
            ten: self.doc_cac_dong(ten)
            for ten in (
                "MonAn",
                "PhienBanMon",
                "DonVi",
                "NguyenLieu",
                "NhomNguyenLieu",
                "NguyenLieuDonVi",
                "CongThucNguyenLieu",
                "MonDungCu",
                "BuaPhuHop",
            )
        }
        DichVuLapThucDon.kiem_tra_thoi_han(han_xu_ly)
        cac_mon_an = {v["maMon"]: v for v in catalog["MonAn"]}
        cac_don_vi = {v["maDonVi"]: v for v in catalog["DonVi"]}
        cac_nguyen_lieu = {v["maNguyenLieu"]: v for v in catalog["NguyenLieu"]}
        seasoning_groups = {
            dong["maNhom"] for dong in catalog["NhomNguyenLieu"] if dong["tenNhom"] == "Gia vị"
        }
        reusable = {
            code
            for code, dong in cac_nguyen_lieu.items()
            if dong["maNhom"] not in seasoning_groups and dong["tenNguyenLieu"] != "nước lọc"
        }
        factors = {
            (v["maNguyenLieu"], v["maDonVi"]): v["heSoQuyDoi"] for v in catalog["NguyenLieuDonVi"]
        }
        templates = {}
        rice_templates = {}
        recipe_minutes = {}
        rice_ids = {r["maMon"] for r in rice_side.ComKem.danh_sach_ma()}
        own_sources = (
            set(
                ket_noi.execute(
                    sa.select(DichVuLapThucDon.lay_bang("DeXuatMon").c.maDeXuat).where(
                        DichVuLapThucDon.lay_bang("DeXuatMon").c.maNguoiGui == ma_tai_khoan
                    )
                ).scalars()
            )
            if any((d.get("maDeXuatNguon") is not None for d in cac_mon_an.values()))
            else set()
        )
        for phien_ban in catalog["PhienBanMon"]:
            DichVuLapThucDon.kiem_tra_thoi_han(han_xu_ly)
            vid = phien_ban["maPhienBan"]
            if phien_ban["trangThaiPhienBan"] != "HIEU_LUC" or not (
                cac_mon_an[phien_ban["maMon"]]["trangThai"] == "CONG_KHAI"
                or (
                    cac_mon_an[phien_ban["maMon"]]["trangThai"] == "RIENG_TU"
                    and cac_mon_an[phien_ban["maMon"]].get("maDeXuatNguon") in own_sources
                )
            ):
                continue
            if phien_ban["loaiChayMan"] not in ("CHAY", "MAN"):
                continue
            bat_buoc = [v for v in catalog["MonDungCu"] if v["maPhienBan"] == vid]
            suitable = sorted(
                (v["loaiBua"] for v in catalog["BuaPhuHop"] if v["maPhienBan"] == vid)
            )
            cong_thuc = [v for v in catalog["CongThucNguyenLieu"] if v["maPhienBan"] == vid]
            if (
                not bat_buoc
                or not suitable
                or (not cong_thuc)
                or (not {v["maDungCu"] for v in bat_buoc} <= cac_dung_cu)
            ):
                continue
            leaves = []
            try:
                for thanh_phan in cong_thuc:
                    ing = cac_nguyen_lieu[thanh_phan["maNguyenLieu"]]
                    if (
                        ing["maNguyenLieu"] in avoid
                        or ing["trangThai"] != "DANG_SU_DUNG"
                        or ing["giaThamChieu"] is None
                    ):
                        raise ValueError()
                    standard, priced = (ing["maDonViChuan"], ing["maDonViTinhGia"])
                    with localcontext() as ngu_canh:
                        ngu_canh.prec = 38
                        factor = factors[ing["maNguyenLieu"], priced]
                        source_factor = factors[ing["maNguyenLieu"], thanh_phan["maDonVi"]]
                        if (
                            factors[ing["maNguyenLieu"], standard] != 1
                            or source_factor <= 0
                            or factor <= 0
                        ):
                            raise ValueError()
                        source_q = thanh_phan["soLuong"] * (
                            1 if phien_ban["maMon"] in rice_ids else so_nguoi
                        )
                        q = source_q * source_factor
                        if (
                            source_q <= 0
                            or source_q >= Decimal("1000000000000000")
                            or source_q.quantize(Decimal(".001")) != source_q
                            or (q <= 0)
                            or (q >= Decimal("1000000000000000"))
                        ):
                            raise ValueError()
                        don_gia = DichVuGiaCaNhan.tinh_gia_hieu_luc(
                            ing["giaThamChieu"],
                            gia_ca_nhan_map.get(ing["maNguyenLieu"]),
                            he_so_gia,
                        )
                        chi_phi = QuyTacCongThuc.tinh_tien_dong_da_chot(q, don_gia, factor)
                    leaves.append(
                        {
                            "maNguyenLieu": ing["maNguyenLieu"],
                            "tenNguyenLieuChot": ing["tenNguyenLieu"],
                            "maDonViSoLuongChot": thanh_phan["maDonVi"],
                            "maDonViChuan": standard,
                            "heSoNguon": source_factor,
                            "kyHieuDonViChot": cac_don_vi[thanh_phan["maDonVi"]]["kyHieu"],
                            "maDonViTinhGiaChot": priced,
                            "soLuongChot": source_q,
                            "donGiaChot": don_gia,
                            "heSoQuyDoiChot": factor,
                            "kyHieuDonViTinhGiaChot": cac_don_vi[priced]["kyHieu"],
                            "thanhTienChot": Decimal(0)
                            if ing["maNguyenLieu"] in pantry_set
                            else chi_phi,
                        }
                    )
            except (ValueError, KeyError, ArithmeticError):
                continue
            templates[vid] = {
                "maPhienBan": vid,
                "maMon": phien_ban["maMon"],
                "tenMon": phien_ban["tenMon"],
                "loaiChayMan": phien_ban["loaiChayMan"],
                "meals": suitable,
                "loaiMon": phien_ban.get("loaiMon"),
                "duongDanAnh": phien_ban.get("duongDanAnh"),
                "calo": phien_ban.get("calo"),
                "dam": float(phien_ban["dam"]) if phien_ban.get("dam") is not None else None,
                "tinhBot": float(phien_ban["tinhBot"])
                if phien_ban.get("tinhBot") is not None
                else None,
                "chatBeo": float(phien_ban["chatBeo"])
                if phien_ban.get("chatBeo") is not None
                else None,
                "mucTieuDinhDuong": phien_ban.get("mucTieuDinhDuong"),
                "leaves": leaves,
                "cost": sum((v["thanhTienChot"] for v in leaves)),
                "toolSnapshots": [(v["maDungCu"], v["tenDungCuChot"]) for v in bat_buoc],
            }
            recipe_minutes[vid] = recipe_content.NoiDungCongThuc.so_phut(phien_ban)
            if phien_ban["maMon"] in rice_ids:
                if (
                    len(leaves) == 1
                    and leaves[0]["maNguyenLieu"] == "NL1386"
                    and (leaves[0]["kyHieuDonViChot"] == "g")
                    and (phien_ban["loaiChayMan"] == "CHAY")
                ):
                    rice_templates[vid] = templates[vid]
                templates.pop(vid)
        profile_basis = {
            "budget": p["nganSachTuan"],
            "people": so_nguoi,
            "diet": p["cheDoAn"],
            "days": p["ngayAnChay"],
            "excludedDays": p.get("ngayKhongAnChay", []),
            "lunarPolicy": "lunar-1-15-v1",
            "tools": sorted(cac_dung_cu),
            "avoid": sorted(avoid),
        }
        favorite_set = set(
            ket_noi.execute(
                sa.select(DichVuLapThucDon.lay_bang("MonYeuThich").c.maMon).where(
                    DichVuLapThucDon.lay_bang("MonYeuThich").c.maTaiKhoan == ma_tai_khoan
                )
            ).scalars()
        )
        blocked_set = set()
        try:
            blocked_tbl = DichVuLapThucDon.lay_bang("MonKhongThich")
            blocked_set = set(
                ket_noi.execute(
                    sa.select(blocked_tbl.c.maMon).where(
                        blocked_tbl.c.maTaiKhoan == ma_tai_khoan
                    )
                ).scalars()
            )
        except Exception:
            blocked_set = set()
        if blocked_set:
            templates = {
                vid: tpl for vid, tpl in templates.items() if tpl["maMon"] not in blocked_set
            }
        return {
            "profile": p,
            "profileBasis": profile_basis,
            "budget": Decimal(p["nganSachTuan"]),
            "templates": templates,
            "riceTemplates": rice_templates,
            "recipeMinutes": recipe_minutes,
            "reusableIngredients": reusable,
            "pantryIngredients": pantry_set,
            "favoriteDishes": favorite_set,
            "ownRecipeDishes": {
                mon_an["maMon"]
                for mon_an in cac_mon_an.values()
                if mon_an.get("maDeXuatNguon") in own_sources
            },
        }

    @staticmethod
    def mon_hop_le(ngu_canh, bua_an):
        vegetarian = ho_so.DichVuHoSo.la_ngay_an_chay(ngu_canh["profile"], bua_an["date"])
        target_goal = ngu_canh["profile"].get("mucTieuDinhDuong")
        target_cal = ngu_canh["profile"].get("mucTieuCaloNgay")
        health_mode = ngu_canh["profile"].get("cheDoSucKhoe") or "BINH_THUONG"
        meal_cal_cap = int(target_cal * 0.55) if target_cal else None

        def _sort_key(v):
            goal_rank = 0 if (not target_goal or v.get("mucTieuDinhDuong") == target_goal) else 1
            cal_rank = (
                0
                if (not meal_cal_cap or v.get("calo") is None or v["calo"] <= meal_cal_cap)
                else 1
            )
            health_rank = 0
            if health_mode == "IT_TINH_BOT" and v.get("tinhBot") is not None:
                health_rank = 0 if v["tinhBot"] <= 25 else 1
            elif health_mode == "GIAU_DAM" and v.get("dam") is not None:
                health_rank = 0 if v["dam"] >= 20 else 1
            elif health_mode == "IT_BEO" and v.get("chatBeo") is not None:
                health_rank = 0 if v["chatBeo"] <= 12 else 1
            return (goal_rank, health_rank, cal_rank, v["cost"], v["maMon"])

        return sorted(
            (
                ngu_canh["templates"][phien_ban]
                for phien_ban, v in ngu_canh["templates"].items()
                if bua_an["loaiBua"] in v["meals"]
                and (not vegetarian or v["loaiChayMan"] == "CHAY")
            ),
            key=_sort_key,
        )

    @staticmethod
    def so_phut_du_kien(ngu_canh, bua_an):
        cac_phien_ban = list(bua_an["versions"])
        if bua_an.get("riceTins") is not None and (
            not rice_side.ComKem.co_mon_tinh_bot(ngu_canh, bua_an)
        ):
            cac_phien_ban.append(bua_an.get("riceVersion"))
        return meal_time.ThoiGianNau.uoc_tinh(ngu_canh.get("recipeMinutes", {}), cac_phien_ban)

    @staticmethod
    def trong_gioi_han_thoi_gian(ngu_canh, bua_an):
        maximum = bua_an.get("maxMinutes")
        if maximum is None:
            return True
        estimate = DichVuLapThucDon.so_phut_du_kien(ngu_canh, bua_an)
        return estimate is not None and estimate <= maximum

    @staticmethod
    def co_so_tinh(ngu_canh, cac_bua_an):
        return DichVuLapThucDon.bam_du_lieu(
            {
                **(
                    {
                        "mealMinutes": [
                            DichVuLapThucDon.so_phut_du_kien(ngu_canh, bua_an)
                            for bua_an in cac_bua_an
                            if bua_an.get("maxMinutes") is not None
                        ]
                    }
                    if any((bua_an.get("maxMinutes") is not None for bua_an in cac_bua_an))
                    else {}
                ),
                "profile": ngu_canh["profileBasis"],
                "recipes": [
                    ngu_canh["templates"][vid]
                    for bua_an in cac_bua_an
                    for vid in bua_an["versions"]
                ],
                "rice": [
                    rice_side.ComKem.thanh_phan(ngu_canh, m)
                    for m in cac_bua_an
                    if m.get("riceTins") is not None
                ],
            }
        )

    @staticmethod
    def ngan_sach_ngay(ngan_sach):
        """Approved equal seven-day allocation; unused days/remainder do not transfer."""
        return Decimal(int(Decimal(ngan_sach)) // 7)

    @staticmethod
    def he_so_bua(bua_an):
        try:
            m = int(bua_an.get("multiplier", 1))
            return m if 1 <= m <= 4 else 1
        except (TypeError, ValueError):
            return 1

    @staticmethod
    def chi_phi_theo_ngay(ngu_canh, cac_bua_an):
        cac_tong = {}
        for bua_an in cac_bua_an:
            mult = DichVuLapThucDon.he_so_bua(bua_an)
            meal_cost = sum(
                (ngu_canh["templates"][vid]["cost"] for vid in bua_an["versions"]), Decimal(0)
            ) + rice_side.ComKem.chi_phi(ngu_canh, bua_an)
            cac_tong[bua_an["date"]] = cac_tong.get(bua_an["date"], Decimal(0)) + meal_cost * mult
        return cac_tong

    @staticmethod
    def an_ngoai_theo_ngay(ngu_canh):
        cac_tong = Counter()
        for dong in ngu_canh.get("eatOutMeals", []):
            cac_tong[dong["ngayAn"]] += Decimal(dong["chiPhi"])
        return cac_tong

    @staticmethod
    def gioi_han_tong_ngay(ngu_canh):
        return DichVuLapThucDon.ngan_sach_ngay(
            ngu_canh["budget"] + ngu_canh.get("eatOutTotal", Decimal(0))
        )

    @staticmethod
    def ngan_sach_ngay_con_lai(ngu_canh, ngay):
        return (
            DichVuLapThucDon.gioi_han_tong_ngay(ngu_canh)
            - DichVuLapThucDon.an_ngoai_theo_ngay(ngu_canh)[ngay]
        )

    @staticmethod
    def trong_ngan_sach_ngay(ngu_canh, cac_bua_an):
        cac_tong = DichVuLapThucDon.an_ngoai_theo_ngay(ngu_canh)
        cac_tong.update(DichVuLapThucDon.chi_phi_theo_ngay(ngu_canh, cac_bua_an))
        return all(
            (
                gia_tri <= DichVuLapThucDon.gioi_han_tong_ngay(ngu_canh)
                for gia_tri in cac_tong.values()
            )
        )

    @staticmethod
    def du_lieu_xem_truoc(ngu_canh, ma_tai_khoan, ngay_bat_dau, cac_bua_an):
        ket_qua = []
        tong = Decimal(0)
        for bua_an in cac_bua_an:
            mult = DichVuLapThucDon.he_so_bua(bua_an)
            cac_mon_an = []
            rice = rice_side.ComKem.thanh_phan(ngu_canh, bua_an)
            if rice:
                tong += rice["cost"] * mult
            for vid in bua_an["versions"]:
                v = ngu_canh["templates"][vid]
                tong += v["cost"] * mult
                pantry_hits = len(
                    {r["maNguyenLieu"] for r in v["leaves"]}
                    & ngu_canh.get("pantryIngredients", set())
                )
                is_fav = v["maMon"] in ngu_canh.get("favoriteDishes", set())
                cac_mon_an.append(
                    {
                        k: v[k]
                        for k in ("maPhienBan", "maMon", "tenMon", "loaiChayMan", "duongDanAnh")
                        if k in v
                    }
                    | {
                        "chiPhi": str(v["cost"] * mult),
                        "loaiMon": v.get("loaiMon"),
                        "pantryCount": pantry_hits,
                        "isFavorite": is_fav,
                    }
                )
            ket_qua.append(
                {k: bua_an[k] for k in ("date", "loaiBua", "count")}
                | {
                    **(
                        {
                            "maxMinutes": bua_an["maxMinutes"],
                            "estimatedMinutes": DichVuLapThucDon.so_phut_du_kien(ngu_canh, bua_an),
                        }
                        if bua_an.get("maxMinutes") is not None
                        else {}
                    ),
                    "multiplier": mult,
                    "dishes": cac_mon_an,
                    "types": bua_an.get("types"),
                    "rice": {
                        "tins": rice["tins"],
                        "grams": rice["grams"] * mult,
                        "chiPhi": str(rice["cost"] * mult),
                    }
                    if rice
                    else None,
                    "riceSkippedForStaple": bua_an.get("riceTins") is not None
                    and rice_side.ComKem.co_mon_tinh_bot(ngu_canh, bua_an),
                }
            )
        claims = {
            "account": ma_tai_khoan,
            "start": ngay_bat_dau.isoformat(),
            "meals": cac_bua_an,
            "basis": DichVuLapThucDon.co_so_tinh(ngu_canh, cac_bua_an),
            **(
                {
                    "eatOutDraft": ngu_canh["eatOutDraft"],
                    "eatOutExisting": ngu_canh["eatOutExisting"],
                }
                if "eatOutDraft" in ngu_canh
                else {}
            ),
            "eatOutTotal": str(ngu_canh.get("eatOutTotal", Decimal(0))),
        }
        return {
            "start": ngay_bat_dau.isoformat(),
            "meals": ket_qua,
            "nganSach": str(ngu_canh["budget"]),
            **({"eatOutMeals": ngu_canh["eatOutMeals"]} if "eatOutMeals" in ngu_canh else {}),
            "eatOutTotal": str(ngu_canh.get("eatOutTotal", Decimal(0))),
            "soNguoiAn": ngu_canh["profile"].get("soNguoiAn", 1),
            "nganSachNgay": str(DichVuLapThucDon.gioi_han_tong_ngay(ngu_canh)),
            "duToanTheoNgay": {
                ngay: str(gia_tri)
                for ngay, gia_tri in DichVuLapThucDon.chi_phi_theo_ngay(
                    ngu_canh, cac_bua_an
                ).items()
            },
            "tongDuToan": str(tong),
            "chenhLech": str(ngu_canh["budget"] - tong),
            "proof": DichVuLapThucDon.ma_hoa(claims),
        }

    @staticmethod
    def chon_tuan_it_trung(pools, cac_so_luong, ngan_sach, han_xu_ly):
        """Min-cost bipartite flow: try avoiding week repetition before the allowed fallback."""
        variants = {v["maPhienBan"]: v for pool in pools for v in pool}
        needed = sum(cac_so_luong)
        if needed > len(variants):
            return None
        vids = sorted(variants)
        nguon = 0
        meal_offset = 1 + len(vids)
        sink = meal_offset + len(pools)
        graph = [[] for _ in range(sink + 1)]

        def edge(a, b, capacity, chi_phi):
            forward = [b, len(graph[b]), capacity, chi_phi]
            reverse = [a, len(graph[a]), 0, -chi_phi]
            graph[a].append(forward)
            graph[b].append(reverse)
            return forward

        indices = {vid: 1 + i for i, vid in enumerate(vids)}
        for vid in vids:
            DichVuLapThucDon.kiem_tra_thoi_han(han_xu_ly)
            edge(nguon, indices[vid], 1, 0)
        assignments = []
        for i, pool in enumerate(pools):
            for v in pool:
                assignments.append(
                    (
                        i,
                        v["maPhienBan"],
                        edge(indices[v["maPhienBan"]], meal_offset + i, 1, int(v["cost"])),
                    )
                )
            edge(meal_offset + i, sink, cac_so_luong[i], 0)
        chi_phi = 0
        for _ in range(needed):
            DichVuLapThucDon.kiem_tra_thoi_han(han_xu_ly)
            distances = [None] * len(graph)
            parents = [None] * len(graph)
            distances[nguon] = 0
            for _ in range(len(graph) - 1):
                DichVuLapThucDon.kiem_tra_thoi_han(han_xu_ly)
                da_thay_doi = False
                for a, edges in enumerate(graph):
                    if distances[a] is None:
                        continue
                    for j, e in enumerate(edges):
                        if e[2] and (
                            distances[e[0]] is None or distances[a] + e[3] < distances[e[0]]
                        ):
                            distances[e[0]] = distances[a] + e[3]
                            parents[e[0]] = (a, j)
                            da_thay_doi = True
                if not da_thay_doi:
                    break
            if distances[sink] is None:
                return None
            node = sink
            while node != nguon:
                a, j = parents[node]
                e = graph[a][j]
                e[2] -= 1
                graph[node][e[1]][2] += 1
                node = a
            chi_phi += distances[sink]
        if chi_phi > ngan_sach:
            return None
        ket_qua = [[] for _ in pools]
        for i, vid, e in assignments:
            if e[2] == 0:
                ket_qua[i].append(vid)
        return ket_qua

    @staticmethod
    def uu_tien_nguyen_lieu_bua_trua(ngu_canh, cac_bua_an, pools, han_xu_ly):
        """Improve an already feasible menu without adding repeated dishes."""
        lunches = {bua_an["date"]: bua_an for bua_an in cac_bua_an if bua_an["loaiBua"] == "TRUA"}
        if not lunches or not ngu_canh.get("reusableIngredients"):
            return
        templates = ngu_canh["templates"]
        keys = {
            vid: {dong["maNguyenLieu"] for dong in mon_an["leaves"]}
            & ngu_canh["reusableIngredients"]
            for vid, mon_an in templates.items()
        }
        cac_chi_phi = DichVuLapThucDon.chi_phi_theo_ngay(ngu_canh, cac_bua_an)
        tong = sum(cac_chi_phi.values())
        used = Counter((vid for bua_an in cac_bua_an for vid in bua_an["versions"]))
        for bua_an, pool in zip(cac_bua_an, pools):
            ngay = bua_an["date"]
            if bua_an["loaiBua"] != "TOI" or ngay not in lunches:
                continue
            lunch = set().union(*(keys[vid] for vid in lunches[ngay]["versions"]))
            if not lunch:
                continue
            for vi_tri_mon, old in enumerate(bua_an["versions"][:]):
                others = set(bua_an["versions"]) - {old}
                shared = lunch - set().union(*(keys[vid] for vid in others))
                best_score = len(shared & keys[old])
                old_rice = rice_side.ComKem.chi_phi(ngu_canh, bua_an)
                best = None
                for ung_vien in pool:
                    if time.monotonic() >= han_xu_ly:
                        return
                    vid = ung_vien["maPhienBan"]
                    score = len(shared & keys[vid])
                    if score <= best_score or vid in others or used[vid] >= used[old]:
                        continue
                    trial = bua_an | {"versions": bua_an["versions"][:]}
                    trial["versions"][vi_tri_mon] = vid
                    if not dish_types.BoChonLoaiMon.khop_yeu_cau(
                        templates, trial
                    ) or not DichVuLapThucDon.trong_gioi_han_thoi_gian(ngu_canh, trial):
                        continue
                    try:
                        mult = DichVuLapThucDon.he_so_bua(bua_an)
                        delta = (
                            ung_vien["cost"]
                            - ngu_canh["templates"][old]["cost"]
                            + rice_side.ComKem.chi_phi(ngu_canh, trial)
                            - old_rice
                        ) * mult
                    except auth.AuthError:
                        continue
                    if tong + delta <= ngu_canh["budget"] and cac_chi_phi[
                        ngay
                    ] + delta <= DichVuLapThucDon.ngan_sach_ngay_con_lai(ngu_canh, ngay):
                        best = (vid, delta)
                        best_score = score
                if best is not None:
                    vid, delta = best
                    bua_an["versions"][vi_tri_mon] = vid
                    used[old] -= 1
                    used[vid] += 1
                    tong += delta
                    cac_chi_phi[ngay] += delta

    @staticmethod
    def uu_tien_kho_va_yeu_thich(
        ngu_canh,
        cac_bua_an,
        pools,
        han_xu_ly,
        prefer_pantry=True,
        prefer_favorites=True,
        priority_order=None,
    ):
        """Improve eligible meals using the student's selected ranking or legacy scoring."""
        if priority_order == []:
            return
        pantry_ings = ngu_canh.get("pantryIngredients", set()) if prefer_pantry else set()
        favorites = ngu_canh.get("favoriteDishes", set()) if prefer_favorites else set()
        own_recipes = ngu_canh.get("ownRecipeDishes", set())
        if not own_recipes and (not pantry_ings) and (not favorites):
            return
        templates = ngu_canh["templates"]

        def dish_score(vid):
            t_dish = templates[vid]
            ing_hits = (
                len({dong["maNguyenLieu"] for dong in t_dish["leaves"]} & pantry_ings)
                if pantry_ings
                else 0
            )
            fav_hit = 3 if t_dish["maMon"] in favorites else 0
            if priority_order is not None:
                scores = {
                    "OWN": t_dish["maMon"] in own_recipes,
                    "FAVORITES": fav_hit,
                    "PANTRY": ing_hits,
                }
                return tuple((scores[khoa] for khoa in priority_order))
            return (t_dish["maMon"] in own_recipes, fav_hit + ing_hits * 2)

        cac_chi_phi = DichVuLapThucDon.chi_phi_theo_ngay(ngu_canh, cac_bua_an)
        tong = sum(cac_chi_phi.values())
        used = Counter(
            (templates[vid]["maMon"] for bua_an in cac_bua_an for vid in bua_an["versions"])
        )
        for bua_an, pool in zip(cac_bua_an, pools):
            ngay = bua_an["date"]
            for vi_tri_mon, old in enumerate(bua_an["versions"][:]):
                old_score = dish_score(old)
                others = set(bua_an["versions"]) - {old}
                old_rice = rice_side.ComKem.chi_phi(ngu_canh, bua_an)
                best = None
                best_score = old_score
                for ung_vien in pool:
                    if time.monotonic() >= han_xu_ly:
                        return
                    vid = ung_vien["maPhienBan"]
                    score = dish_score(vid)
                    if score <= best_score or vid in others:
                        continue
                    if ung_vien["maMon"] != templates[old]["maMon"] and used[ung_vien["maMon"]] > 0:
                        continue
                    trial = bua_an | {"versions": bua_an["versions"][:]}
                    trial["versions"][vi_tri_mon] = vid
                    if not dish_types.BoChonLoaiMon.khop_yeu_cau(
                        templates, trial
                    ) or not DichVuLapThucDon.trong_gioi_han_thoi_gian(ngu_canh, trial):
                        continue
                    try:
                        mult = DichVuLapThucDon.he_so_bua(bua_an)
                        delta = (
                            ung_vien["cost"]
                            - ngu_canh["templates"][old]["cost"]
                            + rice_side.ComKem.chi_phi(ngu_canh, trial)
                            - old_rice
                        ) * mult
                    except auth.AuthError:
                        continue
                    if tong + delta <= ngu_canh["budget"] and cac_chi_phi[
                        ngay
                    ] + delta <= DichVuLapThucDon.ngan_sach_ngay_con_lai(ngu_canh, ngay):
                        best = (vid, delta)
                        best_score = score
                if best is not None:
                    vid, delta = best
                    bua_an["versions"][vi_tri_mon] = vid
                    used[templates[old]["maMon"]] -= 1
                    used[templates[vid]["maMon"]] += 1
                    tong += delta
                    cac_chi_phi[ngay] += delta

    @staticmethod
    def bua_dung_lai(ngay, loai, he_so):
        for _ in range(he_so - 1):
            if loai == "SANG":
                loai = "TRUA"
            elif loai == "TRUA":
                loai = "TOI"
            else:
                ngay += dt.timedelta(days=1)
                loai = "TRUA"
            yield (ngay, loai)

    def _lock_account(self, account_id, write=False):
        menus.DichVuThucDon(self.ket_noi).khoa_tai_khoan(account_id, write)

    def _existing_eatout(self, account_id, start, end):
        tbl = DichVuLapThucDon.lay_bang("BuaAnNgoai")
        return {
            (row.ngayAn, row.loaiBua): (int(row.chiPhi), row.ghiChu)
            for row in self.ket_noi.execute(
                sa.select(tbl.c.ngayAn, tbl.c.loaiBua, tbl.c.chiPhi, tbl.c.ghiChu).where(
                    tbl.c.maTaiKhoan == account_id, tbl.c.ngayAn.between(start, end)
                )
            )
        }

    def nhap_an_ngoai(self, ma_tai_khoan, ngay_bat_dau, cac_bua_an, entries):
        ngay_ket_thuc = ngay_bat_dau + dt.timedelta(days=6)
        cook = {(dt.date.fromisoformat(m["date"]), m["loaiBua"]) for m in cac_bua_an}
        reused = set()
        for m in cac_bua_an:
            targets = set(
                DichVuLapThucDon.bua_dung_lai(
                    dt.date.fromisoformat(m["date"]), m["loaiBua"], DichVuLapThucDon.he_so_bua(m)
                )
            )
            if targets & (cook | reused):
                raise auth.AuthError(
                    422,
                    "MEAL_MODE_CONFLICT",
                    "Một bữa đang được chọn tự nấu hoặc dùng lại từ nhiều bữa. Vui lòng chỉnh nấu gộp.",
                )
            reused.update(targets)
        hien_co = self._existing_eatout(ma_tai_khoan, ngay_bat_dau, max({ngay_ket_thuc, *(d for d, _ in reused)}))
        dang_cho = {}
        for entry in entries:
            ngay = dt.date.fromisoformat(entry["ngayAn"])
            khoa = (ngay, entry["loaiBua"])
            if not ngay_bat_dau <= ngay <= ngay_ket_thuc or khoa in dang_cho:
                raise auth.AuthError(
                    422,
                    "INVALID_EATOUT_DRAFT",
                    "Bữa ăn ngoài phải thuộc tuần đã chọn và không được lặp.",
                )
            dang_cho[khoa] = (entry["chiPhi"], entry["ghiChu"])
        effective = hien_co | dang_cho
        batched = {
            (dt.date.fromisoformat(m["date"]), m["loaiBua"])
            for m in cac_bua_an
            if DichVuLapThucDon.he_so_bua(m) > 1
        }
        cooked = {(dt.date.fromisoformat(m["date"]), m["loaiBua"]) for m in cac_bua_an}
        if effective.keys() & (cooked | batched | reused):
            raise auth.AuthError(
                409,
                "MEAL_MODE_CONFLICT",
                "Bữa bạn ăn ngoài không thể đồng thời là bữa tự nấu hoặc bữa ăn lại từ ghép.",
            )

        def output(cac_dong):
            return [
                {"ngayAn": ngay.isoformat(), "loaiBua": loai, "chiPhi": chi_phi, "ghiChu": ghi_chu}
                for (ngay, loai), (chi_phi, ghi_chu) in sorted(cac_dong.items())
                if ngay <= ngay_ket_thuc
            ]

        return (output(effective), output(hien_co))

    def xem_truoc(
        self,
        ma_tai_khoan,
        ngay_bat_dau,
        requested,
        eat_out_total=Decimal(0),
        prefer_pantry=True,
        prefer_favorites=True,
        eat_out_meals=None,
        priority_order=None,
    ):
        ket_noi = self.ket_noi
        han_xu_ly = time.monotonic() + SEARCH_SECONDS
        ngay_bat_dau = DichVuLapThucDon.kiem_tra_ngay_bat_dau(ngay_bat_dau)
        self._lock_account(ma_tai_khoan)
        ngu_canh = self.tao_ngu_canh(ma_tai_khoan, han_xu_ly)
        if ket_noi is not None or eat_out_meals is not None:
            draft_entries = eat_out_meals if eat_out_meals is not None else []
            effective, hien_co = self.nhap_an_ngoai(
                ma_tai_khoan,
                ngay_bat_dau,
                [m | {"date": m["date"].isoformat()} for m in requested],
                draft_entries,
            )
            ngu_canh.update(
                eatOutMeals=effective, eatOutDraft=draft_entries, eatOutExisting=hien_co
            )
            dated_total = self.tong_tien_an_ngoai(effective)
            # The total is derived only from detail rows; never trust a stale client summary.
            eat_out_total = dated_total
        eat_out_total = Decimal(eat_out_total or 0)
        if eat_out_total > 0:
            if eat_out_total >= ngu_canh["budget"]:
                raise auth.AuthError(
                    422,
                    "EATOUT_EXCEEDS_BUDGET",
                    f"Tổng tiền ăn ngoài ({DichVuLapThucDon.hien_thi_tien(eat_out_total)}) đã chạm hoặc vượt ngân sách tuần ({DichVuLapThucDon.hien_thi_tien(ngu_canh['budget'])}). Hãy giảm tiền ăn ngoài hoặc tăng ngân sách trong Hồ sơ.",
                )
            ngu_canh["eatOutTotal"] = eat_out_total
            ngu_canh["budget"] = ngu_canh["budget"] - eat_out_total
        cac_bua_an = []
        seen = set()
        for request in requested:
            ngay = request["date"]
            loai = request["loaiBua"]
            so_luong = request["count"]
            mult = DichVuLapThucDon.he_so_bua(request)
            if (
                ngay < ngay_bat_dau
                or ngay > ngay_bat_dau + dt.timedelta(days=6)
                or (ngay, loai) in seen
            ):
                raise auth.AuthError(
                    422,
                    "INVALID_MEALS",
                    "Mỗi bữa phải thuộc tuần đã chọn và không được lặp ô ngày/bữa.",
                )
            seen.add((ngay, loai))
            wanted = request.get("types")
            if wanted is not None and (
                len(wanted) != so_luong
                or any((v is not None and v not in dish_types.TYPES for v in wanted))
            ):
                raise auth.AuthError(
                    422,
                    "INVALID_DISH_TYPES",
                    "Loại món phải tương ứng với từng vị trí món đã chọn.",
                )
            cac_bua_an.append(
                {
                    "date": ngay.isoformat(),
                    "loaiBua": loai,
                    "count": so_luong,
                    "multiplier": mult,
                    "versions": [],
                    "types": wanted,
                    "riceTins": rice_side.ComKem.so_luong(request.get("riceTins")),
                    "maxMinutes": request.get("maxMinutes"),
                }
            )
            if cac_bua_an[-1]["riceTins"] is not None:
                # Prefer the electric-cooker method; otherwise use the pot/stove method.
                san_co = {v["maMon"]: vid for vid, v in ngu_canh["riceTemplates"].items()}
                preferred = next(
                    (
                        san_co[r["maMon"]]
                        for r in rice_side.ComKem.danh_sach_ma()
                        if r["maMon"] in san_co
                    ),
                    None,
                )
                cac_bua_an[-1]["riceVersion"] = preferred
        cac_bua_an.sort(key=lambda m: (m["date"], ORDER[m["loaiBua"]]))
        pools = [DichVuLapThucDon.mon_hop_le(ngu_canh, m) for m in cac_bua_an]
        minima = []
        for bua_an, pool in zip(cac_bua_an, pools):
            if len(pool) < bua_an["count"]:
                raise auth.AuthError(
                    409,
                    "NO_FEASIBLE_MENU",
                    f"{DichVuLapThucDon.nhan_bua(bua_an)} cần {bua_an['count']} món khác nhau, nhưng chỉ có {len(pool)} món phù hợp hồ sơ. Giảm số món của bữa này hoặc kiểm tra dụng cụ, lựa chọn ăn uống và nguyên liệu cần tránh.",
                )
            cheapest = rice_side.ComKem.chon(
                ngu_canh,
                pool,
                bua_an,
                Decimal("Infinity"),
                Counter(),
                lambda: DichVuLapThucDon.kiem_tra_thoi_han(han_xu_ly),
            )
            if cheapest is None and bua_an.get("maxMinutes") is not None:
                so_phut = ngu_canh["recipeMinutes"]
                if any((so_phut.get(v["maPhienBan"]) is None for v in pool)) or (
                    bua_an["riceTins"] is not None
                    and so_phut.get(bua_an.get("riceVersion")) is None
                ):
                    raise auth.AuthError(
                        409,
                        "MEAL_TIME_DATA_MISSING",
                        f"{DichVuLapThucDon.nhan_bua(bua_an)} chưa tìm được tổ hợp trong {bua_an['maxMinutes']} phút. Một số công thức phù hợp chưa có đủ thời gian chuẩn bị và nấu. Hãy đổi lựa chọn hoặc bỏ giới hạn thời gian cho bữa này.",
                    )
                raise auth.AuthError(
                    409,
                    "MEAL_TIME_UNAVAILABLE",
                    f"{DichVuLapThucDon.nhan_bua(bua_an)} chưa tìm được tổ hợp món hoàn thành trong {bua_an['maxMinutes']} phút. Hãy tăng thời gian, giảm số món hoặc đổi loại món.",
                )
            if cheapest is None:
                raise auth.AuthError(
                    409,
                    "NO_MATCHING_DISH_TYPES",
                    f"{DichVuLapThucDon.nhan_bua(bua_an)} chưa có đủ {bua_an['count']} món thuộc các loại khác nhau theo lựa chọn của bạn. Giảm số món hoặc đổi loại món yêu cầu ở bữa này. Hệ thống không tự chọn trùng loại hoặc bỏ điều kiện hồ sơ.",
                )
            minima.append(
                (
                    sum((v["cost"] for v in cheapest))
                    + rice_side.ComKem.chi_phi(
                        ngu_canh, bua_an | {"versions": [v["maPhienBan"] for v in cheapest]}
                    )
                )
                * DichVuLapThucDon.he_so_bua(bua_an)
            )
        if sum(minima) > ngu_canh["budget"]:
            raise auth.AuthError(
                409,
                "NO_FEASIBLE_MENU",
                f"Các bữa đã chọn cần ít nhất {DichVuLapThucDon.hien_thi_tien(sum(minima))}, vượt ngân sách tuần {DichVuLapThucDon.hien_thi_tien(ngu_canh['budget'])} là {DichVuLapThucDon.hien_thi_tien(sum(minima) - ngu_canh['budget'])}. Hãy giảm số món hoặc tăng ngân sách trong Hồ sơ. Chi phí đã gồm cơm kèm nếu có.",
            )
        daily_minima = DichVuLapThucDon.an_ngoai_theo_ngay(ngu_canh)
        for bua_an, minimum in zip(cac_bua_an, minima):
            daily_minima[bua_an["date"]] = daily_minima.get(bua_an["date"], Decimal(0)) + minimum
        gioi_han = DichVuLapThucDon.gioi_han_tong_ngay(ngu_canh)
        over_days = [
            (ngay, gia_tri) for ngay, gia_tri in sorted(daily_minima.items()) if gia_tri > gioi_han
        ]
        if over_days:
            details = "\n".join(
                (
                    f"Ngày {dt.date.fromisoformat(ngay):%d/%m/%Y}: cần ít nhất {DichVuLapThucDon.hien_thi_tien(gia_tri)}, vượt {DichVuLapThucDon.hien_thi_tien(gia_tri - gioi_han)} so với mức {DichVuLapThucDon.hien_thi_tien(gioi_han)}/ngày."
                    for ngay, gia_tri in over_days
                )
            )
            raise auth.AuthError(
                409,
                "DAILY_BUDGET_EXCEEDED",
                "Chưa đủ ngân sách cho các ngày sau:\n"
                + details
                + "\nChi phí gồm tự nấu cho số người đã cấu hình, cơm kèm và ăn ngoài nếu có. Hãy giảm số món ở những ngày này hoặc tăng ngân sách tuần trong Hồ sơ.",
            )
        nonrepeating = DichVuLapThucDon.chon_tuan_it_trung(
            pools, [m["count"] for m in cac_bua_an], ngu_canh["budget"], han_xu_ly
        )
        if nonrepeating is not None:
            for bua_an, cac_phien_ban in zip(cac_bua_an, nonrepeating):
                bua_an["versions"] = cac_phien_ban
            try:
                if (
                    all(
                        (
                            dish_types.BoChonLoaiMon.khop_yeu_cau(ngu_canh["templates"], m)
                            and DichVuLapThucDon.trong_gioi_han_thoi_gian(ngu_canh, m)
                            for m in cac_bua_an
                        )
                    )
                    and DichVuLapThucDon.trong_ngan_sach_ngay(ngu_canh, cac_bua_an)
                    and (
                        sum(DichVuLapThucDon.chi_phi_theo_ngay(ngu_canh, cac_bua_an).values())
                        <= ngu_canh["budget"]
                    )
                ):
                    DichVuLapThucDon.uu_tien_nguyen_lieu_bua_trua(
                        ngu_canh, cac_bua_an, pools, han_xu_ly
                    )
                    DichVuLapThucDon.uu_tien_kho_va_yeu_thich(
                        ngu_canh,
                        cac_bua_an,
                        pools,
                        han_xu_ly,
                        prefer_pantry,
                        prefer_favorites,
                        priority_order,
                    )
                    return DichVuLapThucDon.du_lieu_xem_truoc(
                        ngu_canh, ma_tai_khoan, ngay_bat_dau, cac_bua_an
                    )
            except auth.AuthError:
                # Try the conditional-rice search; never silently drop requested rice.
                pass
        spent = Decimal(0)
        spent_days = {}
        used = Counter()
        for vi_tri, (bua_an, pool) in enumerate(zip(cac_bua_an, pools)):
            reserved = sum(minima[vi_tri + 1 :])
            reserved_day = sum(
                (
                    minimum
                    for later, minimum in zip(cac_bua_an[vi_tri + 1 :], minima[vi_tri + 1 :])
                    if later["date"] == bua_an["date"]
                )
            )
            mult = DichVuLapThucDon.he_so_bua(bua_an)
            allowance = min(
                ngu_canh["budget"] - spent - reserved,
                DichVuLapThucDon.ngan_sach_ngay_con_lai(ngu_canh, bua_an["date"])
                - spent_days.get(bua_an["date"], Decimal(0))
                - reserved_day,
            )
            per_unit_allowance = (
                allowance / Decimal(mult) if allowance != Decimal("Infinity") else allowance
            )
            chosen = rice_side.ComKem.chon(
                ngu_canh,
                pool,
                bua_an,
                per_unit_allowance,
                used,
                lambda: DichVuLapThucDon.kiem_tra_thoi_han(han_xu_ly),
            )
            if chosen is None:
                raise auth.AuthError(
                    409,
                    "NO_FEASIBLE_MENU",
                    f"{DichVuLapThucDon.nhan_bua(bua_an)} chưa tìm được cách phối món trong phần ngân sách còn lại {DichVuLapThucDon.hien_thi_tien(allowance)}. Hãy điều chỉnh số món, loại món hoặc ngân sách rồi thử lại.",
                )
            bua_an["versions"] = [v["maPhienBan"] for v in chosen]
            added_rice = rice_side.ComKem.chi_phi(ngu_canh, bua_an) * mult
            spent += added_rice
            spent_days[bua_an["date"]] = spent_days.get(bua_an["date"], Decimal(0)) + added_rice
            for da_chon in chosen:
                c = da_chon["cost"] * mult
                spent += c
                spent_days[bua_an["date"]] = spent_days.get(bua_an["date"], Decimal(0)) + c
                used[da_chon["maMon"]] += 1
        DichVuLapThucDon.uu_tien_nguyen_lieu_bua_trua(ngu_canh, cac_bua_an, pools, han_xu_ly)
        DichVuLapThucDon.uu_tien_kho_va_yeu_thich(
            ngu_canh, cac_bua_an, pools, han_xu_ly, prefer_pantry, prefer_favorites, priority_order
        )
        return DichVuLapThucDon.du_lieu_xem_truoc(ngu_canh, ma_tai_khoan, ngay_bat_dau, cac_bua_an)

    def kiem_tra_ban_chon(self, ma_tai_khoan, ma_xac_nhan, write=False):
        han_xu_ly = time.monotonic() + SEARCH_SECONDS
        claims = DichVuLapThucDon.giai_ma(ma_xac_nhan, ma_tai_khoan)
        ngay_bat_dau = DichVuLapThucDon.kiem_tra_ngay_bat_dau(
            dt.date.fromisoformat(claims["start"])
        )
        self._lock_account(ma_tai_khoan, write)
        ngu_canh = self.tao_ngu_canh(ma_tai_khoan, han_xu_ly)
        claimed_eat_out_total = Decimal(claims.get("eatOutTotal", "0"))
        eat_out_total = Decimal(0)
        if "eatOutDraft" in claims:
            effective, hien_co = self.nhap_an_ngoai(
                ma_tai_khoan, ngay_bat_dau, claims["meals"], claims["eatOutDraft"]
            )
            if hien_co != claims["eatOutExisting"]:
                raise auth.AuthError(
                    409,
                    "STALE_PREVIEW",
                    "Ghi nhận ăn ngoài đã thay đổi. Vui lòng tạo lại bản xem trước.",
                )
            ngu_canh.update(
                eatOutMeals=effective, eatOutDraft=claims["eatOutDraft"], eatOutExisting=hien_co
            )
            eat_out_total = self.xac_nhan_tong_tien_an_ngoai(claimed_eat_out_total, effective)
        if "eatOutDraft" not in claims:
            eat_out_total = self.xac_nhan_tong_tien_an_ngoai(claimed_eat_out_total, [])
        if eat_out_total < 0 or eat_out_total >= ngu_canh["budget"]:
            raise auth.AuthError(
                409,
                "STALE_PREVIEW",
                "Hồ sơ hoặc ngân sách đã thay đổi. Vui lòng tạo lại bản xem trước.",
            )
        ngu_canh["eatOutTotal"] = eat_out_total
        ngu_canh["budget"] = ngu_canh["budget"] - eat_out_total
        tong = Decimal(0)
        try:
            for bua_an in claims["meals"]:
                pool = {v["maPhienBan"]: v for v in DichVuLapThucDon.mon_hop_le(ngu_canh, bua_an)}
                if (
                    not dish_types.BoChonLoaiMon.khop_yeu_cau(ngu_canh["templates"], bua_an)
                    or not DichVuLapThucDon.trong_gioi_han_thoi_gian(ngu_canh, bua_an)
                    or len(bua_an["versions"]) != bua_an["count"]
                    or (len({pool[v]["maMon"] for v in bua_an["versions"]}) != bua_an["count"])
                ):
                    raise ValueError()
                tong += (
                    sum((pool[v]["cost"] for v in bua_an["versions"]))
                    + rice_side.ComKem.chi_phi(ngu_canh, bua_an)
                ) * DichVuLapThucDon.he_so_bua(bua_an)
            if (
                DichVuLapThucDon.co_so_tinh(ngu_canh, claims["meals"]) != claims["basis"]
                or tong > ngu_canh["budget"]
                or (not DichVuLapThucDon.trong_ngan_sach_ngay(ngu_canh, claims["meals"]))
            ):
                raise ValueError()
        except (KeyError, ValueError):
            raise auth.AuthError(
                409,
                "STALE_PREVIEW",
                "Hồ sơ, Tủ lạnh hoặc dữ liệu món ăn đã thay đổi. Vui lòng tạo lại bản xem trước.",
            ) from None
        return (ngu_canh, ngay_bat_dau, copy.deepcopy(claims["meals"]))

    def mon_thay_the(self, ma_tai_khoan, ma_xac_nhan, vi_tri_bua, vi_tri_mon):
        ngu_canh, ngay_bat_dau, cac_bua_an = self.kiem_tra_ban_chon(ma_tai_khoan, ma_xac_nhan)
        if vi_tri_bua >= len(cac_bua_an) or vi_tri_mon >= len(cac_bua_an[vi_tri_bua]["versions"]):
            raise auth.AuthError(422, "INVALID_SLOT", "Vị trí đổi món không hợp lệ.")
        bua_an = cac_bua_an[vi_tri_bua]
        old = bua_an["versions"][vi_tri_mon]
        others = {
            ngu_canh["templates"][v]["maMon"]
            for i, v in enumerate(bua_an["versions"])
            if i != vi_tri_mon
        }
        tong = sum(DichVuLapThucDon.chi_phi_theo_ngay(ngu_canh, cac_bua_an).values())
        day_cost = DichVuLapThucDon.chi_phi_theo_ngay(ngu_canh, cac_bua_an)[bua_an["date"]]
        old_rice_cost = rice_side.ComKem.chi_phi(ngu_canh, bua_an)

        def fits(ung_vien):
            trial = bua_an | {
                "versions": [
                    ung_vien["maPhienBan"] if i == vi_tri_mon else vid
                    for i, vid in enumerate(bua_an["versions"])
                ]
            }
            try:
                mult = DichVuLapThucDon.he_so_bua(bua_an)
                delta = (
                    ung_vien["cost"]
                    - ngu_canh["templates"][old]["cost"]
                    + rice_side.ComKem.chi_phi(ngu_canh, trial)
                    - old_rice_cost
                ) * mult
            except auth.AuthError:
                return False
            return (
                DichVuLapThucDon.trong_gioi_han_thoi_gian(ngu_canh, trial)
                and tong + delta <= ngu_canh["budget"]
                and (
                    day_cost + delta
                    <= DichVuLapThucDon.ngan_sach_ngay_con_lai(ngu_canh, bua_an["date"])
                )
            )

        cac_lua_chon = [
            v
            for v in DichVuLapThucDon.mon_hop_le(ngu_canh, bua_an)
            if dish_types.BoChonLoaiMon.khop_yeu_cau(
                ngu_canh["templates"],
                bua_an
                | {
                    "versions": [
                        v["maPhienBan"] if i == vi_tri_mon else vid
                        for i, vid in enumerate(bua_an["versions"])
                    ]
                },
            )
            and v["maPhienBan"] != old
            and (v["maMon"] not in others)
            and fits(v)
        ]
        return (ngu_canh, ngay_bat_dau, cac_bua_an, cac_lua_chon)

    def doi_mon(self, ma_tai_khoan, ma_xac_nhan, vi_tri_bua, vi_tri_mon, phien_ban):
        ngu_canh, ngay_bat_dau, cac_bua_an, cac_lua_chon = self.mon_thay_the(
            ma_tai_khoan, ma_xac_nhan, vi_tri_bua, vi_tri_mon
        )
        if phien_ban not in {v["maPhienBan"] for v in cac_lua_chon}:
            raise auth.AuthError(
                409, "INVALID_REPLACEMENT", "Món thay thế không đáp ứng điều kiện của kế hoạch."
            )
        cac_bua_an[vi_tri_bua]["versions"][vi_tri_mon] = phien_ban
        return DichVuLapThucDon.du_lieu_xem_truoc(ngu_canh, ma_tai_khoan, ngay_bat_dau, cac_bua_an)

    def xac_nhan(self, ma_tai_khoan, ma_xac_nhan):
        ket_noi = self.ket_noi
        ngu_canh, ngay_bat_dau, cac_bua_an = self.kiem_tra_ban_chon(
            ma_tai_khoan, ma_xac_nhan, write=True
        )
        thuc_don = DichVuLapThucDon.lay_bang("ThucDon")
        hien_co = ket_noi.execute(
            sa.select(thuc_don.c.maThucDon).where(
                thuc_don.c.maTaiKhoan == ma_tai_khoan, thuc_don.c.ngayBatDauTuan == ngay_bat_dau
            )
        ).first()
        if hien_co:
            raise auth.AuthError(
                409,
                "WEEK_ALREADY_CONFIRMED",
                "Tuần này đã có thực đơn xác nhận. Không thể sửa hoặc ghi đè.",
            )
        khoa = ket_noi.execute(
            thuc_don.insert().values(
                maTaiKhoan=ma_tai_khoan,
                ngayBatDauTuan=ngay_bat_dau,
                nganSachChot=ngu_canh["budget"],
            )
        ).inserted_primary_key[0]
        mon_trong_bua_rows = []
        nguyen_lieu_ke_hoach_rows = []
        bua_dung_lai_rows = []
        reused_tbl = DichVuLapThucDon.lay_bang("BuaDungLai")
        for bua_an in cac_bua_an:
            mult = DichVuLapThucDon.he_so_bua(bua_an)
            meal_date = dt.date.fromisoformat(bua_an["date"])
            ma_bua_an = ket_noi.execute(
                DichVuLapThucDon.lay_bang("BuaAn")
                .insert()
                .values(
                    maThucDon=khoa,
                    ngayAn=meal_date,
                    loaiBua=bua_an["loaiBua"],
                    daNau=False,
                    heSoNauGop=mult,
                )
            ).inserted_primary_key[0]
            if mult > 1:
                for cur_d, cur_k in DichVuLapThucDon.bua_dung_lai(
                    meal_date, bua_an["loaiBua"], mult
                ):
                    ket_noi.execute(
                        reused_tbl.delete().where(
                            reused_tbl.c.maTaiKhoan == ma_tai_khoan,
                            reused_tbl.c.ngayAn == cur_d,
                            reused_tbl.c.loaiBua == cur_k,
                        )
                    )
                    bua_dung_lai_rows.append(
                        {
                            "maTaiKhoan": ma_tai_khoan,
                            "maBuaAnNguon": ma_bua_an,
                            "ngayAn": cur_d,
                            "loaiBua": cur_k,
                        }
                    )
            components = [ngu_canh["templates"][vid] for vid in bua_an["versions"]]
            rice = rice_side.ComKem.thanh_phan(ngu_canh, bua_an)
            if rice:
                components.append(rice)
            for component in components:
                vid = component["maPhienBan"]
                mon_trong_bua_rows.append({"maBuaAn": ma_bua_an, "maPhienBan": vid})
                for leaf in component["leaves"]:
                    frozen = {
                        k: leaf[k] * mult if k in ("soLuongChot", "thanhTienChot") else leaf[k]
                        for k in (
                            "maNguyenLieu",
                            "tenNguyenLieuChot",
                            "soLuongChot",
                            "kyHieuDonViChot",
                            "thanhTienChot",
                        )
                    }
                    nguyen_lieu_ke_hoach_rows.append(
                        {"maBuaAn": ma_bua_an, "maPhienBan": vid, **frozen}
                    )
        if bua_dung_lai_rows:
            for i in range(0, len(bua_dung_lai_rows), 200):
                ket_noi.execute(reused_tbl.insert().values(bua_dung_lai_rows[i : i + 200]))
        if mon_trong_bua_rows:
            mon_trong_bua_tbl = DichVuLapThucDon.lay_bang("MonTrongBua")
            for i in range(0, len(mon_trong_bua_rows), 500):
                ket_noi.execute(mon_trong_bua_tbl.insert().values(mon_trong_bua_rows[i : i + 500]))
        if nguyen_lieu_ke_hoach_rows:
            nlkh_tbl = DichVuLapThucDon.lay_bang("NguyenLieuKeHoach")
            for i in range(0, len(nguyen_lieu_ke_hoach_rows), 150):
                ket_noi.execute(nlkh_tbl.insert().values(nguyen_lieu_ke_hoach_rows[i : i + 150]))
        for entry in ngu_canh.get("eatOutDraft", []):
            menus.DichVuThucDon(ket_noi).luu_an_ngoai(
                ma_tai_khoan,
                dt.date.fromisoformat(entry["ngayAn"]),
                entry["loaiBua"],
                Decimal(entry["chiPhi"]),
                entry["ghiChu"],
            )
        return {
            "maThucDon": khoa,
            "start": ngay_bat_dau.isoformat(),
            "message": "Lưu thực đơn tuần thành công!",
        }
