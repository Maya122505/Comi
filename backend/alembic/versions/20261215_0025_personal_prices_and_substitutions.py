"""Add personal ingredient prices, regional price multiplier, and ingredient substitution groups:
- HoSoAnUong.heSoGiaKhuVuc: regional/market price multiplier (0.50..2.00, default 1.00)
- GiaNguyenLieuCaNhan: per-student personal ingredient price override (takes precedence over reference price)
- NguyenLieu.nhomThayThe: substitution group key for equivalent ingredient suggestions
"""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development

revision = "20261215_0025"
down_revision = "20261214_0024"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")

    op.add_column(
        "HoSoAnUong",
        sa.Column(
            "heSoGiaKhuVuc",
            sa.Numeric(4, 2),
            nullable=False,
            server_default="1.00",
        ),
        schema="dbo",
    )
    op.create_check_constraint(
        "CK_HoSoAnUong_heSoGiaKhuVuc",
        "HoSoAnUong",
        "heSoGiaKhuVuc >= 0.50 AND heSoGiaKhuVuc <= 2.00",
        schema="dbo",
    )

    op.add_column(
        "NguyenLieu",
        sa.Column("nhomThayThe", sa.Unicode(50), nullable=True),
        schema="dbo",
    )
    op.create_index(
        "IX_NguyenLieu_nhomThayThe",
        "NguyenLieu",
        ["nhomThayThe"],
        schema="dbo",
    )

    op.create_table(
        "GiaNguyenLieuCaNhan",
        sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
        sa.Column(
            "maNguyenLieu",
            sa.String(21, collation="Latin1_General_100_BIN2"),
            nullable=False,
        ),
        sa.Column("giaCaNhan", sa.Numeric(18, 0), nullable=False),
        sa.Column(
            "ngayCapNhat",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("SYSUTCDATETIME()"),
        ),
        sa.PrimaryKeyConstraint("maTaiKhoan", "maNguyenLieu", name="PK_GiaNguyenLieuCaNhan"),
        sa.ForeignKeyConstraint(
            ["maTaiKhoan"],
            ["dbo.TaiKhoan.maTaiKhoan"],
            name="FK_GiaNguyenLieuCaNhan_TaiKhoan",
        ),
        sa.ForeignKeyConstraint(
            ["maNguyenLieu"],
            ["dbo.NguyenLieu.maNguyenLieu"],
            name="FK_GiaNguyenLieuCaNhan_NguyenLieu",
        ),
        sa.CheckConstraint("giaCaNhan >= 0", name="CK_GiaNguyenLieuCaNhan_giaCaNhan"),
        schema="dbo",
    )


def downgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")

    op.drop_table("GiaNguyenLieuCaNhan", schema="dbo")
    op.drop_index("IX_NguyenLieu_nhomThayThe", table_name="NguyenLieu", schema="dbo")
    op.drop_column("NguyenLieu", "nhomThayThe", schema="dbo")
    op.drop_constraint("CK_HoSoAnUong_heSoGiaKhuVuc", "HoSoAnUong", type_="check", schema="dbo")
    for df_name in cn.exec_driver_sql(
        "SELECT dc.name FROM sys.default_constraints dc "
        "JOIN sys.columns c ON dc.parent_object_id = c.object_id AND dc.parent_column_id = c.column_id "
        "WHERE dc.parent_object_id = OBJECT_ID('dbo.HoSoAnUong') AND c.name = 'heSoGiaKhuVuc'"
    ).scalars().all():
        cn.exec_driver_sql(f"ALTER TABLE dbo.HoSoAnUong DROP CONSTRAINT [{df_name}]")
    op.drop_column("HoSoAnUong", "heSoGiaKhuVuc", schema="dbo")
