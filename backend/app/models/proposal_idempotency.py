"""Approved OQ19 delta; legacy proposals have no inferred request identity."""

import sqlalchemy as sa
from sqlalchemy.dialects import mssql

PAIR = "(clientRequestId IS NULL AND requestPayloadHash IS NULL) OR (clientRequestId IS NOT NULL AND requestPayloadHash IS NOT NULL)"


def apply_idempotency(metadata):
    obj = metadata.tables["dbo.DeXuatMon"]
    obj.append_column(
        sa.Column("clientRequestId", mssql.UNIQUEIDENTIFIER(as_uuid=True), nullable=True)
    )
    obj.append_column(sa.Column("requestPayloadHash", sa.BINARY(32), nullable=True))
    obj.append_constraint(sa.CheckConstraint(PAIR, name="CK_DeXuatMon_RequestPair"))
    sa.Index(
        "UX_DeXuatMon_NguoiGui_RequestKey",
        obj.c.maNguoiGui,
        obj.c.clientRequestId,
        unique=True,
        mssql_where=obj.c.clientRequestId.is_not(None),
    )
    return metadata
