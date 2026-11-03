"""Rehearse approved0005 on the dedicated existing rehearsal DB only."""

import concurrent.futures
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from idempotency_migration_helpers import fingerprint
from sqlalchemy.exc import IntegrityError

from backend.app.development_db import development_engine
from backend.app.models import metadata
from backend.app.services import auth

engine = development_engine(rehearsal=True)
checks = []
accounts = []
tag = "idem_rehearsal_" + uuid.uuid4().hex[:12]
p = metadata.tables["dbo.DeXuatMon"]
a = metadata.tables["dbo.TaiKhoan"]


def check(name, ok):
    checks.append(dict(id=name, passed=bool(ok)))
    assert ok, name


def upgrade(cn):
    cfg = Config("backend/alembic.ini")
    cfg.attributes["connection"] = cn
    command.upgrade(cfg, "20261102_0005")


def values(owner):
    return dict(
        maNguoiGui=owner,
        tenMon=tag,
        loaiChayMan="MAN",
        huongDanCheBien="Fixture.",
        trangThaiDuyet="CHO_DUYET",
        ngayGui=auth.utcnow(),
    )


try:
    with engine.connect() as cn:
        assert cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() == "MamPlan_PatchA_Rehearsal"
        assert (
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261101_0004"
        ), "Rehearsal must be at0004; do not reset"
    for i in range(2):
        accounts.append(
            auth.register(
                engine,
                "Idempotency rehearsal",
                tag + str(i) + "@example.invalid",
                "Rehearsal passphrase2026!",
            )["maTaiKhoan"]
        )
    with engine.begin() as cn:
        legacy = cn.execute(p.insert().values(**values(accounts[0]))).inserted_primary_key[0]
        before = fingerprint(cn)
    with engine.connect() as cn:
        tx = cn.begin()
        upgrade(cn)
        tx.rollback()
        check(
            "DDL rollback column",
            cn.exec_driver_sql(
                "SELECT COL_LENGTH(N'dbo.DeXuatMon',N'clientRequestId')"
            ).scalar_one()
            is None,
        )
        check(
            "DDL rollback revision",
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261101_0004",
        )
    with engine.begin() as cn:
        upgrade(cn)
        check("old business fields unchanged", fingerprint(cn) == before)
        row = cn.execute(
            sa.select(p.c.clientRequestId, p.c.requestPayloadHash).where(p.c.maDeXuat == legacy)
        ).one()
        check("legacy pair NULL", row == (None, None))
    for name, vals in [
        ("key only", dict(clientRequestId=uuid.uuid4())),
        ("hash only", dict(requestPayloadHash=b"x" * 32)),
    ]:
        rejected = False
        try:
            with engine.begin() as cn:
                cn.execute(p.update().where(p.c.maDeXuat == legacy).values(**vals))
        except IntegrityError:
            rejected = True
        check("pair CHECK " + name, rejected)
    key = uuid.uuid4()

    def writer(_):
        try:
            with engine.begin() as cn:
                cn.execute(
                    p.insert().values(
                        **values(accounts[0]), clientRequestId=key, requestPayloadHash=b"a" * 32
                    )
                )
            return "COMMIT"
        except IntegrityError:
            return "DUPLICATE"

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(writer, [0, 1]))
    check("physical two-connection UNIQUE", sorted(results) == ["COMMIT", "DUPLICATE"])
    with engine.begin() as cn:
        cn.execute(
            p.insert().values(
                **values(accounts[1]), clientRequestId=key, requestPayloadHash=b"b" * 32
            )
        )
        check("separate owner namespace", True)
        check(
            "trusted CHECK",
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.check_constraints WHERE name='CK_DeXuatMon_RequestPair' AND is_not_trusted=0 AND is_disabled=0"
            ).scalar_one()
            == 1,
        )
        check(
            "filtered UNIQUE shape",
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.DeXuatMon') AND name='UX_DeXuatMon_NguoiGui_RequestKey' AND is_unique=1 AND has_filter=1"
            ).scalar_one()
            == 1,
        )
        check("business columns159", sum(len(t.columns) for t in metadata.tables.values()) == 159)
finally:
    if accounts:
        with engine.begin() as cn:
            cn.execute(p.delete().where(p.c.maNguoiGui.in_(accounts)))
            cn.execute(a.delete().where(a.c.maTaiKhoan.in_(accounts)))
    engine.dispose()
    Path("docs/04-testing/idempotency-migration-results.json").write_text(
        json.dumps(checks, indent=2), encoding="utf-8"
    )
print(f"{len(checks)} migration rehearsal checks PASS")
