"""SQLAlchemy connection factory. No DDL or implicit connection."""

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url


def build_engine(database_url: str):
    if not database_url:
        raise ValueError("DATABASE_URL is not configured")
    url = make_url(database_url)
    if url.drivername != "mssql+pyodbc":
        raise ValueError("MamPlan requires Microsoft SQL Server with pyodbc")
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)
