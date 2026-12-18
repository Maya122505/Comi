"""Add ecosystem expansion tables and columns:
- ChiTieuChung.danhMuc: categorize roommate shared expenses (food, utilities, rent/wifi, supplies, other)
- ChiTieuSinhHoat: personal monthly living expenses tracker
- TheoDoiSucKhoe: weight trend and daily water intake tracker
- ThucDonCongDong: community shared weekly meal plan templates
"""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development

revision = "20261215_0027"
down_revision = "20261215_0026"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")

    op.add_column(
        "ChiTieuChung",
        sa.Column(
            "danhMuc",
            sa.Unicode(30),
            nullable=False,
            server_default=sa.text("N'AN_UONG'"),
        ),
        schema="dbo",
    )
    op.create_check_constraint(
        "CK_ChiTieuChung_danhMuc",
        "ChiTieuChung",
        "danhMuc IN (N'AN_UONG', N'DIEN_NUOC', N'WIFI_NHA', N'DO_DUNG', N'KHAC')",
        schema="dbo",
    )

    op.create_table(
        "ChiTieuSinhHoat",
        sa.Column("maChiTieu", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
        sa.Column("danhMuc", sa.Unicode(30), nullable=False),
        sa.Column("moTa", sa.Unicode(200), nullable=False),
        sa.Column("soTien", sa.Numeric(18, 0), nullable=False),
        sa.Column("ngayChi", sa.Date(), nullable=False),
        sa.Column(
            "ngayTao",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("SYSUTCDATETIME()"),
        ),
        sa.ForeignKeyConstraint(
            ["maTaiKhoan"],
            ["dbo.TaiKhoan.maTaiKhoan"],
            name="FK_ChiTieuSH_TaiKhoan",
        ),
        sa.CheckConstraint(
            "danhMuc IN (N'DIEN_NUOC', N'TIEN_NHA', N'WIFI', N'DO_DUNG', N'DI_LAI', N'KHAC')",
            name="CK_ChiTieuSH_danhMuc",
        ),
        sa.CheckConstraint("soTien > 0", name="CK_ChiTieuSH_soTien"),
        schema="dbo",
    )
    op.create_index(
        "IX_ChiTieuSH_TK_Ngay",
        "ChiTieuSinhHoat",
        ["maTaiKhoan", "ngayChi"],
        schema="dbo",
    )

    op.create_table(
        "TheoDoiSucKhoe",
        sa.Column("maTheoDoi", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
        sa.Column("ngayGhi", sa.Date(), nullable=False),
        sa.Column("canNang", sa.Numeric(5, 1), nullable=True),
        sa.Column("soLyNuoc", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ghiChu", sa.Unicode(200), nullable=True),
        sa.ForeignKeyConstraint(
            ["maTaiKhoan"],
            ["dbo.TaiKhoan.maTaiKhoan"],
            name="FK_TheoDoiSK_TaiKhoan",
        ),
        sa.UniqueConstraint("maTaiKhoan", "ngayGhi", name="UQ_TheoDoiSK_TK_Ngay"),
        sa.CheckConstraint(
            "canNang IS NULL OR (canNang >= 25 AND canNang <= 250)",
            name="CK_TheoDoiSK_canNang",
        ),
        sa.CheckConstraint(
            "soLyNuoc >= 0 AND soLyNuoc <= 30",
            name="CK_TheoDoiSK_soLyNuoc",
        ),
        schema="dbo",
    )

    op.create_table(
        "ThucDonCongDong",
        sa.Column("maMau", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
        sa.Column("maThucDonGoc", sa.BigInteger(), nullable=False),
        sa.Column("tieuDe", sa.Unicode(150), nullable=False),
        sa.Column("moTa", sa.Unicode(400), nullable=True),
        sa.Column("mucTieu", sa.Unicode(40), nullable=True),
        sa.Column("tongDuToan", sa.Numeric(18, 0), nullable=False),
        sa.Column("soBuaNau", sa.Integer(), nullable=False),
        sa.Column("luotApDung", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "ngayTao",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("SYSUTCDATETIME()"),
        ),
        sa.ForeignKeyConstraint(
            ["maTaiKhoan"],
            ["dbo.TaiKhoan.maTaiKhoan"],
            name="FK_ThucDonCD_TaiKhoan",
        ),
        sa.ForeignKeyConstraint(
            ["maThucDonGoc"],
            ["dbo.ThucDon.maThucDon"],
            ondelete="CASCADE",
            name="FK_ThucDonCD_ThucDon",
        ),
        sa.CheckConstraint("tongDuToan >= 0", name="CK_ThucDonCD_tongDuToan"),
        sa.CheckConstraint("soBuaNau > 0", name="CK_ThucDonCD_soBuaNau"),
        schema="dbo",
    )


def downgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")

    op.drop_table("ThucDonCongDong", schema="dbo")
    op.drop_table("TheoDoiSucKhoe", schema="dbo")
    op.drop_index("IX_ChiTieuSH_TK_Ngay", table_name="ChiTieuSinhHoat", schema="dbo")
    op.drop_table("ChiTieuSinhHoat", schema="dbo")
    op.drop_constraint("CK_ChiTieuChung_danhMuc", "ChiTieuChung", type_="check", schema="dbo")
    for df_name in cn.exec_driver_sql(
        "SELECT dc.name FROM sys.default_constraints dc "
        "JOIN sys.columns c ON dc.parent_object_id = c.object_id AND dc.parent_column_id = c.column_id "
        "WHERE dc.parent_object_id = OBJECT_ID('dbo.ChiTieuChung') AND c.name = 'danhMuc'"
    ).scalars().all():
        cn.exec_driver_sql(f"ALTER TABLE dbo.ChiTieuChung DROP CONSTRAINT [{df_name}]")
    op.drop_column("ChiTieuChung", "danhMuc", schema="dbo")
