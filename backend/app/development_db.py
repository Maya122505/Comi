"""Hard allowlist for this authorized development deployment; never production."""

import os

from sqlalchemy import create_engine
from sqlalchemy.engine import URL

DATABASE_NAME = "MamPlan_Development"


def require_development():
    if os.getenv("APP_ENV", "development") != "development":
        raise RuntimeError("This operation is authorized for development only")
    if os.getenv("DATABASE_URL"):
        raise RuntimeError("Unset DATABASE_URL: development tooling uses a fixed localhost target")


def development_engine(master=False, autocommit=False, *, rehearsal=False):
    require_development()
    name = "master" if master else ("MamPlan_PatchA_Rehearsal" if rehearsal else DATABASE_NAME)
    url = URL.create(
        "mssql+pyodbc",
        query={
            "odbc_connect": "DRIVER={ODBC Driver 18 for SQL Server};SERVER=localhost;"
            f"DATABASE={name};Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes;Connection Timeout=5"
        },
    )
    return create_engine(
        url,
        hide_parameters=True,
        pool_pre_ping=True,
        isolation_level="AUTOCOMMIT" if autocommit else "READ COMMITTED",
    )
