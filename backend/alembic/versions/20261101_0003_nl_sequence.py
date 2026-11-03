"""NL code phase one: commit sequence before allocating/backfilling numbers."""

from alembic import op

from backend.app.development_db import require_development

revision = "20261101_0003"
down_revision = "20261031_0002"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() not in {
        "MamPlan_Development",
        "MamPlan_PatchA_Rehearsal",
    }:
        raise RuntimeError("Authorized NL targets only")
    if (
        cn.exec_driver_sql("SELECT OBJECT_ID(N'dbo.Seq_NguyenLieuBusinessCode')").scalar_one()
        is not None
    ):
        raise RuntimeError("Untracked sequence; no adoption/reset")
    cn.exec_driver_sql(
        "CREATE SEQUENCE dbo.Seq_NguyenLieuBusinessCode AS BIGINT START WITH 1 INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 NO CYCLE CACHE"
    )


def downgrade():
    raise RuntimeError("Never drop/reset business sequence; explicit recovery review required")
