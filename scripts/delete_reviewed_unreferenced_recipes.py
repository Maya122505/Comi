"""Delete only the exact 74 reviewed unreferenced development dishes, after backup."""

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def digest(rows):
    values = [json.dumps(dict(r), sort_keys=True, ensure_ascii=False, default=str) for r in rows]
    return {
        "rows": len(values),
        "sha256": hashlib.sha256("\n".join(sorted(values)).encode()).hexdigest(),
    }


def main():
    import sqlalchemy as sa

    from backend.app.development_db import development_engine, require_development
    from backend.app.models import metadata

    require_development()
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    assert not (ROOT / "docs/04-testing/recipe-cleanup-74-receipt.json").exists(), "Cleanup already applied; do not rerun against new data"
    review_path = ROOT / "docs/05-data/recipe-delete-scope-20261106.json"
    review = json.loads(review_path.read_text(encoding="utf-8"))
    chosen = [
        r
        for r in review["dishes"]
        if r["delete_safety"] == "UNREFERENCED_BUT_REVIEW_REASON_REQUIRED"
    ]
    ids = [r["maMon"] for r in chosen]
    assert len(ids) == 74 and len(set(ids)) == 74
    reviewed_versions = {v for r in chosen for v in r["versions"]}
    engine = development_engine()

    def t(n):
        return metadata.tables["dbo." + n]

    with engine.connect() as cn:
        assert cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() == "Comi_Development"
        assert (
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261106_0013"
        )
        directory = cn.exec_driver_sql(
            "SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))"
        ).scalar_one()
    if not args.apply:
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "dish_ids": ids,
                    "versions": len(reviewed_versions),
                    "history_deletion": False,
                }
            )
        )
        engine.dispose()
        return
    backup = (
        str(directory).rstrip("\\/")
        + "\\Comi_Development_BeforeRecipeCleanup_"
        + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        + ".bak"
    )
    master = development_engine(master=True, autocommit=True)
    with master.connect() as cn:
        cursor = cn.connection.driver_connection.cursor()
        for sql in [
            "BACKUP DATABASE [Comi_Development] TO DISK=? WITH COPY_ONLY,CHECKSUM",
            "RESTORE VERIFYONLY FROM DISK=? WITH CHECKSUM",
        ]:
            cursor.execute(sql, backup)
            while cursor.nextset():
                pass
        cursor.close()
    master.dispose()
    affected = {"MonAn", "PhienBanMon", "CongThucNguyenLieu", "MonDungCu", "BuaPhuHop"}

    def transaction(cn):
        for name in [
            "MonAn",
            "PhienBanMon",
            "MonTrongBua",
            "NguyenLieuKeHoach",
            "DeXuatMon",
            "CongThucNguyenLieu",
            "MonDungCu",
            "BuaPhuHop",
        ]:
            cn.exec_driver_sql(
                f"SELECT COUNT_BIG(*) FROM dbo.[{name}] WITH (TABLOCKX,HOLDLOCK)"
            ).scalar_one()
        current = (
            cn.execute(
                sa.select(t("PhienBanMon").c.maPhienBan).where(t("PhienBanMon").c.maMon.in_(ids))
            )
            .scalars()
            .all()
        )
        assert set(current) == reviewed_versions, "Reviewed versions changed: abort"
        assert (
            cn.scalar(
                sa.select(sa.func.count())
                .select_from(t("MonAn"))
                .where(t("MonAn").c.maMon.in_(ids))
            )
            == 74
        )
        for name, col in [
            ("MonTrongBua", "maPhienBan"),
            ("NguyenLieuKeHoach", "maPhienBan"),
            ("DeXuatMon", "maPhienBanSauDuyet"),
        ]:
            assert (
                cn.scalar(
                    sa.select(sa.func.count())
                    .select_from(t(name))
                    .where(t(name).c[col].in_(current))
                )
                == 0
            ), "New reference: do not delete"
        where = {
            "MonAn": t("MonAn").c.maMon.not_in(ids),
            "PhienBanMon": t("PhienBanMon").c.maPhienBan.not_in(current),
        }
        for name in affected - {"MonAn", "PhienBanMon"}:
            where[name] = t(name).c.maPhienBan.not_in(current)
        before = {
            name: digest(
                cn.execute(
                    sa.select(table).where(where[name]) if name in affected else sa.select(table)
                )
                .mappings()
                .all()
            )
            for name, table in [(table.name, table) for table in metadata.tables.values()]
        }
        deleted = {}
        for name in ["CongThucNguyenLieu", "MonDungCu", "BuaPhuHop", "PhienBanMon"]:
            deleted[name] = cn.execute(
                t(name).delete().where(t(name).c.maPhienBan.in_(current))
            ).rowcount
        deleted["MonAn"] = cn.execute(
            t("MonAn").delete().where(t("MonAn").c.maMon.in_(ids))
        ).rowcount
        after = {
            table.name: digest(cn.execute(sa.select(table)).mappings().all())
            for table in metadata.tables.values()
        }
        assert before == after, "Untargeted data changed"
        checked = cn.exec_driver_sql("DBCC CHECKCONSTRAINTS WITH ALL_CONSTRAINTS, NO_INFOMSGS")
        assert not (checked.all() if checked.returns_rows else [])
        return deleted, after

    with engine.connect() as cn:
        original = {
            table.name: digest(cn.execute(sa.select(table)).mappings().all())
            for table in metadata.tables.values()
        }
        cn.rollback()
        tx = cn.begin()
        try:
            dry_deleted, dry_kept = transaction(cn)
        finally:
            tx.rollback()
        restored = {
            table.name: digest(cn.execute(sa.select(table)).mappings().all())
            for table in metadata.tables.values()
        }
        assert original == restored, "Dry-run rollback did not restore data"
    with engine.begin() as cn:
        deleted, kept = transaction(cn)
    assert dry_deleted == deleted and dry_kept == kept
    receipt = {
        "passed": True,
        "database": "Comi_Development",
        "backup": backup,
        "backup_verify": "PASS",
        "rollback_rehearsal": "PASS",
        "review_sha256": hashlib.sha256(review_path.read_bytes()).hexdigest(),
        "deleted_dish_ids": ids,
        "deleted": deleted,
        "retained_hashes": kept,
        "account_history_deleted": False,
        "schema_changed": False,
    }
    (ROOT / "docs/04-testing/recipe-cleanup-74-receipt.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    engine.dispose()
    print(
        json.dumps(
            {
                k: v
                for k, v in receipt.items()
                if k not in ("retained_hashes", "deleted_dish_ids", "backup")
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
