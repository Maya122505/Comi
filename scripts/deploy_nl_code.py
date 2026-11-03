"""Apply approved NL code migration, preserving all preexisting business fields."""

import datetime as dt
import hashlib
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from backend.app.development_db import development_engine
from backend.app.models import metadata


def fingerprint(cn):
    return hashlib.sha256(
        json.dumps(
            {
                n: sorted(
                    repr(tuple(r))
                    for r in cn.execute(
                        sa.select(*[c for c in t.c if c.name != "maNghiepVu"])
                    ).all()
                )
                for n, t in metadata.tables.items()
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()


engine = development_engine()
with engine.connect() as cn:
    head = cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
    if head not in {"20261031_0002", "20261101_0003"}:
        raise RuntimeError("Expected baseline head; no automatic adoption")
    before = fingerprint(cn)
    directory = cn.exec_driver_sql(
        "SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))"
    ).scalar_one()
    if not directory:
        raise RuntimeError("No backup directory; refusing to guess")
engine.dispose()
path = (
    directory.rstrip("\\/")
    + "\\MamPlan_NL_"
    + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    + "_"
    + uuid.uuid4().hex[:8]
    + ".bak"
)
backup_engine = development_engine(autocommit=True)
with backup_engine.connect() as cn:
    cursor = cn.connection.driver_connection.cursor()
    try:
        cursor.execute(
            "BACKUP DATABASE [MamPlan_Development] TO DISK = ? WITH COPY_ONLY, CHECKSUM", path
        )
        while cursor.nextset():
            pass
        cursor.execute("RESTORE VERIFYONLY FROM DISK = ? WITH CHECKSUM", path)
        while cursor.nextset():
            pass
    finally:
        cursor.close()
backup_engine.dispose()
engine = development_engine()
# Separate committed phase-one transaction is mandatory: never wrap both phases together.
if head == "20261031_0002":
    with engine.begin() as cn:
        cfg = Config("backend/alembic.ini")
        cfg.attributes["connection"] = cn
        command.upgrade(cfg, "20261101_0003")
with engine.begin() as cn:
    cfg = Config("backend/alembic.ini")
    cfg.attributes["connection"] = cn
    command.upgrade(cfg, "20261101_0004")
    if fingerprint(cn) != before:
        raise RuntimeError("Migration altered business data; rollback")
    trusted = (
        cn.exec_driver_sql(
            "SELECT COUNT(*) FROM sys.check_constraints WHERE parent_object_id=OBJECT_ID(N'dbo.NguyenLieu') AND (is_disabled=1 OR is_not_trusted=1)"
        ).scalar_one()
        == 0
    )
    if not trusted:
        raise RuntimeError("Untrusted CHECK")
    head = cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
engine.dispose()
Path("docs/04-testing/nl-deployment-results.json").write_text(
    json.dumps(
        {
            "database": "MamPlan_Development",
            "head": head,
            "business_data_hash_unchanged": True,
            "checks_trusted": trusted,
            "backup_verified": True,
            "backup_path": path,
            "source": "Explicit NL schema/migration authorization in chat: rồi",
        },
        indent=2,
    ),
    encoding="utf-8",
)
print(
    "NL development migration PASS; backup VERIFYONLY PASS; preexisting business fields unchanged"
)
