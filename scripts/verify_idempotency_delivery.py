"""Read-only delivery audit: protected sources, schema, cleanup and live health."""

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.development_db import development_engine

checks = []


def check(name, value):
    checks.append(dict(id=name, passed=bool(value)))
    assert value, name


for source in json.loads(Path("docs/00-intake/source-manifest.json").read_text(encoding="utf-8")):
    check(
        "source " + source["path"],
        hashlib.sha256(Path(source["path"]).read_bytes()).hexdigest() == source["sha256"],
    )
expected = Path("docs/02-architecture/rc1-approved-sha256.txt").read_text().strip()
for path in [
    "docs/02-architecture/schema-final-tables.json",
    "backend/app/models/rc1.json",
    "backend/alembic/rc1.json",
]:
    check("frozen " + path, hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected)
baseline = json.loads(
    Path("docs/04-testing/idempotency-db-objects.json").read_text(encoding="utf-8")
)
queries = {
    "columns": "SELECT t.name AS table_name,c.name,ty.name AS type_name,c.max_length,c.precision,c.scale,c.is_nullable,c.is_identity,c.collation_name FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id JOIN sys.types ty ON ty.user_type_id=c.user_type_id WHERE t.is_ms_shipped=0 ORDER BY t.name,c.column_id",
    "constraints": "SELECT t.name AS table_name,o.name,o.type_desc FROM sys.objects o JOIN sys.tables t ON t.object_id=o.parent_object_id WHERE o.type IN ('PK','F','UQ','C','D') ORDER BY t.name,o.type,o.name",
    "indexes": "SELECT t.name AS table_name,i.name,i.is_unique,i.is_primary_key,i.filter_definition,i.ignore_dup_key FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id WHERE i.index_id>0 ORDER BY t.name,i.name",
}
engine = development_engine()
try:
    with engine.connect() as cn:
        check(
            "head unchanged",
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261102_0005",
        )
        for key, query in queries.items():
            check(
                "schema " + key + " unchanged",
                [dict(r) for r in cn.exec_driver_sql(query).mappings()] == baseline[key],
            )
        check(
            "no fixture accounts",
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM dbo.TaiKhoan WHERE email LIKE 'menu[_]%@example.invalid' OR email LIKE 'admin[_]menu[_]%@example.invalid' OR email LIKE 'admin2[_]menu[_]%@example.invalid'"
            ).scalar_one()
            == 0,
        )
        check(
            "no fixture recipe versions",
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM dbo.PhienBanMon WHERE tenMon LIKE 'menu[_]%' OR tenMon LIKE 'rc1[_]%'"
            ).scalar_one()
            == 0,
        )
    health = json.load(urllib.request.urlopen("http://127.0.0.1:8000/api/health", timeout=10))
    check("live app healthy", health["status"] == "ok")
    openapi = json.load(
        urllib.request.urlopen("http://127.0.0.1:8000/api/openapi.json", timeout=10)
    )
    check("live API deployed", "/api/catalog/dishes/{identity}" in openapi["paths"])
    check("notification read endpoint", "/api/notifications/{identity}/read" in openapi["paths"])
    check(
        "submit requestkey required",
        "clientRequestId" in openapi["components"]["schemas"]["Submission"]["required"],
    )
finally:
    engine.dispose()
    Path("docs/04-testing/idempotency-delivery-audit.json").write_text(
        json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8"
    )
print(f"{len(checks)} read-only delivery checks PASS")
