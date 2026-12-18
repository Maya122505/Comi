"""Approved OQ14: browse public/current recipes without personal profile filtering."""

import math
import unicodedata

import sqlalchemy as sa

from backend.app.dung_chung.chon_mon import loai_mon as dish_types
from backend.app.dung_chung.com_kem import com_kem as rice_side
from backend.app.dung_chung.cong_thuc import quyen_xem as private_recipes
from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.de_xuat_mon import dich_vu as proposals
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo
from backend.app.sinh_vien.thuc_don import dich_vu as menus

PAGE_SIZE = 21
SEARCH_SCAN_SIZE = 500


class DichVuKhoMonAn:
    """Xử lý DichVuKhoMonAn.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    def lay_danh_sach(self, ma_tai_khoan, q="", page=1):
        ket_noi = self.ket_noi
        d, v = (DichVuHoSo.lay_bang("MonAn"), DichVuHoSo.lay_bang("PhienBanMon"))
        base = (
            sa.select(
                d.c.maMon,
                v.c.maPhienBan,
                v.c.tenMon,
                v.c.loaiChayMan,
                v.c.loaiMon,
                v.c.duongDanAnh,
                v.c.calo,
                v.c.mucTieuDinhDuong,
                d.c.trangThai,
            )
            .join(v, v.c.maMon == d.c.maMon)
            .where(
                private_recipes.QuyenXemMonAn.dieu_kien_duoc_xem(d, ma_tai_khoan),
                v.c.trangThaiPhienBan == "HIEU_LUC",
            )
        )
        rice_ids = [r["maMon"] for r in rice_side.ComKem.danh_sach_ma()]
        if rice_ids:
            base = base.where(d.c.maMon.not_in(rice_ids))
        khoa = unicodedata.normalize("NFC", q).casefold().strip()
        if not khoa:
            sub = base.subquery()
            tong = ket_noi.execute(sa.select(sa.func.count()).select_from(sub)).scalar() or 0
            cac_dong = (
                ket_noi.execute(
                    base.order_by(d.c.maMon).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE + 1)
                )
                .mappings()
                .all()
            )
            has_more = len(cac_dong) > PAGE_SIZE
            cac_dong = cac_dong[:PAGE_SIZE]
        else:
            all_rows = ket_noi.execute(base.order_by(d.c.maMon)).mappings().all()
            matched = [
                r for r in all_rows if khoa in unicodedata.normalize("NFC", r["tenMon"]).casefold()
            ]
            tong = len(matched)
            ngay_bat_dau = (page - 1) * PAGE_SIZE
            cac_dong = matched[ngay_bat_dau : ngay_bat_dau + PAGE_SIZE]
            has_more = ngay_bat_dau + PAGE_SIZE < tong
        cac_muc = [dict(dong) for dong in cac_dong]
        total_pages = math.ceil(tong / PAGE_SIZE) if tong > 0 else 1
        return dict(
            items=cac_muc,
            page=page,
            pageSize=PAGE_SIZE,
            hasMore=has_more,
            total=tong,
            totalPages=total_pages,
        )

    def lay_chi_tiet(self, ma_tai_khoan, identity):
        ket_noi = self.ket_noi
        if rice_side.ComKem.la_mon_com(identity):
            raise auth.AuthError(
                404, "CATALOG_DISH_UNAVAILABLE", "Phần cơm được chọn tại màn hình lập thực đơn."
            )
        d, v = (DichVuHoSo.lay_bang("MonAn"), DichVuHoSo.lay_bang("PhienBanMon"))
        parent = (
            ket_noi.execute(
                sa.select(d.c.maMon, d.c.trangThai, d.c.maDeXuatNguon)
                .where(
                    d.c.maMon == identity,
                    private_recipes.QuyenXemMonAn.dieu_kien_duoc_xem(d, ma_tai_khoan),
                )
                .with_hint(d, "WITH (HOLDLOCK)", dialect_name="mssql")
            )
            .mappings()
            .first()
        )
        if parent is None:
            raise auth.AuthError(
                404,
                "CATALOG_DISH_UNAVAILABLE",
                "Món không còn trong kho đang phục vụ. Vui lòng tải lại danh sách.",
            )
        dong = (
            ket_noi.execute(
                sa.select(v).where(v.c.maMon == identity, v.c.trangThaiPhienBan == "HIEU_LUC")
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise auth.AuthError(
                409,
                "CATALOG_VERSION_MISSING",
                "Món thiếu công thức hiện hành. Vui lòng thử lại sau.",
            )
        cong_thuc, ing, don_vi = (
            DichVuHoSo.lay_bang("CongThucNguyenLieu"),
            DichVuHoSo.lay_bang("NguyenLieu"),
            DichVuHoSo.lay_bang("DonVi"),
        )
        from decimal import Decimal

        from backend.app.sinh_vien.gia_ca_nhan.dich_vu import DichVuGiaCaNhan

        gia_sv = DichVuGiaCaNhan(ket_noi)
        he_so_gia = gia_sv.lay_he_so_khu_vuc(ma_tai_khoan)
        gia_ca_nhan_map = gia_sv.lay_ban_do_gia_ca_nhan(ma_tai_khoan)

        ho_so_tbl = DichVuHoSo.lay_bang("HoSoAnUong")
        avoid_tbl = DichVuHoSo.lay_bang("NguyenLieuCanTranh")
        avoid_map = {
            row["maNguyenLieu"]: row["loaiCanTranh"]
            for row in ket_noi.execute(
                sa.select(avoid_tbl.c.maNguyenLieu, avoid_tbl.c.loaiCanTranh)
                .join(ho_so_tbl, ho_so_tbl.c.maHoSo == avoid_tbl.c.maHoSo)
                .where(ho_so_tbl.c.maTaiKhoan == ma_tai_khoan)
            ).mappings()
        }

        unit_sym_map = {
            row["maDonVi"]: row["kyHieu"]
            for row in ket_noi.execute(sa.select(don_vi.c.maDonVi, don_vi.c.kyHieu)).mappings()
        }
        recipe_rows = (
            ket_noi.execute(
                sa.select(
                    cong_thuc.c.maNguyenLieu,
                    cong_thuc.c.maDonVi,
                    ing.c.tenNguyenLieu,
                    ing.c.duongDanAnh,
                    ing.c.trangThai,
                    ing.c.giaThamChieu,
                    ing.c.maDonViTinhGia,
                    ing.c.nhomThayThe,
                    cong_thuc.c.soLuong,
                    don_vi.c.kyHieu,
                )
                .select_from(
                    cong_thuc.join(ing, ing.c.maNguyenLieu == cong_thuc.c.maNguyenLieu).join(
                        don_vi, don_vi.c.maDonVi == cong_thuc.c.maDonVi
                    )
                )
                .where(cong_thuc.c.maPhienBan == dong["maPhienBan"])
                .order_by(cong_thuc.c.maNguyenLieu)
            )
            .mappings()
            .all()
        )
        recipe_ing_ids = [r["maNguyenLieu"] for r in recipe_rows]
        factor_tbl = DichVuHoSo.lay_bang("NguyenLieuDonVi")
        factors = {}
        if recipe_ing_ids:
            for fr in ket_noi.execute(
                sa.select(
                    factor_tbl.c.maNguyenLieu, factor_tbl.c.maDonVi, factor_tbl.c.heSoQuyDoi
                ).where(factor_tbl.c.maNguyenLieu.in_(recipe_ing_ids))
            ).mappings():
                factors[(fr["maNguyenLieu"], fr["maDonVi"])] = Decimal(str(fr["heSoQuyDoi"]))

        sub_groups = {r["nhomThayThe"] for r in recipe_rows if r.get("nhomThayThe")}
        sub_peers = {}
        if sub_groups:
            for pr in ket_noi.execute(
                sa.select(
                    ing.c.maNguyenLieu,
                    ing.c.tenNguyenLieu,
                    ing.c.nhomThayThe,
                    ing.c.giaThamChieu,
                    ing.c.maDonViTinhGia,
                )
                .where(
                    ing.c.trangThai == "DANG_SU_DUNG",
                    ing.c.nhomThayThe.in_(sub_groups),
                )
                .order_by(ing.c.tenNguyenLieu)
            ).mappings():
                sub_peers.setdefault(pr["nhomThayThe"], []).append(pr)

        cac_nguyen_lieu = []
        tong_chi_phi = Decimal(0)
        can_tranh_count = 0
        for r in recipe_rows:
            code = r["maNguyenLieu"]
            gia_ref = r["giaThamChieu"]
            gia_own = gia_ca_nhan_map.get(code)
            gia_eff = DichVuGiaCaNhan.tinh_gia_hieu_luc(gia_ref, gia_own, he_so_gia)
            thanh_tien = None
            if gia_eff is not None:
                src_f = factors.get((code, r["maDonVi"]))
                prc_f = factors.get((code, r["maDonViTinhGia"]))
                if src_f and prc_f and src_f > 0 and prc_f > 0:
                    q_std = Decimal(str(r["soLuong"])) * src_f
                    thanh_tien = QuyTacCongThuc.tinh_tien_dong_da_chot(q_std, gia_eff, prc_f)
                    tong_chi_phi += thanh_tien
            loai_tranh = avoid_map.get(code)
            is_avoid = loai_tranh is not None
            if is_avoid:
                can_tranh_count += 1
            nhom_tt = r.get("nhomThayThe")
            substitutes = []
            if nhom_tt and nhom_tt in sub_peers:
                for peer in sub_peers[nhom_tt]:
                    p_code = peer["maNguyenLieu"]
                    if p_code == code:
                        continue
                    p_eff = DichVuGiaCaNhan.tinh_gia_hieu_luc(
                        peer["giaThamChieu"], gia_ca_nhan_map.get(p_code), he_so_gia
                    )
                    substitutes.append(
                        {
                            "maNguyenLieu": p_code,
                            "tenNguyenLieu": peer["tenNguyenLieu"],
                            "giaHieuLuc": str(p_eff) if p_eff is not None else None,
                            "donViTinhGia": unit_sym_map.get(peer["maDonViTinhGia"], ""),
                            "canTranh": p_code in avoid_map,
                        }
                    )
                substitutes.sort(
                    key=lambda x: (
                        x["canTranh"],
                        Decimal(x["giaHieuLuc"]) if x["giaHieuLuc"] is not None else Decimal(10**12),
                        x["tenNguyenLieu"],
                    )
                )
                substitutes = substitutes[:4]
            cac_nguyen_lieu.append(
                dict(
                    maNguyenLieu=code,
                    maDonVi=r["maDonVi"],
                    tenNguyenLieu=r["tenNguyenLieu"],
                    soLuong=str(r["soLuong"]),
                    donVi=r["kyHieu"],
                    duongDanAnh=r["duongDanAnh"],
                    laNguyenLieuRieng=r["trangThai"] == "RIENG_TU",
                    giaThamChieu=str(gia_ref) if gia_ref is not None else None,
                    giaHieuLuc=str(gia_eff) if gia_eff is not None else None,
                    donViTinhGia=unit_sym_map.get(r["maDonViTinhGia"], ""),
                    daTuyChinhGia=gia_own is not None,
                    thanhTienDuKien=str(thanh_tien) if thanh_tien is not None else None,
                    canTranh=is_avoid,
                    loaiCanTranh=loai_tranh,
                    thayThe=substitutes,
                )
            )
        mon_dc = DichVuHoSo.lay_bang("MonDungCu")
        dung_cu_tbl = DichVuHoSo.lay_bang("DungCu")
        dc_rows = (
            ket_noi.execute(
                sa.select(mon_dc.c.maDungCu, mon_dc.c.tenDungCuChot, dung_cu_tbl.c.trangThai)
                .select_from(mon_dc.join(dung_cu_tbl, dung_cu_tbl.c.maDungCu == mon_dc.c.maDungCu))
                .where(mon_dc.c.maPhienBan == dong["maPhienBan"])
                .order_by(mon_dc.c.maDungCu)
            )
            .mappings()
            .all()
        )
        cac_dung_cu = [r["tenDungCuChot"] for r in dc_rows]
        cac_bua_an = list(
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("BuaPhuHop").c.loaiBua).where(
                    DichVuHoSo.lay_bang("BuaPhuHop").c.maPhienBan == dong["maPhienBan"]
                )
            ).scalars()
        )
        if not cac_nguyen_lieu or not cac_dung_cu or (not cac_bua_an):
            raise auth.AuthError(
                409,
                "CATALOG_RECIPE_INCOMPLETE",
                "Công thức hiện hành thiếu dữ liệu. Vui lòng thử lại sau.",
            )
        extra_private = {}
        if parent["trangThai"] == "RIENG_TU" and parent["maDeXuatNguon"] is not None:
            dx_tbl = DichVuHoSo.lay_bang("DeXuatMon")
            dx_row = (
                ket_noi.execute(
                    sa.select(dx_tbl.c.maDeXuat, dx_tbl.c.trangThaiDuyet, dx_tbl.c.lyDoTuChoi).where(
                        dx_tbl.c.maDeXuat == parent["maDeXuatNguon"],
                        dx_tbl.c.maNguoiGui == ma_tai_khoan,
                    )
                )
                .mappings()
                .one_or_none()
            )
            if dx_row is not None:
                extra_private = dict(
                    laMonRiengCuaToi=True,
                    maDeXuatNguon=dx_row["maDeXuat"],
                    trangThaiDuyetNguon=dx_row["trangThaiDuyet"],
                    lyDoTuChoiNguon=dx_row["lyDoTuChoi"],
                    dungCuIds=[r["maDungCu"] for r in dc_rows if r["trangThai"] != "RIENG_TU"],
                    dungCuMoi=[r["tenDungCuChot"] for r in dc_rows if r["trangThai"] == "RIENG_TU"],
                )
        return dict(
            maMon=identity,
            maPhienBan=dong["maPhienBan"],
            trangThai=parent["trangThai"],
            tenMon=dong["tenMon"],
            loaiChayMan=dong["loaiChayMan"],
            loaiMon=dong["loaiMon"],
            duongDanAnh=dong["duongDanAnh"],
            **NoiDungCongThuc.cac_truong(dong),
            buaAn=cac_bua_an,
            chiPhiDuKien=str(tong_chi_phi),
            coNguyenLieuCanTranh=can_tranh_count > 0,
            soNguyenLieuCanTranh=can_tranh_count,
            ingredients=cac_nguyen_lieu,
            tools=cac_dung_cu,
            **extra_private,
        )

    def _xac_minh_mon_rieng_cua_toi(self, ma_tai_khoan, identity, write=False):
        ket_noi = self.ket_noi
        d = DichVuHoSo.lay_bang("MonAn")
        dx = DichVuHoSo.lay_bang("DeXuatMon")
        stmt = (
            sa.select(
                d.c.maMon,
                d.c.trangThai,
                d.c.maDeXuatNguon,
                dx.c.trangThaiDuyet,
                dx.c.lyDoTuChoi,
            )
            .join(dx, dx.c.maDeXuat == d.c.maDeXuatNguon)
            .where(
                d.c.maMon == identity,
                d.c.trangThai == "RIENG_TU",
                dx.c.maNguoiGui == ma_tai_khoan,
            )
        )
        if write:
            stmt = stmt.with_hint(d, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        dong = ket_noi.execute(stmt).mappings().one_or_none()
        if dong is None:
            raise auth.AuthError(
                404,
                "PRIVATE_DISH_NOT_FOUND",
                "Không tìm thấy món riêng của bạn hoặc món đã được công khai.",
            )
        return dong

    def sua_mon_rieng(self, ma_tai_khoan, identity, du_lieu_gui):
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        mon = self._xac_minh_mon_rieng_cua_toi(ma_tai_khoan, identity, write=True)
        ma_dx_nguon = mon["maDeXuatNguon"]
        de_xuat_sv = proposals.DichVuDeXuatMon(ket_noi)
        cac_dong_nl = proposals.DichVuDeXuatMon.thanh_phan_mot_nguoi(
            du_lieu_gui["ingredients"], du_lieu_gui.get("soNguoiCongThuc", 1)
        )
        loai = du_lieu_gui.get("loaiMon")
        if not loai or loai not in dish_types.TYPES:
            raise auth.AuthError(422, "INVALID_DISH_TYPE", "Vui lòng chọn loại món hợp lệ.")
        ten = proposals.DichVuDeXuatMon.do_dai_utf16(du_lieu_gui["tenMon"], 200)
        instructions = NoiDungCongThuc.cac_truong(du_lieu_gui)["huongDanCheBien"]
        if not instructions:
            raise auth.AuthError(422, "MISSING_INSTRUCTIONS", "Vui lòng bổ sung các bước chế biến.")
        if len(set(du_lieu_gui["dungCu"])) != len(du_lieu_gui["dungCu"]) or len(
            set(du_lieu_gui["buaAn"])
        ) != len(du_lieu_gui["buaAn"]):
            raise auth.AuthError(422, "DUPLICATE_OPTIONS", "Lựa chọn bữa hoặc dụng cụ bị trùng.")
        dc_tbl = DichVuHoSo.lay_bang("DungCu")
        cac_dung_cu = set(
            ket_noi.execute(
                sa.select(dc_tbl.c.maDungCu).where(
                    dc_tbl.c.maDungCu.in_(du_lieu_gui["dungCu"]),
                    sa.or_(
                        dc_tbl.c.trangThai == "DANG_SU_DUNG",
                        sa.and_(
                            dc_tbl.c.trangThai == "RIENG_TU",
                            dc_tbl.c.maDeXuatNguon == ma_dx_nguon,
                        ),
                    ),
                )
            ).scalars()
        )
        if cac_dung_cu != set(du_lieu_gui["dungCu"]):
            raise auth.AuthError(
                422, "INVALID_TOOLS", "Dụng cụ không còn hợp lệ. Vui lòng chọn lại."
            )
        new_tools = [
            proposals.DichVuDeXuatMon.do_dai_utf16(t, 200) for t in du_lieu_gui.get("dungCuMoi", [])
        ]
        if not cac_dung_cu and not new_tools:
            raise auth.AuthError(
                422, "TOOL_REQUIRED", "Vui lòng chọn hoặc nhập ít nhất một dụng cụ."
            )
        if len({QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(t) for t in new_tools}) != len(new_tools):
            raise auth.AuthError(422, "DUPLICATE_NEW_TOOLS", "Tên dụng cụ mới bị trùng.")

        nl_tbl = DichVuHoSo.lay_bang("NguyenLieu")
        nldv_tbl = DichVuHoSo.lay_bang("NguyenLieuDonVi")
        resolved_ingredients = []
        seen_ids = set()
        default_group = None
        for r in cac_dong_nl:
            if r.get("maNguyenLieu") is not None:
                nl_id = r["maNguyenLieu"]
                if nl_id in seen_ids:
                    raise auth.AuthError(
                        422,
                        "DUPLICATE_INGREDIENT",
                        "Vui lòng gộp nguyên liệu bị trùng vào một dòng.",
                    )
                seen_ids.add(nl_id)
                nl_row = (
                    ket_noi.execute(
                        sa.select(nl_tbl).where(
                            nl_tbl.c.maNguyenLieu == nl_id,
                            sa.or_(
                                nl_tbl.c.trangThai == "DANG_SU_DUNG",
                                sa.and_(
                                    nl_tbl.c.trangThai == "RIENG_TU",
                                    nl_tbl.c.maDeXuatNguon == ma_dx_nguon,
                                ),
                            ),
                        )
                    )
                    .mappings()
                    .one_or_none()
                )
                factor_row = (
                    ket_noi.execute(
                        sa.select(nldv_tbl).where(
                            nldv_tbl.c.maNguyenLieu == nl_id,
                            nldv_tbl.c.maDonVi == r["maDonVi"],
                        )
                    )
                    .mappings()
                    .one_or_none()
                )
                if nl_row is None or factor_row is None:
                    raise auth.AuthError(
                        422,
                        "INVALID_INGREDIENT_UNIT",
                        "Nguyên liệu hoặc đơn vị không còn hợp lệ.",
                    )
                resolved_ingredients.append(
                    dict(maNguyenLieu=nl_id, maDonVi=r["maDonVi"], soLuong=r["soLuong"])
                )
            else:
                if default_group is None:
                    default_group = de_xuat_sv._nhom_nguyen_lieu_mac_dinh()
                unit_id = de_xuat_sv._tim_don_vi_rieng(r["tenDonViDeXuat"])
                nl_code = ket_noi.execute(
                    nl_tbl.insert().values(
                        maNhom=default_group,
                        maDonViChuan=unit_id,
                        maDonViTinhGia=unit_id,
                        tenNguyenLieu=proposals.DichVuDeXuatMon.do_dai_utf16(
                            r["tenNguyenLieuMoi"], 200
                        ),
                        giaThamChieu=r["giaUocTinh"],
                        trangThai="RIENG_TU",
                        duongDanAnh=r.get("duongDanAnh"),
                        maDeXuatNguon=ma_dx_nguon,
                    )
                ).inserted_primary_key[0]
                ket_noi.execute(
                    nldv_tbl.insert().values(maNguyenLieu=nl_code, maDonVi=unit_id, heSoQuyDoi=1)
                )
                resolved_ingredients.append(
                    dict(maNguyenLieu=nl_code, maDonVi=unit_id, soLuong=r["soLuong"])
                )

        private_tool_ids = [
            ket_noi.execute(
                dc_tbl.insert().values(
                    tenDungCu=tool_name, trangThai="RIENG_TU", maDeXuatNguon=ma_dx_nguon
                )
            ).inserted_primary_key[0]
            for tool_name in new_tools
        ]
        phien_ban_moi = QuyTacCongThuc(ket_noi).thay_phien_ban_cong_thuc(
            identity,
            dict(
                tenMon=ten,
                loaiChayMan=du_lieu_gui["loaiChayMan"],
                loaiMon=loai,
                huongDanCheBien=instructions,
                **{
                    khoa: gia_tri
                    for khoa, gia_tri in NoiDungCongThuc.cac_truong(du_lieu_gui).items()
                    if khoa != "huongDanCheBien"
                },
                duongDanAnh=du_lieu_gui.get("duongDanAnh"),
                ngayTao=auth.DichVuXacThuc.gio_utc(),
            ),
            resolved_ingredients,
            list(du_lieu_gui["dungCu"]) + private_tool_ids,
            du_lieu_gui["buaAn"],
        )
        return dict(
            maMon=identity,
            maPhienBan=phien_ban_moi,
            message="Đã cập nhật món riêng và lưu phiên bản công thức mới.",
        )

    def an_mon_rieng(self, ma_tai_khoan, identity):
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        self._xac_minh_mon_rieng_cua_toi(ma_tai_khoan, identity, write=True)
        mon_an = DichVuHoSo.lay_bang("MonAn")
        yeu_thich = DichVuHoSo.lay_bang("MonYeuThich")
        ket_noi.execute(
            mon_an.update().where(mon_an.c.maMon == identity).values(trangThai="NGUNG_PHUC_VU")
        )
        ket_noi.execute(
            yeu_thich.delete().where(
                yeu_thich.c.maTaiKhoan == ma_tai_khoan, yeu_thich.c.maMon == identity
            )
        )
        return dict(
            maMon=identity,
            trangThai="NGUNG_PHUC_VU",
            message="Đã ẩn món riêng khỏi kho món ăn và gợi ý thực đơn.",
        )

    def gui_duyet_lai_mon_rieng(self, ma_tai_khoan, identity):
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        mon = self._xac_minh_mon_rieng_cua_toi(ma_tai_khoan, identity, write=True)
        if mon["trangThaiDuyet"] == "CHO_DUYET":
            raise auth.AuthError(
                409,
                "PROPOSAL_ALREADY_PENDING",
                "Món này đang có đề xuất chờ duyệt công khai.",
            )
        if mon["trangThaiDuyet"] == "DA_DUYET":
            raise auth.AuthError(
                409,
                "DISH_ALREADY_PUBLIC",
                "Món này đã được duyệt công khai.",
            )
        v = DichVuHoSo.lay_bang("PhienBanMon")
        dong = (
            ket_noi.execute(
                sa.select(v).where(v.c.maMon == identity, v.c.trangThaiPhienBan == "HIEU_LUC")
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise auth.AuthError(
                409, "CATALOG_VERSION_MISSING", "Món thiếu công thức hiện hành để gửi duyệt."
            )
        ct_tbl = DichVuHoSo.lay_bang("CongThucNguyenLieu")
        nl_tbl = DichVuHoSo.lay_bang("NguyenLieu")
        dv_tbl = DichVuHoSo.lay_bang("DonVi")
        nl_rows = (
            ket_noi.execute(
                sa.select(
                    ct_tbl.c.maNguyenLieu,
                    ct_tbl.c.maDonVi,
                    ct_tbl.c.soLuong,
                    nl_tbl.c.tenNguyenLieu,
                    nl_tbl.c.giaThamChieu,
                    nl_tbl.c.trangThai,
                    nl_tbl.c.duongDanAnh,
                    dv_tbl.c.kyHieu,
                )
                .select_from(
                    ct_tbl.join(nl_tbl, nl_tbl.c.maNguyenLieu == ct_tbl.c.maNguyenLieu).join(
                        dv_tbl, dv_tbl.c.maDonVi == ct_tbl.c.maDonVi
                    )
                )
                .where(ct_tbl.c.maPhienBan == dong["maPhienBan"])
                .order_by(ct_tbl.c.maNguyenLieu)
            )
            .mappings()
            .all()
        )
        mon_dc = DichVuHoSo.lay_bang("MonDungCu")
        dc_tbl = DichVuHoSo.lay_bang("DungCu")
        dc_rows = (
            ket_noi.execute(
                sa.select(mon_dc.c.maDungCu, mon_dc.c.tenDungCuChot, dc_tbl.c.trangThai)
                .select_from(mon_dc.join(dc_tbl, dc_tbl.c.maDungCu == mon_dc.c.maDungCu))
                .where(mon_dc.c.maPhienBan == dong["maPhienBan"])
                .order_by(mon_dc.c.maDungCu)
            )
            .mappings()
            .all()
        )
        bua_rows = list(
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("BuaPhuHop").c.loaiBua).where(
                    DichVuHoSo.lay_bang("BuaPhuHop").c.maPhienBan == dong["maPhienBan"]
                )
            ).scalars()
        )
        if not nl_rows or not dc_rows or not bua_rows:
            raise auth.AuthError(
                409,
                "CATALOG_RECIPE_INCOMPLETE",
                "Công thức hiện hành thiếu dữ liệu, vui lòng cập nhật trước khi gửi duyệt.",
            )
        dx_tbl = DichVuHoSo.lay_bang("DeXuatMon")
        ma_dx_moi = ket_noi.execute(
            dx_tbl.insert().values(
                loaiMon=dong["loaiMon"],
                maNguoiGui=ma_tai_khoan,
                maNguoiDuyet=None,
                tenMon=dong["tenMon"],
                loaiChayMan=dong["loaiChayMan"],
                huongDanCheBien=dong["huongDanCheBien"],
                **{
                    khoa: gia_tri
                    for khoa, gia_tri in NoiDungCongThuc.cac_truong(dong).items()
                    if khoa != "huongDanCheBien"
                },
                duongDanAnh=dong["duongDanAnh"],
                trangThaiDuyet="CHO_DUYET",
                lyDoTuChoi=None,
                maPhienBanSauDuyet=None,
            )
        ).inserted_primary_key[0]
        ket_noi.execute(
            DichVuHoSo.lay_bang("DeXuatThanhPhan").insert(),
            [
                dict(
                    maDeXuat=ma_dx_moi,
                    soDong=idx,
                    tenNguyenLieuDeXuat=r["tenNguyenLieu"],
                    soLuong=r["soLuong"],
                    donViDeXuat=r["kyHieu"],
                    giaUocTinh=r["giaThamChieu"] if r["trangThai"] == "RIENG_TU" else None,
                    duongDanAnh=r["duongDanAnh"],
                    maNguyenLieuSauDuyet=None,
                )
                for idx, r in enumerate(nl_rows, 1)
            ],
        )
        catalog_tools = [r["maDungCu"] for r in dc_rows if r["trangThai"] != "RIENG_TU"]
        private_tools = [r["tenDungCuChot"] for r in dc_rows if r["trangThai"] == "RIENG_TU"]
        if catalog_tools:
            ket_noi.execute(
                DichVuHoSo.lay_bang("DeXuatDungCu").insert(),
                [dict(maDeXuat=ma_dx_moi, maDungCu=dc_id) for dc_id in catalog_tools],
            )
        if private_tools:
            ket_noi.execute(
                DichVuHoSo.lay_bang("DeXuatDungCuMoi").insert(),
                [dict(maDeXuat=ma_dx_moi, tenDungCu=ten_dc) for ten_dc in private_tools],
            )
        ket_noi.execute(
            DichVuHoSo.lay_bang("DeXuatBua").insert(),
            [dict(maDeXuat=ma_dx_moi, loaiBua=bua) for bua in bua_rows],
        )
        ma_dx_cu = mon["maDeXuatNguon"]
        ket_noi.execute(
            DichVuHoSo.lay_bang("MonAn")
            .update()
            .where(DichVuHoSo.lay_bang("MonAn").c.maMon == identity)
            .values(maDeXuatNguon=ma_dx_moi)
        )
        ket_noi.execute(
            nl_tbl.update()
            .where(nl_tbl.c.trangThai == "RIENG_TU", nl_tbl.c.maDeXuatNguon == ma_dx_cu)
            .values(maDeXuatNguon=ma_dx_moi)
        )
        ket_noi.execute(
            dc_tbl.update()
            .where(dc_tbl.c.trangThai == "RIENG_TU", dc_tbl.c.maDeXuatNguon == ma_dx_cu)
            .values(maDeXuatNguon=ma_dx_moi)
        )
        return dict(
            maMon=identity,
            maDeXuat=ma_dx_moi,
            trangThaiDuyet="CHO_DUYET",
            message="Đã gửi lại đề xuất công khai! Đang chờ Quản trị viên xét duyệt.",
        )
