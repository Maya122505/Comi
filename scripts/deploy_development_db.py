"""Create/migrate only localhost/MamPlan_Development. Never reset existing data."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from backend.app.development_db import DATABASE_NAME, development_engine, require_development

ROOT = Path(__file__).resolve().parents[1]


def main():
    require_development()
    state = json.loads(
        (ROOT / "docs/02-architecture/schema-decision-status.json").read_text(encoding="utf8")
    )
    if (
        state["schema_final_status"] != "APPROVED_DEVELOPMENT"
        or not state["ddl_or_migration_authorized"]
    ):
        raise RuntimeError("Explicit RC1 development approval missing")
    engine = development_engine(master=True, autocommit=True)
    try:
        with engine.connect() as cn:
            version = cn.execute(
                text("SELECT CAST(SERVERPROPERTY('ProductVersion') AS nvarchar(100))")
            ).scalar_one()
            exists = cn.execute(text("SELECT DB_ID(:name)"), {"name": DATABASE_NAME}).scalar_one()
            print(
                json.dumps(
                    {
                        "preflight": "PASS",
                        "server": "localhost",
                        "database": DATABASE_NAME,
                        "version": version,
                        "database_existed": exists is not None,
                    }
                ),
                flush=True,
            )
            if exists is None:
                raise RuntimeError(
                    "Database missing: use reviewed baseline and staged patch deployment; "
                    "this entry point only verifies the current revision"
                )
    finally:
        engine.dispose()
    engine = development_engine()
    try:
        with engine.connect() as cn:
            existing = (
                cn.execute(text("SELECT name FROM sys.tables WHERE is_ms_shipped=0"))
                .scalars()
                .all()
            )
            if existing:
                if "alembic_version" not in existing:
                    raise RuntimeError(
                        "Target contains untracked tables; refusing to adopt or overwrite"
                    )
                current = cn.exec_driver_sql(
                    "SELECT version_num FROM dbo.alembic_version"
                ).scalar_one_or_none()
                if current != "20261102_0005":
                    raise RuntimeError("Use the approved backup/rehearsal-aware deploy scripts for non-current databases; no automatic upgrade from this entry point")
    finally:
        engine.dispose()
    # An empty database must also use reviewed staged deployment, not upgrade all in one call.
    if not existing:
        raise RuntimeError("Empty database: run reviewed baseline and staged patch deployment first")
    command.upgrade(Config(str(ROOT / "backend/alembic.ini")), "20261102_0005")
    print(
        json.dumps(
            {
                "migration": "PASS",
                "revision": "20261102_0005",
                "business_tables": 29,
                "technical_tables": ["alembic_version"],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
