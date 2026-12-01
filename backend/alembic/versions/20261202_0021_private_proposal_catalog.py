"""Allow private RIENG_TU ingredients and tools created from student proposals."""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development

revision = "20261202_0021"
down_revision = "20261201_0020"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")

    # 1. NguyenLieu: add maDeXuatNguon, allow trangThai='RIENG_TU', filter UQ_NguyenLieu_1 to public/retired rows
    op.add_column("NguyenLieu", sa.Column("maDeXuatNguon", sa.BigInteger(), nullable=True), schema="dbo")
    op.create_foreign_key(
        "FK_NguyenLieu_maDeXuatNguon",
        "NguyenLieu",
        "DeXuatMon",
        ["maDeXuatNguon"],
        ["maDeXuat"],
        source_schema="dbo",
        referent_schema="dbo",
    )
    op.drop_constraint("CK_NguyenLieu_1", "NguyenLieu", schema="dbo", type_="check")
    op.create_check_constraint(
        "CK_NguyenLieu_1",
        "NguyenLieu",
        "(giaThamChieu IS NULL OR giaThamChieu > 0) AND trangThai IN (N'DANG_SU_DUNG', N'NGUNG_SU_DUNG', N'RIENG_TU')",
        schema="dbo",
    )
    op.create_check_constraint(
        "CK_NguyenLieu_Source",
        "NguyenLieu",
        "(trangThai = N'RIENG_TU' AND maDeXuatNguon IS NOT NULL) OR trangThai <> N'RIENG_TU'",
        schema="dbo",
    )
    op.drop_constraint("UQ_NguyenLieu_1", "NguyenLieu", schema="dbo", type_="unique")
    op.create_index(
        "UQ_NguyenLieu_1",
        "NguyenLieu",
        ["tenNguyenLieu"],
        unique=True,
        schema="dbo",
        mssql_where=sa.text("trangThai <> N'RIENG_TU'"),
    )

    # 2. DungCu: add maDeXuatNguon, enforce trangThai IN ('DANG_SU_DUNG', 'NGUNG_SU_DUNG', 'RIENG_TU')
    op.add_column("DungCu", sa.Column("maDeXuatNguon", sa.BigInteger(), nullable=True), schema="dbo")
    op.create_foreign_key(
        "FK_DungCu_maDeXuatNguon",
        "DungCu",
        "DeXuatMon",
        ["maDeXuatNguon"],
        ["maDeXuat"],
        source_schema="dbo",
        referent_schema="dbo",
    )
    op.create_check_constraint(
        "CK_DungCu_TrangThai",
        "DungCu",
        "trangThai IN (N'DANG_SU_DUNG', N'NGUNG_SU_DUNG', N'RIENG_TU')",
        schema="dbo",
    )
    op.create_check_constraint(
        "CK_DungCu_Source",
        "DungCu",
        "(trangThai = N'RIENG_TU' AND maDeXuatNguon IS NOT NULL) OR trangThai <> N'RIENG_TU'",
        schema="dbo",
    )


def downgrade():
    raise RuntimeError("Private catalog migration requires reviewed data-preserving rollback.")
