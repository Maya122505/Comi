"""Approved patch A: nullable aggregate quantities; preserve all RC1 data.
Revision ID: 20261031_0002
"""

from alembic import op

from backend.app.development_db import require_development
from backend.app.models.patch_a import PRICE_CHECK, QUANTITY_CHECK

revision = "20261031_0002"
down_revision = "20261031_0001"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() not in {
        "MamPlan_Development",
        "MamPlan_PatchA_Rehearsal",
    }:
        raise RuntimeError("Development allowlist only")
    before = cn.exec_driver_sql(
        "SELECT name,is_nullable FROM sys.columns WHERE object_id=OBJECT_ID(N'dbo.NguyenLieuDot') AND name IN ('maDonViChot','kyHieuDonViChot','soLuongCanMua')"
    ).all()
    if len(before) != 3 or any(r.is_nullable for r in before):
        raise RuntimeError("Unexpected baseline nullability; refusing schema drift")
    cn.exec_driver_sql("ALTER TABLE dbo.NguyenLieuDot DROP CONSTRAINT CK_NLDeMua_Operands")
    for name, kind in [
        ("maDonViChot", "BIGINT"),
        ("kyHieuDonViChot", "NVARCHAR(30)"),
        ("soLuongCanMua", "DECIMAL(18,3)"),
    ]:
        cn.exec_driver_sql(f"ALTER TABLE dbo.NguyenLieuDot ALTER COLUMN {name} {kind} NULL")
    cn.exec_driver_sql(
        "ALTER TABLE dbo.NguyenLieuDot WITH CHECK ADD CONSTRAINT CK_NLDeMua_QuantitySummary CHECK ("
        + QUANTITY_CHECK
        + ")"
    )
    cn.exec_driver_sql(
        "ALTER TABLE dbo.NguyenLieuDot WITH CHECK ADD CONSTRAINT CK_NLDeMua_Operands CHECK ("
        + PRICE_CHECK
        + ")"
    )


def downgrade():
    raise RuntimeError(
        "Patch A downgrade can destroy multi-quantity history; explicit recovery review required"
    )
