"""Script to provision and replicate schema & seed data to Azure SQL Database for Comi."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from backend.app.development_db import development_engine
from backend.app.models import metadata

# Order of tables for insertion to respect foreign keys
INSERT_ORDER = [
    "TaiKhoan",
    "HoSoAnUong",
    "DungCu",
    "HoSoDungCu",
    "NgayAnChay",
    "NhomNguyenLieu",
    "NguyenLieu",
    "DonVi",
    "NguyenLieuDonVi",
    "NguyenLieuCanTranh",
    "MonAn",
    "PhienBanMon",
    "MonDungCu",
    "BuaPhuHop",
    "CongThucNguyenLieu",
    "ThucDon",
    "DotMua",
    "BuaAn",
    "MonTrongBua",
    "NguyenLieuKeHoach",
    "NguyenLieuDot",
    "DeXuatMon",
    "DeXuatBua",
    "DeXuatDungCu",
    "DeXuatDungCuMoi",
    "DeXuatThanhPhan",
    "ThongBao",
]


def sync_to_target(target_url: str):
    if not target_url:
        print("ERROR: Target DATABASE_URL is required.")
        sys.exit(1)

    print("--- Step 1: Connecting to Local Development DB ---")
    local_engine = development_engine()

    print("--- Step 2: Connecting to Remote Azure SQL Database ---")
    target_engine = create_engine(
        make_url(target_url),
        pool_pre_ping=True,
        hide_parameters=True,
    )

    with target_engine.begin() as tcn:
        print("Creating sequence dbo.Seq_NguyenLieuBusinessCode if not exists...")
        tcn.exec_driver_sql("""
            IF NOT EXISTS (SELECT * FROM sys.sequences WHERE name = 'Seq_NguyenLieuBusinessCode')
            CREATE SEQUENCE dbo.Seq_NguyenLieuBusinessCode AS BIGINT START WITH 2000 INCREMENT BY 1;
        """)

        print("Creating all 27 tables from schema metadata...")
        metadata.create_all(tcn, checkfirst=True)

        print("Creating alembic_version table...")
        tcn.exec_driver_sql("""
            IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'alembic_version')
            CREATE TABLE dbo.alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY);
        """)
        tcn.exec_driver_sql("""
            IF NOT EXISTS (SELECT * FROM dbo.alembic_version)
            INSERT INTO dbo.alembic_version (version_num) VALUES ('20261114_0015');
            ELSE
            UPDATE dbo.alembic_version SET version_num = '20261114_0015';
        """)

    print("--- Step 3: Copying Data from Local to Remote ---")
    with local_engine.connect() as lcn:
        with target_engine.begin() as tcn:
            # Disable constraints temporarily for clean batch insertion
            for table_name in reversed(INSERT_ORDER):
                tcn.exec_driver_sql(f"ALTER TABLE dbo.[{table_name}] NOCHECK CONSTRAINT ALL;")

            for table_name in INSERT_ORDER:
                table_obj = metadata.tables.get(f"dbo.{table_name}")
                if table_obj is None:
                    continue

                # Read local rows
                rows = lcn.execute(table_obj.select()).mappings().all()
                if not rows:
                    print(f"Table {table_name}: 0 rows (skipped)")
                    continue

                # Check if table has identity columns
                has_identity = any(c.autoincrement is True or getattr(c, "identity", None) is not None for c in table_obj.columns)

                # Clear existing rows in target if any
                tcn.exec_driver_sql(f"DELETE FROM dbo.[{table_name}];")

                if has_identity:
                    tcn.exec_driver_sql(f"SET IDENTITY_INSERT dbo.[{table_name}] ON;")

                # Insert rows
                tcn.execute(table_obj.insert(), [dict(r) for r in rows])

                if has_identity:
                    tcn.exec_driver_sql(f"SET IDENTITY_INSERT dbo.[{table_name}] OFF;")

                print(f"Table {table_name}: successfully copied {len(rows)} rows.")

            # Re-enable constraints and verify
            for table_name in INSERT_ORDER:
                tcn.exec_driver_sql(f"ALTER TABLE dbo.[{table_name}] WITH CHECK CHECK CONSTRAINT ALL;")

    print("\n✅ SYNC COMPLETE: All 27 tables and rows successfully deployed to Azure SQL!")


if __name__ == "__main__":
    url = os.getenv("AZURE_DATABASE_URL")
    if len(sys.argv) > 1:
        url = sys.argv[1]
    if not url:
        print("Usage: python scripts/deploy_to_azure_sql.py '<AZURE_DATABASE_URL>'")
        sys.exit(1)
    sync_to_target(url)
