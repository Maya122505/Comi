"""Shared roommate workspace: room creation/joining, shared weekly menu view, and Splitwise settlement."""

import secrets
from decimal import ROUND_HALF_UP, Decimal

import sqlalchemy as sa

from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo
from backend.app.sinh_vien.thuc_don.dich_vu import DichVuThucDon


class DichVuPhongTro:
    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    @staticmethod
    def tinh_quyet_toan(members: list[dict], expenses: list[dict]) -> dict:
        """Compute exact per-person equal split and minimal transfer instructions."""
        n = len(members)
        total = sum((int(Decimal(str(e["soTien"]))) for e in expenses), 0)
        if n == 0:
            return {"total": 0, "perPerson": 0, "balances": [], "transfers": []}
        base_share, remainder = divmod(total, n)
        per_person = int(
            (Decimal(total) / Decimal(n)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )
        paid_map = {m["maTaiKhoan"]: 0 for m in members}
        name_map = {m["maTaiKhoan"]: m["hoTen"] for m in members}
        for e in expenses:
            uid = e["maNguoiChi"]
            if uid in paid_map:
                paid_map[uid] += int(Decimal(str(e["soTien"])))
        balances = []
        debtors = []
        creditors = []
        for idx, m in enumerate(members):
            uid = m["maTaiKhoan"]
            paid = paid_map[uid]
            share = base_share + (1 if idx < remainder else 0)
            net = paid - share
            balances.append(
                {
                    "maTaiKhoan": uid,
                    "hoTen": m["hoTen"],
                    "paid": paid,
                    "share": share,
                    "net": net,
                }
            )
            if net < 0:
                debtors.append([uid, -net])
            elif net > 0:
                creditors.append([uid, net])
        transfers = []
        i = j = 0
        while i < len(debtors) and j < len(creditors):
            d_uid, d_amt = debtors[i]
            c_uid, c_amt = creditors[j]
            amt = min(d_amt, c_amt)
            if amt > 0:
                transfers.append(
                    {
                        "fromAccount": d_uid,
                        "fromName": name_map[d_uid],
                        "toAccount": c_uid,
                        "toName": name_map[c_uid],
                        "amount": amt,
                    }
                )
            debtors[i][1] -= amt
            creditors[j][1] -= amt
            if debtors[i][1] <= 0:
                i += 1
            if creditors[j][1] <= 0:
                j += 1
        return {
            "total": total,
            "perPerson": per_person,
            "balances": balances,
            "transfers": transfers,
        }

    def _phong_cua_toi(self, ma_tai_khoan: int):
        ket_noi = self.ket_noi
        pt = DichVuHoSo.lay_bang("NhomPhongTro")
        tv = DichVuHoSo.lay_bang("ThanhVienPhongTro")
        return (
            ket_noi.execute(
                sa.select(pt)
                .join(tv, tv.c.maPhong == pt.c.maPhong)
                .where(tv.c.maTaiKhoan == ma_tai_khoan)
            )
            .mappings()
            .first()
        )

    def xem_phong(self, ma_tai_khoan: int) -> dict:
        ket_noi = self.ket_noi
        phong = self._phong_cua_toi(ma_tai_khoan)
        if phong is None:
            return {"room": None}
        tv = DichVuHoSo.lay_bang("ThanhVienPhongTro")
        tk = DichVuHoSo.lay_bang("TaiKhoan")
        ct = DichVuHoSo.lay_bang("ChiTieuChung")
        members = [
            {
                "maTaiKhoan": r["maTaiKhoan"],
                "hoTen": r["hoTen"],
                "email": r["email"],
                "laTruongPhong": r["maTaiKhoan"] == phong["maTruongPhong"],
            }
            for r in ket_noi.execute(
                sa.select(tk.c.maTaiKhoan, tk.c.hoTen, tk.c.email)
                .join(tv, tv.c.maTaiKhoan == tk.c.maTaiKhoan)
                .where(tv.c.maPhong == phong["maPhong"])
                .order_by(tv.c.ngayThamGia)
            ).mappings()
        ]
        expenses = [
            {
                "maChiTieu": r["maChiTieu"],
                "maNguoiChi": r["maNguoiChi"],
                "tenNguoiChi": r["hoTen"],
                "danhMuc": r.get("danhMuc") or "AN_UONG",
                "moTa": r["moTa"],
                "soTien": int(Decimal(str(r["soTien"]))),
                "ngayChi": r["ngayChi"].isoformat() if r["ngayChi"] else None,
                "coTheXoa": r["maNguoiChi"] == ma_tai_khoan
                or phong["maTruongPhong"] == ma_tai_khoan,
            }
            for r in ket_noi.execute(
                sa.select(
                    ct.c.maChiTieu,
                    ct.c.maNguoiChi,
                    tk.c.hoTen,
                    ct.c.danhMuc,
                    ct.c.moTa,
                    ct.c.soTien,
                    ct.c.ngayChi,
                )
                .join(tk, tk.c.maTaiKhoan == ct.c.maNguoiChi)
                .where(ct.c.maPhong == phong["maPhong"])
                .order_by(sa.desc(ct.c.ngayChi))
            ).mappings()
        ]
        cat_totals = {}
        for ex in expenses:
            c_key = ex["danhMuc"]
            cat_totals[c_key] = cat_totals.get(c_key, 0) + ex["soTien"]
        # Shared weekly menu from room leader (current week)
        shared_menu = None
        try:
            shared_menu = DichVuThucDon(ket_noi).doc_tuan(
                phong["maTruongPhong"], DichVuThucDon.dau_tuan()
            )
        except Exception:
            shared_menu = None
        return {
            "room": {
                "maPhong": phong["maPhong"],
                "tenPhong": phong["tenPhong"],
                "maMoi": phong["maMoi"],
                "maTruongPhong": phong["maTruongPhong"],
                "laTruongPhong": phong["maTruongPhong"] == ma_tai_khoan,
                "members": members,
                "expenses": expenses,
                "categoryTotals": cat_totals,
                "settlement": DichVuPhongTro.tinh_quyet_toan(members, expenses),
                "sharedMenu": shared_menu,
            }
        }

    def tao_phong(self, ma_tai_khoan: int, ten_phong: str) -> dict:
        ket_noi = self.ket_noi
        if self._phong_cua_toi(ma_tai_khoan) is not None:
            raise auth.AuthError(
                409, "ALREADY_IN_ROOM", "Bạn đang ở trong một phòng trọ. Hãy rời phòng cũ trước."
            )
        clean_name = ten_phong.strip()[:120]
        if not clean_name:
            raise auth.AuthError(422, "INVALID_ROOM_NAME", "Vui lòng nhập tên phòng trọ.")
        pt = DichVuHoSo.lay_bang("NhomPhongTro")
        tv = DichVuHoSo.lay_bang("ThanhVienPhongTro")
        now = auth.DichVuXacThuc.gio_utc()
        code = ""
        room_id = None
        for _ in range(5):
            code = secrets.token_hex(4).upper()
            try:
                with ket_noi.begin_nested():
                    room_id = ket_noi.execute(
                        pt.insert().values(
                            tenPhong=clean_name, maMoi=code, maTruongPhong=ma_tai_khoan, ngayTao=now
                        )
                    ).inserted_primary_key[0]
                break
            except sa.exc.IntegrityError:
                continue
        if room_id is None:
            raise auth.AuthError(
                503, "ROOM_CODE_CONFLICT", "Chưa thể tạo mã mời phòng trọ. Vui lòng thử lại."
            )
        ket_noi.execute(
            tv.insert().values(maPhong=room_id, maTaiKhoan=ma_tai_khoan, ngayThamGia=now)
        )
        res = self.xem_phong(ma_tai_khoan)
        res["message"] = f"Đã tạo phòng '{clean_name}'! Mã mời: {code}"
        return res

    def tham_gia(self, ma_tai_khoan: int, ma_moi: str) -> dict:
        ket_noi = self.ket_noi
        if self._phong_cua_toi(ma_tai_khoan) is not None:
            raise auth.AuthError(
                409, "ALREADY_IN_ROOM", "Bạn đang ở trong một phòng trọ. Hãy rời phòng cũ trước."
            )
        pt = DichVuHoSo.lay_bang("NhomPhongTro")
        tv = DichVuHoSo.lay_bang("ThanhVienPhongTro")
        phong = (
            ket_noi.execute(sa.select(pt).where(pt.c.maMoi == ma_moi.strip().upper()))
            .mappings()
            .one_or_none()
        )
        if phong is None:
            raise auth.AuthError(404, "ROOM_NOT_FOUND", "Không tìm thấy phòng với mã mời này.")
        ket_noi.execute(
            tv.insert().values(
                maPhong=phong["maPhong"],
                maTaiKhoan=ma_tai_khoan,
                ngayThamGia=auth.DichVuXacThuc.gio_utc(),
            )
        )
        res = self.xem_phong(ma_tai_khoan)
        res["message"] = f"Đã tham gia phòng '{phong['tenPhong']}'!"
        return res

    def roi_phong(self, ma_tai_khoan: int) -> dict:
        ket_noi = self.ket_noi
        phong = self._phong_cua_toi(ma_tai_khoan)
        if phong is None:
            raise auth.AuthError(404, "NOT_IN_ROOM", "Bạn chưa tham gia phòng trọ nào.")
        pt = DichVuHoSo.lay_bang("NhomPhongTro")
        tv = DichVuHoSo.lay_bang("ThanhVienPhongTro")
        ct = DichVuHoSo.lay_bang("ChiTieuChung")
        other_members = ket_noi.execute(
            sa.select(tv.c.maTaiKhoan).where(
                tv.c.maPhong == phong["maPhong"], tv.c.maTaiKhoan != ma_tai_khoan
            )
        ).first()
        if other_members is not None:
            has_expenses = ket_noi.execute(
                sa.select(ct.c.maChiTieu)
                .where(ct.c.maPhong == phong["maPhong"], ct.c.maNguoiChi == ma_tai_khoan)
                .limit(1)
            ).first()
            if has_expenses is not None:
                raise auth.AuthError(
                    409,
                    "UNSETTLED_ROOM_EXPENSES",
                    "Bạn đang có khoản chi chung trong phòng. Vui lòng xóa hoặc tất toán trước khi rời phòng.",
                )
        ket_noi.execute(
            tv.delete().where(tv.c.maPhong == phong["maPhong"], tv.c.maTaiKhoan == ma_tai_khoan)
        )
        remaining = list(
            ket_noi.execute(
                sa.select(tv.c.maTaiKhoan)
                .where(tv.c.maPhong == phong["maPhong"])
                .order_by(tv.c.ngayThamGia)
            ).scalars()
        )
        if not remaining:
            ket_noi.execute(pt.delete().where(pt.c.maPhong == phong["maPhong"]))
        elif phong["maTruongPhong"] == ma_tai_khoan:
            ket_noi.execute(
                pt.update()
                .where(pt.c.maPhong == phong["maPhong"])
                .values(maTruongPhong=remaining[0])
            )
        return {"room": None, "message": "Đã rời khỏi phòng trọ."}

    def them_chi_tieu(
        self, ma_tai_khoan: int, mo_ta: str, so_tien: int, danh_muc: str = "AN_UONG"
    ) -> dict:
        ket_noi = self.ket_noi
        phong = self._phong_cua_toi(ma_tai_khoan)
        if phong is None:
            raise auth.AuthError(404, "NOT_IN_ROOM", "Bạn chưa tham gia phòng trọ nào.")
        clean_desc = mo_ta.strip()[:200]
        if not clean_desc:
            raise auth.AuthError(422, "INVALID_DESCRIPTION", "Vui lòng nhập nội dung chi tiêu.")
        clean_cat = danh_muc if danh_muc in ("AN_UONG", "DIEN_NUOC", "WIFI_NHA", "DO_DUNG", "KHAC") else "AN_UONG"
        ct = DichVuHoSo.lay_bang("ChiTieuChung")
        ket_noi.execute(
            ct.insert().values(
                maPhong=phong["maPhong"],
                maNguoiChi=ma_tai_khoan,
                danhMuc=clean_cat,
                moTa=clean_desc,
                soTien=so_tien,
                ngayChi=auth.DichVuXacThuc.gio_utc(),
            )
        )
        res = self.xem_phong(ma_tai_khoan)
        res["message"] = "Đã ghi khoản chi tiêu chung!"
        return res

    def xoa_chi_tieu(self, ma_tai_khoan: int, ma_chi_tieu: int) -> dict:
        ket_noi = self.ket_noi
        phong = self._phong_cua_toi(ma_tai_khoan)
        if phong is None:
            raise auth.AuthError(404, "NOT_IN_ROOM", "Bạn chưa tham gia phòng trọ nào.")
        ct = DichVuHoSo.lay_bang("ChiTieuChung")
        dong = (
            ket_noi.execute(
                sa.select(ct).where(
                    ct.c.maChiTieu == ma_chi_tieu, ct.c.maPhong == phong["maPhong"]
                )
            )
            .mappings()
            .one_or_none()
        )
        if dong is None:
            raise auth.AuthError(404, "EXPENSE_NOT_FOUND", "Không tìm thấy khoản chi tiêu.")
        if dong["maNguoiChi"] != ma_tai_khoan and phong["maTruongPhong"] != ma_tai_khoan:
            raise auth.AuthError(403, "FORBIDDEN", "Bạn không có quyền xóa khoản chi này.")
        ket_noi.execute(ct.delete().where(ct.c.maChiTieu == ma_chi_tieu))
        res = self.xem_phong(ma_tai_khoan)
        res["message"] = "Đã xóa khoản chi tiêu."
        return res

    def xem_di_cho_nhom(self, ma_tai_khoan: int) -> dict:
        """Return the room leader's latest active weekly shopping batch for shared collaborative checking."""
        from backend.app.sinh_vien.di_cho.dich_vu import DichVuDiCho

        ket_noi = self.ket_noi
        phong = self._phong_cua_toi(ma_tai_khoan)
        if phong is None:
            raise auth.AuthError(404, "NOT_IN_ROOM", "Bạn chưa tham gia phòng trọ nào.")
        leader_id = phong["maTruongPhong"]
        thuc_don_tbl = DichVuHoSo.lay_bang("ThucDon")
        dot_mua_tbl = DichVuHoSo.lay_bang("DotMua")
        monday = DichVuThucDon.dau_tuan()
        latest_batch = (
            ket_noi.execute(
                sa.select(dot_mua_tbl.c.maDotMua, thuc_don_tbl.c.ngayBatDauTuan)
                .join(thuc_don_tbl, thuc_don_tbl.c.maThucDon == dot_mua_tbl.c.maThucDon)
                .where(
                    thuc_don_tbl.c.maTaiKhoan == leader_id,
                    thuc_don_tbl.c.ngayBatDauTuan >= monday,
                )
                .order_by(thuc_don_tbl.c.ngayBatDauTuan.asc(), dot_mua_tbl.c.maDotMua.desc())
                .limit(1)
            )
            .mappings()
            .first()
        )
        if latest_batch is None:
            return {"roomName": phong["tenPhong"], "batch": None}
        detail = DichVuDiCho(ket_noi).lay_chi_tiet(leader_id, latest_batch["maDotMua"])
        return {
            "roomName": phong["tenPhong"],
            "weekStart": str(latest_batch["ngayBatDauTuan"]),
            "batch": detail,
        }

    def cap_nhat_di_cho_nhom(
        self,
        ma_tai_khoan: int,
        ma_dot_mua: int,
        ma_nguyen_lieu: str,
        da_mua: bool,
        da_co_san: bool = False,
    ) -> dict:
        """Allow any member of the room to check/uncheck an ingredient on the room leader's batch."""
        from backend.app.sinh_vien.di_cho.dich_vu import DichVuDiCho

        ket_noi = self.ket_noi
        phong = self._phong_cua_toi(ma_tai_khoan)
        if phong is None:
            raise auth.AuthError(404, "NOT_IN_ROOM", "Bạn chưa tham gia phòng trọ nào.")
        leader_id = phong["maTruongPhong"]
        active = self.xem_di_cho_nhom(ma_tai_khoan).get("batch")
        if not active or active.get("maDotMua") != ma_dot_mua:
            raise auth.AuthError(
                403,
                "ROOM_BATCH_FORBIDDEN",
                "Chỉ có thể cập nhật đợt đi chợ hiện tại đang chia sẻ của phòng.",
            )
        return DichVuDiCho(ket_noi).cap_nhat_trang_thai_mua(
            leader_id, ma_dot_mua, ma_nguyen_lieu, da_mua, da_co_san
        )
