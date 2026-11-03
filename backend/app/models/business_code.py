"""Approved NL business code delta; RC1 manifests stay frozen."""

import sqlalchemy as sa
from sqlalchemy.dialects import mssql

CHECK_CODE = """LEFT(maNghiepVu,2)='NL'
AND TRY_CONVERT(BIGINT,SUBSTRING(maNghiepVu,3,19)) IS NOT NULL
AND TRY_CONVERT(BIGINT,SUBSTRING(maNghiepVu,3,19))>0
AND maNghiepVu='NL'+CONVERT(VARCHAR(19),TRY_CONVERT(BIGINT,SUBSTRING(maNghiepVu,3,19)))
AND DATALENGTH(maNghiepVu)=DATALENGTH('NL'+CONVERT(VARCHAR(19),TRY_CONVERT(BIGINT,SUBSTRING(maNghiepVu,3,19))))"""


def allocate_code(context):
    number = context.connection.exec_driver_sql(
        "SELECT NEXT VALUE FOR dbo.Seq_NguyenLieuBusinessCode"
    ).scalar_one()
    return "NL" + str(number)


def apply_business_code(metadata):
    obj = metadata.tables["dbo.NguyenLieu"]
    obj.append_column(
        sa.Column(
            "maNghiepVu",
            mssql.VARCHAR(21, collation="Latin1_General_100_BIN2"),
            nullable=False,
            default=allocate_code,
        )
    )
    obj.append_constraint(sa.UniqueConstraint("maNghiepVu", name="UQ_NguyenLieu_MaNghiepVu"))
    obj.append_constraint(sa.CheckConstraint(CHECK_CODE, name="CK_NguyenLieu_MaNghiepVu"))
    return metadata
