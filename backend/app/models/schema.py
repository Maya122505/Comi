"""SQLAlchemy schema builder for the approved RC1 manifest (no implicit DDL)."""

import json
import re
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.dialects import mssql
from sqlalchemy.orm import registry

from backend.app.models.business_code import allocate_code

# Ordinary indexes explicitly described in RC1 notes/R05; no added business columns.
ORDINARY_INDEXES = {
    "PhienDangNhap": [("maTaiKhoan",), ("thoiDiemHetHan",)],
    "YeuThich": [("maMon",)],
    "BuaTrongDot": [("maDotMua",)],
    "DeXuatMon": [("maMonSauDuyet",)],
    "ThongBao": [("maTaiKhoan", "daDoc", "ngayTao")],
}


def datatype(spec, collation=None):
    match = re.fullmatch(r"(\w+)(?:\(([^)]+)\))?", spec)
    name, args = match.groups()
    if name in ("VARCHAR", "NVARCHAR"):
        length = None if args == "MAX" else int(args)
        return getattr(mssql, name)(length, collation=collation)
    if name == "DECIMAL":
        return sa.Numeric(*map(int, args.split(",")))
    if name == "DATETIME2":
        return mssql.DATETIME2(precision=int(args))
    return {"BIGINT": sa.BigInteger, "INT": sa.Integer, "DATE": sa.Date, "BIT": mssql.BIT}[name]()


TRANSITIVE_FKS_OMITTED = {
    ("NguyenLieu", "maDonViChuan"),
    ("NguyenLieu", "maDonViTinhGia"),
    ("CongThucNguyenLieu", "maDonVi"),
    ("NguyenLieuKeHoach", "maNguyenLieu"),
    ("DeXuatMon", "maPhienBanSauDuyet"),
    ("ThongBao", "maTaiKhoan"),
}
TRANSITIVE_FKC_OMITTED = {("BuaAn", "DotMua"), ("CongThucNguyenLieu", "NguyenLieuDonVi")}


def build_metadata(manifest, ordinary_indexes=None):
    ordinary_indexes = ORDINARY_INDEXES if ordinary_indexes is None else ordinary_indexes
    metadata = sa.MetaData(schema="dbo")
    for table in manifest["tables"]:
        columns = []
        for c in table["columns"]:
            args = [c["name"], datatype(c["type"], c.get("collation_candidate"))]
            if c.get("identity"):
                args.append(sa.Identity(start=1, increment=1))
            if c["references"] and (table["name"], c["name"]) not in TRANSITIVE_FKS_OMITTED:
                parent, key = c["references"]
                args.append(
                    sa.ForeignKey(
                        f"dbo.{parent}.{key}",
                        name=f"FK_{table['name']}_{c['name']}",
                        use_alter=(table["name"] == "MonAn" and c["name"] == "maDeXuatNguon"),
                        ondelete="NO ACTION",
                        onupdate="NO ACTION",
                    )
                )
            default = (
                sa.DefaultClause(sa.text(c["default_candidate"]))
                if "default_candidate" in c
                else None
            )
            columns.append(
                sa.Column(
                    *args,
                    nullable=c["nullable"],
                    primary_key=c["primary_key"],
                    autoincrement=bool(c.get("identity")),
                    server_default=default,
                )
            )
        obj = sa.Table(table["name"], metadata, *columns)
        obj.primary_key.name = "PK_" + table["name"]
        # Nonfiltered UNIQUE constraints supply candidate keys for composite FKs.
        for i, unique in enumerate(table.get("unique_indexes_candidate", []), 1):
            name = f"UQ_{table['name']}_{i}"
            if unique["filter"]:
                sa.Index(
                    name,
                    *(obj.c[k] for k in unique["columns"]),
                    unique=True,
                    mssql_where=sa.text(unique["filter"]),
                )
            else:
                obj.append_constraint(sa.UniqueConstraint(*unique["columns"], name=name))
        for ck in table.get("check_constraints_candidate", []):
            obj.append_constraint(sa.CheckConstraint(ck["predicate"], name=ck["name"]))
        for i, fk in enumerate(table.get("composite_foreign_keys_candidate", []), 1):
            if (table["name"], fk["target_table"]) in TRANSITIVE_FKC_OMITTED:
                continue
            obj.append_constraint(
                sa.ForeignKeyConstraint(
                    fk["columns"],
                    [f"dbo.{fk['target_table']}.{key}" for key in fk["target_columns"]],
                    name=f"FKC_{table['name']}_{i}",
                    ondelete="NO ACTION",
                    onupdate="NO ACTION",
                )
            )
        for i, keys in enumerate(ordinary_indexes.get(table["name"], []), 1):
            sa.Index(f"IX_{table['name']}_{i}", *(obj.c[k] for k in keys))
    return metadata


