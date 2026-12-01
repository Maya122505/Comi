"""Approved removal of dish update timestamp; historical recipe creation dates stay."""

from alembic import op

from backend.app.development_db import require_development

revision = "20261105_0008"
down_revision = "20261104_0007"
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
    if not op.get_context().config.attributes.get("dish_timestamp_backup_verified"):
        raise RuntimeError("Use guarded timestamp deployment after verified backup")
    op.drop_column("MonAn", "ngayCapNhat", schema="dbo")


def downgrade():
    raise RuntimeError("Dropped timestamps cannot be reconstructed; use reviewed backup recovery")
