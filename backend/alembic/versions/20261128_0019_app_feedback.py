"""Store one current application review per student account."""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development

revision = "20261128_0019"
down_revision = "20261127_0018"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    if op.get_bind().exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")
    op.create_table(
        "DanhGiaUngDung",
        sa.Column("maTaiKhoan", sa.BigInteger(), primary_key=True, autoincrement=False),
        sa.Column("soSao", sa.SmallInteger(), nullable=False),
        sa.Column("noiDung", sa.Unicode(1000), nullable=True),
        sa.Column("ngayCapNhat", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["maTaiKhoan"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_DanhGiaUngDung_TaiKhoan"
        ),
        sa.CheckConstraint("soSao BETWEEN 1 AND 5", name="CK_DanhGiaUngDung_soSao"),
        schema="dbo",
    )


def downgrade():
    require_development()
    if op.get_bind().exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")
    op.drop_table("DanhGiaUngDung", schema="dbo")
