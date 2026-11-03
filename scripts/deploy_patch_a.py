"""Apply approved patch A to fixed development target with backup and no data rewrite."""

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
                n: sorted(repr(tuple(r)) for r in cn.execute(sa.select(t)).all())
                for n, t in metadata.tables.items()
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()


engine = development_engine()
with engine.connect() as cn:
    head = cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
    if head != "20261031_0001":
        raise RuntimeError("Expected baseline head; no automatic adoption")
    before = fingerprint(cn)
    check = cn.exec_driver_sql("SELECT COUNT_BIG(*) FROM dbo.NguyenLieuDot").scalar_one()
    if check:
        raise RuntimeError(
            "Existing shopping batches require full source/summary preflight before deployment"
        )
    directory = cn.exec_driver_sql(
        "SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))"
    ).scalar_one()
    if not directory:
        raise RuntimeError("No backup directory; refusing to guess")
engine.dispose()
path = (
    directory.rstrip("\\/")
    + "\\MamPlan_PatchA_"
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
with engine.begin() as cn:
    cfg = Config("backend/alembic.ini")
    cfg.attributes["connection"] = cn
    command.upgrade(cfg, "20261031_0002")
    if fingerprint(cn) != before:
        raise RuntimeError("Migration altered business data; rollback")
    trusted = (
        cn.exec_driver_sql(
            "SELECT COUNT(*) FROM sys.check_constraints WHERE parent_object_id=OBJECT_ID(N'dbo.NguyenLieuDot') AND (is_disabled=1 OR is_not_trusted=1)"
        ).scalar_one()
        == 0
    )
    if not trusted:
        raise RuntimeError("Untrusted CHECK")
    head = cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
engine.dispose()
Path("docs/04-testing/patch-a-deployment-results.json").write_text(
    json.dumps(
        {
            "database": "MamPlan_Development",
            "head": head,
            "business_data_hash_unchanged": True,
            "checks_trusted": trusted,
            "backup_verified": True,
            "backup_path": path,
            "source": "Explicit development patch A authorization in chat",
        },
        indent=2,
    ),
    encoding="utf-8",
)
print("Development migration PASS; backup VERIFYONLY PASS; all business data unchanged")
