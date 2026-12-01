"""Guarded development0012: backup, rollback rehearsal, retained-data proof."""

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
    parser.add_argument("--target", choices=["main", "rehearsal"], required=True)
    args = parser.parse_args()
    name = "Comi_Development" if args.target == "main" else "MamPlan_Lean_Rehearsal_02"
    engine = development_engine() if args.target == "main" else rehearsal_engine()
    frozen = {
        str(p.resolve().relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [
            *Path("backend/alembic/versions").glob("*.py"),
            *Path("backend/app/models").glob("lean*.json"),
        ]
        if "0012" not in p.name
    }

    def snapshot(cn):
        result = {}
        for table in (
            cn.exec_driver_sql(
                "SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name NOT IN ('alembic_version','sysdiagrams') ORDER BY name"
            )
            .scalars()
            .all()
        ):
            rows = []
            for row in cn.exec_driver_sql(f"SELECT * FROM dbo.[{table}]").mappings().all():
                row = dict(row)
                if table == "HoSoAnUong":
                    row.pop("soNguoiAn", None)
                rows.append(json.dumps(row, sort_keys=True, default=str, ensure_ascii=False))
            result[table] = {
                "rows": len(rows),
                "hash": hashlib.sha256("\n".join(sorted(rows)).encode()).hexdigest(),
            }
        return result

    def objects(cn):
        return sorted(
            tuple(r)
            for r in cn.exec_driver_sql(
                "SELECT name,type FROM sys.objects WHERE schema_id=SCHEMA_ID('dbo') AND type IN ('PK','F','UQ','C','D') AND name NOT IN ('DF_HoSoAnUong_soNguoiAn','CK_HoSoAnUong_soNguoiAn')"
            ).all()
        )

    def upgrade(cn):
        cfg = Config(str(ROOT / "backend/alembic.ini"))
        cfg.attributes.update(connection=cn, servings_backup_verified=True)
        command.upgrade(cfg, "20261106_0012")

    with engine.connect() as cn:
        assert cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() == name
        assert (
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261106_0011"
        ), "Never rerun deployment"
        assert (
            cn.exec_driver_sql("SELECT COL_LENGTH('dbo.HoSoAnUong','soNguoiAn')").scalar_one()
            is None
        )
        before = snapshot(cn)
        old_objects = objects(cn)
        assert len(before) == 26
        directory = cn.exec_driver_sql(
            "SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))"
        ).scalar_one()
    if args.target == "main":
        receipt = json.loads(
            (ROOT / "docs/04-testing/shared-servings-rehearsal.json").read_text(encoding="utf-8")
        )
        assert receipt["passed"] and receipt["source_hash"] == source_hash()
        for f in ["lean-db-rehearsal.json", "lean-api-rehearsal.json", "lean-browser/results.json"]:
            r = json.loads((ROOT / "docs/04-testing" / f).read_text(encoding="utf-8"))
            assert r["passed"] and r["source_hash"] == source_hash(), f
    backup = (
        str(directory).rstrip("\\/")
        + "\\"
        + name
        + "_Before0012_"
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
    if args.target == "rehearsal":
        with engine.connect() as cn:
            tx = cn.begin()
            try:
                upgrade(cn)
            finally:
                tx.rollback()
        with engine.connect() as cn:
            assert (
                cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
                == "20261106_0011"
            )
            assert snapshot(cn) == before and objects(cn) == old_objects
            assert (
                cn.exec_driver_sql("SELECT COL_LENGTH('dbo.HoSoAnUong','soNguoiAn')").scalar_one()
                is None
            )
    with engine.begin() as cn:
        upgrade(cn)
        assert snapshot(cn) == before and objects(cn) == old_objects
        assert (
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM dbo.HoSoAnUong WHERE soNguoiAn<>1"
            ).scalar_one()
            == 0
        )
        assert (
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.columns WHERE object_id IN (SELECT object_id FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name NOT IN ('alembic_version','sysdiagrams'))"
            ).scalar_one()
            == 111
        )
        assert (
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.default_constraints WHERE name='DF_HoSoAnUong_soNguoiAn'"
            ).scalar_one()
            == 1
        )
    with engine.connect() as cn:
        assert (
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.check_constraints WHERE name='CK_HoSoAnUong_soNguoiAn' AND is_disabled=0 AND is_not_trusted=0"
            ).scalar_one()
            == 1
        )
    assert all(hashlib.sha256((ROOT / k).read_bytes()).hexdigest() == v for k, v in frozen.items())
    out = {
        "passed": True,
        "target": name,
        "revision": "20261106_0012",
        "backup": backup,
        "backup_verify": "PASS",
        "rollback_rehearsal": args.target == "rehearsal",
        "retained_data": before,
        "frozen_hashes": frozen,
        "source_hash": source_hash(),
    }
    (ROOT / f"docs/04-testing/shared-servings-{args.target}.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    engine.dispose()
    print(
        json.dumps(
            {"passed": True, "target": name, "tables": 26, "columns": 111, "retained_data": "PASS"}
        )
    )


if __name__ == "__main__":
    main()
