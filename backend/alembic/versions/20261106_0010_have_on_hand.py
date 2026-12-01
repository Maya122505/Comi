"""Approved whole-batch ingredient availability; development only."""

from alembic import op

from backend.app.development_db import require_development

revision = "20261106_0010"
down_revision = "20261105_0009"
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
    if not op.get_context().config.attributes.get("availability_backup_verified"):
        raise RuntimeError("Use verified backup/guarded deployment")
    op.execute(
        "ALTER TABLE dbo.NguyenLieuDot ADD daCoSan bit NOT NULL CONSTRAINT DF_NguyenLieuDot_daCoSan DEFAULT (0) WITH VALUES"
    )
    op.execute(
        "ALTER TABLE dbo.NguyenLieuDot WITH CHECK ADD CONSTRAINT CK_NguyenLieuDot_purchase_availability CHECK (NOT (daMua=1 AND daCoSan=1))"
    )


def downgrade():
    raise RuntimeError("No automatic downgrade; reviewed recovery required")
