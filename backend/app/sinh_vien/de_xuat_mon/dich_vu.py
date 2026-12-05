"""UC3.2 student submissions. Pending recipes never write public catalog/menus."""

from decimal import Decimal
from fractions import Fraction

import sqlalchemy as sa

from backend.app.dung_chung.chon_mon import loai_mon as dish_types
from backend.app.dung_chung.cong_thuc.noi_dung import FIELDS, NoiDungCongThuc
from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo
from backend.app.sinh_vien.thuc_don import dich_vu as menus


class DichVuDeXuatMon:
    """Xử lý DichVuDeXuatMon.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    def lich_su(self, ma_tai_khoan, before=None):
        ket_noi = self.ket_noi
        proposal = DichVuHoSo.lay_bang("DeXuatMon")
        truy_van = sa.select(
            proposal.c.maDeXuat,
            proposal.c.tenMon,
            proposal.c.trangThaiDuyet,
            proposal.c.lyDoTuChoi,
            proposal.c.loaiMon,
            proposal.c.loaiChayMan,
            proposal.c.huongDanCheBien,
            proposal.c.duongDanAnh,
            *(proposal.c[khoa] for khoa in FIELDS),
        ).where(proposal.c.maNguoiGui == ma_tai_khoan)
        if before is not None:
            truy_van = truy_van.where(proposal.c.maDeXuat < before)
        cac_dong = (
            ket_noi.execute(truy_van.order_by(proposal.c.maDeXuat.desc()).limit(21))
            .mappings()
            .all()
        )
        cac_muc = []
        for dong in cac_dong[:20]:
            muc = dict(dong)
            muc.update(NoiDungCongThuc.cac_truong(dong))
            muc["maDeXuat"] = str(dong["maDeXuat"])
            cac_thanh_phan = (
                ket_noi.execute(
                    sa.select(
                        DichVuHoSo.lay_bang("DeXuatThanhPhan").c.soDong,
                        DichVuHoSo.lay_bang("DeXuatThanhPhan").c.tenNguyenLieuDeXuat,
                        DichVuHoSo.lay_bang("DeXuatThanhPhan").c.soLuong,
                        DichVuHoSo.lay_bang("DeXuatThanhPhan").c.donViDeXuat,
                        DichVuHoSo.lay_bang("DeXuatThanhPhan").c.giaUocTinh,
                        DichVuHoSo.lay_bang("DeXuatThanhPhan").c.duongDanAnh,
                    )
                    .where(DichVuHoSo.lay_bang("DeXuatThanhPhan").c.maDeXuat == dong["maDeXuat"])
                    .order_by(DichVuHoSo.lay_bang("DeXuatThanhPhan").c.soDong)
                )
                .mappings()
                .all()
            )
            muc["ingredients"] = [
                dict(
                    tenNguyenLieu=thanh_phan["tenNguyenLieuDeXuat"],
                    soLuong=str(thanh_phan["soLuong"]).rstrip("0").rstrip(".")
                    if thanh_phan["soLuong"] is not None
                    else "",
                    donVi=thanh_phan["donViDeXuat"] or "",
                    giaUocTinh=str(thanh_phan["giaUocTinh"])
                    if thanh_phan["giaUocTinh"] is not None
                    else "",
                    duongDanAnh=thanh_phan["duongDanAnh"],
                )
                for thanh_phan in cac_thanh_phan
            ]
            cac_dung_cu = list(
                ket_noi.execute(
                    sa.select(DichVuHoSo.lay_bang("DungCu").c.tenDungCu)
                    .select_from(
                        DichVuHoSo.lay_bang("DeXuatDungCu").join(
                            DichVuHoSo.lay_bang("DungCu"),
                            DichVuHoSo.lay_bang("DeXuatDungCu").c.maDungCu
                            == DichVuHoSo.lay_bang("DungCu").c.maDungCu,
                        )
                    )
                    .where(DichVuHoSo.lay_bang("DeXuatDungCu").c.maDeXuat == dong["maDeXuat"])
                )
                .scalars()
                .all()
            )
            try:
                cac_dung_cu.extend(
                    ket_noi.execute(
                        sa.select(DichVuHoSo.lay_bang("DeXuatDungCuMoi").c.tenDungCu).where(
                            DichVuHoSo.lay_bang("DeXuatDungCuMoi").c.maDeXuat == dong["maDeXuat"]
                        )
                    )
                    .scalars()
                    .all()
                )
            except Exception:
                pass
            muc["tools"] = cac_dung_cu
            muc["meals"] = list(
                ket_noi.execute(
                    sa.select(DichVuHoSo.lay_bang("DeXuatBua").c.loaiBua).where(
                        DichVuHoSo.lay_bang("DeXuatBua").c.maDeXuat == dong["maDeXuat"]
                    )
                )
                .scalars()
                .all()
            )
            cac_chi_phi = []
            for thanh_phan in cac_thanh_phan:
                if thanh_phan["giaUocTinh"] is not None and thanh_phan["soLuong"] is not None:
                    cac_chi_phi.append(
                        Fraction(thanh_phan["soLuong"]) * Fraction(thanh_phan["giaUocTinh"])
                    )
            muc["tongTienUocTinh"] = (
                str(
                    (2 * sum(cac_chi_phi).numerator + sum(cac_chi_phi).denominator)
                    // (2 * sum(cac_chi_phi).denominator)
                )
                if cac_chi_phi
                else None
            )
            cac_muc.append(muc)
        return {
            "items": cac_muc,
            "nextBefore": str(cac_dong[19]["maDeXuat"]) if len(cac_dong) > 20 else None,
        }

    def danh_muc_lua_chon(self):
        ket_noi = self.ket_noi
        cac_don_vi = {
            r["maDonVi"]: r
            for r in ket_noi.execute(sa.select(DichVuHoSo.lay_bang("DonVi"))).mappings().all()
        }
        factors = (
            ket_noi.execute(sa.select(DichVuHoSo.lay_bang("NguyenLieuDonVi"))).mappings().all()
        )
        cac_nguyen_lieu = []
        for dong in (
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("NguyenLieu"))
                .where(DichVuHoSo.lay_bang("NguyenLieu").c.trangThai == "DANG_SU_DUNG")
                .order_by(DichVuHoSo.lay_bang("NguyenLieu").c.maNguyenLieu)
            )
            .mappings()
            .all()
        ):
            cac_nguyen_lieu.append(
                dict(
                    maNguyenLieu=dong["maNguyenLieu"],
                    tenNguyenLieu=dong["tenNguyenLieu"],
                    duongDanAnh=dong["duongDanAnh"],
                    units=[
                        dict(maDonVi=f["maDonVi"], kyHieu=cac_don_vi[f["maDonVi"]]["kyHieu"])
                        for f in factors
                        if f["maNguyenLieu"] == dong["maNguyenLieu"]
                    ],
                )
            )
        cac_dung_cu = [
            dict(maDungCu=r["maDungCu"], tenDungCu=r["tenDungCu"])
            for r in ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("DungCu"))
                .where(DichVuHoSo.lay_bang("DungCu").c.trangThai == "DANG_SU_DUNG")
                .order_by(DichVuHoSo.lay_bang("DungCu").c.maDungCu)
            )
            .mappings()
            .all()
        ]
        return dict(ingredients=cac_nguyen_lieu, tools=cac_dung_cu)

    @staticmethod
    def do_dai_utf16(gia_tri, gioi_han):
        gia_tri = gia_tri.strip()
        if not gia_tri or len(gia_tri.encode("utf-16-le")) // 2 > gioi_han:
            raise auth.AuthError(
                422, "INVALID_PROPOSAL_TEXT", "Tên hoặc đơn vị còn thiếu hoặc vượt độ dài cho phép."
            )
        return gia_tri

    def chuan_bi_thanh_phan(self, cac_thanh_phan):
        ket_noi = self.ket_noi
        seen = set()
        persist = []
        cac_chi_phi = []
        complete = True
        for dong in cac_thanh_phan:
            so_luong = dong["soLuong"]
            if dong.get("maNguyenLieu") is not None:
                identity = dong["maNguyenLieu"]
                if identity in seen:
                    raise auth.AuthError(
                        422,
                        "DUPLICATE_INGREDIENT",
                        "Vui lòng gộp nguyên liệu có sẵn bị trùng vào một dòng; không tự cộng khác đơn vị.",
                    )
                seen.add(identity)
                nguyen_lieu = (
                    ket_noi.execute(
                        sa.select(DichVuHoSo.lay_bang("NguyenLieu")).where(
                            DichVuHoSo.lay_bang("NguyenLieu").c.maNguyenLieu == identity,
                            DichVuHoSo.lay_bang("NguyenLieu").c.trangThai == "DANG_SU_DUNG",
                        )
                    )
                    .mappings()
                    .one_or_none()
                )
                factor = (
                    ket_noi.execute(
                        sa.select(DichVuHoSo.lay_bang("NguyenLieuDonVi")).where(
                            DichVuHoSo.lay_bang("NguyenLieuDonVi").c.maNguyenLieu == identity,
                            DichVuHoSo.lay_bang("NguyenLieuDonVi").c.maDonVi == dong["maDonVi"],
                        )
                    )
                    .mappings()
                    .one_or_none()
                )
                if nguyen_lieu is None or factor is None:
                    raise auth.AuthError(
                        422,
                        "INVALID_INGREDIENT_UNIT",
                        "Nguyên liệu hoặc đơn vị không còn hợp lệ trong danh mục.",
                    )
                don_vi = (
                    ket_noi.execute(
                        sa.select(DichVuHoSo.lay_bang("DonVi")).where(
                            DichVuHoSo.lay_bang("DonVi").c.maDonVi == dong["maDonVi"]
                        )
                    )
                    .mappings()
                    .one()
                )
                persist.append(
                    dict(
                        maNguyenLieuDaChon=identity,
                        maDonViDaChon=dong["maDonVi"],
                        kyHieuDonViDaChon=don_vi["kyHieu"],
                        soLuong=so_luong,
                        tenNguyenLieuMoi=None,
                        tenDonViDeXuat=None,
                        giaUocTinh=None,
                        maNguyenLieuSauDuyet=None,
                    )
                )
                price_factor = ket_noi.scalar(
                    sa.select(DichVuHoSo.lay_bang("NguyenLieuDonVi").c.heSoQuyDoi).where(
                        DichVuHoSo.lay_bang("NguyenLieuDonVi").c.maNguyenLieu == identity,
                        DichVuHoSo.lay_bang("NguyenLieuDonVi").c.maDonVi
                        == nguyen_lieu["maDonViTinhGia"],
                    )
                )
                price = nguyen_lieu["giaThamChieu"]
                standard_factor = ket_noi.scalar(
                    sa.select(DichVuHoSo.lay_bang("NguyenLieuDonVi").c.heSoQuyDoi).where(
                        DichVuHoSo.lay_bang("NguyenLieuDonVi").c.maNguyenLieu == identity,
                        DichVuHoSo.lay_bang("NguyenLieuDonVi").c.maDonVi
                        == nguyen_lieu["maDonViChuan"],
                    )
                )
                if (
                    price is None
                    or price_factor is None
                    or standard_factor != 1
                    or (price <= 0)
                    or (price_factor <= 0)
                    or (factor["heSoQuyDoi"] <= 0)
                ):
                    complete = False
                    continue
                du_lieu_goc = (
                    Fraction(so_luong)
                    * Fraction(factor["heSoQuyDoi"])
                    * Fraction(price)
                    / Fraction(price_factor)
                )
            else:
                ten = DichVuDeXuatMon.do_dai_utf16(dong["tenNguyenLieuMoi"], 200)
                don_vi = DichVuDeXuatMon.do_dai_utf16(dong["tenDonViDeXuat"], 200)
                try:
                    khoa = QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(ten)
                except ValueError:
                    raise auth.AuthError(
                        422, "INVALID_NEW_INGREDIENT", "Tên nguyên liệu mới không hợp lệ."
                    ) from None
                if (
                    ket_noi.scalar(
                        sa.select(DichVuHoSo.lay_bang("NguyenLieu").c.maNguyenLieu).where(
                            DichVuHoSo.lay_bang("NguyenLieu").c.tenNguyenLieu == khoa,
                            DichVuHoSo.lay_bang("NguyenLieu").c.trangThai != "RIENG_TU",
                        )
                    )
                    is not None
                ):
                    raise auth.AuthError(
                        422,
                        "EXISTING_INGREDIENT_REQUIRED",
                        "Nguyên liệu đã có trong danh mục. Vui lòng chọn từ danh mục thay vì nhập tên mới.",
                    )
                persist.append(
                    dict(
                        maNguyenLieuDaChon=None,
                        maDonViDaChon=None,
                        kyHieuDonViDaChon=None,
                        soLuong=so_luong,
                        tenNguyenLieuMoi=ten,
                        tenDonViDeXuat=don_vi,
                        giaUocTinh=dong["giaUocTinh"],
                        maNguyenLieuSauDuyet=None,
                    )
                )
                du_lieu_goc = Fraction(so_luong) * Fraction(dong["giaUocTinh"])
            cac_chi_phi.append(
                (2 * du_lieu_goc.numerator + du_lieu_goc.denominator)
                // (2 * du_lieu_goc.denominator)
            )
        tong = sum(cac_chi_phi) if complete else None
        raw_lines = []
        for vi_tri, dong in enumerate(persist, 1):
            da_chon = dong["maNguyenLieuDaChon"]
            nhan = (
                ket_noi.scalar(
                    sa.select(DichVuHoSo.lay_bang("NguyenLieu").c.tenNguyenLieu).where(
                        DichVuHoSo.lay_bang("NguyenLieu").c.maNguyenLieu == da_chon
                    )
                )
                if da_chon is not None
                else dong["tenNguyenLieuMoi"]
            )
            raw_lines.append(
                dict(
                    soDong=vi_tri,
                    tenNguyenLieuDeXuat=nhan,
                    soLuong=dong["soLuong"],
                    donViDeXuat=dong["kyHieuDonViDaChon"]
                    if da_chon is not None
                    else dong["tenDonViDeXuat"],
                    giaUocTinh=dong["giaUocTinh"],
                )
            )
        return (
            raw_lines,
            dict(
                tongDuKien=str(tong) if tong is not None else None,
                complete=complete,
                message=None
                if complete
                else "Chưa đủ dữ liệu để tính tổng chi phí dự kiến. Quản trị viên sẽ chuẩn hóa thông tin khi xét duyệt.",
            ),
        )

    @staticmethod
    def thanh_phan_mot_nguoi(cac_thanh_phan, so_nguoi=1):
        """Normalize once at the request boundary; never round user quantities silently."""
        if type(so_nguoi) is not int or so_nguoi < 1 or so_nguoi > 9223372036854775807:
            raise auth.AuthError(
                422,
                "INVALID_RECIPE_PEOPLE",
                "Số người của công thức phải là số nguyên từ 1 trở lên.",
            )
        da_chuan_hoa = []
        for vi_tri, dong in enumerate(cac_thanh_phan, 1):
            scaled = Fraction(dong["soLuong"]) * 1000 / so_nguoi
            if scaled.denominator != 1 or scaled.numerator < 1:
                raise auth.AuthError(
                    422,
                    "RECIPE_QUANTITY_PRECISION",
                    f"Nguyên liệu dòng {vi_tri}: chia cho {so_nguoi} người chưa biểu diễn được chính xác đến 0,001 đơn vị/người. Hãy điều chỉnh lượng hoặc chọn đơn vị nhỏ hơn; hệ thống không tự làm tròn.",
                )
            if scaled.numerator >= 10**18:
                raise auth.AuthError(
                    422,
                    "RECIPE_QUANTITY_OVERFLOW",
                    f"Định lượng dòng {vi_tri} vượt khả năng lưu trữ.",
                )
            da_chuan_hoa.append(dong | {"soLuong": Decimal(scaled.numerator) / 1000})
        return da_chuan_hoa

    def bao_gia_cong_thuc(self, cac_thanh_phan, so_nguoi=1):
        ket_qua = self.chuan_bi_thanh_phan(
            DichVuDeXuatMon.thanh_phan_mot_nguoi(cac_thanh_phan, so_nguoi)
        )[1]
        toan_bo = self.chuan_bi_thanh_phan(cac_thanh_phan)[1]
        return ket_qua | {
            "soNguoiCongThuc": so_nguoi,
            "donViKhauPhan": "1 người",
            "tongCaCongThuc": toan_bo["tongDuKien"],
        }

    def _tim_don_vi_rieng(self, unit_label):
        ket_noi = self.ket_noi
        khoa = QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(unit_label)
        cac_dong = ket_noi.execute(sa.select(DichVuHoSo.lay_bang("DonVi"))).mappings().all()
        for dong in cac_dong:
            if (
                QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(dong["kyHieu"]) == khoa
                or QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(dong["tenDonVi"]) == khoa
            ):
                return dong["maDonVi"]
        return ket_noi.execute(
            DichVuHoSo.lay_bang("DonVi")
            .insert()
            .values(
                tenDonVi=DichVuDeXuatMon.do_dai_utf16(unit_label, 200),
                kyHieu=DichVuDeXuatMon.do_dai_utf16(unit_label, 30),
                nhomDoLuong="KHAC",
            )
        ).inserted_primary_key[0]

    def _nhom_nguyen_lieu_mac_dinh(self):
        ket_noi = self.ket_noi
        cac_dong = (
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("NhomNguyenLieu")).order_by(
                    DichVuHoSo.lay_bang("NhomNguyenLieu").c.maNhom
                )
            )
            .mappings()
            .all()
        )
        for dong in cac_dong:
            if "khác" in dong["tenNhom"].casefold():
                return dong["maNhom"]
        return cac_dong[0]["maNhom"]

    def gui_de_xuat(self, ma_tai_khoan, du_lieu_gui):
        ket_noi = self.ket_noi
        du_lieu_gui = du_lieu_gui | {
            "ingredients": DichVuDeXuatMon.thanh_phan_mot_nguoi(
                du_lieu_gui["ingredients"], du_lieu_gui.get("soNguoiCongThuc", 1)
            )
        }
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        loai = du_lieu_gui.get("loaiMon")
        if loai is not None and loai not in dish_types.TYPES:
            raise auth.AuthError(422, "INVALID_DISH_TYPE", "Loại món không hợp lệ.")
        ten = DichVuDeXuatMon.do_dai_utf16(du_lieu_gui["tenMon"], 200)
        instructions = NoiDungCongThuc.cac_truong(du_lieu_gui)["huongDanCheBien"]
        if not instructions:
            raise auth.AuthError(422, "MISSING_INSTRUCTIONS", "Vui lòng bổ sung các bước chế biến.")
        if len(set(du_lieu_gui["dungCu"])) != len(du_lieu_gui["dungCu"]) or len(
            set(du_lieu_gui["buaAn"])
        ) != len(du_lieu_gui["buaAn"]):
            raise auth.AuthError(422, "DUPLICATE_OPTIONS", "Lựa chọn bữa hoặc dụng cụ bị trùng.")
        cac_dung_cu = set(
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("DungCu").c.maDungCu).where(
                    DichVuHoSo.lay_bang("DungCu").c.maDungCu.in_(du_lieu_gui["dungCu"]),
                    DichVuHoSo.lay_bang("DungCu").c.trangThai == "DANG_SU_DUNG",
                )
            ).scalars()
        )
        if cac_dung_cu != set(du_lieu_gui["dungCu"]):
            raise auth.AuthError(
                422, "INVALID_TOOLS", "Dụng cụ không còn hợp lệ. Vui lòng chọn lại."
            )
        new_tools = [
            DichVuDeXuatMon.do_dai_utf16(ten, 200) for ten in du_lieu_gui.get("dungCuMoi", [])
        ]
        if not cac_dung_cu and (not new_tools):
            raise auth.AuthError(
                422, "TOOL_REQUIRED", "Vui lòng chọn hoặc đề xuất ít nhất một dụng cụ."
            )
        keys = {QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(ten) for ten in new_tools}
        if len(keys) != len(new_tools):
            raise auth.AuthError(422, "DUPLICATE_NEW_TOOLS", "Tên dụng cụ đề xuất bị trùng.")
        cac_thanh_phan, quote = self.chuan_bi_thanh_phan(du_lieu_gui["ingredients"])
        for thanh_phan, nguon in zip(cac_thanh_phan, du_lieu_gui["ingredients"]):
            thanh_phan["duongDanAnh"] = nguon.get("duongDanAnh")
        identity = ket_noi.execute(
            DichVuHoSo.lay_bang("DeXuatMon")
            .insert()
            .values(
                loaiMon=loai,
                maNguoiGui=ma_tai_khoan,
                maNguoiDuyet=None,
                tenMon=ten,
                loaiChayMan=du_lieu_gui["loaiChayMan"],
                huongDanCheBien=instructions,
                **{
                    khoa: gia_tri
                    for khoa, gia_tri in NoiDungCongThuc.cac_truong(du_lieu_gui).items()
                    if khoa != "huongDanCheBien"
                },
                duongDanAnh=du_lieu_gui.get("duongDanAnh"),
                trangThaiDuyet="CHO_DUYET",
                lyDoTuChoi=None,
                maPhienBanSauDuyet=None,
            )
        ).inserted_primary_key[0]
        ket_noi.execute(
            DichVuHoSo.lay_bang("DeXuatThanhPhan").insert(),
            [dict(maDeXuat=identity, **dong) for dong in cac_thanh_phan],
        )
        if cac_dung_cu:
            ket_noi.execute(
                DichVuHoSo.lay_bang("DeXuatDungCu").insert(),
                [dict(maDeXuat=identity, maDungCu=dung_cu) for dung_cu in du_lieu_gui["dungCu"]],
            )
        if new_tools:
            ket_noi.execute(
                DichVuHoSo.lay_bang("DeXuatDungCuMoi").insert(),
                [dict(maDeXuat=identity, tenDungCu=dung_cu) for dung_cu in new_tools],
            )
        ket_noi.execute(
            DichVuHoSo.lay_bang("DeXuatBua").insert(),
            [dict(maDeXuat=identity, loaiBua=bua_an) for bua_an in du_lieu_gui["buaAn"]],
        )
        private_dish = None
        ready = bool(loai and quote["complete"])
        if ready:
            resolved_ingredients = []
            default_group = None
            for r in du_lieu_gui["ingredients"]:
                if r.get("maNguyenLieu") is not None:
                    resolved_ingredients.append(
                        {k: r[k] for k in ("maNguyenLieu", "maDonVi", "soLuong")}
                    )
                    continue
                if default_group is None:
                    default_group = self._nhom_nguyen_lieu_mac_dinh()
                unit_id = self._tim_don_vi_rieng(r["tenDonViDeXuat"])
                nl_code = ket_noi.execute(
                    DichVuHoSo.lay_bang("NguyenLieu")
                    .insert()
                    .values(
                        maNhom=default_group,
                        maDonViChuan=unit_id,
                        maDonViTinhGia=unit_id,
                        tenNguyenLieu=DichVuDeXuatMon.do_dai_utf16(r["tenNguyenLieuMoi"], 200),
                        giaThamChieu=r["giaUocTinh"],
                        trangThai="RIENG_TU",
                        duongDanAnh=r.get("duongDanAnh"),
                        maDeXuatNguon=identity,
                    )
                ).inserted_primary_key[0]
                ket_noi.execute(
                    DichVuHoSo.lay_bang("NguyenLieuDonVi")
                    .insert()
                    .values(maNguyenLieu=nl_code, maDonVi=unit_id, heSoQuyDoi=1)
                )
                resolved_ingredients.append(
                    dict(maNguyenLieu=nl_code, maDonVi=unit_id, soLuong=r["soLuong"])
                )
            private_tool_ids = [
                ket_noi.execute(
                    DichVuHoSo.lay_bang("DungCu")
                    .insert()
                    .values(tenDungCu=tool_name, trangThai="RIENG_TU", maDeXuatNguon=identity)
                ).inserted_primary_key[0]
                for tool_name in new_tools
            ]
            private_dish = ket_noi.execute(
                DichVuHoSo.lay_bang("MonAn")
                .insert()
                .values(trangThai="RIENG_TU", maDeXuatNguon=identity)
            ).inserted_primary_key[0]
            QuyTacCongThuc(ket_noi).thay_phien_ban_cong_thuc(
                private_dish,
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
            privateReady=ready,
            maMonRieng=private_dish,
            privateMessage="Món đã có thể được gợi ý riêng cho bạn khi phù hợp hồ sơ."
            if ready
            else "Món chưa được gợi ý riêng: cần loại món và nguyên liệu có giá, quy đổi hợp lệ.",
            maDeXuat=identity,
            trangThai="CHO_DUYET",
            quote=quote,
            message="Gửi đề xuất thành công! Đang chờ duyệt công khai. "
            + (
                "Món có thể được gợi ý riêng cho bạn khi phù hợp hồ sơ."
                if ready
                else "Chưa dùng riêng được: cần loại món và nguyên liệu đủ giá, quy đổi."
            ),
        )
