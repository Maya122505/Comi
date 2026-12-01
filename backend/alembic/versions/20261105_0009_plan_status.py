"""Confirmed-only plans: remove status and enforce one plan/account/week."""

from alembic import op

from backend.app.development_db import require_development

revision = "20261105_0009"
down_revision = "20261105_0008"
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
    if not op.get_context().config.attributes.get("plan_status_backup_verified"):
        raise RuntimeError("Use guarded plan-status deploy after verified backup")
    if cn.exec_driver_sql(
        "SELECT COUNT(*) FROM dbo.ThucDon WHERE trangThai<>N'DA_XAC_NHAN'"
    ).scalar_one():
        raise RuntimeError("Unapproved plan states exist; stop for review")
    if cn.exec_driver_sql(
        "SELECT COUNT(*) FROM (SELECT maTaiKhoan,ngayBatDauTuan FROM dbo.ThucDon GROUP BY maTaiKhoan,ngayBatDauTuan HAVING COUNT(*)>1) d"
    ).scalar_one():
        raise RuntimeError("Duplicate account/week; never delete or merge automatically")
    op.drop_index("UQ_ThucDon_1", table_name="ThucDon", schema="dbo")
    op.drop_column("ThucDon", "trangThai", schema="dbo")
    op.create_unique_constraint(
        "UQ_ThucDon_1", "ThucDon", ["maTaiKhoan", "ngayBatDauTuan"], schema="dbo"
    )


def downgrade():
    raise RuntimeError("No automatic downgrade; use reviewed backup recovery")
