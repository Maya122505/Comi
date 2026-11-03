"""NL phased migration rehearsal; reuse known development rehearsal DB, no reset/drop."""

import concurrent.futures
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from backend.app.development_db import development_engine
from backend.app.models import metadata
from backend.app.models.patch_a import apply_patch_a
from backend.app.models.schema import build_metadata, manifest

engine = development_engine(rehearsal=True)
base = build_metadata(apply_patch_a(manifest))
checks = []


def check(name, value):
    checks.append({"id": name, "passed": bool(value)})
    assert value, name


def upgrade(cn, head):
    cfg = Config("backend/alembic.ini")
    cfg.attributes["connection"] = cn
    command.upgrade(cfg, head)


tag = "nl_" + uuid.uuid4().hex
ing = group = unit = None
try:
    with engine.begin() as cn:
        if (
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            != "20261031_0002"
        ):
            raise RuntimeError("Expected rehearsal patchA head; no reset")
        group = cn.execute(
            base.tables["dbo.NhomNguyenLieu"].insert().values(tenNhom=tag, moTa="Test")
        ).inserted_primary_key[0]
        unit = cn.execute(
            base.tables["dbo.DonVi"]
            .insert()
            .values(tenDonVi=tag, kyHieu="g", nhomDoLuong="KHOI_LUONG")
        ).inserted_primary_key[0]
        ing = cn.execute(
            base.tables["dbo.NguyenLieu"]
            .insert()
            .values(
                maNhom=group,
                maDonViChuan=unit,
                maDonViTinhGia=unit,
                tenNguyenLieu=tag,
                tenNguyenLieuChuanHoa=tag,
                giaThamChieu=1,
                trangThai="DANG_SU_DUNG",
            )
        ).inserted_primary_key[0]
        before = dict(
            cn.execute(
                sa.select(base.tables["dbo.NguyenLieu"]).where(
                    base.tables["dbo.NguyenLieu"].c.maNguyenLieu == ing
                )
            )
            .mappings()
            .one()
        )
    with engine.begin() as cn:
        upgrade(cn, "20261101_0003")
    try:
        with engine.begin() as cn:
            upgrade(cn, "20261101_0004")
            raise RuntimeError("intentional phase2 rollback")
    except RuntimeError as e:
        if str(e) != "intentional phase2 rollback":
            raise
    with engine.connect() as cn:
        check(
            "phase1_revision_survives",
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261101_0003",
        )
        check(
            "column_rollback",
            cn.exec_driver_sql("SELECT COL_LENGTH(N'dbo.NguyenLieu',N'maNghiepVu')").scalar_one()
            is None,
        )
        consumed = cn.exec_driver_sql(
            "SELECT CAST(current_value AS bigint) FROM sys.sequences WHERE name='Seq_NguyenLieuBusinessCode'"
        ).scalar_one()
    with engine.begin() as cn:
        upgrade(cn, "20261101_0004")
    obj = metadata.tables["dbo.NguyenLieu"]
    with engine.connect() as cn:
        row = dict(cn.execute(sa.select(obj).where(obj.c.maNguyenLieu == ing)).mappings().one())
        code = row.pop("maNghiepVu")
        check("business_data_preserved", row == before)
        check("rollback_number_not_reused", int(code[2:]) > consumed)
        check(
            "one_column_added",
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id WHERE t.is_ms_shipped=0 AND t.name<>'alembic_version'"
            ).scalar_one()
            == 157,
        )
    for code in [
        "NL1",
        "NL10",
        "NL10000",
        "NL9223372036854775807",
        "NL0",
        "NL01",
        "nl1",
        "NL+1",
        "NL-1",
        "NL1 ",
        "NL",
        "NL9223372036854775808",
    ]:
        valid = False
        with engine.connect() as cn:
            tx = cn.begin()
            try:
                cn.execute(obj.update().where(obj.c.maNguyenLieu == ing).values(maNghiepVu=code))
                valid = True
            except sa.exc.IntegrityError:
                pass
            finally:
                tx.rollback()
        check(
            "canonical_" + code,
            valid == (code in ["NL1", "NL10", "NL10000", "NL9223372036854775807"]),
        )

    def allocate(_):
        with engine.begin() as cn:
            return cn.exec_driver_sql(
                "SELECT NEXT VALUE FOR dbo.Seq_NguyenLieuBusinessCode"
            ).scalar_one()

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        numbers = list(pool.map(allocate, range(32)))
    check("concurrent_sequence_unique", len(set(numbers)) == 32)
    with engine.connect() as cn:
        tx = cn.begin()
        lost = cn.exec_driver_sql(
            "SELECT NEXT VALUE FOR dbo.Seq_NguyenLieuBusinessCode"
        ).scalar_one()
        tx.rollback()
    check("runtime_rollback_not_reused", allocate(0) > lost)
    with engine.begin() as cn:
        values = dict(before)
        values.pop("maNguyenLieu")
        values["tenNguyenLieu"] = tag + " extra"
        values["tenNguyenLieuChuanHoa"] = tag + " extra"
        extra = cn.execute(obj.insert().values(**values)).inserted_primary_key[0]
        assigned = cn.scalar(sa.select(obj.c.maNghiepVu).where(obj.c.maNguyenLieu == extra))
        check("orm_auto_allocates", assigned.startswith("NL") and int(assigned[2:]) > lost)
        try:
            nested = cn.begin_nested()
            cn.execute(obj.update().where(obj.c.maNguyenLieu == extra).values(maNghiepVu=code))
            nested.rollback()
        except sa.exc.IntegrityError:
            nested.rollback()
        cn.execute(obj.delete().where(obj.c.maNguyenLieu == extra))
    with engine.begin() as cn:
        upgrade(cn, "head")
    check("head_noop", True)
finally:
    with engine.begin() as cn:
        if ing:
            cn.execute(
                base.tables["dbo.NguyenLieu"]
                .delete()
                .where(base.tables["dbo.NguyenLieu"].c.maNguyenLieu == ing)
            )
        if group:
            cn.execute(
                base.tables["dbo.NhomNguyenLieu"]
                .delete()
                .where(base.tables["dbo.NhomNguyenLieu"].c.maNhom == group)
            )
        if unit:
            cn.execute(
                base.tables["dbo.DonVi"].delete().where(base.tables["dbo.DonVi"].c.maDonVi == unit)
            )
    engine.dispose()
    Path("docs/04-testing/nl-migration-results.json").write_text(
        json.dumps(
            {
                "checks": checks,
                "scope": "Known rehearsal DB phase1commit/phase2rollback/backfill/concurrency; fixtures cleaned; sequence retained",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
print(len(checks), "NL migration checks PASS")
