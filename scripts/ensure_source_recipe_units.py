"""Add source-display unit catalog rows only; never invent conversion factors."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
UNITS = [
    ("Mililít", "ml", "THE_TICH"),
    ("Lít", "l", "THE_TICH"),
    ("Quả", "quả", "DEM"),
    ("Trái", "trái", "DEM"),
    ("Miếng", "miếng", "DEM"),
    ("Củ", "củ", "DEM"),
    ("Tép", "tép", "DEM"),
    ("Bó", "bó", "DEM"),
    ("Muỗng canh", "muỗng canh", "THE_TICH"),
    ("Muỗng cà phê", "muỗng cà phê", "THE_TICH"),
    ("Muỗng", "muỗng", "THE_TICH"),
    ("Chén", "chén", "THE_TICH"),
    ("Bát", "bát", "THE_TICH"),
]


def snapshot(cn, table):
    rows = [
        json.dumps(dict(r), sort_keys=True, ensure_ascii=False, default=str)
        for r in cn.exec_driver_sql(f"SELECT * FROM dbo.[{table}]").mappings().all()
    ]
    return hashlib.sha256("\n".join(sorted(rows)).encode()).hexdigest()


def main():
    from backend.app.development_db import development_engine, require_development

    require_development()
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    engine = development_engine()
    with engine.begin() as cn:
        assert cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() == "Comi_Development"
        tables = [
            r[0]
            for r in cn.exec_driver_sql(
                "SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name NOT IN ('alembic_version','sysdiagrams','DonVi')"
            )
        ]
        before = {t: snapshot(cn, t) for t in tables}
        old = [
            tuple(r)
            for r in cn.exec_driver_sql(
                "SELECT maDonVi,tenDonVi,kyHieu,nhomDoLuong FROM dbo.DonVi WITH (TABLOCKX,HOLDLOCK)"
            )
        ]
        created = []
        for name, symbol, group in UNITS:
            matches = [r for r in old if r[2] == symbol]
            assert len(matches) <= 1, "Duplicate source unit: review catalog"
            if matches:
                continue
            if args.apply:
                identity = cn.exec_driver_sql(
                    "INSERT dbo.DonVi(tenDonVi,kyHieu,nhomDoLuong) OUTPUT INSERTED.maDonVi VALUES(?,?,?)",
                    (name, symbol, group),
                ).scalar_one()
                created.append(
                    {"maDonVi": identity, "tenDonVi": name, "kyHieu": symbol, "nhomDoLuong": group}
                )
            else:
                created.append({"would_add": symbol})
        assert all(snapshot(cn, t) == h for t, h in before.items())
        now = [
            tuple(r)
            for r in cn.exec_driver_sql("SELECT maDonVi,tenDonVi,kyHieu,nhomDoLuong FROM dbo.DonVi")
        ]
        assert set(old) <= set(now)
        result = {
            "applied": args.apply,
            "schema_changed": False,
            "other_25_table_hashes_unchanged": True,
            "old_units_unchanged": True,
            "created": created,
            "conversion_factors_added": 0,
        }
    engine.dispose()
    if args.apply:
        (ROOT / "docs/04-testing/source-recipe-units-added.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
