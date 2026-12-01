"""Store recipe metadata separately from instructions."""

import sqlalchemy as sa
from alembic import op

from backend.app.development_db import require_development
from backend.app.services.recipe_content import FIELDS, fields

revision = "20261201_0020"
down_revision = "20261128_0019"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "Comi_Development":
        raise RuntimeError("Guarded development deployment only")
    for name, key in (("PhienBanMon", "maPhienBan"), ("DeXuatMon", "maDeXuat")):
        columns = [
            sa.Column("moTaNgan", sa.UnicodeText(), nullable=True),
            sa.Column("thoiGianChuanBi", sa.Integer(), nullable=True),
            sa.Column("thoiGianNau", sa.Integer(), nullable=True),
            sa.Column("doKho", sa.Unicode(100), nullable=True),
            sa.Column("meoNau", sa.UnicodeText(), nullable=True),
        ]
        for column in columns:
            op.add_column(name, column, schema="dbo")
        for column in ("thoiGianChuanBi", "thoiGianNau"):
            op.create_check_constraint(f"CK_{name}_{column}", name, f"{column} IS NULL OR {column} >= 0", schema="dbo")
        table = sa.table(name, sa.column(key), sa.column("huongDanCheBien"), *(sa.column(k) for k in FIELDS), schema="dbo")
        for row in cn.execute(sa.select(table.c[key], table.c.huongDanCheBien)).mappings().all():
            parsed = fields(row)
            # Keep the original historical text unchanged. New writes use plain instructions.
            cn.execute(table.update().where(table.c[key] == row[key]).values(**{k: parsed[k] for k in FIELDS}))
    op.add_column("DeXuatThanhPhan", sa.Column("duongDanAnh", sa.Unicode(500), nullable=True), schema="dbo")


def downgrade():
    raise RuntimeError("Recipe metadata requires a reviewed data-preserving rollback.")
