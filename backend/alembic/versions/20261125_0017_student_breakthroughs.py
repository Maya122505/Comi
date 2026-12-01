"""Add student breakthroughs tables and columns (BuaAn.heSoNauGop, BuaAnNgoai, BuaDungLai)."""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development

revision = "20261125_0017"
down_revision = "20261123_0016"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    if op.get_bind().exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")

    op.add_column(
        "BuaAn",
        sa.Column("heSoNauGop", sa.Integer(), nullable=False, server_default="1"),
        schema="dbo",
    )
    op.create_check_constraint(
        "CK_BuaAn_heSoNauGop",
        "BuaAn",
        "heSoNauGop BETWEEN 1 AND 4",
        schema="dbo",
    )

    op.create_table(
        "BuaAnNgoai",
        sa.Column("maBuaAnNgoai", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "maTaiKhoan",
            sa.BigInteger(),
            sa.ForeignKey("dbo.TaiKhoan.maTaiKhoan"),
            nullable=False,
        ),
        sa.Column("ngayAn", sa.Date(), nullable=False),
        sa.Column("loaiBua", sa.Unicode(10), nullable=False),
        sa.Column("chiPhi", sa.Numeric(18, 0), nullable=False),
        sa.Column("ghiChu", sa.Unicode(120), nullable=True),
        sa.CheckConstraint("loaiBua IN ('SANG', 'TRUA', 'TOI')", name="CK_BuaAnNgoai_loaiBua"),
        sa.CheckConstraint("chiPhi >= 0", name="CK_BuaAnNgoai_chiPhi"),
        sa.UniqueConstraint(
            "maTaiKhoan", "ngayAn", "loaiBua", name="UQ_BuaAnNgoai_TaiKhoan_Ngay_Bua"
        ),
        schema="dbo",
    )

    op.create_table(
        "BuaDungLai",
        sa.Column("maBuaDungLai", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "maTaiKhoan",
            sa.BigInteger(),
            sa.ForeignKey("dbo.TaiKhoan.maTaiKhoan"),
            nullable=False,
        ),
        sa.Column(
            "maBuaAnNguon",
            sa.BigInteger(),
            sa.ForeignKey("dbo.BuaAn.maBuaAn", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ngayAn", sa.Date(), nullable=False),
        sa.Column("loaiBua", sa.Unicode(10), nullable=False),
        sa.CheckConstraint("loaiBua IN ('TRUA', 'TOI')", name="CK_BuaDungLai_loaiBua"),
        sa.UniqueConstraint(
            "maTaiKhoan", "ngayAn", "loaiBua", name="UQ_BuaDungLai_TaiKhoan_Ngay_Bua"
        ),
        schema="dbo",
    )


def downgrade():
    require_development()
    op.drop_table("BuaDungLai", schema="dbo")
    op.drop_table("BuaAnNgoai", schema="dbo")
    op.drop_constraint("CK_BuaAn_heSoNauGop", "BuaAn", type_="check", schema="dbo")
    op.drop_column("BuaAn", "heSoNauGop", schema="dbo")
