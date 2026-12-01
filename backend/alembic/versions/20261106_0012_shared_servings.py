"""Approved single profile count; historical quantities are already snapshotted."""

from alembic import op

from backend.app.development_db import require_development

revision = "20261106_0012"
down_revision = "20261106_0011"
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
    if not op.get_context().config.attributes.get("servings_backup_verified"):
        raise RuntimeError("Use guarded servings deployment after verified backup")
    op.execute(
        "ALTER TABLE dbo.HoSoAnUong ADD soNguoiAn int NOT NULL CONSTRAINT DF_HoSoAnUong_soNguoiAn DEFAULT (1) WITH VALUES"
    )
    op.execute(
        "ALTER TABLE dbo.HoSoAnUong WITH CHECK ADD CONSTRAINT CK_HoSoAnUong_soNguoiAn CHECK (soNguoiAn>=1)"
    )


def downgrade():
    raise RuntimeError("No automatic downgrade; reviewed recovery required")
