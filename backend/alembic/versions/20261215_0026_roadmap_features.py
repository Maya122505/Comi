"""Add roadmap features:
- HoSoAnUong.doiTuongSuDung & cheDoSucKhoe: expanded user personas and health/macro modes
- DotMua.anhHoaDon: receipt photo attachment on shopping batches
- LichSuGiaNguyenLieu: ingredient reference price change history
- BaoGiaThiTruong: crowdsourced student market price reports for admin review
"""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development

revision = "20261215_0026"
down_revision = "20261215_0025"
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
            "doiTuongSuDung",
            sa.Unicode(30),
            nullable=False,
            server_default=sa.text("N'SINH_VIEN'"),
        ),
        schema="dbo",
    )
    op.add_column(
        "HoSoAnUong",
        sa.Column(
            "cheDoSucKhoe",
            sa.Unicode(30),
            nullable=False,
            server_default=sa.text("N'BINH_THUONG'"),
        ),
        schema="dbo",
    )
    op.create_check_constraint(
        "CK_HoSoAnUong_doiTuongSuDung",
        "HoSoAnUong",
        "doiTuongSuDung IN (N'SINH_VIEN', N'VAN_PHONG', N'GIA_DINH', N'TAP_GYM')",
        schema="dbo",
    )
    op.create_check_constraint(
        "CK_HoSoAnUong_cheDoSucKhoe",
        "HoSoAnUong",
        "cheDoSucKhoe IN (N'BINH_THUONG', N'IT_TINH_BOT', N'GIAU_DAM', N'IT_BEO')",
        schema="dbo",
    )

    op.add_column(
        "DotMua",
        sa.Column("anhHoaDon", sa.Unicode(500), nullable=True),
        schema="dbo",
    )

    op.create_table(
        "LichSuGiaNguyenLieu",
        sa.Column("maLichSu", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "maNguyenLieu",
            sa.String(21, collation="Latin1_General_100_BIN2"),
            nullable=False,
        ),
        sa.Column("giaCu", sa.Numeric(18, 2), nullable=True),
        sa.Column("giaMoi", sa.Numeric(18, 2), nullable=False),
        sa.Column("maNguoiSua", sa.BigInteger(), nullable=True),
        sa.Column("lyDo", sa.Unicode(200), nullable=True),
        sa.Column(
            "ngayCapNhat",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("SYSUTCDATETIME()"),
        ),
        sa.ForeignKeyConstraint(
            ["maNguyenLieu"],
            ["dbo.NguyenLieu.maNguyenLieu"],
            name="FK_LichSuGiaNL_NguyenLieu",
        ),
        sa.ForeignKeyConstraint(
            ["maNguoiSua"],
            ["dbo.TaiKhoan.maTaiKhoan"],
            name="FK_LichSuGiaNL_TaiKhoan",
        ),
        schema="dbo",
    )
    op.create_index(
        "IX_LichSuGiaNL_NL_Ngay",
        "LichSuGiaNguyenLieu",
        ["maNguyenLieu", "ngayCapNhat"],
        schema="dbo",
    )

    op.create_table(
        "BaoGiaThiTruong",
        sa.Column("maBaoGia", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
        sa.Column(
            "maNguyenLieu",
            sa.String(21, collation="Latin1_General_100_BIN2"),
            nullable=False,
        ),
        sa.Column("giaDeXuat", sa.Numeric(18, 0), nullable=False),
        sa.Column("khuVuc", sa.Unicode(120), nullable=True),
        sa.Column("ghiChu", sa.Unicode(200), nullable=True),
        sa.Column(
            "trangThai",
            sa.Unicode(20),
            nullable=False,
            server_default=sa.text("N'CHO_DUYET'"),
        ),
        sa.Column(
            "ngayTao",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("SYSUTCDATETIME()"),
        ),
        sa.Column("maNguoiDuyet", sa.BigInteger(), nullable=True),
        sa.Column("ngayDuyet", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["maTaiKhoan"],
            ["dbo.TaiKhoan.maTaiKhoan"],
            name="FK_BaoGiaTT_TaiKhoan",
        ),
        sa.ForeignKeyConstraint(
            ["maNguyenLieu"],
            ["dbo.NguyenLieu.maNguyenLieu"],
            name="FK_BaoGiaTT_NguyenLieu",
        ),
        sa.ForeignKeyConstraint(
            ["maNguoiDuyet"],
            ["dbo.TaiKhoan.maTaiKhoan"],
            name="FK_BaoGiaTT_NguoiDuyet",
        ),
        sa.CheckConstraint("giaDeXuat >= 0", name="CK_BaoGiaTT_giaDeXuat"),
        sa.CheckConstraint(
            "trangThai IN (N'CHO_DUYET', N'DA_DUYET', N'TU_CHOI')",
            name="CK_BaoGiaTT_trangThai",
        ),
        schema="dbo",
    )


def downgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")

    op.drop_table("BaoGiaThiTruong", schema="dbo")
    op.drop_index("IX_LichSuGiaNL_NL_Ngay", table_name="LichSuGiaNguyenLieu", schema="dbo")
    op.drop_table("LichSuGiaNguyenLieu", schema="dbo")
    op.drop_column("DotMua", "anhHoaDon", schema="dbo")
    op.drop_constraint("CK_HoSoAnUong_cheDoSucKhoe", "HoSoAnUong", type_="check", schema="dbo")
    op.drop_constraint("CK_HoSoAnUong_doiTuongSuDung", "HoSoAnUong", type_="check", schema="dbo")
    for col_name in ("cheDoSucKhoe", "doiTuongSuDung"):
        for df_name in cn.exec_driver_sql(
            "SELECT dc.name FROM sys.default_constraints dc "
            "JOIN sys.columns c ON dc.parent_object_id = c.object_id AND dc.parent_column_id = c.column_id "
            f"WHERE dc.parent_object_id = OBJECT_ID('dbo.HoSoAnUong') AND c.name = '{col_name}'"
        ).scalars().all():
            cn.exec_driver_sql(f"ALTER TABLE dbo.HoSoAnUong DROP CONSTRAINT [{df_name}]")
    op.drop_column("HoSoAnUong", "cheDoSucKhoe", schema="dbo")
    op.drop_column("HoSoAnUong", "doiTuongSuDung", schema="dbo")
