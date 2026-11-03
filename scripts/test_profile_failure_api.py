"""UC2 transaction failure after mutations: real SQL, private account, no schema change."""

import datetime as dt
import json
import sys
import uuid
from pathlib import Path

import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from backend.app.development_db import development_engine
    from backend.app.main import create_app
    from backend.app.services import auth, profile

    engine = development_engine()
    key = None
    checks = []

    def check(name, value):
        checks.append(dict(id=name, passed=bool(value)))
        assert value, name

    try:
        email = "profile_failure_" + uuid.uuid4().hex + "@example.invalid"
        password = "Profile failure fixture passphrase!"
        key = auth.register(engine, "UC2 rollback fixture", email, password)["maTaiKhoan"]
        with engine.begin() as cn:
            tools = list(
                cn.execute(sa.select(profile.table("DungCu").c.maDungCu).limit(2)).scalars()
            )
            assert len(tools) == 2
            profile.save(cn, key, "budget", {"nganSachTuan": 500000})
            profile.save(cn, key, "tools", {"dungCu": [tools[0]]})
            profile.save(
                cn, key, "diet", {"cheDoAn": "CHAY_LINH_HOAT", "ngayAnChay": [dt.date(2026, 11, 2)]}
            )
        app = create_app()
        app.state.db_engine = engine
        app.state.owns_db_engine = False
        with TestClient(app, raise_server_exceptions=False) as client:
            login = client.post("/api/auth/login", json={"email": email, "password": password})
            assert login.status_code == 200
            client.headers["X-CSRF-Token"] = login.json()["csrfToken"]
            for kind, table, operation, body in [
                ("budget", "HoSoAnUong", sa.sql.dml.Update, {"nganSachTuan": 600000}),
                ("tools", "HoSoDungCu", sa.sql.dml.Insert, {"dungCu": [tools[1]]}),
                (
                    "diet",
                    "NgayAnChay",
                    sa.sql.dml.Insert,
                    {"cheDoAn": "CHAY_LINH_HOAT", "ngayAnChay": ["2026-11-09"]},
                ),
            ]:
                before = client.get("/api/profile").json()

                def fail(cn, cursor, statement, parameters, context, executemany):
                    query = getattr(getattr(context, "compiled", None), "statement", None)
                    if isinstance(query, operation) and query.table.name == table:
                        raise SQLAlchemyError("private UC2 injected failure")

                sa.event.listen(engine, "before_cursor_execute", fail)
                try:
                    response = client.put("/api/profile/" + kind, json=body)
                finally:
                    sa.event.remove(engine, "before_cursor_execute", fail)
                check(kind + "_failure_503", response.status_code == 503)
                check(kind + "_private_error_not_exposed", "private UC2" not in response.text)
                check(
                    kind + "_whole_profile_rolled_back", client.get("/api/profile").json() == before
                )
                check(
                    kind + "_retry_succeeds",
                    client.put("/api/profile/" + kind, json=body).status_code == 200,
                )
            with engine.begin() as cn:
                cn.execute(
                    auth.SESSION.update()
                    .where(auth.SESSION.c.maTaiKhoan == key)
                    .values(
                        thoiDiemTao=auth.utcnow() - dt.timedelta(hours=25),
                        thoiDiemHetHan=auth.utcnow() - dt.timedelta(hours=1),
                    )
                )
                before = profile.current(cn, key)
            expired = client.put("/api/profile/tools", json={"dungCu": [tools[0]]})
            check("expired_session_tools_write_denied", expired.status_code == 401)
            with engine.begin() as cn:
                check("expired_session_does_not_change_profile", profile.current(cn, key) == before)
    finally:
        try:
            if key is not None:
                with engine.begin() as cn:
                    ids = list(
                        cn.execute(
                            sa.select(profile.PROFILE.c.maHoSo).where(
                                profile.PROFILE.c.maTaiKhoan == key
                            )
                        ).scalars()
                    )
                    for table in [profile.TOOLS, profile.DAYS, profile.AVOID]:
                        cn.execute(table.delete().where(table.c.maHoSo.in_(ids)))
                    cn.execute(profile.PROFILE.delete().where(profile.PROFILE.c.maTaiKhoan == key))
                    cn.execute(auth.SESSION.delete().where(auth.SESSION.c.maTaiKhoan == key))
                    cn.execute(auth.ACCOUNT.delete().where(auth.ACCOUNT.c.maTaiKhoan == key))
        finally:
            engine.dispose()
            (ROOT / "docs/04-testing/profile-failure-api-results.json").write_text(
                json.dumps(dict(count=len(checks), checks=checks), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
    print(f"{len(checks)} UC2 failure API/SQL checks PASS; private fixture cleaned")


if __name__ == "__main__":
    main()
