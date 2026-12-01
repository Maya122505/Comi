"""Authorized one-time reset of one development student's data, preserving login."""

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EMAIL = "sinhvien.test@example.com"
ACCOUNT = 25


def digest(rows):
    values = [json.dumps(dict(r), ensure_ascii=False, sort_keys=True, default=str) for r in rows]
    return {
        "rows": len(values),
        "sha256": hashlib.sha256("\n".join(sorted(values)).encode()).hexdigest(),
    }


def main():
    import sqlalchemy as sa

    from backend.app.development_db import development_engine, require_development
    from backend.app.models import metadata
    from backend.app.services import menus, profile

    require_development()
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    assert args.email == EMAIL, "This authorization is for the named account only"
    receipt_file = ROOT / "docs/04-testing/student-25-data-reset.json"
    assert not receipt_file.exists(), "One-time reset already executed: do not erase new user data"
    engine = development_engine()

    def t(n):
        return metadata.tables["dbo." + n]

    def scope(cn):
        account = (
            cn.execute(sa.select(t("TaiKhoan")).where(t("TaiKhoan").c.email == EMAIL))
            .mappings()
            .one()
        )
        assert account["maTaiKhoan"] == ACCOUNT and account["vaiTro"] == "SINH_VIEN"
        menus.lock_account(cn, ACCOUNT, True)

        def ids(name, col, predicate):
            return cn.execute(sa.select(t(name).c[col]).where(predicate)).scalars().all()

        plans = ids("ThucDon", "maThucDon", t("ThucDon").c.maTaiKhoan == ACCOUNT)
        meals = ids("BuaAn", "maBuaAn", t("BuaAn").c.maThucDon.in_(plans))
        batches = ids("DotMua", "maDotMua", t("DotMua").c.maThucDon.in_(plans))
        profiles = ids("HoSoAnUong", "maHoSo", t("HoSoAnUong").c.maTaiKhoan == ACCOUNT)
        proposals = ids("DeXuatMon", "maDeXuat", t("DeXuatMon").c.maNguoiGui == ACCOUNT)
        assert (
            cn.scalar(
                sa.select(sa.func.count())
                .select_from(t("ThongBao"))
                .where(
                    t("ThongBao").c.maDeXuat.in_(proposals), t("ThongBao").c.maTaiKhoan != ACCOUNT
                )
            )
            == 0
        ), "Other recipients' notifications require separate review"
        assert (
            cn.scalar(
                sa.select(sa.func.count())
                .select_from(t("DeXuatMon"))
                .where(
                    t("DeXuatMon").c.maNguoiDuyet == ACCOUNT, t("DeXuatMon").c.maNguoiGui != ACCOUNT
                )
            )
            == 0
        ), "Other proposal reviews must be preserved"
        predicates = {
            "ThongBao": t("ThongBao").c.maTaiKhoan == ACCOUNT,
            "HoSoAnUong": t("HoSoAnUong").c.maTaiKhoan == ACCOUNT,
            "ThucDon": t("ThucDon").c.maThucDon.in_(plans),
            "BuaAn": t("BuaAn").c.maBuaAn.in_(meals),
            "DotMua": t("DotMua").c.maDotMua.in_(batches),
            "DeXuatMon": t("DeXuatMon").c.maDeXuat.in_(proposals),
        }
        for name in ["HoSoDungCu", "NgayAnChay", "NguyenLieuCanTranh"]:
            predicates[name] = t(name).c.maHoSo.in_(profiles)
        for name in ["MonTrongBua", "NguyenLieuKeHoach"]:
            predicates[name] = t(name).c.maBuaAn.in_(meals)
        predicates["NguyenLieuDot"] = t("NguyenLieuDot").c.maDotMua.in_(batches)
        for name in ["DeXuatBua", "DeXuatDungCu", "DeXuatThanhPhan"]:
            predicates[name] = t(name).c.maDeXuat.in_(proposals)
        return predicates, account

    with engine.begin() as cn:
        assert cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() == "Comi_Development"
        assert (
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261106_0013"
        )
        predicates, account = scope(cn)
        counts = {
            name: cn.scalar(sa.select(sa.func.count()).select_from(t(name)).where(predicate))
            for name, predicate in predicates.items()
        }
        directory = cn.exec_driver_sql(
            "SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))"
        ).scalar_one()
    if not args.apply:
        print(json.dumps({"account_id": ACCOUNT, "would_delete": counts, "keep_account": True}))
        engine.dispose()
        return
    backup = (
        str(directory).rstrip("\\/")
        + "\\Comi_Development_BeforeStudent25Reset_"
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
    order = [
        "ThongBao",
        "DeXuatThanhPhan",
        "DeXuatDungCu",
        "DeXuatBua",
        "DeXuatMon",
        "NguyenLieuDot",
        "NguyenLieuKeHoach",
        "MonTrongBua",
        "BuaAn",
        "DotMua",
        "ThucDon",
        "HoSoDungCu",
        "NgayAnChay",
        "NguyenLieuCanTranh",
        "HoSoAnUong",
    ]

    def transaction(cn):
        predicates, account = scope(cn)
        before = {
            table.name: digest(
                cn.execute(
                    sa.select(table).where(~predicates[table.name])
                    if table.name in predicates
                    else sa.select(table)
                )
                .mappings()
                .all()
            )
            for table in metadata.tables.values()
        }
        deleted = {
            name: cn.execute(t(name).delete().where(predicates[name])).rowcount for name in order
        }
        assert deleted == counts, "User scope changed: abort instead of deleting extra data"
        after = {
            table.name: digest(cn.execute(sa.select(table)).mappings().all())
            for table in metadata.tables.values()
        }
        assert before == after, "Untargeted data changed"
        empty = profile.current(cn, ACCOUNT)
        assert not empty["complete"] and empty["nganSachTuan"] is None and not empty["dungCu"]
        result = cn.exec_driver_sql("DBCC CHECKCONSTRAINTS WITH ALL_CONSTRAINTS, NO_INFOMSGS")
        assert not (result.all() if result.returns_rows else [])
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
        assert original == {
            table.name: digest(cn.execute(sa.select(table)).mappings().all())
            for table in metadata.tables.values()
        }
    with engine.begin() as cn:
        deleted, kept = transaction(cn)
    assert dry_deleted == deleted and dry_kept == kept
    receipt = {
        "passed": True,
        "account_id": ACCOUNT,
        "email": EMAIL,
        "account_and_credentials_unchanged": True,
        "profile_and_history_empty": True,
        "other_accounts_unchanged": True,
        "backup": backup,
        "backup_verify": "PASS",
        "rollback_rehearsal": "PASS",
        "deleted": deleted,
        "retained_hashes": kept,
        "schema_changed": False,
    }
    receipt_file.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    engine.dispose()
    print(
        json.dumps(
            {k: v for k, v in receipt.items() if k not in ("backup", "retained_hashes")},
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
