"""Patch A rehearsal on a dedicated allowlisted development DB; never reset/drop."""

import hashlib
import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from menu_fixture import MenuFixture, t

from backend.app.development_db import development_engine
from backend.app.models import metadata
from backend.app.services import shopping

checks = []


def check(name, value):
    checks.append({"id": name, "passed": bool(value)})
    assert value, name


def migrate(cn, revision):
    cfg = Config("backend/alembic.ini")
    cfg.attributes["connection"] = cn
    command.upgrade(cfg, revision)


def fingerprint(cn):
    data = {
        name: sorted([repr(tuple(r)) for r in cn.execute(sa.select(table)).all()])
        for name, table in metadata.tables.items()
    }
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


master = development_engine(master=True, autocommit=True)
with master.connect() as cn:
    if cn.exec_driver_sql("SELECT DB_ID(N'MamPlan_PatchA_Rehearsal')").scalar_one() is None:
        cn.exec_driver_sql("CREATE DATABASE [MamPlan_PatchA_Rehearsal]")
master.dispose()
engine = development_engine(rehearsal=True)
f = MenuFixture(engine)
try:
    with engine.begin() as cn:
        tables = (
            cn.exec_driver_sql("SELECT name FROM sys.tables WHERE is_ms_shipped=0").scalars().all()
        )
        if tables and "alembic_version" not in tables:
            raise RuntimeError("Untracked rehearsal DB; do not adopt")
        if not tables:
            migrate(cn, "20261031_0001")
        current = cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
        if current != "20261031_0001":
            raise RuntimeError("Rehearsal already upgraded; refusing reset/downgrade")
    f.create()
    with engine.begin() as cn:
        batch = shopping.create(
            cn, f.accounts[0], f.ids["ThucDon"], "Rehearsal", "2020-01-01", f.meals
        )["maDotMua"]
        shopping.purchased(cn, f.accounts[0], batch, f.ids["NguyenLieu"], True)
        shopping.actual(cn, f.accounts[0], batch, 0, "2020-01-01")
        before = fingerprint(cn)
    try:
        with engine.begin() as cn:
            migrate(cn, "20261031_0002")
            raise RuntimeError("intentional migration rollback")
    except RuntimeError as err:
        if str(err) != "intentional migration rollback":
            raise
    with engine.connect() as cn:
        check(
            "ddl_revision_rollback",
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261031_0001",
        )
        check(
            "ddl_nullable_rollback",
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.columns WHERE object_id=OBJECT_ID(N'dbo.NguyenLieuDot') AND is_nullable=1"
            ).scalar_one()
            == 1,
        )
        check("data_after_rollback", fingerprint(cn) == before)
    with engine.begin() as cn:
        migrate(cn, "20261031_0002")
    with engine.connect() as cn:
        check("populated_data_preserved", fingerprint(cn) == before)
        check(
            "head_upgraded",
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261031_0002",
        )
        check(
            "business_table_count",
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.tables WHERE is_ms_shipped=0 AND name<>'alembic_version'"
            ).scalar_one()
            == 29,
        )
        check(
            "business_column_count",
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id WHERE t.is_ms_shipped=0 AND t.name<>'alembic_version'"
            ).scalar_one()
            == 156,
        )
        check(
            "trusted_checks",
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.check_constraints WHERE parent_object_id=OBJECT_ID(N'dbo.NguyenLieuDot') AND (is_disabled=1 OR is_not_trusted=1)"
            ).scalar_one()
            == 0,
        )
    fields = ["maDonViChot", "kyHieuDonViChot", "soLuongCanMua"]
    for bits in itertools.product([False, True], repeat=3):
        values = dict(
            zip(
                fields,
                [
                    f.ids["gram"] if bits[0] else None,
                    "g" if bits[1] else None,
                    10 if bits[2] else None,
                ],
            )
        )
        values["donGiaDuKien"] = None
        valid = False
        with engine.connect() as cn:
            tx = cn.begin()
            try:
                cn.execute(
                    t("NguyenLieuDot")
                    .update()
                    .where(t("NguyenLieuDot").c.maDotMua == batch)
                    .values(**values)
                )
                valid = True
            except sa.exc.IntegrityError:
                pass
            finally:
                tx.rollback()
        check("null_matrix_" + str(bits), valid == (all(bits) or not any(bits)))
    for name, values in [
        ("zero", {"soLuongCanMua": 0}),
        ("negative", {"soLuongCanMua": -1}),
        (
            "price_without_summary",
            {
                "maDonViChot": None,
                "kyHieuDonViChot": None,
                "soLuongCanMua": None,
                "donGiaDuKien": 1,
            },
        ),
        ("fraction_money", {"thanhTienDuKien": 1.5}),
        ("bad_unit_fk", {"maDonViChot": -1}),
    ]:
        rejected = False
        with engine.connect() as cn:
            tx = cn.begin()
            try:
                cn.execute(
                    t("NguyenLieuDot")
                    .update()
                    .where(t("NguyenLieuDot").c.maDotMua == batch)
                    .values(**values)
                )
            except sa.exc.IntegrityError:
                rejected = True
            finally:
                tx.rollback()
        check("reject_" + name, rejected)
    with engine.begin() as cn:
        migrate(cn, "head")
    check("upgrade_head_idempotent", True)
finally:
    f.cleanup()
    engine.dispose()
    Path("docs/04-testing/patch-a-migration-results.json").write_text(
        json.dumps(
            {
                "checks": checks,
                "scope": "Dedicated MamPlan_PatchA_Rehearsal; populated baseline upgrade + forced rollback; fixtures cleaned; DB retained",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
print(len(checks), "checks PASS")
