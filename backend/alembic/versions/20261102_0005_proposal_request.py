"""Durable proposal retry metadata, approved development only."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

from backend.app.development_db import require_development
from backend.app.models.proposal_idempotency import PAIR

revision = "20261102_0005"
down_revision = "20261101_0004"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() not in {
        "MamPlan_Development",
        "MamPlan_PatchA_Rehearsal",
    }:
        raise RuntimeError("Outside authorized development databases")
    if (
        cn.exec_driver_sql("SELECT COL_LENGTH(N'dbo.DeXuatMon',N'clientRequestId')").scalar_one()
        is not None
        or cn.exec_driver_sql(
            "SELECT COL_LENGTH(N'dbo.DeXuatMon',N'requestPayloadHash')"
        ).scalar_one()
        is not None
    ):
        raise RuntimeError("Unexpected existing columns; no adoption")
    op.add_column(
        "DeXuatMon",
        sa.Column("clientRequestId", mssql.UNIQUEIDENTIFIER(), nullable=True),
        schema="dbo",
    )
    op.add_column(
        "DeXuatMon", sa.Column("requestPayloadHash", sa.BINARY(32), nullable=True), schema="dbo"
    )
    op.create_check_constraint("CK_DeXuatMon_RequestPair", "DeXuatMon", PAIR, schema="dbo")
    op.create_index(
        "UX_DeXuatMon_NguoiGui_RequestKey",
        "DeXuatMon",
        ["maNguoiGui", "clientRequestId"],
        unique=True,
        schema="dbo",
        mssql_where=sa.text("clientRequestId IS NOT NULL"),
    )


def downgrade():
    raise RuntimeError("Dropping durable request receipts requires separate explicit review")
