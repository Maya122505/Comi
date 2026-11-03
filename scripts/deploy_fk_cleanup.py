"""Backup, transactional rehearsal, negative checks, then approved development migration."""

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import sqlalchemy as sa
    from alembic import command
    from alembic.config import Config

    from backend.app.development_db import development_engine
    from backend.app.models import metadata
    from backend.app.models.fk_cleanup import REMOVED

    engine = development_engine()
    report = {"removed": list(REMOVED), "tests": []}

    def fingerprint(cn):
        return hashlib.sha256(
            repr(
                {
                    n: sorted(repr(tuple(r)) for r in cn.execute(sa.select(t)))
                    for n, t in metadata.tables.items()
                }
            ).encode()
        ).hexdigest()

    def fks(cn):
        return [
            dict(r)
            for r in cn.exec_driver_sql(
                "SELECT name,is_disabled,is_not_trusted FROM sys.foreign_keys ORDER BY name"
            ).mappings()
        ]

    def structure(cn):
        return (
            [
                tuple(r)
                for r in cn.exec_driver_sql(
                    "SELECT object_id,column_id,name,system_type_id,max_length,precision,scale,is_nullable FROM sys.columns WHERE object_id IN(SELECT object_id FROM sys.tables WHERE name<>'alembic_version') ORDER BY object_id,column_id"
                )
            ],
            [
                tuple(r)
                for r in cn.exec_driver_sql(
                    "SELECT object_id,index_id,name,is_unique,filter_definition FROM sys.indexes WHERE object_id IN(SELECT object_id FROM sys.tables WHERE name<>'alembic_version') ORDER BY object_id,index_id"
                )
            ],
            [
                tuple(r)
                for r in cn.exec_driver_sql(
                    "SELECT name,definition FROM sys.check_constraints ORDER BY name"
                )
            ],
        )

    def tests(cn, label):
        statements = [
            "UPDATE dbo.BuaTrongDot SET maBuaAn=-1 WHERE maBuaAn=(SELECT MIN(maBuaAn) FROM dbo.BuaTrongDot)",
            "UPDATE dbo.BuaTrongDot SET maDotMua=-1 WHERE maBuaAn=(SELECT MIN(maBuaAn) FROM dbo.BuaTrongDot)",
            "UPDATE dbo.BuaTrongDot SET maThucDon=-1 WHERE maBuaAn=(SELECT MIN(maBuaAn) FROM dbo.BuaTrongDot)",
            "UPDATE dbo.DeXuatMon SET maPhienBanSauDuyet=-1 WHERE maDeXuat=(SELECT MIN(maDeXuat) FROM dbo.DeXuatMon)",
            "UPDATE dbo.DeXuatMon SET maMonSauDuyet=(SELECT MIN(maMon) FROM dbo.MonAn),maPhienBanSauDuyet=-1 WHERE maDeXuat=(SELECT MIN(maDeXuat) FROM dbo.DeXuatMon)",
        ]
        for i, sql in enumerate(statements):
            save = cn.begin_nested()
            rejected = False
            try:
                result = cn.exec_driver_sql(sql)
                assert result.rowcount > 0
            except sa.exc.IntegrityError as exc:
                rejected = "547" in str(exc.orig)
            finally:
                save.rollback()
            assert rejected, (label, i)
            report["tests"].append({"phase": label, "case": i + 1, "rejected_547": True})

    with engine.connect() as cn:
        assert (
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261102_0005"
        )
        before = fingerprint(cn)
        old = fks(cn)
        shape = structure(cn)
        directory = cn.exec_driver_sql(
            "SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))"
        ).scalar_one()
        assert directory
        tests(cn, "baseline")
    backup = (
        directory.rstrip("\\/")
        + "\\MamPlan_FK_"
        + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
        + ".bak"
    )
    be = development_engine(autocommit=True)
    with be.connect() as cn:
        cur = cn.connection.driver_connection.cursor()
        for sql in [
            "BACKUP DATABASE [MamPlan_Development] TO DISK = ? WITH COPY_ONLY,CHECKSUM",
            "RESTORE VERIFYONLY FROM DISK = ? WITH CHECKSUM",
        ]:
            cur.execute(sql, backup)
            while cur.nextset():
                pass
        cur.close()
    be.dispose()

    def migrate(cn):
        cfg = Config(str(ROOT / "backend/alembic.ini"))
        cfg.attributes["connection"] = cn
        command.upgrade(cfg, "20261102_0006")
        assert fks(cn) == [f for f in old if f["name"] not in REMOVED]
        assert structure(cn) == shape
        assert fingerprint(cn) == before

    with engine.connect() as cn:
        tx = cn.begin()
        try:
            migrate(cn)
            tests(cn, "rehearsal")
        finally:
            tx.rollback()
    with engine.begin() as cn:
        assert (
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261102_0005"
        )
        migrate(cn)
        tests(cn, "deployed")
        assert fingerprint(cn) == before
        report.update(
            head="20261102_0006",
            foreign_keys_before=len(old),
            foreign_keys_after=len(fks(cn)),
            all_business_data_unchanged=True,
            columns_indexes_checks_unchanged=True,
            backup=backup,
            backup_verifyonly="PASS",
        )
    (ROOT / "docs/04-testing/fk-cleanup-deployment.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
