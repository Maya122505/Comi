"""One-time user-authorized deletion of legacy dishes and four development plans."""

import json
import sys
from pathlib import Path

import sqlalchemy as sa

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.models import metadata
from scripts.classify_legacy_dishes import KINDS
from scripts.seed_student_recipe_batch import (
    ROOT,
    backup,
    capture,
    development_engine,
    digest,
    schema_hash,
)

OUT = ROOT / "docs/04-testing/delete-legacy29-20261107"


def perform(cn):
    # Serialize against normal development writers for this short destructive transaction.
    for table in metadata.sorted_tables:
        cn.exec_driver_sql(
            f"SELECT COUNT_BIG(*) FROM dbo.[{table.name}] WITH (TABLOCKX,HOLDLOCK)"
        ).scalar_one()
    before = capture(cn)
    schema = schema_hash(cn)
    accounts = {r["maTaiKhoan"]: r for r in before["TaiKhoan"]}
    assert accounts[25]["email"] == "sinhvien.test@example.com"
    targets = {417: 615, 418: 615, 419: 615, 738: 25}
    plans = [r for r in before["ThucDon"] if r["maThucDon"] in targets]
    assert len(plans) == 4 and all(r["maTaiKhoan"] == targets[r["maThucDon"]] for r in plans)
    assert set(KINDS) <= {r["maMon"] for r in before["MonAn"]}
    versions = {r["maPhienBan"] for r in before["PhienBanMon"] if r["maMon"] in KINDS}
    meals = {r["maBuaAn"] for r in before["BuaAn"] if r["maThucDon"] in targets}
    batches = {r["maDotMua"] for r in before["DotMua"] if r["maThucDon"] in targets}
    assert not any(
        r["maPhienBan"] in versions and r["maBuaAn"] not in meals for r in before["MonTrongBua"]
    )
    assert not any(r.get("maPhienBanSauDuyet") in versions for r in before["DeXuatMon"])
    assert not any(r["maDotMua"] in batches and r["maBuaAn"] not in meals for r in before["BuaAn"])
    filters = {
        "MonAn": ("maMon", set(KINDS)),
        "PhienBanMon": ("maPhienBan", versions),
        "ThucDon": ("maThucDon", set(targets)),
        "BuaAn": ("maBuaAn", meals),
        "DotMua": ("maDotMua", batches),
        "NguyenLieuDot": ("maDotMua", batches),
        "MonTrongBua": ("maBuaAn", meals),
        "NguyenLieuKeHoach": ("maBuaAn", meals),
    }
    for name in ["CongThucNguyenLieu", "MonDungCu", "BuaPhuHop"]:
        filters[name] = ("maPhienBan", versions)
    expected = {
        name: [
            r for r in rows if name not in filters or r[filters[name][0]] not in filters[name][1]
        ]
        for name, rows in before.items()
    }
    deleted = {}
    for table in reversed(metadata.sorted_tables):
        if table.name in filters:
            col, ids = filters[table.name]
            result = cn.execute(sa.delete(table).where(table.c[col].in_(ids)))
            deleted[table.name] = result.rowcount
            assert result.rowcount == len(before[table.name]) - len(expected[table.name])
    after = capture(cn)
    assert {n: digest(v) for n, v in expected.items()} == {n: digest(v) for n, v in after.items()}
    assert schema_hash(cn) == schema
    assert not cn.exec_driver_sql(
        "SELECT name FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1"
    ).all()
    assert not cn.exec_driver_sql(
        "SELECT name FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1"
    ).all()
    cursor = cn.exec_driver_sql("DBCC CHECKCONSTRAINTS WITH ALL_CONSTRAINTS")
    assert not cursor.returns_rows or not cursor.fetchall()
    return {
        "deleted": deleted,
        "dishIds": sorted(KINDS),
        "versionIds": sorted(versions),
        "planOwners": targets,
        "beforeHashes": {n: digest(v) for n, v in before.items()},
        "afterHashes": {n: digest(v) for n, v in after.items()},
        "remainingCounts": {n: len(v) for n, v in after.items()},
        "schemaHash": schema,
        "retainedRowsExactMatch": True,
        "constraintCheckPass": True,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    assert not (OUT / "apply.json").exists(), "Already applied; never rerun"
    engine = development_engine()
    try:
        with engine.connect() as cn:
            tx = cn.begin()
            try:
                rehearsal = perform(cn)
            finally:
                tx.rollback()
            assert {n: digest(v) for n, v in capture(cn).items()} == rehearsal["beforeHashes"]
        (OUT / "rehearse.json").write_text(
            json.dumps(rehearsal, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
        )
        saved_backup = backup(engine)
        with engine.connect() as cn:
            tx = cn.begin()
            try:
                assert {n: digest(v) for n, v in capture(cn).items()} == rehearsal["beforeHashes"]
                result = perform(cn)
                assert result["afterHashes"] == rehearsal["afterHashes"]
                tx.commit()
            finally:
                if tx.is_active:
                    tx.rollback()
            assert {n: digest(v) for n, v in capture(cn).items()} == result["afterHashes"]
        result["backup"] = saved_backup
        (OUT / "apply.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
        )
        print(
            json.dumps(
                {
                    "deleted": result["deleted"],
                    "remainingDishes": result["remainingCounts"]["MonAn"],
                    "rollbackVerified": True,
                    "backupVerified": True,
                    "retainedRowsExactMatch": True,
                }
            )
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
