"""SQLAlchemy schema builder for the approved RC1 manifest (no implicit DDL)."""

import json
import re
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.dialects import mssql
from sqlalchemy.orm import registry

from backend.app.models.business_code import apply_business_code
from backend.app.models.fk_cleanup import apply_fk_cleanup
from backend.app.models.patch_a import apply_patch_a
from backend.app.models.proposal_idempotency import apply_idempotency

# Ordinary indexes explicitly described in RC1 notes/R05; no added business columns.
ORDINARY_INDEXES = {
    "PhienDangNhap": [("maTaiKhoan",), ("thoiDiemHetHan",)],
    "YeuThich": [("maMon",)],
    "BuaTrongDot": [("maDotMua",)],
    "DeXuatMon": [("maMonSauDuyet",)],
    "ThongBao": [("maTaiKhoan", "daDoc", "ngayTao")],
}


def datatype(spec, collation=None):
    match = re.fullmatch(r"(\w+)(?:\(([^)]+)\))?", spec)
    name, args = match.groups()
    if name in ("VARCHAR", "NVARCHAR"):
        length = None if args == "MAX" else int(args)
        return getattr(mssql, name)(length, collation=collation)
    if name == "DECIMAL":
        return sa.Numeric(*map(int, args.split(",")))
    if name == "DATETIME2":
        return mssql.DATETIME2(precision=int(args))
    return {"BIGINT": sa.BigInteger, "INT": sa.Integer, "DATE": sa.Date, "BIT": mssql.BIT}[name]()


def build_metadata(manifest):
    metadata = sa.MetaData(schema="dbo")
    for table in manifest["tables"]:
        columns = []
        for c in table["columns"]:
            args = [c["name"], datatype(c["type"], c.get("collation_candidate"))]
            if c.get("identity"):
                args.append(sa.Identity(start=1, increment=1))
            if c["references"]:
                parent, key = c["references"]
                args.append(
                    sa.ForeignKey(
                        f"dbo.{parent}.{key}",
                        name=f"FK_{table['name']}_{c['name']}",
                        ondelete="NO ACTION",
                        onupdate="NO ACTION",
                    )
                )
            default = (
                sa.DefaultClause(sa.text(c["default_candidate"]))
                if "default_candidate" in c
                else None
            )
            columns.append(
                sa.Column(
                    *args,
                    nullable=c["nullable"],
                    primary_key=c["primary_key"],
                    autoincrement=bool(c.get("identity")),
                    server_default=default,
                )
            )
        obj = sa.Table(table["name"], metadata, *columns)
        obj.primary_key.name = "PK_" + table["name"]
        # Nonfiltered UNIQUE constraints supply candidate keys for composite FKs.
        for i, unique in enumerate(table.get("unique_indexes_candidate", []), 1):
            name = f"UQ_{table['name']}_{i}"
            if unique["filter"]:
                sa.Index(
                    name,
                    *(obj.c[k] for k in unique["columns"]),
                    unique=True,
                    mssql_where=sa.text(unique["filter"]),
                )
            else:
                obj.append_constraint(sa.UniqueConstraint(*unique["columns"], name=name))
        for ck in table.get("check_constraints_candidate", []):
            obj.append_constraint(sa.CheckConstraint(ck["predicate"], name=ck["name"]))
        for i, fk in enumerate(table.get("composite_foreign_keys_candidate", []), 1):
            obj.append_constraint(
                sa.ForeignKeyConstraint(
                    fk["columns"],
                    [f"dbo.{fk['target_table']}.{key}" for key in fk["target_columns"]],
                    name=f"FKC_{table['name']}_{i}",
                    ondelete="NO ACTION",
                    onupdate="NO ACTION",
                )
            )
        for i, keys in enumerate(ORDINARY_INDEXES.get(table["name"], []), 1):
            sa.Index(f"IX_{table['name']}_{i}", *(obj.c[k] for k in keys))
    return metadata


manifest = json.loads(Path(__file__).with_name("rc1.json").read_text(encoding="utf8"))

metadata = apply_fk_cleanup(
    apply_idempotency(apply_business_code(build_metadata(apply_patch_a(manifest))))
)
mapper_registry = registry(metadata=metadata)
models = {}
for table in metadata.tables.values():
    cls = type(table.name, (), {"__module__": "backend.app.models"})
    mapper_registry.map_imperatively(cls, table)
    models[table.name] = cls
