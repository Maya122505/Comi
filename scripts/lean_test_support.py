"""Exact-key cleanup for tagged lean integration/browser fixtures only."""

import sqlalchemy as sa

from backend.app.models import metadata


def cleanup_fixture(engine, accounts, ids, tag):
    def t(name):
        return metadata.tables["dbo." + name]

    # Never delete by broad user email pattern; only exact fixture identities.
    with engine.begin() as cn:
        plans = list(
            cn.execute(
                sa.select(t("ThucDon").c.maThucDon).where(t("ThucDon").c.maTaiKhoan.in_(accounts))
            ).scalars()
        )
        meals = list(
            cn.execute(
                sa.select(t("BuaAn").c.maBuaAn).where(t("BuaAn").c.maThucDon.in_(plans))
            ).scalars()
        )
        batches = list(
            cn.execute(
                sa.select(t("DotMua").c.maDotMua).where(t("DotMua").c.maThucDon.in_(plans))
            ).scalars()
        )
        proposals = list(
            cn.execute(
                sa.select(t("DeXuatMon").c.maDeXuat).where(
                    t("DeXuatMon").c.maNguoiGui.in_(accounts)
                )
            ).scalars()
        )
        cn.execute(t("ThongBao").delete().where(t("ThongBao").c.maTaiKhoan.in_(accounts)))
        for extra_tbl in ("TuLanhSinhVien", "MonYeuThich", "BuaAnNgoai", "BuaDungLai"):
            try:
                cn.execute(t(extra_tbl).delete().where(t(extra_tbl).c.maTaiKhoan.in_(accounts)))
            except Exception:
                pass
        for name in ("DeXuatThanhPhan", "DeXuatDungCu", "DeXuatDungCuMoi", "DeXuatBua"):
            try:
                cn.execute(t(name).delete().where(t(name).c.maDeXuat.in_(proposals)))
            except Exception:
                pass
        cn.execute(
            t("MonAn")
            .update()
            .where(t("MonAn").c.maDeXuatNguon.in_(proposals))
            .values(maDeXuatNguon=None, trangThai="NGUNG_PHUC_VU")
        )
        cn.execute(t("DeXuatMon").delete().where(t("DeXuatMon").c.maDeXuat.in_(proposals)))
        cn.execute(t("NguyenLieuDot").delete().where(t("NguyenLieuDot").c.maDotMua.in_(batches)))
        cn.execute(
            t("NguyenLieuKeHoach").delete().where(t("NguyenLieuKeHoach").c.maBuaAn.in_(meals))
        )
        cn.execute(t("MonTrongBua").delete().where(t("MonTrongBua").c.maBuaAn.in_(meals)))
        cn.execute(t("BuaAn").delete().where(t("BuaAn").c.maBuaAn.in_(meals)))
        cn.execute(t("DotMua").delete().where(t("DotMua").c.maDotMua.in_(batches)))
        cn.execute(t("ThucDon").delete().where(t("ThucDon").c.maThucDon.in_(plans)))
        dishes = list(
            cn.execute(
                sa.select(t("MonAn").c.maMon)
                .join(t("PhienBanMon"), t("PhienBanMon").c.maMon == t("MonAn").c.maMon)
                .where(t("PhienBanMon").c.tenMon.startswith(tag))
            ).scalars()
        )
        versions = list(
            cn.execute(
                sa.select(t("PhienBanMon").c.maPhienBan).where(t("PhienBanMon").c.maMon.in_(dishes))
            ).scalars()
        )
        for name in ("CongThucNguyenLieu", "MonDungCu", "BuaPhuHop"):
            cn.execute(t(name).delete().where(t(name).c.maPhienBan.in_(versions)))
        cn.execute(t("PhienBanMon").delete().where(t("PhienBanMon").c.maPhienBan.in_(versions)))
        cn.execute(t("MonAn").delete().where(t("MonAn").c.maMon.in_(dishes)))
        for name in ("HoSoDungCu", "NgayAnChay", "NguyenLieuCanTranh"):
            cn.execute(
                t(name)
                .delete()
                .where(
                    t(name).c.maHoSo.in_(
                        sa.select(t("HoSoAnUong").c.maHoSo).where(
                            t("HoSoAnUong").c.maTaiKhoan.in_(accounts)
                        )
                    )
                )
            )
        cn.execute(t("HoSoAnUong").delete().where(t("HoSoAnUong").c.maTaiKhoan.in_(accounts)))
        cn.execute(t("TaiKhoan").delete().where(t("TaiKhoan").c.maTaiKhoan.in_(accounts)))
        if "ing" in ids:
            cn.execute(
                t("NguyenLieuDonVi")
                .delete()
                .where(t("NguyenLieuDonVi").c.maNguyenLieu == ids["ing"])
            )
            cn.execute(t("NguyenLieu").delete().where(t("NguyenLieu").c.maNguyenLieu == ids["ing"]))
        for key, name, col in [
            ("tool", "DungCu", "maDungCu"),
            ("tool_extra", "DungCu", "maDungCu"),
            ("unit", "DonVi", "maDonVi"),
            ("group", "NhomNguyenLieu", "maNhom"),
        ]:
            if key in ids:
                cn.execute(t(name).delete().where(t(name).c[col] == ids[key]))
