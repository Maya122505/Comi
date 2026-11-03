"""Private test-only historical plan fixture; never for the user's account."""

import datetime as dt
import uuid

import sqlalchemy as sa

from backend.app.models import metadata
from backend.app.services import auth
from backend.app.services.db_integrity import ingredient_key, replace_recipe_version


def t(n):
    return metadata.tables["dbo." + n]


class MenuFixture:
    def __init__(self, engine):
        self.engine = engine
        self.tag = "menu_" + uuid.uuid4().hex[:10]
        self.email = self.tag + "@example.invalid"
        self.password = "Menu fixture passphrase2026!"
        self.accounts = []
        self.ids = {}
        self.versions = []
        self.meals = []
        self.items = []

    def create(self):
        account = auth.register(self.engine, "Menu fixture", self.email, self.password)[
            "maTaiKhoan"
        ]
        self.accounts.append(account)
        with self.engine.begin() as c:

            def add(name, **kw):
                key = c.execute(t(name).insert().values(**kw)).inserted_primary_key[0]
                self.ids[name] = key
                return key

            group = add("NhomNguyenLieu", tenNhom=self.tag, moTa="Fixture only")
            gram = add("DonVi", tenDonVi=self.tag + "g", kyHieu="g", nhomDoLuong="KHOI_LUONG")
            self.ids["gram"] = gram
            kg = add("DonVi", tenDonVi=self.tag + "kg", kyHieu="kg", nhomDoLuong="KHOI_LUONG")
            self.ids["kg"] = kg
            tool = add(
                "DungCu", tenDungCu="[Test] Chảo cũ", trangThai="DANG_SU_DUNG", moTa="Fixture only"
            )
            ing = add(
                "NguyenLieu",
                maNhom=group,
                maDonViChuan=gram,
                maDonViTinhGia=kg,
                tenNguyenLieu=self.tag,
                tenNguyenLieuChuanHoa=ingredient_key(self.tag),
                giaThamChieu=13330,
                trangThai="DANG_SU_DUNG",
            )
            for unit, k in ((gram, 1), (kg, 1000)):
                c.execute(
                    t("NguyenLieuDonVi")
                    .insert()
                    .values(maNguyenLieu=ing, maDonVi=unit, heSoQuyDoi=k)
                )
            dish = add("MonAn", trangThai="CONG_KHAI", ngayTao=auth.utcnow(), ngayCapNhat=None)
            content = dict(
                tenMon="[Test] Món lịch sử",
                loaiChayMan="CHAY",
                huongDanCheBien="Các bước chế biến cũ.",
                ngayTao=auth.utcnow(),
            )
            old = replace_recipe_version(
                c,
                dish,
                content,
                [dict(maNguyenLieu=ing, maDonVi=gram, soLuong=50)],
                [tool],
                ["SANG", "TRUA"],
            )
            self.versions.append(old)
            plan = add(
                "ThucDon",
                maTaiKhoan=account,
                ngayBatDauTuan=dt.date(2026, 11, 2),
                nganSachChot=500000,
                ngayXacNhan=auth.utcnow(),
                trangThai="DA_XAC_NHAN",
            )
            for kind in ["SANG", "TRUA"]:
                meal = c.execute(
                    t("BuaAn")
                    .insert()
                    .values(maThucDon=plan, ngayAn=dt.date(2026, 11, 2), loaiBua=kind, daNau=False)
                ).inserted_primary_key[0]
                self.meals.append(meal)
                item = c.execute(
                    t("MonTrongBua").insert().values(maBuaAn=meal, maPhienBan=old, soLuongPhan=1)
                ).inserted_primary_key[0]
                self.items.append(item)
                c.execute(
                    t("NguyenLieuKeHoach")
                    .insert()
                    .values(
                        maMonTrongBua=item,
                        maNguyenLieu=ing,
                        tenNguyenLieuChot="[Test] Nguyên liệu cũ",
                        maDonViSoLuongChot=gram,
                        kyHieuDonViChot="g",
                        maDonViTinhGiaChot=kg,
                        soLuongChot=50,
                        donGiaChot=13330,
                        heSoQuyDoiChot=1000,
                        kyHieuDonViTinhGiaChot="kg",
                        thanhTienChot=667,
                    )
                )
            c.execute(
                t("DungCu")
                .update()
                .where(t("DungCu").c.maDungCu == tool)
                .values(tenDungCu="[Test] Chảo mới")
            )
            c.execute(
                t("NguyenLieu")
                .update()
                .where(t("NguyenLieu").c.maNguyenLieu == ing)
                .values(tenNguyenLieu="[Test] Tên hiện tại", giaThamChieu=99999)
            )
            c.execute(t("DonVi").update().where(t("DonVi").c.maDonVi == gram).values(kyHieu="GMOI"))
            content.update(tenMon="[Test] Món mới", huongDanCheBien="Các bước mới.")
            self.versions.append(
                replace_recipe_version(
                    c,
                    dish,
                    content,
                    [dict(maNguyenLieu=ing, maDonVi=gram, soLuong=70)],
                    [tool],
                    ["SANG", "TRUA"],
                )
            )
        return self

    def cleanup(self):
        if not self.accounts:
            return
        with self.engine.begin() as c:
            extra_publications = c.execute(
                sa.select(t("PhienBanMon").c.maMon, t("PhienBanMon").c.maPhienBan).where(
                    t("PhienBanMon").c.tenMon.startswith(self.tag, autoescape=True)
                )
            ).all()
            extra_dishes = {r.maMon for r in extra_publications}
            self.versions.extend(
                r.maPhienBan for r in extra_publications if r.maPhienBan not in self.versions
            )
            plan_ids = (
                c.execute(
                    sa.select(t("ThucDon").c.maThucDon).where(
                        t("ThucDon").c.maTaiKhoan.in_(self.accounts)
                    )
                )
                .scalars()
                .all()
            )
            batch_ids = (
                c.execute(
                    sa.select(t("DotMua").c.maDotMua).where(t("DotMua").c.maThucDon.in_(plan_ids))
                )
                .scalars()
                .all()
            )
            for name in ("NguyenLieuDot", "BuaTrongDot", "DotMua"):
                c.execute(t(name).delete().where(t(name).c.maDotMua.in_(batch_ids)))
            meal_ids = (
                c.execute(
                    sa.select(t("BuaAn").c.maBuaAn).where(t("BuaAn").c.maThucDon.in_(plan_ids))
                )
                .scalars()
                .all()
            )
            item_ids = (
                c.execute(
                    sa.select(t("MonTrongBua").c.maMonTrongBua).where(
                        t("MonTrongBua").c.maBuaAn.in_(meal_ids)
                    )
                )
                .scalars()
                .all()
            )
            proposals = (
                c.execute(
                    sa.select(t("DeXuatMon").c.maDeXuat).where(
                        t("DeXuatMon").c.maNguoiGui.in_(self.accounts)
                    )
                )
                .scalars()
                .all()
            )
            for name in ("ThongBao", "DeXuatThanhPhan", "DeXuatDungCu", "DeXuatBua"):
                c.execute(t(name).delete().where(t(name).c.maDeXuat.in_(proposals)))
            c.execute(t("DeXuatMon").delete().where(t("DeXuatMon").c.maDeXuat.in_(proposals)))
            profile_ids = (
                c.execute(
                    sa.select(t("HoSoAnUong").c.maHoSo).where(
                        t("HoSoAnUong").c.maTaiKhoan.in_(self.accounts)
                    )
                )
                .scalars()
                .all()
            )
            for name in ("HoSoDungCu", "NgayAnChay", "NguyenLieuCanTranh"):
                c.execute(t(name).delete().where(t(name).c.maHoSo.in_(profile_ids)))
            c.execute(
                t("HoSoAnUong").delete().where(t("HoSoAnUong").c.maTaiKhoan.in_(self.accounts))
            )
            c.execute(t("YeuThich").delete().where(t("YeuThich").c.maTaiKhoan.in_(self.accounts)))
            c.execute(
                t("PhienDangNhap")
                .delete()
                .where(t("PhienDangNhap").c.maTaiKhoan.in_(self.accounts))
            )
            c.execute(
                t("NguyenLieuKeHoach")
                .delete()
                .where(t("NguyenLieuKeHoach").c.maMonTrongBua.in_(item_ids))
            )
            c.execute(
                t("MonTrongBua").delete().where(t("MonTrongBua").c.maMonTrongBua.in_(item_ids))
            )
            c.execute(t("BuaAn").delete().where(t("BuaAn").c.maBuaAn.in_(meal_ids)))
            c.execute(t("ThucDon").delete().where(t("ThucDon").c.maTaiKhoan.in_(self.accounts)))
            for name in ("CongThucNguyenLieu", "MonDungCu", "BuaPhuHop"):
                c.execute(t(name).delete().where(t(name).c.maPhienBan.in_(self.versions)))
            c.execute(
                t("PhienBanMon").delete().where(t("PhienBanMon").c.maPhienBan.in_(self.versions))
            )
            if extra_dishes:
                c.execute(t("MonAn").delete().where(t("MonAn").c.maMon.in_(extra_dishes)))
            for name, key in [
                ("MonAn", "maMon"),
                ("NguyenLieuDonVi", "maNguyenLieu"),
                ("NguyenLieu", "maNguyenLieu"),
                ("DungCu", "maDungCu"),
                ("NhomNguyenLieu", "maNhom"),
            ]:
                value = self.ids.get("NguyenLieu" if name == "NguyenLieuDonVi" else name)
                if value is not None:
                    c.execute(t(name).delete().where(t(name).c[key] == value))
            c.execute(
                t("DonVi")
                .delete()
                .where(
                    t("DonVi").c.maDonVi.in_(
                        [x for x in [self.ids.get("gram"), self.ids.get("kg")] if x is not None]
                    )
                )
            )
            c.execute(t("TaiKhoan").delete().where(t("TaiKhoan").c.maTaiKhoan.in_(self.accounts)))
