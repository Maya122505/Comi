"""Add authorized practical-unit estimates and reset exactly one development plan."""

import json
import sys
from pathlib import Path

import sqlalchemy as sa

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decimal import Decimal

from backend.app.models import metadata
from backend.app.services import proposals
from scripts.seed_student_recipe_batch import (
    ROOT,
    backup,
    capture,
    development_engine,
    digest,
    schema_hash,
    t,
)

OUT = ROOT / "docs/04-testing/practical-units-20261107"


def perform(cn):
    for table in metadata.sorted_tables:
        cn.exec_driver_sql(
            f"SELECT COUNT_BIG(*) FROM dbo.[{table.name}] WITH (TABLOCKX,HOLDLOCK)"
        ).scalar_one()
    before = capture(cn)
    schema = schema_hash(cn)
    source = json.loads(
        (ROOT / "docs/05-data/practical-unit-estimates-20261107.json").read_text(encoding="utf8")
    )
    assert (
        next(r for r in before["TaiKhoan"] if r["maTaiKhoan"] == 25)["email"]
        == "sinhvien.test@example.com"
    )
    plans = [r for r in before["ThucDon"] if r["maTaiKhoan"] == 25]
    assert {r["maThucDon"] for r in plans} == {739}, "Scope changed; review first"
    meals = {r["maBuaAn"] for r in before["BuaAn"] if r["maThucDon"] == 739}
    batches = {r["maDotMua"] for r in before["DotMua"] if r["maThucDon"] == 739}
    assert not any(r["maDotMua"] in batches and r["maBuaAn"] not in meals for r in before["BuaAn"])
    filters = {
        "ThucDon": ("maThucDon", {739}),
        "BuaAn": ("maBuaAn", meals),
        "DotMua": ("maDotMua", batches),
        "NguyenLieuDot": ("maDotMua", batches),
        "MonTrongBua": ("maBuaAn", meals),
        "NguyenLieuKeHoach": ("maBuaAn", meals),
    }
    expected = {
        n: [r for r in rows if n not in filters or r[filters[n][0]] not in filters[n][1]]
        for n, rows in before.items()
    }
    existing = {(r["maNguyenLieu"], r["maDonVi"]) for r in before["NguyenLieuDonVi"]}
    examples = []
    ingredients = {r["maNguyenLieu"]: r for r in before["NguyenLieu"]}
    for row in source["rows"]:
        assert (row["maNguyenLieu"], row["maDonVi"]) not in existing
        factor = Decimal(row["factor"]).quantize(Decimal(".000001"))
        assert factor > 0 and factor == factor.quantize(Decimal(".000001"))
        value = {
            "maNguyenLieu": row["maNguyenLieu"],
            "maDonVi": row["maDonVi"],
            "heSoQuyDoi": factor,
        }
        assert ingredients[row["maNguyenLieu"]]["tenNguyenLieu"] == row["name"]
        assert ingredients[row["maNguyenLieu"]]["maDonViChuan"] == 7
        cn.execute(t("NguyenLieuDonVi").insert().values(**value))
        expected["NguyenLieuDonVi"].append(value)
        # Exercise the real conversion/quote service for every new selectable unit.
        _, quote = proposals.prepare_lines(
            cn,
            [
                {
                    "maNguyenLieu": row["maNguyenLieu"],
                    "maDonVi": row["maDonVi"],
                    "soLuong": Decimal("1"),
                }
            ],
        )
        examples.append(
            {
                "ingredient": row["maNguyenLieu"],
                "unit": row["unit"],
                "factor": str(factor),
                "quote": quote,
            }
        )
    deleted = {}
    for table in reversed(metadata.sorted_tables):
        if table.name in filters:
            col, ids = filters[table.name]
            deleted[table.name] = cn.execute(sa.delete(table).where(table.c[col].in_(ids))).rowcount
    after = capture(cn)
    assert {n: digest(v) for n, v in expected.items()} == {n: digest(v) for n, v in after.items()}
    assert schema_hash(cn) == schema
    cursor = cn.exec_driver_sql("DBCC CHECKCONSTRAINTS WITH ALL_CONSTRAINTS")
    assert not cursor.returns_rows or not cursor.fetchall()
    return {
        "deleted": deleted,
        "addedFactors": len(source["rows"]),
        "ingredients": len({r["maNguyenLieu"] for r in source["rows"]}),
        "quoteChecks": examples,
        "schemaHash": schema,
        "beforeHashes": {n: digest(v) for n, v in before.items()},
        "afterHashes": {n: digest(v) for n, v in after.items()},
        "remainingCounts": {n: len(v) for n, v in after.items()},
        "retainedRowsExactMatch": True,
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
                    "addedFactors": result["addedFactors"],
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

