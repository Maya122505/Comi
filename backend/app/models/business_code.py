"""Approved NL business code delta; RC1 manifests stay frozen."""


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
