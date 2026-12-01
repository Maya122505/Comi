"""Explicit date overrides for recurring lunar vegetarian defaults."""

from alembic import op

from backend.app.development_db import require_development

revision = "20261106_0011"
down_revision = "20261106_0010"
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
    if not op.get_context().config.attributes.get("lunar_backup_verified"):
        raise RuntimeError("Use guarded lunar deploy after verified backup")
    op.execute(
        "ALTER TABLE dbo.NgayAnChay ADD anChay bit NOT NULL CONSTRAINT DF_NgayAnChay_anChay DEFAULT (1) WITH VALUES"
    )


def downgrade():
    raise RuntimeError("No automatic downgrade; reviewed recovery required")
