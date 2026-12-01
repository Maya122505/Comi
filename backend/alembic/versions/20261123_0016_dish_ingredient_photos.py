"""Store dish and ingredient photos in database directly."""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development

revision = "20261123_0016"
down_revision = "20261114_0015"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    if (
        op.get_bind().exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development"
        or not op.get_context().config.attributes.get("photos_migration_verified")
    ):
        raise RuntimeError("Guarded development deployment only")

    op.add_column(
        "PhienBanMon",
        sa.Column("duongDanAnh", sa.Unicode(500), nullable=True),
        schema="dbo",
    )
    op.add_column(
        "DeXuatMon",
        sa.Column("duongDanAnh", sa.Unicode(500), nullable=True),
        schema="dbo",
    )
    op.add_column(
        "NguyenLieu",
        sa.Column("duongDanAnh", sa.Unicode(500), nullable=True),
        schema="dbo",
    )


def downgrade():
    require_development()
    op.drop_column("NguyenLieu", "duongDanAnh", schema="dbo")
    op.drop_column("DeXuatMon", "duongDanAnh", schema="dbo")
    op.drop_column("PhienBanMon", "duongDanAnh", schema="dbo")
