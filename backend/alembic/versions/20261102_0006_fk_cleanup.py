"""Remove exactly three covered single-column foreign keys, user approved."""

from alembic import op

from backend.app.development_db import require_development
from backend.app.models.fk_cleanup import REMOVED

revision = "20261102_0006"
down_revision = "20261102_0005"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "MamPlan_Development":
        raise RuntimeError("Development only")
    for name, table in REMOVED.items():
        op.drop_constraint(name, table, schema="dbo", type_="foreignkey")


def downgrade():
    raise RuntimeError("Separate review required; no automatic downgrade")
