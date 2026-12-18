"""UC6.3 pending moderation and post-commit in-app result notifications."""

import logging
import re
import unicodedata
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.exc import SQLAlchemyError

from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc
from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.de_xuat_mon import dich_vu as proposals
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo
from backend.app.sinh_vien.thuc_don import dich_vu as menus

logger = logging.getLogger("mamplan")


class DichVuDuyetDeXuat:
    """Xử lý DichVuDuyetDeXuat.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    def cho_duyet(self):
        ket_noi = self.ket_noi
        obj = DichVuHoSo.lay_bang("DeXuatMon")
        ma_tai_khoan = DichVuHoSo.lay_bang("TaiKhoan")
        return [
            dict(
                maDeXuat=r["maDeXuat"],
                tenMon=r["tenMon"],
                nguoiGui=r["hoTen"],
                loaiChayMan=r["loaiChayMan"],
                loaiMon=r["loaiMon"],
                duongDanAnh=r["duongDanAnh"],
            )
            for r in ket_noi.execute(
                sa.select(
                    obj.c.maDeXuat,
                    obj.c.tenMon,
                    ma_tai_khoan.c.hoTen,
                    obj.c.loaiChayMan,
                    obj.c.loaiMon,
                    obj.c.duongDanAnh,
                )
                .join(ma_tai_khoan, ma_tai_khoan.c.maTaiKhoan == obj.c.maNguoiGui)
                .where(obj.c.trangThaiDuyet == "CHO_DUYET")
                .order_by(sa.desc(obj.c.maDeXuat))
            )
            .mappings()
            .all()
        ]

    def dem_cho_duyet(self):
        ket_noi = self.ket_noi
        obj = DichVuHoSo.lay_bang("DeXuatMon")
        return {
            "count": ket_noi.scalar(
                sa.select(sa.func.count())
                .select_from(obj)
                .where(obj.c.trangThaiDuyet == "CHO_DUYET")
            )
        }

    def da_tu_choi(self):
        ket_noi = self.ket_noi
        obj = DichVuHoSo.lay_bang("DeXuatMon")
        tai_khoan = DichVuHoSo.lay_bang("TaiKhoan")
        nguoi_gui = tai_khoan.alias("nguoi_gui")
        nguoi_duyet = tai_khoan.alias("nguoi_duyet")
        return [
            dict(
                maDeXuat=r["maDeXuat"],
                tenMon=r["tenMon"],
                nguoiGui=r["nguoiGui"],
                nguoiDuyet=r["nguoiDuyet"],
                loaiChayMan=r["loaiChayMan"],
                loaiMon=r["loaiMon"],
                duongDanAnh=r["duongDanAnh"],
                lyDoTuChoi=r["lyDoTuChoi"],
            )
            for r in ket_noi.execute(
                sa.select(
                    obj.c.maDeXuat,
                    obj.c.tenMon,
                    nguoi_gui.c.hoTen.label("nguoiGui"),
                    nguoi_duyet.c.hoTen.label("nguoiDuyet"),
                    obj.c.loaiChayMan,
                    obj.c.loaiMon,
                    obj.c.duongDanAnh,
                    obj.c.lyDoTuChoi,
                )
                .join(nguoi_gui, nguoi_gui.c.maTaiKhoan == obj.c.maNguoiGui)
                .outerjoin(nguoi_duyet, nguoi_duyet.c.maTaiKhoan == obj.c.maNguoiDuyet)
                .where(obj.c.trangThaiDuyet == "TU_CHOI")
                .order_by(sa.desc(obj.c.maDeXuat))
            )
            .mappings()
            .all()
        ]

    def dem_da_tu_choi(self):
        ket_noi = self.ket_noi
        obj = DichVuHoSo.lay_bang("DeXuatMon")
        return {
            "count": ket_noi.scalar(
                sa.select(sa.func.count())
                .select_from(obj)
                .where(obj.c.trangThaiDuyet == "TU_CHOI")
            )
        }

    def lay_de_xuat(self, identity, write=False, allow_rejected=False):
        ket_noi = self.ket_noi
        stmt = sa.select(DichVuHoSo.lay_bang("DeXuatMon")).where(
            DichVuHoSo.lay_bang("DeXuatMon").c.maDeXuat == identity
        )
        if write:
            stmt = stmt.with_hint(
                DichVuHoSo.lay_bang("DeXuatMon"), "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql"
            )
        dong = ket_noi.execute(stmt).mappings().one_or_none()
        if dong is None:
            raise auth.AuthError(404, "PROPOSAL_NOT_FOUND", "Không tìm thấy đề xuất.")
        allowed = ("CHO_DUYET", "TU_CHOI") if (allow_rejected and not write) else ("CHO_DUYET",)
        if dong["trangThaiDuyet"] not in allowed:
            raise auth.AuthError(
                409,
                "PROPOSAL_ALREADY_PROCESSED",
                "Đề xuất đã được xử lý ("
                + {"DA_DUYET": "Đã duyệt", "TU_CHOI": "Từ chối"}.get(
                    dong["trangThaiDuyet"], "Không còn chờ duyệt"
                )
                + "). Vui lòng tải lại danh sách.",
            )
        return dong

    def lay_chi_tiet(self, identity, allow_rejected=False):
        ket_noi = self.ket_noi
        dong = self.lay_de_xuat(identity, allow_rejected=allow_rejected)
        sender = ket_noi.scalar(
            sa.select(DichVuHoSo.lay_bang("TaiKhoan").c.hoTen).where(
                DichVuHoSo.lay_bang("TaiKhoan").c.maTaiKhoan == dong["maNguoiGui"]
            )
        )
        reviewer = (
            ket_noi.scalar(
                sa.select(DichVuHoSo.lay_bang("TaiKhoan").c.hoTen).where(
                    DichVuHoSo.lay_bang("TaiKhoan").c.maTaiKhoan == dong["maNguoiDuyet"]
                )
            )
            if dong.get("maNguoiDuyet") is not None
            else None
        )
        cac_thanh_phan = [
            dict(r)
            for r in ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("DeXuatThanhPhan"))
                .where(DichVuHoSo.lay_bang("DeXuatThanhPhan").c.maDeXuat == identity)
                .order_by(DichVuHoSo.lay_bang("DeXuatThanhPhan").c.soDong)
            )
            .mappings()
            .all()
        ]
        mon_an, phien_ban, cong_thuc, don_vi = (
            DichVuHoSo.lay_bang(ten)
            for ten in ("MonAn", "PhienBanMon", "CongThucNguyenLieu", "DonVi")
        )
        source_version = (
            sa.select(sa.func.min(phien_ban.c.maPhienBan))
            .join(mon_an, mon_an.c.maMon == phien_ban.c.maMon)
            .where(mon_an.c.maDeXuatNguon == identity, mon_an.c.trangThai == "RIENG_TU")
            .scalar_subquery()
        )
        cac_ung_vien = ket_noi.execute(
            sa.select(
                cong_thuc.c.maNguyenLieu, cong_thuc.c.maDonVi, cong_thuc.c.soLuong, don_vi.c.kyHieu
            )
            .join(don_vi, don_vi.c.maDonVi == cong_thuc.c.maDonVi)
            .where(cong_thuc.c.maPhienBan == source_version)
        ).all()
        # The source rows lack catalog IDs. Recover only unambiguous pairs from the
        # private recipe created in the same submission transaction.
        if len(cac_ung_vien) == len(cac_thanh_phan):
            for thanh_phan in cac_thanh_phan:
                khoa = (thanh_phan["soLuong"], thanh_phan["donViDeXuat"])
                matches = [r for r in cac_ung_vien if (r.soLuong, r.kyHieu) == khoa]
                if (
                    len(matches) == 1
                    and sum(((r["soLuong"], r["donViDeXuat"]) == khoa for r in cac_thanh_phan)) == 1
                ):
                    thanh_phan["maNguyenLieuGoiY"] = matches[0].maNguyenLieu
                    thanh_phan["maDonViGoiY"] = matches[0].maDonVi
        missing_suggestions = [tp for tp in cac_thanh_phan if not tp.get("maNguyenLieuGoiY")]
        if missing_suggestions:
            nguyen_lieu_tbl = DichVuHoSo.lay_bang("NguyenLieu")
            nl_dv_tbl = DichVuHoSo.lay_bang("NguyenLieuDonVi")
            nl_rows = ket_noi.execute(
                sa.select(
                    nguyen_lieu_tbl.c.maNguyenLieu,
                    nguyen_lieu_tbl.c.tenNguyenLieu,
                    nl_dv_tbl.c.maDonVi,
                    don_vi.c.kyHieu,
                    don_vi.c.tenDonVi,
                )
                .outerjoin(nl_dv_tbl, nl_dv_tbl.c.maNguyenLieu == nguyen_lieu_tbl.c.maNguyenLieu)
                .outerjoin(don_vi, don_vi.c.maDonVi == nl_dv_tbl.c.maDonVi)
                .where(nguyen_lieu_tbl.c.maDeXuatNguon.is_(None))
            ).all()

            def _norm_vi(val):
                s = (val or "").strip().lower().replace("đ", "d")
                s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
                return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]+", " ", s)).strip()

            by_exact = {}
            by_norm = {}
            units_by_ing = {}
            for r in nl_rows:
                exact_k = (r.tenNguyenLieu or "").strip().casefold()
                norm_k = _norm_vi(r.tenNguyenLieu)
                if exact_k and exact_k not in by_exact:
                    by_exact[exact_k] = r.maNguyenLieu
                if norm_k and norm_k not in by_norm:
                    by_norm[norm_k] = r.maNguyenLieu
                if r.maDonVi is not None:
                    units_by_ing.setdefault(r.maNguyenLieu, []).append(
                        (r.maDonVi, r.kyHieu or "", r.tenDonVi or "")
                    )

            for thanh_phan in missing_suggestions:
                raw_name = thanh_phan.get("tenNguyenLieuDeXuat") or ""
                matched_id = by_exact.get(raw_name.strip().casefold()) or by_norm.get(
                    _norm_vi(raw_name)
                )
                if not matched_id:
                    continue
                thanh_phan["maNguyenLieuGoiY"] = matched_id
                unit_raw = (thanh_phan.get("donViDeXuat") or "").strip()
                unit_norm = _norm_vi(unit_raw)
                for ma_dv, ky_hieu, ten_dv in units_by_ing.get(matched_id, []):
                    if (
                        ky_hieu == unit_raw
                        or ky_hieu.casefold() == unit_raw.casefold()
                        or _norm_vi(ky_hieu) == unit_norm
                        or _norm_vi(ten_dv) == unit_norm
                    ):
                        thanh_phan["maDonViGoiY"] = ma_dv
                        break
        for thanh_phan in cac_thanh_phan:
            for khoa, gia_tri in list(thanh_phan.items()):
                if isinstance(gia_tri, Decimal):
                    thanh_phan[khoa] = str(gia_tri)
        return dict(
            maDeXuat=identity,
            tenMon=dong["tenMon"],
            loaiChayMan=dong["loaiChayMan"],
            loaiMon=dong["loaiMon"],
            duongDanAnh=dong["duongDanAnh"],
            trangThaiDuyet=dong["trangThaiDuyet"],
            lyDoTuChoi=dong.get("lyDoTuChoi"),
            nguoiDuyet=reviewer,
            **NoiDungCongThuc.cac_truong(dong),
            nguoiGui=sender,
            ingredients=cac_thanh_phan,
            dungCuMoi=self.dung_cu_de_xuat(identity),
            dungCu=ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("DeXuatDungCu").c.maDungCu).where(
                    DichVuHoSo.lay_bang("DeXuatDungCu").c.maDeXuat == identity
                )
            )
            .scalars()
            .all(),
            buaAn=ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("DeXuatBua").c.loaiBua).where(
                    DichVuHoSo.lay_bang("DeXuatBua").c.maDeXuat == identity
                )
            )
            .scalars()
            .all(),
        )

    def dung_cu_de_xuat(self, identity):
        ket_noi = self.ket_noi
        nguon = DichVuHoSo.lay_bang("DeXuatDungCuMoi")
        return ket_noi.scalars(
            sa.select(nguon.c.tenDungCu)
            .where(nguon.c.maDeXuat == identity)
            .order_by(nguon.c.tenDungCu)
        ).all()

    def tu_choi(self, ma_tai_khoan, identity, ly_do):
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        dong = self.lay_de_xuat(identity, True)
        ly_do = ly_do.strip()
        if not ly_do:
            raise auth.AuthError(422, "REJECTION_REASON_REQUIRED", "Vui lòng nhập lý do từ chối.")
        ket_noi.execute(
            DichVuHoSo.lay_bang("DeXuatMon")
            .update()
            .where(DichVuHoSo.lay_bang("DeXuatMon").c.maDeXuat == identity)
            .values(trangThaiDuyet="TU_CHOI", maNguoiDuyet=ma_tai_khoan, lyDoTuChoi=ly_do)
        )
        return dict(
            maDeXuat=identity,
            maNguoiGui=dong["maNguoiGui"],
            message="Đã từ chối đề xuất món ăn",
            notification=f"Đề xuất “{dong['tenMon']}” đã bị từ chối. Lý do: {ly_do}",
        )

    def duyet(self, ma_tai_khoan, identity, du_lieu_gui):
        ket_noi = self.ket_noi
        menus.DichVuThucDon(ket_noi).khoa_tai_khoan(ma_tai_khoan, True)
        dong = self.lay_de_xuat(identity, True)
        tool_mapping = du_lieu_gui.get("toolMapping", {})
        if set(tool_mapping) != set(self.dung_cu_de_xuat(identity)) or not set(
            tool_mapping.values()
        ).issubset(du_lieu_gui["dungCu"]):
            raise auth.AuthError(
                422, "INVALID_TOOL_MAPPING", "Vui lòng liên kết tất cả dụng cụ mới."
            )
        nguon = (
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("DeXuatThanhPhan")).where(
                    DichVuHoSo.lay_bang("DeXuatThanhPhan").c.maDeXuat == identity
                )
            )
            .mappings()
            .all()
        )
        mapping = du_lieu_gui["mapping"]
        targets = {r["maNguyenLieu"] for r in du_lieu_gui["ingredients"]}
        if (
            len(mapping) != len(nguon)
            or {m["soDong"] for m in mapping} != {r["soDong"] for r in nguon}
            or {m["maNguyenLieu"] for m in mapping} != targets
        ):
            raise auth.AuthError(
                422,
                "INVALID_SOURCE_MAPPING",
                "Mọi dòng nguồn phải được liên kết đúng một lần với thành phần đã chuẩn hóa.",
            )
        if any((r["maNguyenLieu"] is None for r in du_lieu_gui["ingredients"])):
            raise auth.AuthError(
                422,
                "UNNORMALIZED_INGREDIENT",
                "Vui lòng chọn nguyên liệu đang sử dụng trong danh mục trước khi phê duyệt.",
            )
        ten = proposals.DichVuDeXuatMon.do_dai_utf16(du_lieu_gui["tenMon"], 200)
        instructions = NoiDungCongThuc.cac_truong(du_lieu_gui)["huongDanCheBien"]
        if (
            not instructions
            or len(set(du_lieu_gui["buaAn"])) != len(du_lieu_gui["buaAn"])
            or len(set(du_lieu_gui["dungCu"])) != len(du_lieu_gui["dungCu"])
        ):
            raise auth.AuthError(
                422,
                "INVALID_APPROVAL",
                "Vui lòng bổ sung hướng dẫn và kiểm tra lựa chọn bữa/dụng cụ.",
            )
        for identity_ing in sorted(targets):
            for obj, condition in [
                (
                    DichVuHoSo.lay_bang("NguyenLieu"),
                    DichVuHoSo.lay_bang("NguyenLieu").c.maNguyenLieu == identity_ing,
                ),
                (
                    DichVuHoSo.lay_bang("NguyenLieuDonVi"),
                    DichVuHoSo.lay_bang("NguyenLieuDonVi").c.maNguyenLieu == identity_ing,
                ),
            ]:
                ket_noi.execute(
                    sa.select(obj)
                    .where(condition)
                    .with_hint(obj, "WITH (HOLDLOCK)", dialect_name="mssql")
                ).all()
        cac_dung_cu = set(
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("DungCu").c.maDungCu)
                .where(
                    DichVuHoSo.lay_bang("DungCu").c.maDungCu.in_(du_lieu_gui["dungCu"]),
                    DichVuHoSo.lay_bang("DungCu").c.trangThai == "DANG_SU_DUNG",
                )
                .with_hint(DichVuHoSo.lay_bang("DungCu"), "WITH (HOLDLOCK)", dialect_name="mssql")
            ).scalars()
        )
        if cac_dung_cu != set(du_lieu_gui["dungCu"]):
            raise auth.AuthError(422, "INVALID_TOOLS", "Dụng cụ không còn hợp lệ.")
        _, quote = proposals.DichVuDeXuatMon(ket_noi).chuan_bi_thanh_phan(
            du_lieu_gui["ingredients"]
        )
        if not quote["complete"]:
            raise auth.AuthError(
                422,
                "APPROVAL_COST_INCOMPLETE",
                "Chưa đủ giá hoặc quy đổi hợp lệ để phê duyệt. Vui lòng chuẩn hóa danh mục trước.",
            )
        thoi_diem_hien_tai = auth.DichVuXacThuc.gio_utc()
        linked = (
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("MonAn"))
                .where(DichVuHoSo.lay_bang("MonAn").c.maDeXuatNguon == identity)
                .with_hint(
                    DichVuHoSo.lay_bang("MonAn"), "WITH (UPDLOCK,HOLDLOCK)", dialect_name="mssql"
                )
            )
            .mappings()
            .one_or_none()
        )
        if linked:
            mon_an = linked["maMon"]
            if linked["trangThai"] != "RIENG_TU":
                raise auth.AuthError(
                    409, "PRIVATE_RECIPE_CHANGED", "Món không còn ở trạng thái riêng tư."
                )
            ket_noi.execute(
                DichVuHoSo.lay_bang("MonAn")
                .update()
                .where(DichVuHoSo.lay_bang("MonAn").c.maMon == mon_an)
                .values(trangThai="CONG_KHAI")
            )
        else:
            mon_an = ket_noi.execute(
                DichVuHoSo.lay_bang("MonAn")
                .insert()
                .values(trangThai="CONG_KHAI", maDeXuatNguon=identity)
            ).inserted_primary_key[0]
        phien_ban = None
        if linked:
            from backend.app.quan_tri_vien.quan_ly_mon_an import dich_vu as dish_catalog

            hien_tai = dish_catalog.DichVuMonAn(ket_noi).lay_chi_tiet(mon_an)

            def recipe_key(cac_dong):
                return sorted(
                    (
                        (r["maNguyenLieu"], r["maDonVi"], Decimal(str(r["soLuong"])))
                        for r in cac_dong
                    )
                )

            if (
                hien_tai["tenMon"] == ten
                and hien_tai["loaiChayMan"] == du_lieu_gui["loaiChayMan"]
                and all(
                    (
                        hien_tai.get(khoa) == gia_tri
                        for khoa, gia_tri in NoiDungCongThuc.cac_truong(du_lieu_gui).items()
                    )
                )
                and (hien_tai["loaiMon"] == (du_lieu_gui.get("loaiMon") or dong["loaiMon"]))
                and (
                    hien_tai.get("duongDanAnh")
                    == du_lieu_gui.get("duongDanAnh", dong.get("duongDanAnh"))
                )
                and (set(hien_tai["dungCu"]) == set(du_lieu_gui["dungCu"]))
                and (set(hien_tai["buaAn"]) == set(du_lieu_gui["buaAn"]))
                and (recipe_key(hien_tai["ingredients"]) == recipe_key(du_lieu_gui["ingredients"]))
            ):
                phien_ban = hien_tai["maPhienBan"]
        if phien_ban is None:
            phien_ban = QuyTacCongThuc(ket_noi).thay_phien_ban_cong_thuc(
                mon_an,
                dict(
                    loaiMon=du_lieu_gui.get("loaiMon") or dong["loaiMon"],
                    tenMon=ten,
                    loaiChayMan=du_lieu_gui["loaiChayMan"],
                    **NoiDungCongThuc.cac_truong(du_lieu_gui),
                    duongDanAnh=du_lieu_gui.get("duongDanAnh", dong.get("duongDanAnh")),
                    ngayTao=thoi_diem_hien_tai,
                ),
                [
                    dict(maNguyenLieu=r["maNguyenLieu"], maDonVi=r["maDonVi"], soLuong=r["soLuong"])
                    for r in du_lieu_gui["ingredients"]
                ],
                du_lieu_gui["dungCu"],
                du_lieu_gui["buaAn"],
            )
        ket_noi.execute(
            DichVuHoSo.lay_bang("DeXuatMon")
            .update()
            .where(DichVuHoSo.lay_bang("DeXuatMon").c.maDeXuat == dong["maDeXuat"])
            .values(
                trangThaiDuyet="DA_DUYET",
                maNguoiDuyet=ma_tai_khoan,
                lyDoTuChoi=None,
                maPhienBanSauDuyet=phien_ban,
            )
        )
        return dict(
            maDeXuat=dong["maDeXuat"],
            maMon=mon_an,
            maPhienBan=phien_ban,
            maNguoiGui=dong["maNguoiGui"],
            message="Phê duyệt và công khai món ăn thành công",
            notification=f"Đề xuất “{dong['tenMon']}” đã được phê duyệt và công khai.",
        )

    @staticmethod
    def thong_bao_sau_khi_luu(engine, ket_qua):
        try:
            with engine.begin() as ket_noi:
                ket_noi.execute(
                    DichVuHoSo.lay_bang("ThongBao")
                    .insert()
                    .values(
                        maTaiKhoan=ket_qua["maNguoiGui"],
                        maDeXuat=ket_qua["maDeXuat"],
                        noiDung=ket_qua["notification"],
                        daDoc=False,
                    )
                )
            sent = True
        except SQLAlchemyError:
            logger.error(
                "Proposal result committed; in-app notification failed for proposal %s",
                ket_qua["maDeXuat"],
            )
            sent = False
        return {k: v for k, v in ket_qua.items() if k not in {"notification", "maNguoiGui"}} | {
            "notificationSaved": sent
        }
