"""Read-only local SQL Server probe; never creates databases or prints secrets."""

import json
import sys


def main():
    try:
        import pyodbc

        drivers = pyodbc.drivers()
        print(json.dumps({"drivers": drivers}, ensure_ascii=True))
        with pyodbc.connect(
            "DRIVER={ODBC Driver 18 for SQL Server};SERVER=localhost;"
            "DATABASE=master;Trusted_Connection=yes;Encrypt=yes;"
            "TrustServerCertificate=yes",  # Diagnostic local probe only.
            timeout=5,
        ) as connection:
            row = connection.execute(
                "SELECT CAST(SERVERPROPERTY('ProductVersion') AS nvarchar(100)), "
                "CAST(SERVERPROPERTY('Edition') AS nvarchar(100))"
            ).fetchone()
            print(json.dumps({"status": "PASS", "version": row[0], "edition": row[1]}))
        from sqlalchemy import create_engine, text
        from sqlalchemy.engine import URL

        diagnostic_url = URL.create(
            "mssql+pyodbc",
            query={
                "odbc_connect": (
                    "DRIVER={ODBC Driver 18 for SQL Server};SERVER=localhost;"
                    "DATABASE=master;Trusted_Connection=yes;Encrypt=yes;"
                    "TrustServerCertificate=yes"
                )
            },
        )
        engine = create_engine(diagnostic_url, hide_parameters=True)
        try:
            with engine.connect() as connection:
                value = connection.execute(text("SELECT 1")).scalar_one()
                print(json.dumps({"sqlalchemy": "PASS", "select_one": value}))
        finally:
            engine.dispose()
        return 0
    except ImportError:
        print(json.dumps({"status": "BLOCKED", "reason": "pyodbc unavailable"}))
    except Exception as error:
        # Do not dump connection strings or account details.
        print(
            json.dumps(
                {
                    "status": "BLOCKED",
                    "type": type(error).__name__,
                    "sqlstate": str(error.args[0]) if error.args else "unknown",
                }
            )
        )
    return 1


if __name__ == "__main__":
    sys.exit(main())
