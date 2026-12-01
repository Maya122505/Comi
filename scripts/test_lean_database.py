"""Reflect the real SQL Server schema and test UNIQUE races without changing business rows."""

import argparse
import concurrent.futures
import json
import sys
import threading
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import sqlalchemy as sa

    from backend.app.development_db import development_engine
    from backend.app.models import metadata
    from backend.app.services.db_integrity import ingredient_key
    from scripts.deploy_lean_schema import rehearsal_engine, source_hash

    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=["rehearsal", "main"], default="rehearsal")
    args = parser.parse_args()
    engine = development_engine() if args.target == "main" else rehearsal_engine()
    checks = []

    def check(name, value):
        if not value:
            raise AssertionError(name)
        checks.append(name)

    try:
        with engine.connect() as cn:
            inspector = sa.inspect(cn)
            names = set(inspector.get_table_names(schema="dbo")) - {
                "alembic_version",
                "sysdiagrams",
            }
            check("exact_tables", names == {t.name for t in metadata.tables.values()})
            check(
                "head0015",
                cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
                == "20261114_0015",
            )
            for table in metadata.tables.values():
                actual = {c["name"]: c for c in inspector.get_columns(table.name, schema="dbo")}
                check(table.name + ":columns", set(actual) == set(table.c.keys()))
                for col in table.c:
                    a = actual[col.name]
                    actual_type = str(a["type"].compile(dialect=cn.dialect)).split(" COLLATE ")[0]
                    expected_type = str(col.type.compile(dialect=cn.dialect)).split(" COLLATE ")[0]
                    if expected_type.startswith("DATETIME2("):
                        scale = cn.exec_driver_sql(
                            "SELECT scale FROM sys.columns WHERE object_id=OBJECT_ID(?) AND name=?",
                            ("dbo." + table.name, col.name),
                        ).scalar_one()
                        actual_type = f"DATETIME2({scale})"
                    check(
                        table.name + ":" + col.name,
                        a["nullable"] == col.nullable
                        and actual_type == expected_type
                        and (
                            getattr(col.type, "collation", None) is None
                            or a["type"].collation == col.type.collation
                        )
                        and bool(a.get("identity")) == bool(col.identity),
                    )
                pk = inspector.get_pk_constraint(table.name, schema="dbo")
                check(
                    table.name + ":PK",
                    pk["constrained_columns"] == [c.name for c in table.primary_key],
                )
                fks = inspector.get_foreign_keys(table.name, schema="dbo")
                check(
                    table.name + ":FK",
                    {
                        (
                            tuple(f["constrained_columns"]),
                            f["referred_table"],
                            tuple(f["referred_columns"]),
                        )
                        for f in fks
                    }
                    == {
                        (
                            tuple(c.name for c in f.columns),
                            next(iter(f.elements)).column.table.name,
                            tuple(e.column.name for e in f.elements),
                        )
                        for f in table.foreign_key_constraints
                    },
                )
                wanted_checks = {
                    c.name for c in table.constraints if isinstance(c, sa.CheckConstraint)
                }
                check(
                    table.name + ":CHECK",
                    set(
                        cn.exec_driver_sql(
                            "SELECT name FROM sys.check_constraints WHERE parent_object_id=OBJECT_ID(?)",
                            ("dbo." + table.name,),
                        ).scalars()
                    )
                    == wanted_checks,
                )
                unique_names = set(
                    cn.exec_driver_sql(
                        "SELECT name FROM sys.key_constraints WHERE type='UQ' AND parent_object_id=OBJECT_ID(?)",
                        ("dbo." + table.name,),
                    ).scalars()
                )
                actual_unique = {
                    tuple(u["column_names"])
                    for u in inspector.get_indexes(table.name, schema="dbo")
                    if u["name"] in unique_names
                }
                expected_unique = {
                    tuple(c.name for c in u.columns)
                    for u in table.constraints
                    if isinstance(u, sa.UniqueConstraint)
                }
                check(table.name + ":UNIQUE", actual_unique == expected_unique)
                indexes = {i["name"]: i for i in inspector.get_indexes(table.name, schema="dbo")}
                for index in table.indexes:
                    check(
                        table.name + ":" + index.name,
                        index.name in indexes
                        and indexes[index.name]["column_names"] == [c.name for c in index.columns]
                        and bool(indexes[index.name]["unique"]) == index.unique,
                    )
                for col in table.c:
                    if col.identity is not None:
                        continue
                    check(
                        table.name + ":default:" + col.name,
                        (actual[col.name]["default"] is not None)
                        == (col.server_default is not None),
                    )
            check(
                "all_constraints_trusted",
                cn.exec_driver_sql(
                    "SELECT (SELECT COUNT(*) FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1)+(SELECT COUNT(*) FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1)"
                ).scalar_one()
                == 0,
            )
            ing = metadata.tables["dbo.NguyenLieu"]
            base = dict(cn.execute(sa.select(ing).limit(1)).mappings().one())
        tag = "leanrace_" + uuid.uuid4().hex
        barrier = threading.Barrier(2)
        inserted = []
        mutex = threading.Lock()

        def compete(label):
            row = {k: v for k, v in base.items() if k != "maNguyenLieu"}
            row["tenNguyenLieu"] = ingredient_key(label)
            barrier.wait(timeout=15)
            try:
                with engine.begin() as cn:
                    key = cn.execute(ing.insert().values(**row)).inserted_primary_key[0]
                with mutex:
                    inserted.append(key)
                return "COMMIT"
            except sa.exc.IntegrityError:
                return "UNIQUE_REJECT"

        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                futures = [
                    pool.submit(compete, label) for label in (tag + "  CÁ", tag + " ca\u0301")
                ]
                check(
                    "physical_UNIQUE_two_connections_NFC_casefold",
                    sorted(f.result() for f in futures) == ["COMMIT", "UNIQUE_REJECT"],
                )
            with engine.begin() as cn:
                canonical = ingredient_key(tag + "  CÁ")
                rows = (
                    cn.execute(
                        sa.select(ing.c.maNguyenLieu).where(ing.c.tenNguyenLieu == canonical)
                    )
                    .scalars()
                    .all()
                )
                check("lookup_same_as_UNIQUE", rows == inserted)
                # Accent distinction must remain valid under the actual SQL collation.
                row = {k: v for k, v in base.items() if k != "maNguyenLieu"}
                row["tenNguyenLieu"] = ingredient_key(tag + " ca")
                key = cn.execute(ing.insert().values(**row)).inserted_primary_key[0]
                inserted.append(key)
                check("accent_distinction_preserved", key not in rows)
                save = cn.begin_nested()
                rejected = False
                try:
                    cn.execute(
                        ing.update().where(ing.c.maNguyenLieu == key).values(maNguyenLieu="NL01")
                    )
                except sa.exc.IntegrityError:
                    rejected = True
                finally:
                    save.rollback()
                check("invalid_NL_format_rejected", rejected)
        finally:
            with engine.begin() as cn:
                cn.execute(ing.delete().where(ing.c.maNguyenLieu.in_(inserted)))
        report = {
            "passed": True,
            "checks": checks,
            "source_hash": source_hash(),
            "target": args.target,
        }
        path = ROOT / f"docs/04-testing/lean-db-{args.target}.json"
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
        print(
            json.dumps(
                {
                    "checks_passed": len(checks),
                    "target": args.target,
                    "cleanup": "exact fixture keys; sequence gaps retained",
                }
            )
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
