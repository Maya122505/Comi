"""Add TuLanhSinhVien (pantry inventory) and MonYeuThich (favorite dishes)."""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development

revision = "20261127_0018"
down_revision = "20261125_0017"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    if op.get_bind().exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")

    op.create_table(
        "TuLanhSinhVien",
        sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
        sa.Column("maNguyenLieu", sa.String(21, collation="Latin1_General_100_BIN2"), nullable=False),
        sa.Column("soLuong", sa.Numeric(18, 3), nullable=True),
        sa.Column("maDonVi", sa.BigInteger(), nullable=True),
        sa.Column("ghiChu", sa.Unicode(120), nullable=True),
        sa.Column(
            "ngayCapNhat",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("SYSUTCDATETIME()"),
        ),
        sa.PrimaryKeyConstraint("maTaiKhoan", "maNguyenLieu", name="PK_TuLanhSinhVien"),
        sa.ForeignKeyConstraint(["maTaiKhoan"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_TuLanhSinhVien_TaiKhoan"),
        sa.ForeignKeyConstraint(["maNguyenLieu"], ["dbo.NguyenLieu.maNguyenLieu"], name="FK_TuLanhSinhVien_NguyenLieu"),
        sa.ForeignKeyConstraint(["maDonVi"], ["dbo.DonVi.maDonVi"], name="FK_TuLanhSinhVien_DonVi"),
        sa.CheckConstraint("soLuong IS NULL OR soLuong > 0", name="CK_TuLanhSinhVien_soLuong"),
        schema="dbo",
    )

    op.create_table(
        "MonYeuThich",
        sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
        sa.Column("maMon", sa.BigInteger(), nullable=False),
        sa.Column(
            "ngayTao",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("SYSUTCDATETIME()"),
        ),
        sa.PrimaryKeyConstraint("maTaiKhoan", "maMon", name="PK_MonYeuThich"),
        sa.ForeignKeyConstraint(["maTaiKhoan"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_MonYeuThich_TaiKhoan"),
        sa.ForeignKeyConstraint(["maMon"], ["dbo.MonAn.maMon"], name="FK_MonYeuThich_MonAn"),
        schema="dbo",
    )


def downgrade():
    require_development()
    op.drop_table("MonYeuThich", schema="dbo")
    op.drop_table("TuLanhSinhVien", schema="dbo")
