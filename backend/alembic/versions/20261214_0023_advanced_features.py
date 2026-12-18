"""Add tables and columns for advanced features:
- HoSoAnUong: mucTieuDinhDuong, mucTieuCaloNgay (BMI/TDEE & nutrition target)
- TuLanhSinhVien: hanSuDung (expiry tracking)
- MonKhongThich: dish blacklist
- DanhGiaMonAn: dish ratings, comments & photos
- NhomPhongTro, ThanhVienPhongTro, ChiTieuChung: shared roommate workspace & expense splitting
"""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development

revision = "20261214_0023"
down_revision = "20261214_0022"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")

    # 1. HoSoAnUong nutrition target
    op.add_column(
        "HoSoAnUong",
        sa.Column("mucTieuDinhDuong", sa.Unicode(40), nullable=True),
        schema="dbo",
    )
    op.add_column(
        "HoSoAnUong",
        sa.Column("mucTieuCaloNgay", sa.Integer(), nullable=True),
        schema="dbo",
    )
    op.create_check_constraint(
        "CK_HoSoAnUong_mucTieuDinhDuong",
        "HoSoAnUong",
        "mucTieuDinhDuong IS NULL OR mucTieuDinhDuong IN (N'GIAM_CAN', N'TANG_CAN', N'CAN_BANG', N'HEALTHY')",
        schema="dbo",
    )
    op.create_check_constraint(
        "CK_HoSoAnUong_mucTieuCaloNgay",
        "HoSoAnUong",
        "mucTieuCaloNgay IS NULL OR (mucTieuCaloNgay BETWEEN 800 AND 6000)",
        schema="dbo",
    )

    # 2. TuLanhSinhVien expiry date
    op.add_column(
        "TuLanhSinhVien",
        sa.Column("hanSuDung", sa.Date(), nullable=True),
        schema="dbo",
    )

    # 3. MonKhongThich (dish blacklist)
    op.create_table(
        "MonKhongThich",
        sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
        sa.Column("maMon", sa.BigInteger(), nullable=False),
        sa.Column(
            "ngayTao", sa.DateTime(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")
        ),
        sa.PrimaryKeyConstraint("maTaiKhoan", "maMon", name="PK_MonKhongThich"),
        sa.ForeignKeyConstraint(
            ["maTaiKhoan"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_MonKhongThich_TaiKhoan"
        ),
        sa.ForeignKeyConstraint(
            ["maMon"], ["dbo.MonAn.maMon"], name="FK_MonKhongThich_MonAn"
        ),
        schema="dbo",
    )

    # 4. DanhGiaMonAn (dish community ratings & photos)
    op.create_table(
        "DanhGiaMonAn",
        sa.Column("maDanhGiaMon", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("maMon", sa.BigInteger(), nullable=False),
        sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
        sa.Column("soSao", sa.SmallInteger(), nullable=False),
        sa.Column("binhLuan", sa.Unicode(1000), nullable=True),
        sa.Column("duongDanAnh", sa.Unicode(500), nullable=True),
        sa.Column(
            "ngayCapNhat",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("SYSUTCDATETIME()"),
        ),
        sa.ForeignKeyConstraint(["maMon"], ["dbo.MonAn.maMon"], name="FK_DanhGiaMonAn_MonAn"),
        sa.ForeignKeyConstraint(
            ["maTaiKhoan"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_DanhGiaMonAn_TaiKhoan"
        ),
        sa.UniqueConstraint("maMon", "maTaiKhoan", name="UQ_DanhGiaMonAn_Mon_TaiKhoan"),
        sa.CheckConstraint("soSao BETWEEN 1 AND 5", name="CK_DanhGiaMonAn_soSao"),
        schema="dbo",
    )

    # 5. Shared roommate workspace tables
    op.create_table(
        "NhomPhongTro",
        sa.Column("maPhong", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("tenPhong", sa.Unicode(120), nullable=False),
        sa.Column("maMoi", sa.String(16), nullable=False),
        sa.Column("maTruongPhong", sa.BigInteger(), nullable=False),
        sa.Column(
            "ngayTao", sa.DateTime(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")
        ),
        sa.ForeignKeyConstraint(
            ["maTruongPhong"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_NhomPhongTro_TruongPhong"
        ),
        sa.UniqueConstraint("maMoi", name="UQ_NhomPhongTro_maMoi"),
        schema="dbo",
    )
    op.create_table(
        "ThanhVienPhongTro",
        sa.Column("maPhong", sa.BigInteger(), nullable=False),
        sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
        sa.Column(
            "ngayThamGia",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("SYSUTCDATETIME()"),
        ),
        sa.PrimaryKeyConstraint("maPhong", "maTaiKhoan", name="PK_ThanhVienPhongTro"),
        sa.ForeignKeyConstraint(
            ["maPhong"],
            ["dbo.NhomPhongTro.maPhong"],
            ondelete="CASCADE",
            name="FK_ThanhVienPhongTro_Phong",
        ),
        sa.ForeignKeyConstraint(
            ["maTaiKhoan"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_ThanhVienPhongTro_TaiKhoan"
        ),
        schema="dbo",
    )
    op.create_table(
        "ChiTieuChung",
        sa.Column("maChiTieu", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("maPhong", sa.BigInteger(), nullable=False),
        sa.Column("maNguoiChi", sa.BigInteger(), nullable=False),
        sa.Column("moTa", sa.Unicode(200), nullable=False),
        sa.Column("soTien", sa.Numeric(18, 0), nullable=False),
        sa.Column(
            "ngayChi", sa.DateTime(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")
        ),
        sa.ForeignKeyConstraint(
            ["maPhong"],
            ["dbo.NhomPhongTro.maPhong"],
            ondelete="CASCADE",
            name="FK_ChiTieuChung_Phong",
        ),
        sa.ForeignKeyConstraint(
            ["maNguoiChi"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_ChiTieuChung_NguoiChi"
        ),
        sa.CheckConstraint("soTien > 0", name="CK_ChiTieuChung_soTien"),
        schema="dbo",
    )


def downgrade():
    raise RuntimeError("Advanced features migration requires reviewed data-preserving rollback.")
