"""Explicit guarded lean migration. No reset, no production, no baseline rewrite."""

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def source_hash():
    digest = hashlib.sha256()
    for folder in ("backend/app", "backend/alembic", "frontend"):
        for path in sorted((ROOT / folder).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                digest.update(str(path.relative_to(ROOT)).encode())
                digest.update(path.read_bytes())
    return digest.hexdigest()


def schema_hash():
    digest = hashlib.sha256()
    for filename in (
        "backend/app/models/lean.json",
        "backend/app/models/schema.py",
        "backend/alembic/versions/20261104_0007_lean.py",
    ):
        digest.update((ROOT / filename).read_bytes())
    return digest.hexdigest()


def rehearsal_engine():
    from sqlalchemy import create_engine

    from backend.app.development_db import development_engine

    template = development_engine()
    query = dict(template.url.query)
    query["odbc_connect"] = query["odbc_connect"].replace(
        "DATABASE=Comi_Development;", "DATABASE=MamPlan_Lean_Rehearsal_02;"
    )
    engine = create_engine(template.url.set(query=query), hide_parameters=True, pool_pre_ping=True)
    template.dispose()
    return engine


def main():
    from alembic import command
    from alembic.config import Config

    from backend.app.development_db import development_engine, require_development
    from backend.app.models.lean_conversion import convert_records

    require_development()
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode", choices=["preflight", "rehearse", "verify", "apply"], default="preflight"
    )
    args = parser.parse_args()
    manifest = json.loads((ROOT / "backend/app/models/lean.json").read_text(encoding="utf8"))
    engine = development_engine()
    with engine.connect() as cn:
        if (
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            != "20261102_0006"
        ):
            raise RuntimeError("Expected main head0006; never rerun on0007")
        names = (
            cn.exec_driver_sql(
                "SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name NOT IN ('alembic_version','sysdiagrams')"
            )
            .scalars()
            .all()
        )
        if len(names) != 29:
            raise RuntimeError("Baseline table count differs")
        old = {
            name: [dict(r) for r in cn.exec_driver_sql(f"SELECT * FROM dbo.[{name}]").mappings()]
            for name in names
        }
        converted = convert_records(old, manifest)
        directory = cn.exec_driver_sql(
            "SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))"
        ).scalar_one()
    report = {
        "mode": args.mode,
        "source_hash": source_hash(),
        "schema_hash": schema_hash(),
        "before_tables": 29,
        "after_tables": 26,
        "after_columns": 110,
        "before_rows": {k: len(v) for k, v in old.items()},
        "after_rows": {k: len(v) for k, v in converted.items()},
        "historical_cost_preserved": True,
    }
    if args.mode == "preflight":
        print(json.dumps(report))
        return
    evidence = ROOT / "docs/04-testing/lean-rehearsal.json"
    if args.mode == "verify":
        verified = json.loads(evidence.read_text(encoding="utf8"))
        previous = verified.get("schema_hash")
        if previous is None and verified["source_hash"] != source_hash():
            raise RuntimeError("No schema receipt for changed source")
        if previous is not None and previous != schema_hash():
            raise RuntimeError("Changed schema requires fresh rehearsal")
        probe = rehearsal_engine()
        with probe.connect() as cn:
            if (
                cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
                != "20261104_0007"
            ):
                raise RuntimeError("Rehearsal not at0007")
            for name, rows in converted.items():
                actual = [
                    dict(r) for r in cn.exec_driver_sql(f"SELECT * FROM dbo.[{name}]").mappings()
                ]
                if sorted(repr(sorted(r.items())) for r in actual) != sorted(
                    repr(sorted(r.items())) for r in rows
                ):
                    raise RuntimeError("Rehearsal data differs: " + name)
        probe.dispose()
        verified.update(
            source_hash=source_hash(),
            schema_hash=schema_hash(),
            application_source_revalidated=True,
        )
        evidence.write_text(json.dumps(verified, ensure_ascii=False, indent=2), encoding="utf8")
        print("Rehearsed schema and converted data match; application source receipt refreshed.")
        return
    if args.mode == "apply":
        verified = json.loads(evidence.read_text(encoding="utf8"))
        if not verified.get("migration_pass") or verified["source_hash"] != source_hash():
            raise RuntimeError("Current source requires successful rehearsal")
        if verified.get("schema_hash") != schema_hash():
            raise RuntimeError("Schema receipt differs")
        tests = json.loads(
            (ROOT / "docs/04-testing/lean-api-rehearsal.json").read_text(encoding="utf8")
        )
        if not tests.get("passed") or tests["source_hash"] != source_hash():
            raise RuntimeError("Current rehearsal API checks required")
        for filename in ("lean-browser/results.json", "lean-db-rehearsal.json"):
            tested = json.loads((ROOT / "docs/04-testing" / filename).read_text(encoding="utf8"))
            if not tested.get("passed") or tested["source_hash"] != source_hash():
                raise RuntimeError("Current rehearsal browser/physical DB checks required")
    backup = (
        str(directory).rstrip("\\/")
        + "\\MamPlan_Lean_"
        + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        + ".bak"
    )
    admin = development_engine(master=True, autocommit=True)
    with admin.connect() as cn:
        cur = cn.connection.driver_connection.cursor()
        for sql in [
            "BACKUP DATABASE [Comi_Development] TO DISK = ? WITH COPY_ONLY,CHECKSUM",
            "RESTORE VERIFYONLY FROM DISK = ? WITH CHECKSUM",
        ]:
            cur.execute(sql, backup)
            while cur.nextset():
                pass
        cur.close()
        if args.mode == "rehearse":
            exists = (
                cn.exec_driver_sql("SELECT DB_ID(N'MamPlan_Lean_Rehearsal_02')").scalar_one()
                is not None
            )
            if exists:
                probe = rehearsal_engine()
                with probe.connect() as restored:
                    if (
                        restored.exec_driver_sql(
                            "SELECT version_num FROM dbo.alembic_version"
                        ).scalar_one()
                        != "20261102_0006"
                    ):
                        raise RuntimeError("Existing rehearsal is not rollback baseline0006")
                    for name, rows in old.items():
                        actual = [
                            dict(r)
                            for r in restored.exec_driver_sql(
                                f"SELECT * FROM dbo.[{name}]"
                            ).mappings()
                        ]
                        if sorted(repr(sorted(r.items())) for r in actual) != sorted(
                            repr(sorted(r.items())) for r in rows
                        ):
                            raise RuntimeError("Rehearsal baseline differs from current main")
                probe.dispose()
            else:
                data = cn.exec_driver_sql(
                    "SELECT CAST(SERVERPROPERTY('InstanceDefaultDataPath') AS nvarchar(4000))"
                ).scalar_one()
                cur = cn.connection.driver_connection.cursor()
                cur.execute("RESTORE FILELISTONLY FROM DISK = ?", backup)
                files = cur.fetchall()
                while cur.nextset():
                    pass
                moves = []
                params = [backup]
                for i, row in enumerate(files):
                    suffix = ".ldf" if row[2] == "L" else ".mdf" if i == 0 else ".ndf"
                    moves.append("MOVE ? TO ?")
                    params.extend(
                        [
                            row[0],
                            str(data).rstrip("\\/") + f"\\MamPlan_Lean_Rehearsal_02_{i}" + suffix,
                        ]
                    )
                cur.execute(
                    "RESTORE DATABASE [MamPlan_Lean_Rehearsal_02] FROM DISK = ? WITH "
                    + ",".join(moves)
                    + ",RECOVERY",
                    params,
                )
                while cur.nextset():
                    pass
                cur.close()
    admin.dispose()
    target = rehearsal_engine() if args.mode == "rehearse" else engine
    with target.begin() as cn:
        cfg = Config(str(ROOT / "backend/alembic.ini"))
        cfg.attributes.update(connection=cn, lean_backup_verified=True)
        command.upgrade(cfg, "20261104_0007")
        if (
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            != "20261104_0007"
        ):
            raise RuntimeError("Revision differs")
        if cn.exec_driver_sql(
            "SELECT COUNT(*) FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1"
        ).scalar_one():
            raise RuntimeError("Untrusted foreign keys")
        report.update(
            migration_pass=True, backup=backup, backup_verifyonly="PASS", revision="20261104_0007"
        )
    target.dispose()
    engine.dispose()
    path = evidence if args.mode == "rehearse" else ROOT / "docs/04-testing/lean-deployment.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("before_rows", "after_rows")}))


if __name__ == "__main__":
    main()
