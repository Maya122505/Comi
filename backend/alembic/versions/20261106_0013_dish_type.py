"""Approved one principal dish type per recipe version; old versions stay NULL."""

from alembic import op

from backend.app.development_db import require_development

revision = "20261106_0013"
down_revision = "20261106_0012"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() not in {
        "Comi_Development",
        "MamPlan_Lean_Rehearsal_02",
    }:
        raise RuntimeError("Development targets only")
    if not op.get_context().config.attributes.get("dish_types_backup_verified"):
        raise RuntimeError("Use guarded dish-type deployment")
    op.execute("ALTER TABLE dbo.PhienBanMon ADD loaiMon nvarchar(30) NULL")
    op.execute(
        "ALTER TABLE dbo.PhienBanMon WITH CHECK ADD CONSTRAINT CK_PhienBanMon_loaiMon CHECK (loaiMon IS NULL OR loaiMon IN (N'CANH',N'KHO',N'XAO',N'CHIEN_RAN',N'LUOC_HAP',N'MON_NUOC',N'MON_TINH_BOT',N'KHAC'))"
    )


def downgrade():
    raise RuntimeError("No automatic downgrade")
