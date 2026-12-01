"""Authorized private student recipes; no backfill of existing proposals."""

from alembic import op

from backend.app.development_db import require_development

revision = "20261107_0014"
down_revision = "20261106_0013"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    c = op.get_bind()
    if c.exec_driver_sql(
        "SELECT DB_NAME()"
    ).scalar_one() != "Comi_Development" or not op.get_context().config.attributes.get(
        "private_recipes_backup_verified"
    ):
        raise RuntimeError("Guarded development deployment only")
    op.execute("ALTER TABLE dbo.MonAn ADD maDeXuatNguon bigint NULL")
    op.execute("ALTER TABLE dbo.DeXuatMon ADD loaiMon nvarchar(30) NULL")
    op.execute("ALTER TABLE dbo.MonAn DROP CONSTRAINT CK_MonAn_1")
    op.execute(
        "ALTER TABLE dbo.MonAn WITH CHECK ADD CONSTRAINT CK_MonAn_1 CHECK (trangThai IN (N'CONG_KHAI',N'NGUNG_PHUC_VU',N'RIENG_TU'))"
    )
    op.execute(
        "ALTER TABLE dbo.MonAn WITH CHECK ADD CONSTRAINT CK_MonAn_PrivateSource CHECK (trangThai<>N'RIENG_TU' OR maDeXuatNguon IS NOT NULL)"
    )
    op.execute(
        "ALTER TABLE dbo.MonAn WITH CHECK ADD CONSTRAINT FK_MonAn_maDeXuatNguon FOREIGN KEY(maDeXuatNguon) REFERENCES dbo.DeXuatMon(maDeXuat)"
    )
    op.execute(
        "CREATE UNIQUE INDEX UQ_MonAn_1 ON dbo.MonAn(maDeXuatNguon) WHERE maDeXuatNguon IS NOT NULL"
    )
    op.execute(
        "ALTER TABLE dbo.DeXuatMon WITH CHECK ADD CONSTRAINT CK_DeXuatMon_LoaiMon CHECK (loaiMon IS NULL OR loaiMon IN (N'CANH',N'KHO',N'XAO',N'CHIEN_RAN',N'LUOC_HAP',N'MON_NUOC',N'MON_TINH_BOT',N'KHAC'))"
    )


def downgrade():
    raise RuntimeError("No destructive automatic downgrade")
