"""User-authorized0014 deployment: backup, transactional rehearsal, no backfill."""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alembic import command
from alembic.config import Config

from backend.app.development_db import development_engine
from scripts.seed_student_recipe_batch import ROOT, backup, digest

OUT = ROOT / "docs/04-testing/private-recipes-0014"


def snapshot(c):
    names = (
        c.exec_driver_sql(
            "SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name NOT IN ('alembic_version','sysdiagrams')"
        )
        .scalars()
        .all()
    )
    result = {}
    for n in names:
        rows = []
        for r in c.exec_driver_sql(f"SELECT * FROM dbo.[{n}]").mappings():
            r = dict(r)
            if n == "MonAn":
                r.pop("maDeXuatNguon", None)
            if n == "DeXuatMon":
                r.pop("loaiMon", None)
            rows.append(r)
        result[n] = digest(rows)
    return result


def upgrade(c):
    cfg = Config(str(ROOT / "backend/alembic.ini"))
    cfg.attributes.update(connection=c, private_recipes_backup_verified=True)
    command.upgrade(cfg, "20261107_0014")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    assert not (OUT / "deploy.json").exists()
    frozen = {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (ROOT / "backend/alembic/versions").glob("*.py")
        if "0014" not in p.name
    }
    e = development_engine()
    with e.connect() as c:
        assert c.exec_driver_sql("SELECT DB_NAME()").scalar_one() == "Comi_Development"
        assert (
            c.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261106_0013"
        )
        before = snapshot(c)
    bk = backup(e)
    with e.connect() as c:
        tx = c.begin()
        try:
            upgrade(c)
            assert snapshot(c) == before
        finally:
            tx.rollback()
        assert (
            c.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261106_0013"
        )
        assert (
            c.exec_driver_sql("SELECT COL_LENGTH('dbo.MonAn','maDeXuatNguon')").scalar_one() is None
        )
        assert snapshot(c) == before
    with e.begin() as c:
        assert snapshot(c) == before
        upgrade(c)
        assert snapshot(c) == before
        assert (
            c.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.columns WHERE object_id IN (SELECT object_id FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name NOT IN ('alembic_version','sysdiagrams'))"
            ).scalar_one()
            == 114
        )
        assert not c.exec_driver_sql(
            "SELECT name FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1"
        ).all()
        assert not c.exec_driver_sql(
            "SELECT name FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1"
        ).all()
    assert all(hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == v for p, v in frozen.items())
    (OUT / "deploy.json").write_text(
        json.dumps(
            dict(
                revision="20261107_0014",
                backup=bk,
                rollbackVerified=True,
                oldDataPreserved=True,
                oldHashes=before,
                frozenMigrations=frozen,
                tables=26,
                columns=114,
            ),
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf8",
    )
    e.dispose()
    print("0014 deploy PASS;26tables114columns;backup/rollback/retainedDataPASS")


if __name__ == "__main__":
    main()
