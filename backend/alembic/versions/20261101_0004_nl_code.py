"""NL code phase two; preserve keys and backfill only the new business code."""

from alembic import op

from backend.app.development_db import require_development
from backend.app.models.business_code import CHECK_CODE

revision = "20261101_0004"
down_revision = "20261101_0003"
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
        cn.exec_driver_sql("SELECT COL_LENGTH(N'dbo.NguyenLieu',N'maNghiepVu')").scalar_one()
        is not None
    ):
        raise RuntimeError("Unexpected column; no overwrite")
    if (
        cn.exec_driver_sql("SELECT OBJECT_ID(N'dbo.Seq_NguyenLieuBusinessCode')").scalar_one()
        is None
    ):
        raise RuntimeError("Committed phase-one sequence missing")
    cn.exec_driver_sql(
        "ALTER TABLE dbo.NguyenLieu ADD maNghiepVu VARCHAR(21) COLLATE Latin1_General_100_BIN2 NULL"
    )
    keys = (
        cn.exec_driver_sql("SELECT maNguyenLieu FROM dbo.NguyenLieu ORDER BY maNguyenLieu")
        .scalars()
        .all()
    )
    for key in keys:
        number = cn.exec_driver_sql(
            "SELECT NEXT VALUE FOR dbo.Seq_NguyenLieuBusinessCode"
        ).scalar_one()
        cn.exec_driver_sql(
            "UPDATE dbo.NguyenLieu SET maNghiepVu=? WHERE maNguyenLieu=?", ("NL" + str(number), key)
        )
    cn.exec_driver_sql(
        "ALTER TABLE dbo.NguyenLieu ALTER COLUMN maNghiepVu VARCHAR(21) COLLATE Latin1_General_100_BIN2 NOT NULL"
    )
    cn.exec_driver_sql(
        "ALTER TABLE dbo.NguyenLieu ADD CONSTRAINT UQ_NguyenLieu_MaNghiepVu UNIQUE(maNghiepVu)"
    )
    cn.exec_driver_sql(
        "ALTER TABLE dbo.NguyenLieu WITH CHECK ADD CONSTRAINT CK_NguyenLieu_MaNghiepVu CHECK ("
        + CHECK_CODE
        + ")"
    )


def downgrade():
    raise RuntimeError("Business codes may have been published; destructive downgrade prohibited")
