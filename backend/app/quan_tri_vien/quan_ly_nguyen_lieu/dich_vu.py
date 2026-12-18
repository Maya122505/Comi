"""UC7 catalog lifecycle on approved schema, preserving historical snapshots."""

import hashlib
import json
from decimal import Decimal

import sqlalchemy as sa

from backend.app.dung_chung.cong_thuc.quy_tac_cong_thuc import QuyTacCongThuc
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.de_xuat_mon import dich_vu as proposals
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo


class DichVuNguyenLieu:
    """Xử lý DichVuNguyenLieu.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    def lay_danh_muc(self):
        ket_noi = self.ket_noi
        return dict(
            groups=[
                dict(r)
                for r in ket_noi.execute(
                    sa.select(
                        DichVuHoSo.lay_bang("NhomNguyenLieu").c.maNhom,
                        DichVuHoSo.lay_bang("NhomNguyenLieu").c.tenNhom,
                    )
                )
                .mappings()
                .all()
            ],
            units=[
                dict(r)
                for r in ket_noi.execute(sa.select(DichVuHoSo.lay_bang("DonVi"))).mappings().all()
            ],
        )

    def lay_chi_tiet(self, identity, write=False):
        ket_noi = self.ket_noi
        obj = DichVuHoSo.lay_bang("NguyenLieu")
        stmt = sa.select(obj).where(obj.c.maNguyenLieu == identity)
        if write:
            stmt = stmt.with_hint(obj, "WITH (UPDLOCK,HOLDLOCK)", dialect_name="mssql")
        dong = ket_noi.execute(stmt).mappings().one_or_none()
        if dong is None:
            raise auth.AuthError(404, "INGREDIENT_NOT_FOUND", "Không tìm thấy nguyên liệu.")
        factors = (
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("NguyenLieuDonVi"))
                .where(DichVuHoSo.lay_bang("NguyenLieuDonVi").c.maNguyenLieu == identity)
                .order_by(DichVuHoSo.lay_bang("NguyenLieuDonVi").c.maDonVi)
                .with_hint(
                    DichVuHoSo.lay_bang("NguyenLieuDonVi"), "WITH (HOLDLOCK)", dialect_name="mssql"
                )
            )
            .mappings()
            .all()
        )
        ket_qua = dict(dong)
        ket_qua["factors"] = [
            dict(maDonVi=r["maDonVi"], heSoQuyDoi=str(r["heSoQuyDoi"])) for r in factors
        ]
        if ket_qua["giaThamChieu"] is not None:
            ket_qua["giaThamChieu"] = str(ket_qua["giaThamChieu"])
        ket_qua["token"] = hashlib.sha256(
            json.dumps(ket_qua, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        return ket_qua

    def lay_danh_sach(self, q="", nhom=None, state=None):
        ket_noi = self.ket_noi
        obj = DichVuHoSo.lay_bang("NguyenLieu")
        stmt = sa.select(obj).where(obj.c.trangThai != "RIENG_TU")
        if q.strip():
            try:
                khoa = QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(q).replace("[", "[[]")
            except ValueError:
                raise auth.AuthError(
                    422, "INVALID_SEARCH", "Nội dung tìm kiếm không hợp lệ."
                ) from None
            stmt = stmt.where(obj.c.tenNguyenLieu.contains(khoa, autoescape=True))
        if nhom is not None:
            stmt = stmt.where(obj.c.maNhom == nhom)
        if state is not None:
            stmt = stmt.where(obj.c.trangThai == state)
        return [
            dict(r)
            | {"giaThamChieu": str(r["giaThamChieu"]) if r["giaThamChieu"] is not None else None}
            for r in ket_noi.execute(stmt.order_by(obj.c.maNguyenLieu)).mappings().all()
        ]

    def kiem_tra_trung(self, khoa, exclude=None):
        ket_noi = self.ket_noi
        obj = DichVuHoSo.lay_bang("NguyenLieu")
        stmt = sa.select(obj).where(obj.c.tenNguyenLieu == khoa, obj.c.trangThai != "RIENG_TU")
        if exclude is not None:
            stmt = stmt.where(obj.c.maNguyenLieu != exclude)
        dong = ket_noi.execute(stmt).mappings().one_or_none()
        if dong:
            raise auth.AuthError(
                409,
                "DUPLICATE_INGREDIENT",
                f"Nguyên liệu này đã tồn tại trong danh mục: {dong['maNguyenLieu']} — "
                + ("Đang sử dụng" if dong["trangThai"] == "DANG_SU_DUNG" else "Ngừng sử dụng")
                + ".",
            )

    def kiem_tra_anh_huong(self, identity):
        ket_noi = self.ket_noi
        dong = self.lay_chi_tiet(identity)
        cong_thuc, ver, mon_an = (
            DichVuHoSo.lay_bang("CongThucNguyenLieu"),
            DichVuHoSo.lay_bang("PhienBanMon"),
            DichVuHoSo.lay_bang("MonAn"),
        )
        links = [
            dict(r)
            for r in ket_noi.execute(
                sa.select(ver.c.maMon, ver.c.tenMon, ver.c.trangThaiPhienBan, mon_an.c.trangThai)
                .select_from(
                    cong_thuc.join(ver, ver.c.maPhienBan == cong_thuc.c.maPhienBan).join(
                        mon_an, mon_an.c.maMon == ver.c.maMon
                    )
                )
                .where(cong_thuc.c.maNguyenLieu == identity)
                .order_by(ver.c.maMon, ver.c.maPhienBan)
            )
            .mappings()
            .all()
        ]
        return dict(ingredient=dong, recipes=links)

    def luu(self, du_lieu_gui, identity=None, *, validate_only=False):
        ket_noi = self.ket_noi
        old = self.lay_chi_tiet(identity, True) if identity else None
        if old and du_lieu_gui["expectedToken"] != old["token"]:
            raise auth.AuthError(
                409, "CATALOG_CHANGED", "Bản ghi đã thay đổi. Vui lòng tải lại danh sách."
            )
        try:
            ten = QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(
                proposals.DichVuDeXuatMon.do_dai_utf16(du_lieu_gui["tenNguyenLieu"], 200)
            )
            khoa = QuyTacCongThuc.chuan_hoa_ten_nguyen_lieu(ten)
        except ValueError:
            raise auth.AuthError(422, "INVALID_NAME", "Tên nguyên liệu không hợp lệ.") from None
        self.kiem_tra_trung(khoa, identity)
        standard, priced = (du_lieu_gui["maDonViChuan"], du_lieu_gui["maDonViTinhGia"])
        if old and standard != old["maDonViChuan"]:
            if (
                ket_noi.scalar(
                    sa.select(DichVuHoSo.lay_bang("CongThucNguyenLieu").c.maPhienBan)
                    .where(DichVuHoSo.lay_bang("CongThucNguyenLieu").c.maNguyenLieu == identity)
                    .limit(1)
                )
                is not None
            ):
                raise auth.AuthError(
                    422,
                    "STANDARD_UNIT_IN_USE",
                    "Nguyên liệu đã được sử dụng trong công thức. Vui lòng giữ đơn vị chuẩn và cập nhật thông tin quy đổi.",
                )
            if not {r["maDonVi"] for r in old["factors"]} <= {
                r["maDonVi"] for r in du_lieu_gui["factors"]
            }:
                raise auth.AuthError(
                    422,
                    "CONVERSION_REBASE_INCOMPLETE",
                    "Đổi đơn vị chuẩn cần khai báo lại đầy đủ các quy đổi đang có.",
                )
        factors = {r["maDonVi"]: r["heSoQuyDoi"] for r in old["factors"]} if old else {}
        supplied = {}
        for dong in du_lieu_gui["factors"]:
            if dong["maDonVi"] in supplied and supplied[dong["maDonVi"]] != dong["heSoQuyDoi"]:
                raise auth.AuthError(
                    422, "CONFLICTING_CONVERSION", "Một đơn vị có nhiều hệ số mâu thuẫn."
                )
            supplied[dong["maDonVi"]] = dong["heSoQuyDoi"]
        factors.update(supplied)
        if standard in supplied and supplied[standard] != 1:
            raise auth.AuthError(
                422,
                "INVALID_STANDARD_FACTOR",
                "Một đơn vị chuẩn phải tương đương một đơn vị chuẩn.",
            )
        factors[standard] = 1
        if priced not in factors:
            raise auth.AuthError(
                422, "PRICE_CONVERSION_REQUIRED", "Vui lòng nhập hệ số quy đổi cho đơn vị tính giá."
            )
        unit_ids = set(
            ket_noi.execute(
                sa.select(DichVuHoSo.lay_bang("DonVi").c.maDonVi).where(
                    DichVuHoSo.lay_bang("DonVi").c.maDonVi.in_(list(factors))
                )
            ).scalars()
        )
        if (
            unit_ids != set(factors)
            or ket_noi.scalar(
                sa.select(DichVuHoSo.lay_bang("NhomNguyenLieu").c.maNhom).where(
                    DichVuHoSo.lay_bang("NhomNguyenLieu").c.maNhom == du_lieu_gui["maNhom"]
                )
            )
            is None
        ):
            raise auth.AuthError(422, "INVALID_CATALOG_REFERENCE", "Nhóm hoặc đơn vị không hợp lệ.")
        cac_gia_tri = {
            k: du_lieu_gui[k] for k in ["maNhom", "maDonViChuan", "maDonViTinhGia", "giaThamChieu"]
        }
        if "duongDanAnh" in du_lieu_gui:
            cac_gia_tri["duongDanAnh"] = du_lieu_gui["duongDanAnh"]
        cac_gia_tri.update(tenNguyenLieu=khoa)
        if validate_only:
            return None
        if old:
            old_price = Decimal(str(old["giaThamChieu"])) if old.get("giaThamChieu") is not None else None
            new_price = Decimal(str(cac_gia_tri["giaThamChieu"]))
            ket_noi.execute(
                DichVuHoSo.lay_bang("NguyenLieu")
                .update()
                .where(DichVuHoSo.lay_bang("NguyenLieu").c.maNguyenLieu == identity)
                .values(**cac_gia_tri)
            )
            if old_price is not None and old_price != new_price:
                self._ghi_lich_su_gia(identity, old_price, new_price, None, "Cập nhật đơn lẻ từ QTV")
        else:
            identity = ket_noi.execute(
                DichVuHoSo.lay_bang("NguyenLieu")
                .insert()
                .values(**cac_gia_tri, trangThai="DANG_SU_DUNG")
            ).inserted_primary_key[0]
        hien_co = {r["maDonVi"] for r in old["factors"]} if old else set()
        for don_vi, factor in sorted(factors.items()):
            obj = DichVuHoSo.lay_bang("NguyenLieuDonVi")
            cac_gia_tri = dict(heSoQuyDoi=factor)
            if don_vi in hien_co:
                ket_noi.execute(
                    obj.update()
                    .where(obj.c.maNguyenLieu == identity, obj.c.maDonVi == don_vi)
                    .values(**cac_gia_tri)
                )
            else:
                ket_noi.execute(
                    obj.insert().values(maNguyenLieu=identity, maDonVi=don_vi, **cac_gia_tri)
                )
        return self.lay_chi_tiet(identity)

    def ngung_su_dung(self, identity, ma_phien):
        ket_noi = self.ket_noi
        dong = self.lay_chi_tiet(identity, True)
        if dong["token"] != ma_phien or dong["trangThai"] != "DANG_SU_DUNG":
            raise auth.AuthError(
                409,
                "CATALOG_CHANGED",
                "Bản ghi hoặc trạng thái đã thay đổi. Vui lòng tải lại danh sách.",
            )
        ket_noi.execute(
            DichVuHoSo.lay_bang("NguyenLieu")
            .update()
            .where(DichVuHoSo.lay_bang("NguyenLieu").c.maNguyenLieu == identity)
            .values(trangThai="NGUNG_SU_DUNG")
        )
        return self.lay_chi_tiet(identity)

    def _ghi_lich_su_gia(self, ma_nguyen_lieu, gia_cu, gia_moi, ma_nguoi_sua=None, ly_do=None):
        import datetime as dt

        ls = DichVuHoSo.lay_bang("LichSuGiaNguyenLieu")
        self.ket_noi.execute(
            ls.insert().values(
                maNguyenLieu=ma_nguyen_lieu,
                giaCu=gia_cu,
                giaMoi=gia_moi,
                maNguoiSua=ma_nguoi_sua,
                lyDo=(ly_do or "").strip()[:200] or None,
                ngayCapNhat=dt.datetime.now(dt.timezone.utc).replace(tzinfo=None),
            )
        )

    def cap_nhat_gia_hang_loat(self, ma_nguoi_sua, phan_tram, ma_nhom=None, ly_do=None):
        from decimal import ROUND_HALF_UP

        ket_noi = self.ket_noi
        pct = Decimal(str(phan_tram))
        if pct < Decimal("-50") or pct > Decimal("100") or pct == 0:
            raise auth.AuthError(
                422,
                "INVALID_PERCENT",
                "Phần trăm điều chỉnh phải khác 0 và nằm trong khoảng -50% đến +100%.",
            )
        nl = DichVuHoSo.lay_bang("NguyenLieu")
        stmt = sa.select(nl.c.maNguyenLieu, nl.c.giaThamChieu).where(
            nl.c.trangThai == "DANG_SU_DUNG", nl.c.giaThamChieu.is_not(None)
        )
        if ma_nhom is not None:
            stmt = stmt.where(nl.c.maNhom == ma_nhom)
        rows = ket_noi.execute(stmt).mappings().all()
        factor = Decimal("1") + (pct / Decimal("100"))
        reason_txt = (ly_do or "").strip() or f"Điều chỉnh hàng loạt {pct:+}%"
        updated = 0
        for r in rows:
            old_p = Decimal(str(r["giaThamChieu"]))
            raw_new = old_p * factor
            if raw_new >= Decimal("1000"):
                new_p = (raw_new / Decimal("1000")).quantize(
                    Decimal("1"), rounding=ROUND_HALF_UP
                ) * Decimal("1000")
            else:
                new_p = raw_new.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            if new_p < 0:
                new_p = Decimal("0")
            if new_p != old_p:
                ket_noi.execute(
                    nl.update()
                    .where(nl.c.maNguyenLieu == r["maNguyenLieu"])
                    .values(giaThamChieu=new_p)
                )
                self._ghi_lich_su_gia(r["maNguyenLieu"], old_p, new_p, ma_nguoi_sua, reason_txt)
                updated += 1
        return {
            "updated": updated,
            "percent": str(pct),
            "message": f"Đã cập nhật giá cho {updated} nguyên liệu ({pct:+}%).",
        }

    def lich_su_gia(self, ma_nguyen_lieu):
        ls = DichVuHoSo.lay_bang("LichSuGiaNguyenLieu")
        tk = DichVuHoSo.lay_bang("TaiKhoan")
        rows = (
            self.ket_noi.execute(
                sa.select(
                    ls.c.maLichSu,
                    ls.c.giaCu,
                    ls.c.giaMoi,
                    ls.c.lyDo,
                    ls.c.ngayCapNhat,
                    tk.c.hoTen.label("nguoiSua"),
                )
                .select_from(ls.outerjoin(tk, tk.c.maTaiKhoan == ls.c.maNguoiSua))
                .where(ls.c.maNguyenLieu == ma_nguyen_lieu)
                .order_by(ls.c.maLichSu.desc())
                .limit(30)
            )
            .mappings()
            .all()
        )
        return {
            "maNguyenLieu": ma_nguyen_lieu,
            "items": [
                {
                    "maLichSu": r["maLichSu"],
                    "giaCu": str(r["giaCu"]) if r["giaCu"] is not None else None,
                    "giaMoi": str(r["giaMoi"]),
                    "lyDo": r["lyDo"],
                    "nguoiSua": r["nguoiSua"] or "Quản trị viên",
                    "ngayCapNhat": str(r["ngayCapNhat"]),
                }
                for r in rows
            ],
        }

    def danh_sach_bao_gia(self, trang_thai=None):
        bg = DichVuHoSo.lay_bang("BaoGiaThiTruong")
        nl = DichVuHoSo.lay_bang("NguyenLieu")
        dv = DichVuHoSo.lay_bang("DonVi")
        tk = DichVuHoSo.lay_bang("TaiKhoan")
        stmt = (
            sa.select(
                bg.c.maBaoGia,
                bg.c.maNguyenLieu,
                nl.c.tenNguyenLieu,
                nl.c.giaThamChieu.label("giaHienTai"),
                dv.c.kyHieu.label("donViTinhGia"),
                bg.c.giaDeXuat,
                bg.c.khuVuc,
                bg.c.ghiChu,
                bg.c.trangThai,
                bg.c.ngayTao,
                tk.c.hoTen.label("nguoiGui"),
            )
            .select_from(
                bg.join(nl, nl.c.maNguyenLieu == bg.c.maNguyenLieu)
                .join(dv, dv.c.maDonVi == nl.c.maDonViTinhGia)
                .join(tk, tk.c.maTaiKhoan == bg.c.maTaiKhoan)
            )
            .order_by(bg.c.maBaoGia.desc())
            .limit(100)
        )
        if trang_thai in ("CHO_DUYET", "DA_DUYET", "TU_CHOI"):
            stmt = stmt.where(bg.c.trangThai == trang_thai)
        rows = self.ket_noi.execute(stmt).mappings().all()
        return {
            "items": [
                {
                    "maBaoGia": r["maBaoGia"],
                    "maNguyenLieu": r["maNguyenLieu"],
                    "tenNguyenLieu": r["tenNguyenLieu"],
                    "giaHienTai": str(r["giaHienTai"]) if r["giaHienTai"] is not None else None,
                    "donViTinhGia": r["donViTinhGia"],
                    "giaDeXuat": str(r["giaDeXuat"]),
                    "khuVuc": r["khuVuc"],
                    "ghiChu": r["ghiChu"],
                    "trangThai": r["trangThai"],
                    "nguoiGui": r["nguoiGui"],
                    "ngayTao": str(r["ngayTao"]),
                }
                for r in rows
            ]
        }

    def duyet_bao_gia(self, ma_qtv, ma_bao_gia, chap_nhan: bool):
        import datetime as dt

        ket_noi = self.ket_noi
        bg = DichVuHoSo.lay_bang("BaoGiaThiTruong")
        nl = DichVuHoSo.lay_bang("NguyenLieu")
        dong = (
            ket_noi.execute(sa.select(bg).where(bg.c.maBaoGia == ma_bao_gia))
            .mappings()
            .one_or_none()
        )
        if dong is None or dong["trangThai"] != "CHO_DUYET":
            raise auth.AuthError(
                404, "REPORT_NOT_FOUND", "Không tìm thấy báo giá đang chờ duyệt."
            )
        now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        new_state = "DA_DUYET" if chap_nhan else "TU_CHOI"
        updated = ket_noi.execute(
            bg.update()
            .where(bg.c.maBaoGia == ma_bao_gia, bg.c.trangThai == "CHO_DUYET")
            .values(trangThai=new_state, maNguoiDuyet=ma_qtv, ngayDuyet=now)
        )
        if updated.rowcount == 0:
            raise auth.AuthError(
                404, "REPORT_NOT_FOUND", "Không tìm thấy báo giá đang chờ duyệt."
            )
        if chap_nhan:
            old_price = ket_noi.execute(
                sa.select(nl.c.giaThamChieu).where(nl.c.maNguyenLieu == dong["maNguyenLieu"])
            ).scalar_one_or_none()
            new_price = Decimal(str(dong["giaDeXuat"]))
            ket_noi.execute(
                nl.update()
                .where(nl.c.maNguyenLieu == dong["maNguyenLieu"])
                .values(giaThamChieu=new_price)
            )
            ly_do = f"Duyệt báo giá chợ #{ma_bao_gia}" + (
                f" ({dong['khuVuc']})" if dong.get("khuVuc") else ""
            )
            self._ghi_lich_su_gia(dong["maNguyenLieu"], old_price, new_price, ma_qtv, ly_do)
        return {
            "maBaoGia": ma_bao_gia,
            "trangThai": new_state,
            "message": (
                "Đã duyệt báo giá và cập nhật giá tham chiếu hệ thống!"
                if chap_nhan
                else "Đã từ chối báo giá."
            ),
        }
