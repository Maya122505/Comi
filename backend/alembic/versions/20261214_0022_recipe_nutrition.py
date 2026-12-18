"""Add optional nutrition & calorie fields to PhienBanMon and DeXuatMon."""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development

revision = "20261214_0022"
down_revision = "20261202_0021"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")

    for table in ("PhienBanMon", "DeXuatMon"):
        op.add_column(table, sa.Column("calo", sa.Integer(), nullable=True), schema="dbo")
        op.add_column(table, sa.Column("dam", sa.Numeric(8, 1), nullable=True), schema="dbo")
        op.add_column(table, sa.Column("tinhBot", sa.Numeric(8, 1), nullable=True), schema="dbo")
        op.add_column(table, sa.Column("chatBeo", sa.Numeric(8, 1), nullable=True), schema="dbo")
        op.add_column(
            table, sa.Column("mucTieuDinhDuong", sa.Unicode(40), nullable=True), schema="dbo"
        )
        for col in ("calo", "dam", "tinhBot", "chatBeo"):
            op.create_check_constraint(
                f"CK_{table}_{col}",
                table,
                f"{col} IS NULL OR {col} >= 0",
                schema="dbo",
            )
        op.create_check_constraint(
            f"CK_{table}_mucTieuDinhDuong",
            table,
            "mucTieuDinhDuong IS NULL OR mucTieuDinhDuong IN (N'GIAM_CAN', N'TANG_CAN', N'CAN_BANG', N'HEALTHY')",
            schema="dbo",
        )


def downgrade():
    raise RuntimeError("Nutrition migration requires reviewed data-preserving rollback.")
