"""Provision a new, empty local development DB directly at the lean revision.

Existing business databases are never reset, adopted or silently migrated.
Historical migrations remain available for an existing 0006 development DB.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from alembic import command
    from alembic.config import Config

    from backend.app.development_db import development_engine, require_development
    from backend.app.models import metadata

    require_development()
    admin = development_engine(master=True, autocommit=True)
    with admin.connect() as cn:
        if cn.exec_driver_sql("SELECT DB_ID(N'Comi_Development')").scalar_one() is None:
            cn.exec_driver_sql("CREATE DATABASE [Comi_Development]")
    admin.dispose()
    engine = development_engine()
    try:
        with engine.begin() as cn:
            tables = (
                cn.exec_driver_sql(
                    "SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name<>'sysdiagrams'"
                )
                .scalars()
                .all()
            )
            if tables:
                if (
                    "alembic_version" in tables
                    and cn.exec_driver_sql(
                        "SELECT version_num FROM dbo.alembic_version"
                    ).scalar_one()
                    == "20261104_0007"
                ):
                    print("Development DB already at lean0007; no changes.")
                    return
                raise RuntimeError(
                    "Existing DB requires its reviewed migration; no reset or overwrite"
                )
            cn.exec_driver_sql(
                "CREATE SEQUENCE dbo.Seq_NguyenLieuBusinessCode AS BIGINT START WITH 1 INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 NO CYCLE CACHE"
            )
            metadata.create_all(cn, checkfirst=False)
            cfg = Config(str(ROOT / "backend/alembic.ini"))
            cfg.attributes["connection"] = cn
            command.stamp(cfg, "20261104_0007")
        print(
            "Created empty development schema:26 tables/110 columns,revision20261104_0007. No user or recipe seed."
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
