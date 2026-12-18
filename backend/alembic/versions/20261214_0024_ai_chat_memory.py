"""Add cross-session AI chat history and long-term memory tables:
- LichSuTroLyAI: persistent chat messages per student account
- GhiNhoTroLyAI: explicit long-term preference notes remembered across sessions
"""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development

revision = "20261214_0024"
down_revision = "20261214_0023"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")

    op.create_table(
        "LichSuTroLyAI",
        sa.Column("maTinNhan", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
        sa.Column("vaiTro", sa.String(16), nullable=False),
        sa.Column("noiDung", sa.Unicode(2000), nullable=False),
        sa.Column("cheDo", sa.String(16), nullable=True),
        sa.Column(
            "ngayTao", sa.DateTime(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")
        ),
        sa.ForeignKeyConstraint(
            ["maTaiKhoan"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_LichSuTroLyAI_TaiKhoan"
        ),
        sa.CheckConstraint("vaiTro IN ('user', 'assistant')", name="CK_LichSuTroLyAI_vaiTro"),
        schema="dbo",
    )
    op.create_index(
        "IX_LichSuTroLyAI_TaiKhoan_TinNhan",
        "LichSuTroLyAI",
        ["maTaiKhoan", "maTinNhan"],
        schema="dbo",
    )

    op.create_table(
        "GhiNhoTroLyAI",
        sa.Column("maGhiNho", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("maTaiKhoan", sa.BigInteger(), nullable=False),
        sa.Column("noiDung", sa.Unicode(300), nullable=False),
        sa.Column(
            "ngayTao", sa.DateTime(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")
        ),
        sa.ForeignKeyConstraint(
            ["maTaiKhoan"], ["dbo.TaiKhoan.maTaiKhoan"], name="FK_GhiNhoTroLyAI_TaiKhoan"
        ),
        schema="dbo",
    )
    op.create_index(
        "IX_GhiNhoTroLyAI_TaiKhoan",
        "GhiNhoTroLyAI",
        ["maTaiKhoan", "maGhiNho"],
        schema="dbo",
    )


def downgrade():
    raise RuntimeError("AI chat memory migration requires reviewed data-preserving rollback.")
