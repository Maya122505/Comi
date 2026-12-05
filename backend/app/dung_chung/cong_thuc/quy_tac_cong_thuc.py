"""RC1 persistence helpers; no HTTP business workflow or extra schema."""

import unicodedata
from decimal import ROUND_HALF_UP, Decimal, localcontext

import sqlalchemy as sa

from backend.app.models import metadata


class HistoricalContentError(ValueError):
    pass


class QuyTacCongThuc:
    """Xử lý QuyTacCongThuc.

    Mỗi đối tượng dùng kết nối do router truyền vào. Router quản lý transaction;
    service không tự commit và không giữ dữ liệu của người dùng khác.
    Method static nhận dữ liệu qua tham số; method instance dùng self.ket_noi."""

    def __init__(self, ket_noi):
        self.ket_noi = ket_noi

    @staticmethod
    def chuan_hoa_ten_nguyen_lieu(gia_tri):
        gia_tri = unicodedata.normalize(
            "NFC", " ".join(unicodedata.normalize("NFC", gia_tri).split()).casefold()
        )
        if not gia_tri or len(gia_tri.encode("utf-16-le")) // 2 > 200:
            raise ValueError("Ingredient key must fit NVARCHAR(200) and cannot be empty")
        return gia_tri

    @staticmethod
    def doc_mo_ta(gia_tri):
        return "" if gia_tri is None or not gia_tri.strip() else gia_tri

    @staticmethod
    def cap_nhat_mo_ta(du_lieu_gui, old):
        return QuyTacCongThuc.doc_mo_ta(du_lieu_gui["moTa"]) if "moTa" in du_lieu_gui else old

    @staticmethod
    def tinh_tien_dong_da_chot(q, price, factor):
        if any((v is None for v in (q, price, factor))):
            raise ValueError("Incomplete source cost")
        with localcontext() as ngu_canh:
            ngu_canh.prec = 38
            q, price, factor = map(Decimal, (q, price, factor))
            if min(q, price, factor) <= 0:
                raise ValueError("Cost operands must be positive")
            gia_tri = (q / factor * price).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            if gia_tri >= Decimal("10000000000000000"):
                raise ValueError("Cost exceeds DECIMAL(18,2)")
            return gia_tri

    @staticmethod
    def cong_gop_du_lieu_da_chot(cac_dong):
        if not cac_dong:
            raise ValueError("Missing ingredient snapshots")
        bat_buoc = (
            "donGiaChot",
            "heSoQuyDoiChot",
            "maDonViTinhGiaChot",
            "kyHieuDonViTinhGiaChot",
            "soLuongChot",
            "thanhTienChot",
        )
        for dong in cac_dong:
            if any((dong.get(khoa) is None for khoa in bat_buoc)):
                raise ValueError("Incomplete snapshot")
            if (
                min((Decimal(dong[k]) for k in ("donGiaChot", "heSoQuyDoiChot", "soLuongChot")))
                <= 0
            ):
                raise ValueError("Invalid snapshot operands")
        bases = {
            (
                r["maDonViTinhGiaChot"],
                r["kyHieuDonViTinhGiaChot"],
                Decimal(r["donGiaChot"]),
                Decimal(r["heSoQuyDoiChot"]),
            )
            for r in cac_dong
        }
        return (
            Decimal(cac_dong[0]["donGiaChot"]) if len(bases) == 1 else None,
            sum((Decimal(r["thanhTienChot"]) for r in cac_dong), Decimal(0)),
        )

    def kiem_tra_quyen_sua_noi_dung(self, table_name, khoa):
        ket_noi = self.ket_noi
        table = metadata.tables["dbo." + table_name]
        pk = next(iter(table.primary_key))
        ket_noi.execute(
            sa.select(table)
            .where(pk == khoa)
            .with_hint(table, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        ).mappings().one()
        if table_name in {"PhienBanMon", "ThucDon"}:
            raise HistoricalContentError(
                "Published recipe / confirmed plan content cannot be overwritten"
            )

    def thay_phien_ban_cong_thuc(self, ma_mon_an, noi_dung, ingredient_rows, tool_ids, cac_bua_an):
        """Caller owns transaction. No commit inside; all content/links rollback together."""
        ket_noi = self.ket_noi
        mon_an, ver = (metadata.tables["dbo." + ten] for ten in ("MonAn", "PhienBanMon"))
        ket_noi.execute(
            sa.select(mon_an.c.maMon)
            .where(mon_an.c.maMon == ma_mon_an)
            .with_hint(mon_an, "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
        ).one()
        if not ingredient_rows or not tool_ids or (not cac_bua_an):
            raise ValueError("Recipe requires ingredients, tools and suitable meals")
        if (
            not noi_dung.get("tenMon", "").strip()
            or not noi_dung.get("huongDanCheBien", "").strip()
        ):
            raise ValueError("Name and instructions are mandatory")
        ket_noi.execute(
            ver.update()
            .where(ver.c.maMon == ma_mon_an, ver.c.trangThaiPhienBan == "HIEU_LUC")
            .values(trangThaiPhienBan="HET_HIEU_LUC")
        )
        du_lieu_gui = {
            k: noi_dung[k] for k in ("tenMon", "loaiChayMan", "huongDanCheBien", "ngayTao")
        }
        du_lieu_gui["loaiMon"] = noi_dung.get("loaiMon")
        du_lieu_gui["duongDanAnh"] = noi_dung.get("duongDanAnh")
        from backend.app.dung_chung.cong_thuc.noi_dung import NoiDungCongThuc

        du_lieu_gui.update(NoiDungCongThuc.cac_truong(noi_dung))
        du_lieu_gui.update(maMon=ma_mon_an, trangThaiPhienBan="HIEU_LUC")
        khoa = ket_noi.execute(ver.insert().values(**du_lieu_gui)).inserted_primary_key[0]
        for dong in ingredient_rows:
            ket_noi.execute(
                metadata.tables["dbo.CongThucNguyenLieu"].insert().values(maPhienBan=khoa, **dong)
            )
        dung_cu = metadata.tables["dbo.DungCu"]
        for tool_id in tool_ids:
            nhan = ket_noi.execute(
                sa.select(dung_cu.c.tenDungCu)
                .where(dung_cu.c.maDungCu == tool_id)
                .with_hint(dung_cu, "WITH (HOLDLOCK)", dialect_name="mssql")
            ).scalar_one()
            ket_noi.execute(
                metadata.tables["dbo.MonDungCu"]
                .insert()
                .values(maPhienBan=khoa, maDungCu=tool_id, tenDungCuChot=nhan)
            )
        for bua_an in cac_bua_an:
            ket_noi.execute(
                metadata.tables["dbo.BuaPhuHop"].insert().values(maPhienBan=khoa, loaiBua=bua_an)
            )
        return khoa