manifest = json.loads(Path(__file__).with_name("rc1.json").read_text(encoding="utf8"))

lean_manifest = json.loads(Path(__file__).with_name("lean0014.json").read_text(encoding="utf8"))
metadata = build_metadata(
    lean_manifest,
    ordinary_indexes={
        "BuaAn": [("maDotMua",)],
        "MonTrongBua": [("maPhienBan",)],
        "CongThucNguyenLieu": [("maNguyenLieu",)],
        "ThongBao": [("maTaiKhoan", "daDoc")],
        "DeXuatMon": [("maNguoiGui",), ("trangThaiDuyet",)],
    },
)
metadata.tables["dbo.NguyenLieu"].c.maNguyenLieu.default = sa.ColumnDefault(allocate_code)
sa.Table(
    "DeXuatDungCuMoi", metadata,
    sa.Column("maDeXuat", sa.BigInteger()),
    sa.Column("tenDungCu", sa.Unicode(200, collation="Latin1_General_100_BIN2")),
    sa.PrimaryKeyConstraint("maDeXuat", "tenDungCu", name="PK_DeXuatDungCuMoi"),
    sa.ForeignKeyConstraint(
        ["maDeXuat"], ["dbo.DeXuatMon.maDeXuat"], name="FK_DeXuatDungCuMoi_DeXuatMon"
    ),
    sa.CheckConstraint("LEN(TRIM(tenDungCu)) > 0", name="CK_DeXuatDungCuMoi_Ten"),
    schema="dbo",
)
metadata.tables["dbo.BuaAn"].append_column(
    sa.Column("heSoNauGop", sa.Integer(), nullable=False, server_default="1")
)
metadata.tables["dbo.BuaAn"].append_constraint(
    sa.CheckConstraint("heSoNauGop BETWEEN 1 AND 4", name="CK_BuaAn_heSoNauGop")
)
sa.Table(
    "BuaAnNgoai", metadata,
    sa.Column("maBuaAnNgoai", sa.BigInteger(), primary_key=True, autoincrement=True),
    sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
    sa.Column("ngayAn", sa.Date(), nullable=False),
    sa.Column("loaiBua", sa.Unicode(10), nullable=False),
    sa.Column("chiPhi", sa.Numeric(18, 0), nullable=False),
    sa.Column("ghiChu", sa.Unicode(120), nullable=True),
    sa.ForeignKeyConstraint(
        ["maTaiKhoan"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_BuaAnNgoai_TaiKhoan"
    ),
    sa.CheckConstraint("loaiBua IN ('SANG', 'TRUA', 'TOI')", name="CK_BuaAnNgoai_loaiBua"),
    sa.CheckConstraint("chiPhi >= 0", name="CK_BuaAnNgoai_chiPhi"),
    sa.UniqueConstraint("maTaiKhoan", "ngayAn", "loaiBua", name="UQ_BuaAnNgoai_TaiKhoan_Ngay_Bua"),
    schema="dbo",
)
sa.Table(
    "BuaDungLai", metadata,
    sa.Column("maBuaDungLai", sa.BigInteger(), primary_key=True, autoincrement=True),
    sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
    sa.Column("maBuaAnNguon", sa.BigInteger(), nullable=False),
    sa.Column("ngayAn", sa.Date(), nullable=False),
    sa.Column("loaiBua", sa.Unicode(10), nullable=False),
    sa.ForeignKeyConstraint(
        ["maBuaAnNguon"], ["dbo.BuaAn.maBuaAn"], ondelete="CASCADE", name="FK_BuaDungLai_BuaAn"
    ),
    sa.CheckConstraint("loaiBua IN ('TRUA', 'TOI')", name="CK_BuaDungLai_loaiBua"),
    sa.UniqueConstraint("maTaiKhoan", "ngayAn", "loaiBua", name="UQ_BuaDungLai_TaiKhoan_Ngay_Bua"),
    schema="dbo",
)
sa.Table(
    "TuLanhSinhVien", metadata,
    sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
    sa.Column("maNguyenLieu", sa.String(21, collation="Latin1_General_100_BIN2"), nullable=False),
    sa.Column("soLuong", sa.Numeric(18, 3), nullable=True),
    sa.Column("maDonVi", sa.BigInteger(), nullable=True),
    sa.Column("ghiChu", sa.Unicode(120), nullable=True),
    sa.Column("ngayCapNhat", sa.DateTime(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
    sa.PrimaryKeyConstraint("maTaiKhoan", "maNguyenLieu", name="PK_TuLanhSinhVien"),
    sa.ForeignKeyConstraint(["maTaiKhoan"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_TuLanhSinhVien_TaiKhoan"),
    sa.ForeignKeyConstraint(["maNguyenLieu"], ["dbo.NguyenLieu.maNguyenLieu"], name="FK_TuLanhSinhVien_NguyenLieu"),
    sa.ForeignKeyConstraint(["maDonVi"], ["dbo.DonVi.maDonVi"], name="FK_TuLanhSinhVien_DonVi"),
    sa.CheckConstraint("soLuong IS NULL OR soLuong > 0", name="CK_TuLanhSinhVien_soLuong"),
    schema="dbo",
)
sa.Table(
    "MonYeuThich", metadata,
    sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
    sa.Column("maMon", sa.BigInteger(), nullable=False),
    sa.Column("ngayTao", sa.DateTime(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
    sa.PrimaryKeyConstraint("maTaiKhoan", "maMon", name="PK_MonYeuThich"),
    sa.ForeignKeyConstraint(["maTaiKhoan"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_MonYeuThich_TaiKhoan"),
    sa.ForeignKeyConstraint(["maMon"], ["dbo.MonAn.maMon"], name="FK_MonYeuThich_MonAn"),
    schema="dbo",
)
sa.Table(
    "DanhGiaUngDung", metadata,
    sa.Column("maTaiKhoan", sa.BigInteger(), primary_key=True, autoincrement=False),
    sa.Column("soSao", sa.SmallInteger(), nullable=False),
    sa.Column("noiDung", sa.Unicode(1000), nullable=True),
    sa.Column("ngayCapNhat", sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(
        ["maTaiKhoan"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_DanhGiaUngDung_TaiKhoan"
    ),
    sa.CheckConstraint("soSao BETWEEN 1 AND 5", name="CK_DanhGiaUngDung_soSao"),
    schema="dbo",
)
for recipe_table in ("PhienBanMon", "DeXuatMon"):
    for column in (
        sa.Column("moTaNgan", sa.UnicodeText(), nullable=True),
        sa.Column("thoiGianChuanBi", sa.Integer(), nullable=True),
        sa.Column("thoiGianNau", sa.Integer(), nullable=True),
        sa.Column("doKho", sa.Unicode(100), nullable=True),
        sa.Column("meoNau", sa.UnicodeText(), nullable=True),
    ):
        metadata.tables["dbo." + recipe_table].append_column(column)
    for name in ("thoiGianChuanBi", "thoiGianNau"):
        metadata.tables["dbo." + recipe_table].append_constraint(
            sa.CheckConstraint(f"{name} IS NULL OR {name} >= 0", name=f"CK_{recipe_table}_{name}")
        )
metadata.tables["dbo.DeXuatThanhPhan"].append_column(sa.Column("duongDanAnh", sa.Unicode(500), nullable=True))
for private_tbl in ("NguyenLieu", "DungCu"):
    tbl = metadata.tables["dbo." + private_tbl]
    tbl.append_column(sa.Column("maDeXuatNguon", sa.BigInteger(), nullable=True))
    tbl.append_constraint(
        sa.ForeignKeyConstraint(
            ["maDeXuatNguon"], ["dbo.DeXuatMon.maDeXuat"], name=f"FK_{private_tbl}_maDeXuatNguon"
        )
    )
    tbl.append_constraint(
        sa.CheckConstraint(
            "(trangThai = N'RIENG_TU' AND maDeXuatNguon IS NOT NULL) OR trangThai <> N'RIENG_TU'",
            name=f"CK_{private_tbl}_Source",
        )
    )
metadata.tables["dbo.DungCu"].append_constraint(
    sa.CheckConstraint(
        "trangThai IN (N'DANG_SU_DUNG', N'NGUNG_SU_DUNG', N'RIENG_TU')",
        name="CK_DungCu_TrangThai",
    )
)

mapper_registry = registry(metadata=metadata)
models = {}
for table in metadata.tables.values():
    cls = type(table.name, (), {"__module__": "backend.app.models"})
    mapper_registry.map_imperatively(cls, table)
    models[table.name] = cls
