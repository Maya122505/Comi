"""Community ratings, comments/tips and finished-dish photos per dish (DanhGiaMonAn)."""

import re

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError

from backend.app.dung_chung.cong_thuc.quyen_xem import QuyenXemMonAn
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo

_VALID_UPLOAD_RE = re.compile(r"^/uploads/[0-9a-f]{64}\.(jpg|png|webp)$")


class DichVuDanhGiaMon:
    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    def _kiem_tra_quyen_xem_mon(self, ma_mon: int, ma_tai_khoan: int | None) -> None:
        mon_tbl = DichVuHoSo.lay_bang("MonAn")
        stmt = sa.select(mon_tbl.c.maMon).where(mon_tbl.c.maMon == ma_mon)
        if ma_tai_khoan is not None:
            stmt = stmt.where(QuyenXemMonAn.dieu_kien_duoc_xem(mon_tbl, ma_tai_khoan))
        else:
            stmt = stmt.where(mon_tbl.c.trangThai == "CONG_KHAI")
        if self.ket_noi.execute(stmt).first() is None:
            raise auth.AuthError(404, "DISH_NOT_FOUND", "Không tìm thấy món ăn.")

    def danh_sach(self, ma_mon: int, ma_tai_khoan: int | None = None) -> dict:
        ket_noi = self.ket_noi
        self._kiem_tra_quyen_xem_mon(ma_mon, ma_tai_khoan)
        dg = DichVuHoSo.lay_bang("DanhGiaMonAn")
        tk = DichVuHoSo.lay_bang("TaiKhoan")
        rows = (
            ket_noi.execute(
                sa.select(
                    dg.c.maDanhGiaMon,
                    dg.c.maTaiKhoan,
                    tk.c.hoTen,
                    dg.c.soSao,
                    dg.c.binhLuan,
                    dg.c.duongDanAnh,
                    dg.c.ngayCapNhat,
                )
                .join(tk, tk.c.maTaiKhoan == dg.c.maTaiKhoan)
                .where(dg.c.maMon == ma_mon)
                .order_by(sa.desc(dg.c.ngayCapNhat))
            )
            .mappings()
            .all()
        )
        total = len(rows)
        avg = round(sum(r["soSao"] for r in rows) / total, 1) if total else None
        my_review = None
        items = []
        for r in rows:
            entry = {
                "maDanhGiaMon": r["maDanhGiaMon"],
                "hoTen": r["hoTen"],
                "soSao": int(r["soSao"]),
                "binhLuan": r["binhLuan"],
                "duongDanAnh": r["duongDanAnh"],
                "ngayCapNhat": r["ngayCapNhat"].isoformat() if r["ngayCapNhat"] else None,
                "laCuaToi": ma_tai_khoan is not None and r["maTaiKhoan"] == ma_tai_khoan,
            }
            if entry["laCuaToi"]:
                my_review = entry
            items.append(entry)
        return {
            "maMon": ma_mon,
            "averageRating": avg,
            "totalReviews": total,
            "myReview": my_review,
            "items": items,
        }

    def luu(
        self,
        ma_tai_khoan: int,
        ma_mon: int,
        so_sao: int,
        binh_luan: str | None = None,
        duong_dan_anh: str | None = None,
    ) -> dict:
        ket_noi = self.ket_noi
        self._kiem_tra_quyen_xem_mon(ma_mon, ma_tai_khoan)
        dg = DichVuHoSo.lay_bang("DanhGiaMonAn")
        clean_comment = binh_luan.strip()[:1000] if binh_luan and binh_luan.strip() else None
        clean_photo = duong_dan_anh.strip()[:500] if duong_dan_anh and duong_dan_anh.strip() else None
        if clean_photo and not _VALID_UPLOAD_RE.fullmatch(clean_photo):
            raise auth.AuthError(422, "INVALID_IMAGE_PATH", "Đường dẫn ảnh đánh giá không hợp lệ.")
        now = auth.DichVuXacThuc.gio_utc()
        existing = ket_noi.execute(
            sa.select(dg.c.maDanhGiaMon).where(
                dg.c.maMon == ma_mon, dg.c.maTaiKhoan == ma_tai_khoan
            )
        ).first()
        if existing is None:
            try:
                with ket_noi.begin_nested():
                    ket_noi.execute(
                        dg.insert().values(
                            maMon=ma_mon,
                            maTaiKhoan=ma_tai_khoan,
                            soSao=so_sao,
                            binhLuan=clean_comment,
                            duongDanAnh=clean_photo,
                            ngayCapNhat=now,
                        )
                    )
            except IntegrityError:
                ket_noi.execute(
                    dg.update()
                    .where(dg.c.maMon == ma_mon, dg.c.maTaiKhoan == ma_tai_khoan)
                    .values(
                        soSao=so_sao,
                        binhLuan=clean_comment,
                        duongDanAnh=clean_photo,
                        ngayCapNhat=now,
                    )
                )
        else:
            ket_noi.execute(
                dg.update()
                .where(dg.c.maMon == ma_mon, dg.c.maTaiKhoan == ma_tai_khoan)
                .values(
                    soSao=so_sao,
                    binhLuan=clean_comment,
                    duongDanAnh=clean_photo,
                    ngayCapNhat=now,
                )
            )
        result = self.danh_sach(ma_mon, ma_tai_khoan)
        result["message"] = "Đã lưu đánh giá món ăn của bạn!"
        return result
