"""Guarded 0008 deploy; verified backup, rehearsal rollback, retained-row hashes."""

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from alembic import command
    from alembic.config import Config

    from backend.app.development_db import development_engine, require_development
    from scripts.deploy_lean_schema import rehearsal_engine, source_hash

    require_development()
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=["rehearsal", "main"], required=True)
    parser.add_argument(
        "--verify", action="store_true", help="Read-only verification, never rerun migration"
    )
    args = parser.parse_args()
    name = "Comi_Development" if args.target == "main" else "MamPlan_Lean_Rehearsal_02"
    engine = development_engine() if args.target == "main" else rehearsal_engine()
    out = ROOT / f"docs/04-testing/dish-timestamp-{args.target}.json"
    frozen = [
        ROOT / "backend/app/models/lean.json",
        *sorted((ROOT / "backend/alembic/versions").glob("*.py")),
    ]
    frozen = {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in frozen
        if "0008" not in p.name
    }

    def snapshot(cn):
        names = (
            cn.exec_driver_sql(
                "SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name NOT IN ('alembic_version','sysdiagrams') ORDER BY name"
            )
            .scalars()
            .all()
        )
        result = {}
        for table in names:
            rows = []
            for r in cn.exec_driver_sql(f"SELECT * FROM dbo.[{table}]").mappings():
                row = dict(r)
                if table == "MonAn":
                    row.pop("ngayCapNhat", None)
                rows.append(json.dumps(row, sort_keys=True, default=str, ensure_ascii=False))
            result[table] = {
                "rows": len(rows),
                "hash": hashlib.sha256("\n".join(sorted(rows)).encode()).hexdigest(),
            }
        constraints = cn.exec_driver_sql(
            "SELECT name,type FROM sys.objects WHERE type IN ('F','PK','UQ','C','D') AND schema_id=SCHEMA_ID('dbo') ORDER BY name"
        ).all()
        indexes = cn.exec_driver_sql(
            "SELECT OBJECT_NAME(object_id),name,is_unique,filter_definition FROM sys.indexes WHERE object_id IN (SELECT object_id FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name NOT IN ('alembic_version','sysdiagrams')) AND index_id>0 ORDER BY object_id,name"
        ).all()
        return result, [tuple(r) for r in constraints], [tuple(r) for r in indexes]

    def upgrade(cn):
        cfg = Config(str(ROOT / "backend/alembic.ini"))
        cfg.attributes.update(connection=cn, dish_timestamp_backup_verified=True)
        command.upgrade(cfg, "20261105_0008")

    if args.verify:
        receipt = json.loads(out.read_text(encoding="utf-8"))
        with engine.connect() as cn:
            assert cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() == name
            assert (
                cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
                == "20261105_0008"
            )
            assert (
                cn.exec_driver_sql("SELECT COL_LENGTH('dbo.MonAn','ngayCapNhat')").scalar_one()
                is None
            )
            assert snapshot(cn)[0] == receipt["retained_data"]
            assert (
                cn.exec_driver_sql(
                    "SELECT COUNT(*) FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1"
                ).scalar_one()
                == 0
            )
        assert receipt["frozen_hashes"] == frozen
        receipt["source_hash"] = source_hash()
        receipt["read_only_reverified"] = True
        out.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
        engine.dispose()
        print(json.dumps({"verified": True, "target": name, "data_preserved": True}))
        return

    with engine.connect() as cn:
        assert cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() == name
        assert (
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261104_0007"
        ), "Expected head0007; never rerun"
        before = snapshot(cn)
        assert len(before[0]) == 26
        directory = cn.exec_driver_sql(
            "SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))"
        ).scalar_one()
    if args.target == "main":
        rehearsal = json.loads(
            (ROOT / "docs/04-testing/dish-timestamp-rehearsal.json").read_text(encoding="utf-8")
        )
        assert rehearsal["passed"] and rehearsal["source_hash"] == source_hash()
        for filename in [
            "lean-db-rehearsal.json",
            "lean-api-rehearsal.json",
            "lean-browser/results.json",
        ]:
            tested = json.loads((ROOT / "docs/04-testing" / filename).read_text(encoding="utf-8"))
            assert tested["passed"] and tested["source_hash"] == source_hash(), filename
    backup = (
        str(directory).rstrip("\\/")
        + "\\"
        + name
        + "_Before0008_"
        + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        + ".bak"
    )
    master = development_engine(master=True, autocommit=True)
    with master.connect() as cn:
        cur = cn.connection.driver_connection.cursor()
        for query in [
            f"BACKUP DATABASE [{name}] TO DISK = ? WITH COPY_ONLY,CHECKSUM",
            "RESTORE VERIFYONLY FROM DISK = ? WITH CHECKSUM",
        ]:
            cur.execute(query, backup)
            while cur.nextset():
                pass
        cur.close()
    master.dispose()
    rollback = "NOT_APPLICABLE"
    if args.target == "rehearsal":
        with engine.connect() as cn:
            tx = cn.begin()
            try:
                upgrade(cn)
                assert (
                    cn.exec_driver_sql("SELECT COL_LENGTH('dbo.MonAn','ngayCapNhat')").scalar_one()
                    is None
                )
            finally:
                tx.rollback()
        with engine.connect() as cn:
            assert (
                cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
                == "20261104_0007"
            )
            assert (
                cn.exec_driver_sql("SELECT COL_LENGTH('dbo.MonAn','ngayCapNhat')").scalar_one()
                is not None
            )
            assert snapshot(cn) == before
        rollback = "PASS"
    with engine.begin() as cn:
        upgrade(cn)
        assert snapshot(cn) == before, "Retained data/constraints/indexes differ"
        assert (
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261105_0008"
        )
        assert (
            cn.exec_driver_sql("SELECT COL_LENGTH('dbo.MonAn','ngayCapNhat')").scalar_one() is None
        )
        columns = cn.exec_driver_sql(
            "SELECT COUNT(*) FROM sys.columns WHERE object_id IN (SELECT object_id FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name NOT IN ('alembic_version','sysdiagrams'))"
        ).scalar_one()
        assert columns == 109
    assert all(
        hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == digest
        for p, digest in frozen.items()
    )
    receipt = dict(
        passed=True,
        target=name,
        revision="20261105_0008",
        tables=26,
        columns=columns,
        backup=backup,
        backup_verifyonly="PASS",
        rollback=rollback,
        retained_data=before[0],
        constraints_indexes_preserved=True,
        frozen_hashes=frozen,
        source_hash=source_hash(),
    )
    out.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    engine.dispose()
    print(
        json.dumps(
            {"passed": True, "target": name, "tables": 26, "columns": columns, "rollback": rollback}
        )
    )


if __name__ == "__main__":
    main()
