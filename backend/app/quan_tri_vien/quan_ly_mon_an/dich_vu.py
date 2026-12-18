"""UC6.1/6.2/6.4: immutable recipe versions, separate dish availability."""

import hashlib
import json
import unicodedata
from decimal import Decimal, InvalidOperation

import sqlalchemy as sa

from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.de_xuat_mon import dich_vu as proposals
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo


class DichVuMonAn:
    """Xử lý DichVuMonAn.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    def lay_danh_sach(self, q="", state=None):
        ket_noi = self.ket_noi
        mon_an, ver = (DichVuHoSo.lay_bang("MonAn"), DichVuHoSo.lay_bang("PhienBanMon"))
        de_xuat = DichVuHoSo.lay_bang("DeXuatMon")
        cong_khai_nguon = sa.or_(
            mon_an.c.maDeXuatNguon.is_(None),
            sa.exists(
                sa.select(de_xuat.c.maDeXuat).where(
                    de_xuat.c.maDeXuat == mon_an.c.maDeXuatNguon,
                    de_xuat.c.trangThaiDuyet == "DA_DUYET",
                )
            ),
        )
        stmt = (
            sa.select(
                mon_an.c.maMon,
                mon_an.c.trangThai,
                ver.c.maPhienBan,
                ver.c.tenMon,
                ver.c.loaiChayMan,
                ver.c.loaiMon,
                ver.c.duongDanAnh,
            )
            .join(ver, ver.c.maMon == mon_an.c.maMon)
            .where(
                ver.c.trangThaiPhienBan == "HIEU_LUC",
                mon_an.c.trangThai != "RIENG_TU",
                cong_khai_nguon,
            )
        )
        if state:
            stmt = stmt.where(mon_an.c.trangThai == state)
        khoa = unicodedata.normalize("NFC", q).casefold().strip()
        return [
            dict(r)
            for r in ket_noi.execute(stmt.order_by(mon_an.c.maMon)).mappings()
            if khoa in unicodedata.normalize("NFC", r["tenMon"]).casefold()
        ]

    def lay_chi_tiet(self, identity, write=False):
        ket_noi = self.ket_noi
        mon_an, ver = (DichVuHoSo.lay_bang("MonAn"), DichVuHoSo.lay_bang("PhienBanMon"))
        stmt = sa.select(mon_an).where(mon_an.c.maMon == identity)
        if write:
            stmt = stmt.with_hint(mon_an, "WITH (UPDLOCK,HOLDLOCK)", dialect_name="mssql")
        dong = ket_noi.execute(stmt).mappings().one_or_none()
        la_mon_rieng_bi_an = False
        if dong is not None and dong["maDeXuatNguon"] is not None:
            de_xuat = DichVuHoSo.lay_bang("DeXuatMon")
            trang_thai_dx = ket_noi.scalar(
                sa.select(de_xuat.c.trangThaiDuyet).where(
                    de_xuat.c.maDeXuat == dong["maDeXuatNguon"]
                )
            )
            la_mon_rieng_bi_an = trang_thai_dx != "DA_DUYET"
        if dong is None or dong["trangThai"] == "RIENG_TU" or la_mon_rieng_bi_an:
            raise auth.AuthError(
                404, "DISH_NOT_FOUND", "Món ăn không còn tồn tại. Vui lòng tải lại danh sách."
            )
        hien_tai = (
            ket_noi.execute(
                sa.select(ver).where(ver.c.maMon == identity, ver.c.trangThaiPhienBan == "HIEU_LUC")
            )
            .mappings()
            .one_or_none()
        )
        if hien_tai is None:
            raise auth.AuthError(
                409,
                "DISH_VERSION_MISSING",
                "Không tìm thấy phiên bản hiện hành. Vui lòng tải lại danh sách.",
            )
        phien_ban = hien_tai["maPhienBan"]
        cong_thuc, ing, don_vi = (
            DichVuHoSo.lay_bang("CongThucNguyenLieu"),
            DichVuHoSo.lay_bang("NguyenLieu"),
            DichVuHoSo.lay_bang("DonVi"),
        )
        cac_nguyen_lieu = [
            dict(
                maNguyenLieu=r["maNguyenLieu"],
                tenNguyenLieu=r["tenNguyenLieu"],
                soLuong=str(r["soLuong"]),
                maDonVi=r["maDonVi"],
                donVi=r["kyHieu"],
                duongDanAnh=r["duongDanAnh"],
            )
            for r in ket_noi.execute(
                sa.select(
                    cong_thuc.c.maNguyenLieu,
                    ing.c.tenNguyenLieu,
                    ing.c.duongDanAnh,
                    cong_thuc.c.soLuong,
                    cong_thuc.c.maDonVi,
                    don_vi.c.kyHieu,
                )
                .select_from(
                    cong_thuc.join(ing, ing.c.maNguyenLieu == cong_thuc.c.maNguyenLieu).join(
                        don_vi, don_vi.c.maDonVi == cong_thuc.c.maDonVi
                    )
                )
                .where(cong_thuc.c.maPhienBan == phien_ban)
                .order_by(cong_thuc.c.maNguyenLieu)
            ).mappings()
        ]
        cac_dung_cu = list(
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("MonDungCu").c.tenDungCuChot)
                .where(DichVuHoSo.lay_bang("MonDungCu").c.maPhienBan == phien_ban)
                .order_by(DichVuHoSo.lay_bang("MonDungCu").c.maDungCu)
            ).scalars()
        )
        ket_qua = dict(
            maMon=identity,
            trangThai=dong["trangThai"],
            maPhienBan=phien_ban,
            tenMon=hien_tai["tenMon"],
            **NoiDungCongThuc.cac_truong(hien_tai),
            loaiChayMan=hien_tai["loaiChayMan"],
            loaiMon=hien_tai["loaiMon"],
            duongDanAnh=hien_tai["duongDanAnh"],
            ingredients=cac_nguyen_lieu,
            tools=cac_dung_cu,
        )
        for khoa, ten, cot in [
            ("dungCu", "MonDungCu", "maDungCu"),
            ("buaAn", "BuaPhuHop", "loaiBua"),
        ]:
            obj = DichVuHoSo.lay_bang(ten)
            ket_qua[khoa] = list(
                ket_noi.execute(
                    sa.select(obj.c[cot]).where(obj.c.maPhienBan == phien_ban).order_by(obj.c[cot])
                ).scalars()
            )
        ket_qua["token"] = hashlib.sha256(
            json.dumps(ket_qua, ensure_ascii=False, sort_keys=True).encode()
        ).hexdigest()
        return ket_qua

    def kiem_tra(self, du_lieu_gui, lock=False):
        ket_noi = self.ket_noi
        ten = proposals.DichVuDeXuatMon.do_dai_utf16(du_lieu_gui["tenMon"], 200)
        instructions = NoiDungCongThuc.cac_truong(du_lieu_gui)["huongDanCheBien"]
        if (
            not instructions
            or not du_lieu_gui["ingredients"]
            or (not du_lieu_gui["dungCu"])
            or (not du_lieu_gui["buaAn"])
            or (du_lieu_gui["loaiChayMan"] not in {"CHAY", "MAN"})
            or (not set(du_lieu_gui["buaAn"]) <= {"SANG", "TRUA", "TOI"})
            or (len(set(du_lieu_gui["buaAn"])) != len(du_lieu_gui["buaAn"]))
            or (len(set(du_lieu_gui["dungCu"])) != len(du_lieu_gui["dungCu"]))
        ):
            raise auth.AuthError(
                422, "INVALID_RECIPE", "Vui lòng bổ sung hướng dẫn và kiểm tra bữa ăn, dụng cụ."
            )
        if any((r.get("maNguyenLieu") is None for r in du_lieu_gui["ingredients"])):
            raise auth.AuthError(
                422,
                "CATALOG_INGREDIENT_REQUIRED",
                "Vui lòng chọn nguyên liệu đang sử dụng trong danh mục.",
            )
        if lock:
            for identity in sorted({r["maNguyenLieu"] for r in du_lieu_gui["ingredients"]}):
                for obj in [
                    DichVuHoSo.lay_bang("NguyenLieu"),
                    DichVuHoSo.lay_bang("NguyenLieuDonVi"),
                ]:
                    ket_noi.execute(
                        sa.select(obj)
                        .where(obj.c.maNguyenLieu == identity)
                        .with_hint(obj, "WITH (HOLDLOCK)", dialect_name="mssql")
                    ).all()
        tools_stmt = sa.select(DichVuHoSo.lay_bang("DungCu").c.maDungCu).where(
            DichVuHoSo.lay_bang("DungCu").c.maDungCu.in_(du_lieu_gui["dungCu"]),
            DichVuHoSo.lay_bang("DungCu").c.trangThai == "DANG_SU_DUNG",
        )
        if lock:
            tools_stmt = tools_stmt.with_hint(
                DichVuHoSo.lay_bang("DungCu"), "WITH (HOLDLOCK)", dialect_name="mssql"
            )
        if set(ket_noi.execute(tools_stmt).scalars()) != set(du_lieu_gui["dungCu"]):
            raise auth.AuthError(422, "INVALID_TOOLS", "Vui lòng chọn dụng cụ đang sử dụng.")

        def line_error(vi_tri, thanh_phan, thong_bao, code):
            nhan = ket_noi.scalar(
                sa.select(DichVuHoSo.lay_bang("NguyenLieu").c.tenNguyenLieu).where(
                    DichVuHoSo.lay_bang("NguyenLieu").c.maNguyenLieu == thanh_phan["maNguyenLieu"]
                )
            )
            return auth.AuthError(
                422,
                code,
                f"Dòng nguyên liệu {vi_tri + 1}"
                + (f" ({nhan})" if nhan else "")
                + ": "
                + thong_bao,
            )

        try:
            _, quote = proposals.DichVuDeXuatMon(ket_noi).chuan_bi_thanh_phan(
                du_lieu_gui["ingredients"]
            )
        except auth.AuthError as loi:
            for vi_tri, thanh_phan in enumerate(du_lieu_gui["ingredients"]):
                try:
                    proposals.DichVuDeXuatMon(ket_noi).chuan_bi_thanh_phan([thanh_phan])
                except auth.AuthError as source_error:
                    raise line_error(
                        vi_tri, thanh_phan, source_error.message, source_error.code
                    ) from None
            raise loi
        if not quote["complete"]:
            for vi_tri, thanh_phan in enumerate(du_lieu_gui["ingredients"]):
                if not proposals.DichVuDeXuatMon(ket_noi).chuan_bi_thanh_phan([thanh_phan])[1][
                    "complete"
                ]:
                    raise line_error(
                        vi_tri,
                        thanh_phan,
                        "Chưa đủ dữ liệu tính chi phí. Vui lòng kiểm tra giá tham chiếu và đơn vị quy đổi.",
                        "DISH_COST_INCOMPLETE",
                    )
            raise auth.AuthError(
                422,
                "DISH_COST_INCOMPLETE",
                "Chưa đủ dữ liệu tính chi phí. Vui lòng kiểm tra giá tham chiếu và đơn vị quy đổi của nguyên liệu.",
            )
        return (ten, instructions, quote)

    def luu(self, du_lieu_gui, identity=None):
        ket_noi = self.ket_noi
        old = self.lay_chi_tiet(identity, True) if identity is not None else None
        if old and du_lieu_gui["expectedToken"] != old["token"]:
            raise auth.AuthError(
                409, "DISH_CHANGED", "Món ăn đã thay đổi. Vui lòng tải lại danh sách."
            )
        ten, instructions, quote = self.kiem_tra(du_lieu_gui, True)
        thoi_diem_hien_tai = auth.DichVuXacThuc.gio_utc()
        if old is None:
            identity = ket_noi.execute(
                DichVuHoSo.lay_bang("MonAn").insert().values(trangThai="CONG_KHAI")
            ).inserted_primary_key[0]
        QuyTacCongThuc(ket_noi).thay_phien_ban_cong_thuc(
            identity,
            dict(
                tenMon=ten,
                loaiChayMan=du_lieu_gui["loaiChayMan"],
                loaiMon=du_lieu_gui.get("loaiMon", old["loaiMon"] if old else None),
                duongDanAnh=du_lieu_gui.get("duongDanAnh", old.get("duongDanAnh") if old else None),
                **NoiDungCongThuc.cac_truong(du_lieu_gui),
                ngayTao=thoi_diem_hien_tai,
            ),
            [
                {k: r[k] for k in ["maNguyenLieu", "maDonVi", "soLuong"]}
                for r in du_lieu_gui["ingredients"]
            ],
            du_lieu_gui["dungCu"],
            du_lieu_gui["buaAn"],
        )
        return self.lay_chi_tiet(identity) | {
            "quote": quote,
            "message": "Cập nhật thông tin món ăn thành công" if old else "Thêm món ăn thành công!",
        }

    def doi_trang_thai(self, identity, ma_phien, activate):
        ket_noi = self.ket_noi
        old = self.lay_chi_tiet(identity, True)
        du_kien = "NGUNG_PHUC_VU" if activate else "CONG_KHAI"
        if ma_phien != old["token"] or old["trangThai"] != du_kien:
            raise auth.AuthError(
                409, "DISH_CHANGED", "Trạng thái món ăn đã thay đổi. Vui lòng tải lại danh sách."
            )
        quote = None
        if activate:
            _, _, quote = self.kiem_tra(old, True)
        ket_noi.execute(
            DichVuHoSo.lay_bang("MonAn")
            .update()
            .where(DichVuHoSo.lay_bang("MonAn").c.maMon == identity)
            .values(trangThai="CONG_KHAI" if activate else "NGUNG_PHUC_VU")
        )
        return self.lay_chi_tiet(identity) | {
            "quote": quote,
            "message": "Đã kích hoạt lại món ăn" if activate else "Đã ngừng phục vụ món ăn",
        }

    @staticmethod
    def _doc_so_nguyen_tuy_chon(gia_tri, vi_tri, field_name):
        if gia_tri is None or not str(gia_tri).strip():
            return None
        s = str(gia_tri).strip()
        if not s.isascii() or not s.isdigit() or int(s) > 2147483647:
            raise auth.AuthError(
                422,
                "INVALID_RECIPE_TIME",
                f"Dòng dữ liệu {vi_tri}: {field_name} phải là số phút nguyên không âm.",
            )
        return int(s)

    def _them_cac_nhom(self, indexed_rows):
        ket_noi = self.ket_noi
        if not indexed_rows:
            return 0
        existing_names = {
            r.strip().casefold()
            for r in ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("PhienBanMon").c.tenMon)
                .join(
                    DichVuHoSo.lay_bang("MonAn"),
                    DichVuHoSo.lay_bang("MonAn").c.maMon
                    == DichVuHoSo.lay_bang("PhienBanMon").c.maMon,
                )
                .where(
                    DichVuHoSo.lay_bang("PhienBanMon").c.trangThaiPhienBan == "HIEU_LUC",
                    DichVuHoSo.lay_bang("MonAn").c.trangThai.in_(["CONG_KHAI", "NGUNG_PHUC_VU"]),
                )
            ).scalars()
        }
        nl_by_name = {
            r["tenNguyenLieu"].strip().casefold(): r["maNguyenLieu"]
            for r in ket_noi.execute(
                sa.select(
                    DichVuHoSo.lay_bang("NguyenLieu").c.maNguyenLieu,
                    DichVuHoSo.lay_bang("NguyenLieu").c.tenNguyenLieu,
                ).where(DichVuHoSo.lay_bang("NguyenLieu").c.trangThai == "DANG_SU_DUNG")
            ).mappings()
        }
        dv_map = {}
        for r in ket_noi.execute(
            sa.select(
                DichVuHoSo.lay_bang("DonVi").c.maDonVi,
                DichVuHoSo.lay_bang("DonVi").c.kyHieu,
                DichVuHoSo.lay_bang("DonVi").c.tenDonVi,
            )
        ).mappings():
            if r["kyHieu"]:
                dv_map[r["kyHieu"].strip().casefold()] = r["maDonVi"]
            if r["tenDonVi"]:
                dv_map[r["tenDonVi"].strip().casefold()] = r["maDonVi"]
        dc_by_name = {
            r["tenDungCu"].strip().casefold(): r["maDungCu"]
            for r in ket_noi.execute(
                sa.select(
                    DichVuHoSo.lay_bang("DungCu").c.maDungCu,
                    DichVuHoSo.lay_bang("DungCu").c.tenDungCu,
                ).where(DichVuHoSo.lay_bang("DungCu").c.trangThai == "DANG_SU_DUNG")
            ).mappings()
        }
        meal_aliases = {
            "sang": "SANG",
            "sáng": "SANG",
            "bữa sáng": "SANG",
            "trua": "TRUA",
            "trưa": "TRUA",
            "bữa trưa": "TRUA",
            "toi": "TOI",
            "tối": "TOI",
            "bữa tối": "TOI",
        }
        cac_nhom = {}
        for vi_tri, dong in indexed_rows:
            dish_name = (dong.get("tenMon") or "").strip()
            if not dish_name:
                raise auth.AuthError(
                    422,
                    "INVALID_RECIPE",
                    f"Dòng dữ liệu {vi_tri}: Món mới cần có tên món (tenMon).",
                )
            cac_nhom.setdefault(dish_name.casefold(), []).append((vi_tri, dish_name, dong))
        created_count = 0
        for norm_name, cac_muc in cac_nhom.items():
            first_idx, dish_name, _ = cac_muc[0]
            if norm_name in existing_names:
                raise auth.AuthError(
                    409,
                    "DISH_EXISTS",
                    f"Dòng dữ liệu {first_idx}: Món '{dish_name}' đã tồn tại trong kho.",
                )

            def pick(field_name):
                for _, _, r in cac_muc:
                    val = r.get(field_name)
                    if val is not None and str(val).strip():
                        return str(val).strip()
                return None

            loai_mon = pick("loaiMon")
            loai_chay_man = pick("loaiChayMan")
            huong_dan = pick("huongDanCheBien")
            if not loai_mon or not loai_chay_man or (not huong_dan):
                raise auth.AuthError(
                    422,
                    "INVALID_RECIPE",
                    f"Món mới '{dish_name}' (dòng {first_idx}): Vui lòng điền đủ loaiMon, loaiChayMan và huongDanCheBien.",
                )
            raw_tools = pick("dungCu")
            if not raw_tools:
                raise auth.AuthError(
                    422,
                    "INVALID_TOOLS",
                    f"Món mới '{dish_name}' (dòng {first_idx}): Thiếu cột dungCu (vd: Nồi, Chảo).",
                )
            dung_cu_ids = []
            for tool_part in raw_tools.split(","):
                t_key = tool_part.strip().casefold()
                if not t_key:
                    continue
                tool_id = dc_by_name.get(t_key)
                if tool_id is None:
                    raise auth.AuthError(
                        422,
                        "INVALID_TOOLS",
                        f"Món mới '{dish_name}': Không tìm thấy dụng cụ '{tool_part.strip()}'.",
                    )
                if tool_id not in dung_cu_ids:
                    dung_cu_ids.append(tool_id)
            raw_meals = pick("buaPhuHop")
            if raw_meals:
                bua_an = []
                for m_part in raw_meals.split(","):
                    m_key = m_part.strip().casefold()
                    if not m_key:
                        continue
                    mapped = meal_aliases.get(m_key, m_part.strip().upper())
                    if mapped not in {"SANG", "TRUA", "TOI"}:
                        raise auth.AuthError(
                            422,
                            "INVALID_RECIPE",
                            f"Món mới '{dish_name}': Bữa phù hợp không hợp lệ ('{m_part.strip()}').",
                        )
                    if mapped not in bua_an:
                        bua_an.append(mapped)
            else:
                bua_an = ["TRUA", "TOI"]
            cac_nguyen_lieu = []
            for idx, _, r in cac_muc:
                ing_name = (r.get("tenNguyenLieu") or "").strip()
                qty_raw = (r.get("soLuong") or "").strip().replace(",", ".")
                unit_raw = (r.get("donVi") or "").strip()
                if not ing_name and (not qty_raw) and (not unit_raw):
                    continue
                if not ing_name or not qty_raw or (not unit_raw):
                    raise auth.AuthError(
                        422,
                        "INVALID_RECIPE",
                        f"Dòng {idx} (món '{dish_name}'): Cần nhập đủ tenNguyenLieu, soLuong và donVi.",
                    )
                nl_id = nl_by_name.get(ing_name.casefold())
                if nl_id is None:
                    raise auth.AuthError(
                        422,
                        "CATALOG_INGREDIENT_REQUIRED",
                        f"Dòng {idx} (món '{dish_name}'): Nguyên liệu '{ing_name}' chưa có trong kho.",
                    )
                dv_id = dv_map.get(unit_raw.casefold())
                if dv_id is None:
                    raise auth.AuthError(
                        422,
                        "INVALID_UNIT",
                        f"Dòng {idx} (món '{dish_name}'): Không tìm thấy đơn vị '{unit_raw}'.",
                    )
                try:
                    qty = Decimal(qty_raw)
                except InvalidOperation:
                    raise auth.AuthError(
                        422,
                        "INVALID_QUANTITY",
                        f"Dòng {idx} (món '{dish_name}'): Số lượng '{qty_raw}' không hợp lệ.",
                    ) from None
                if qty <= 0:
                    raise auth.AuthError(
                        422,
                        "INVALID_QUANTITY",
                        f"Dòng {idx} (món '{dish_name}'): Số lượng phải lớn hơn 0.",
                    )
                cac_nguyen_lieu.append({"maNguyenLieu": nl_id, "maDonVi": dv_id, "soLuong": qty})
            if not cac_nguyen_lieu:
                raise auth.AuthError(
                    422,
                    "INVALID_RECIPE",
                    f"Món mới '{dish_name}' (dòng {first_idx}): Cần ít nhất 1 dòng nguyên liệu.",
                )
            du_lieu_gui = {
                "tenMon": dish_name,
                "loaiMon": loai_mon,
                "loaiChayMan": loai_chay_man,
                "moTaNgan": pick("moTaNgan"),
                "thoiGianChuanBi": DichVuMonAn._doc_so_nguyen_tuy_chon(
                    pick("thoiGianChuanBi"), first_idx, "thoiGianChuanBi"
                ),
                "thoiGianNau": DichVuMonAn._doc_so_nguyen_tuy_chon(
                    pick("thoiGianNau"), first_idx, "thoiGianNau"
                ),
                "doKho": pick("doKho"),
                "huongDanCheBien": huong_dan,
                "meoNau": pick("meoNau"),
                "duongDanAnh": pick("duongDanAnh"),
                "dungCu": dung_cu_ids,
                "buaAn": bua_an,
                "ingredients": cac_nguyen_lieu,
            }
            try:
                created = self.luu(du_lieu_gui, identity=None)
                state = pick("trangThai")
                if state == "NGUNG_PHUC_VU":
                    self.doi_trang_thai(created["maMon"], created["token"], False)
            except auth.AuthError as loi:
                raise auth.AuthError(
                    loi.status, loi.code, f"Món mới '{dish_name}' (dòng {first_idx}): {loi.message}"
                ) from loi
            existing_names.add(norm_name)
            created_count += 1
        return created_count

    def cap_nhat_hang_loat(self, cac_dong):
        ma_tbl = DichVuHoSo.lay_bang("MonAn")
        ver_tbl = DichVuHoSo.lay_bang("PhienBanMon")
        mdc_tbl = DichVuHoSo.lay_bang("MonDungCu")
        bph_tbl = DichVuHoSo.lay_bang("BuaPhuHop")
        dc_tbl = DichVuHoSo.lay_bang("DungCu")
        dc_by_name = {
            r["tenDungCu"].strip().casefold(): r["maDungCu"]
            for r in self.ket_noi.execute(
                sa.select(dc_tbl.c.maDungCu, dc_tbl.c.tenDungCu).where(
                    dc_tbl.c.trangThai == "DANG_SU_DUNG"
                )
            ).mappings()
        }
        meal_aliases = {
            "sang": "SANG",
            "sáng": "SANG",
            "bữa sáng": "SANG",
            "trua": "TRUA",
            "trưa": "TRUA",
            "bữa trưa": "TRUA",
            "toi": "TOI",
            "tối": "TOI",
            "bữa tối": "TOI",
        }
        tools_by_mon: dict[int, set[int]] = {}
        for r in self.ket_noi.execute(
            sa.select(ver_tbl.c.maMon, mdc_tbl.c.maDungCu)
            .select_from(ver_tbl.join(mdc_tbl, mdc_tbl.c.maPhienBan == ver_tbl.c.maPhienBan))
            .where(ver_tbl.c.trangThaiPhienBan == "HIEU_LUC")
        ).mappings():
            if r["maDungCu"] is not None:
                tools_by_mon.setdefault(r["maMon"], set()).add(r["maDungCu"])
        meals_by_mon: dict[int, set[str]] = {}
        for r in self.ket_noi.execute(
            sa.select(ver_tbl.c.maMon, bph_tbl.c.loaiBua)
            .select_from(ver_tbl.join(bph_tbl, bph_tbl.c.maPhienBan == ver_tbl.c.maPhienBan))
            .where(ver_tbl.c.trangThaiPhienBan == "HIEU_LUC")
        ).mappings():
            meals_by_mon.setdefault(r["maMon"], set()).add(r["loaiBua"])
        ctnl_tbl = DichVuHoSo.lay_bang("CongThucNguyenLieu")
        nl_tbl = DichVuHoSo.lay_bang("NguyenLieu")
        dv_tbl = DichVuHoSo.lay_bang("DonVi")
        nl_by_name = {
            r["tenNguyenLieu"].strip().casefold(): r["maNguyenLieu"]
            for r in self.ket_noi.execute(
                sa.select(nl_tbl.c.maNguyenLieu, nl_tbl.c.tenNguyenLieu).where(
                    nl_tbl.c.trangThai == "DANG_SU_DUNG"
                )
            ).mappings()
        }
        dv_map = {}
        for r in self.ket_noi.execute(
            sa.select(dv_tbl.c.maDonVi, dv_tbl.c.tenDonVi, dv_tbl.c.kyHieu)
        ).mappings():
            if r["kyHieu"]:
                dv_map[r["kyHieu"].strip().casefold()] = r["maDonVi"]
            if r["tenDonVi"]:
                dv_map[r["tenDonVi"].strip().casefold()] = r["maDonVi"]
        ings_by_mon: dict[int, set[tuple[str, int, Decimal]]] = {}
        for r in self.ket_noi.execute(
            sa.select(
                ver_tbl.c.maMon,
                ctnl_tbl.c.maNguyenLieu,
                ctnl_tbl.c.maDonVi,
                ctnl_tbl.c.soLuong,
            )
            .select_from(ver_tbl.join(ctnl_tbl, ctnl_tbl.c.maPhienBan == ver_tbl.c.maPhienBan))
            .where(ver_tbl.c.trangThaiPhienBan == "HIEU_LUC")
        ).mappings():
            ings_by_mon.setdefault(r["maMon"], set()).add(
                (r["maNguyenLieu"], int(r["maDonVi"]), Decimal(str(r["soLuong"])).normalize())
            )
        current_dishes = {}
        for r in self.ket_noi.execute(
            sa.select(
                ma_tbl.c.maMon,
                ma_tbl.c.trangThai,
                ver_tbl.c.tenMon,
                ver_tbl.c.loaiMon,
                ver_tbl.c.loaiChayMan,
                ver_tbl.c.huongDanCheBien,
                ver_tbl.c.duongDanAnh,
                ver_tbl.c.moTaNgan,
                ver_tbl.c.thoiGianChuanBi,
                ver_tbl.c.thoiGianNau,
                ver_tbl.c.doKho,
                ver_tbl.c.meoNau,
            )
            .select_from(
                ma_tbl.join(
                    ver_tbl,
                    sa.and_(
                        ver_tbl.c.maMon == ma_tbl.c.maMon,
                        ver_tbl.c.trangThaiPhienBan == "HIEU_LUC",
                    ),
                )
            )
        ).mappings():
            parsed = NoiDungCongThuc.cac_truong(r)
            current_dishes[r["maMon"]] = {
                "tenMon": r["tenMon"],
                "loaiMon": r["loaiMon"],
                "loaiChayMan": r["loaiChayMan"],
                "trangThai": r["trangThai"],
                "duongDanAnh": (r["duongDanAnh"] or "").strip(),
                "dungCu": tools_by_mon.get(r["maMon"], set()),
                "buaAn": meals_by_mon.get(r["maMon"], set()),
                "ingredients": ings_by_mon.get(r["maMon"], set()),
                **parsed,
            }
        updated = skipped = 0
        create_rows = []
        existing_groups: dict[int, list[tuple[int, dict]]] = {}
        for vi_tri, dong in enumerate(cac_dong, 1):
            identity = dong.get("maMon")
            if identity is None:
                create_rows.append((vi_tri, dong))
                continue
            existing_groups.setdefault(identity, []).append((vi_tri, dong))
        for identity, group_rows in existing_groups.items():
            vi_tri, dong = group_rows[0]
            cur = current_dishes.get(identity)
            if cur is None:
                skipped += len(group_rows)
                continue
            cac_thay_doi = {
                khoa: gia_tri
                for khoa in ("tenMon", "loaiMon", "loaiChayMan")
                if (gia_tri := (dong.get(khoa) or "").strip()) and gia_tri != cur.get(khoa)
            }
            for khoa in (
                "moTaNgan",
                "thoiGianChuanBi",
                "thoiGianNau",
                "doKho",
                "huongDanCheBien",
                "meoNau",
            ):
                gia_tri = dong.get(khoa)
                if gia_tri is None or not str(gia_tri).strip():
                    continue
                gia_tri = (
                    str(gia_tri)
                    .replace("_x000D_", "")
                    .replace("\r\n", "\n")
                    .replace("\r", "\n")
                    .strip()
                )
                if khoa in ("thoiGianChuanBi", "thoiGianNau"):
                    gia_tri = DichVuMonAn._doc_so_nguyen_tuy_chon(gia_tri, vi_tri, khoa)
                    if gia_tri != cur.get(khoa):
                        cac_thay_doi[khoa] = gia_tri
                else:
                    cur_val = (
                        str(cur.get(khoa) or "")
                        .replace("_x000D_", "")
                        .replace("\r\n", "\n")
                        .replace("\r", "\n")
                        .strip()
                    )
                    if gia_tri != cur_val:
                        cac_thay_doi[khoa] = gia_tri
            raw_img = (dong.get("duongDanAnh") or "").strip()
            if raw_img and raw_img != cur.get("duongDanAnh"):
                cac_thay_doi["duongDanAnh"] = raw_img
            raw_tools = (dong.get("dungCu") or "").strip()
            if raw_tools:
                new_tool_ids = []
                for part in raw_tools.split(","):
                    t_key = part.strip().casefold()
                    if not t_key:
                        continue
                    tid = dc_by_name.get(t_key)
                    if tid is None:
                        raise auth.AuthError(
                            422,
                            "INVALID_TOOLS",
                            f"Dòng dữ liệu {vi_tri} (món {identity}): Không tìm thấy dụng cụ '{part.strip()}'.",
                        )
                    if tid not in new_tool_ids:
                        new_tool_ids.append(tid)
                if new_tool_ids and set(new_tool_ids) != cur.get("dungCu", set()):
                    cac_thay_doi["dungCu"] = new_tool_ids
            raw_meals = (dong.get("buaPhuHop") or "").strip()
            if raw_meals:
                new_meals = []
                for part in raw_meals.split(","):
                    m_key = part.strip().casefold()
                    if not m_key:
                        continue
                    mapped = meal_aliases.get(m_key, part.strip().upper())
                    if mapped not in {"SANG", "TRUA", "TOI"}:
                        raise auth.AuthError(
                            422,
                            "INVALID_RECIPE",
                            f"Dòng dữ liệu {vi_tri} (món {identity}): Bữa phù hợp không hợp lệ ('{part.strip()}').",
                        )
                    if mapped not in new_meals:
                        new_meals.append(mapped)
                if new_meals and set(new_meals) != cur.get("buaAn", set()):
                    cac_thay_doi["buaAn"] = new_meals
            has_ing_cols = any(
                (r.get("tenNguyenLieu") or "").strip()
                or (r.get("soLuong") or "").strip()
                or (r.get("donVi") or "").strip()
                for _, r in group_rows
            )
            if has_ing_cols:
                new_ings = []
                new_ing_set = set()
                for r_idx, r in group_rows:
                    ing_name = (r.get("tenNguyenLieu") or "").strip()
                    qty_raw = str(r.get("soLuong") or "").strip().replace(",", ".")
                    unit_raw = (r.get("donVi") or "").strip()
                    if not ing_name and not qty_raw and not unit_raw:
                        continue
                    if not ing_name or not qty_raw or not unit_raw:
                        raise auth.AuthError(
                            422,
                            "INVALID_RECIPE",
                            f"Dòng dữ liệu {r_idx} (món {identity}): Cần nhập đủ Nguyên liệu, Số lượng và Đơn vị.",
                        )
                    nl_id = nl_by_name.get(ing_name.casefold())
                    if nl_id is None:
                        raise auth.AuthError(
                            422,
                            "CATALOG_INGREDIENT_REQUIRED",
                            f"Dòng dữ liệu {r_idx} (món {identity}): Nguyên liệu '{ing_name}' chưa có trong kho.",
                        )
                    dv_id = dv_map.get(unit_raw.casefold())
                    if dv_id is None:
                        raise auth.AuthError(
                            422,
                            "INVALID_UNIT",
                            f"Dòng dữ liệu {r_idx} (món {identity}): Không tìm thấy đơn vị '{unit_raw}'.",
                        )
                    try:
                        qty = Decimal(qty_raw)
                    except InvalidOperation:
                        raise auth.AuthError(
                            422,
                            "INVALID_QUANTITY",
                            f"Dòng dữ liệu {r_idx} (món {identity}): Số lượng '{qty_raw}' không hợp lệ.",
                        ) from None
                    if qty <= 0:
                        raise auth.AuthError(
                            422,
                            "INVALID_QUANTITY",
                            f"Dòng dữ liệu {r_idx} (món {identity}): Số lượng phải lớn hơn 0.",
                        )
                    new_ings.append({"maNguyenLieu": nl_id, "maDonVi": dv_id, "soLuong": qty})
                    new_ing_set.add((nl_id, int(dv_id), qty.normalize()))
                if new_ings and new_ing_set != cur.get("ingredients", set()):
                    cac_thay_doi["ingredients"] = new_ings
            state = dong.get("trangThai")
            change_state = state is not None and state != cur.get("trangThai")
            if not cac_thay_doi and not change_state:
                skipped += 1
                continue
            try:
                old = self.lay_chi_tiet(identity, True)
                if cac_thay_doi:
                    old = self.luu(old | cac_thay_doi | {"expectedToken": old["token"]}, identity)
                if change_state:
                    self.doi_trang_thai(identity, old["token"], state == "CONG_KHAI")
            except auth.AuthError as loi:
                raise auth.AuthError(
                    loi.status, loi.code, f"Dòng dữ liệu {vi_tri} (món {identity}): {loi.message}"
                ) from loi
            for k, v in cac_thay_doi.items():
                cur[k] = set(v) if k in ("dungCu", "buaAn") else v
            if change_state:
                cur["trangThai"] = state
            updated += 1
        created = self._them_cac_nhom(create_rows)
        if created and updated:
            msg = f"Đã thêm {created} món mới, cập nhật {updated} món ăn (bỏ qua {skipped} dòng)."
        elif created:
            msg = f"Đã thêm {created} món ăn mới vào kho."
        else:
            msg = f"Đã cập nhật {updated} món ăn (bỏ qua {skipped} dòng)."
        return {"updated": updated, "created": created, "skipped": skipped, "message": msg}

    def them_dung_cu(self, ten):
        """Add a catalog tool; serialize duplicate-name checks without schema changes."""
        ket_noi = self.ket_noi
        ten = ten.strip()
        if not ten or len(ten.encode("utf-16-le")) // 2 > 200:
            raise auth.AuthError(
                422, "INVALID_TOOL_NAME", "Vui lòng nhập tên dụng cụ từ 1 đến 200 ký tự."
            )
        cac_dung_cu = DichVuHoSo.lay_bang("DungCu")
        hien_co = (
            ket_noi.execute(
                sa.select(cac_dung_cu.c.tenDungCu).with_hint(
                    cac_dung_cu, "WITH (TABLOCKX, HOLDLOCK)", dialect_name="mssql"
                )
            )
            .scalars()
            .all()
        )
        if ten in hien_co:
            raise auth.AuthError(
                409, "TOOL_EXISTS", "Dụng cụ đã có trong danh mục. Vui lòng chọn dụng cụ hiện có."
            )
        identity = ket_noi.execute(
            cac_dung_cu.insert().values(tenDungCu=ten, trangThai="DANG_SU_DUNG")
        ).inserted_primary_key[0]
        return {"maDungCu": identity, "tenDungCu": ten, "trangThai": "DANG_SU_DUNG"}
