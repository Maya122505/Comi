"""Store student-proposed tools without publishing them to the catalog."""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development

revision = "20261114_0015"
down_revision = "20261107_0014"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    if (
        op.get_bind().exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development"
        or not op.get_context().config.attributes.get("proposed_tools_backup_verified")
    ):
        raise RuntimeError("Guarded development deployment only")
    op.create_table(
        "DeXuatDungCuMoi",
        sa.Column("maDeXuat", sa.BigInteger(), nullable=False),
        sa.Column("tenDungCu", sa.Unicode(200, collation="Latin1_General_100_BIN2"), nullable=False),
        sa.PrimaryKeyConstraint("maDeXuat", "tenDungCu", name="PK_DeXuatDungCuMoi"),
        sa.ForeignKeyConstraint(
            ["maDeXuat"], ["dbo.DeXuatMon.maDeXuat"], name="FK_DeXuatDungCuMoi_DeXuatMon"
        ),
        sa.CheckConstraint("LEN(TRIM(tenDungCu)) > 0", name="CK_DeXuatDungCuMoi_Ten"),
        schema="dbo",
    )


def downgrade():
    raise RuntimeError("Downgrade would remove submitted tool names")
