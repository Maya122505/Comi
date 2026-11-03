"""UC1 5a/5b/7a and expired-lock reset: isolated real SQL fixture, no DDL."""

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
    from backend.app.services import auth

    engine = development_engine()
    email = "auth_failure_" + uuid.uuid4().hex + "@example.invalid"
    password = "Isolated auth failure test 2026!"
    key = None
    checks = []

    def check(name, value):
        checks.append(dict(id=name, passed=bool(value)))
        assert value, name

    def reject_session_insert(cn, cursor, statement, parameters, context, executemany):
        compiled = getattr(context, "compiled", None)
        query = getattr(compiled, "statement", None)
        if isinstance(query, sa.sql.dml.Insert) and query.table.name == "PhienDangNhap":
            raise SQLAlchemyError("private injected session insert failure")

    try:
        key = auth.register(engine, "UC1 failure fixture", email, password)["maTaiKhoan"]
        app = create_app()
        app.state.db_engine = engine
        app.state.owns_db_engine = False
        with TestClient(app, raise_server_exceptions=False) as client:
            for label, body in [
                ("email_missing", {"password": password}),
                ("password_missing", {"email": email}),
                ("email_empty", {"email": "", "password": password}),
                ("password_empty", {"email": email, "password": ""}),
                ("email_invalid", {"email": "not-an-email", "password": password}),
            ]:
                response = client.post("/api/auth/login", json=body)
                check(label, response.status_code == 422 and auth.COOKIE not in client.cookies)
            with engine.begin() as cn:
                cn.execute(
                    auth.ACCOUNT.update()
                    .where(auth.ACCOUNT.c.maTaiKhoan == key)
                    .values(soLanDangNhapSai=3)
                )
            sa.event.listen(engine, "before_cursor_execute", reject_session_insert)
            try:
                failed = client.post("/api/auth/login", json={"email": email, "password": password})
            finally:
                sa.event.remove(engine, "before_cursor_execute", reject_session_insert)
            check("session_insert_failure_returns_503", failed.status_code == 503)
            check("no_session_cookie_on_failure", auth.COOKIE not in client.cookies)
            check("private_database_detail_not_exposed", "private injected" not in failed.text)
            with engine.connect() as cn:
                count = cn.execute(
                    sa.select(sa.func.count())
                    .select_from(auth.SESSION)
                    .where(auth.SESSION.c.maTaiKhoan == key)
                ).scalar_one()
                attempts = cn.execute(
                    sa.select(auth.ACCOUNT.c.soLanDangNhapSai).where(
                        auth.ACCOUNT.c.maTaiKhoan == key
                    )
                ).scalar_one()
            check("failed_transaction_has_no_session", count == 0)
            check("counter_reset_rolled_back_with_failed_session", attempts == 3)
            check(
                "protected_resource_denied_after_failure",
                client.get("/api/auth/me").status_code == 401,
            )
            retried = client.post("/api/auth/login", json={"email": email, "password": password})
            check("retry_after_failure_succeeds", retried.status_code == 200)
        with engine.begin() as cn:
            cn.execute(
                auth.ACCOUNT.update()
                .where(auth.ACCOUNT.c.maTaiKhoan == key)
                .values(soLanDangNhapSai=5, khoaDangNhapDen=auth.utcnow() - dt.timedelta(seconds=1))
            )
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.post(
                "/api/auth/login", json={"email": email, "password": "wrong password"}
            )
            check("expired_lock_wrong_password_is_not_still_locked", response.status_code == 401)
        with engine.connect() as cn:
            row = (
                cn.execute(sa.select(auth.ACCOUNT).where(auth.ACCOUNT.c.maTaiKhoan == key))
                .mappings()
                .one()
            )
        check(
            "expired_lock_restarts_counter_at_one",
            row["soLanDangNhapSai"] == 1 and row["khoaDangNhapDen"] is None,
        )
    finally:
        try:
            if key is not None:
                with engine.begin() as cn:
                    cn.execute(auth.SESSION.delete().where(auth.SESSION.c.maTaiKhoan == key))
                    cn.execute(auth.ACCOUNT.delete().where(auth.ACCOUNT.c.maTaiKhoan == key))
        finally:
            engine.dispose()
            (ROOT / "docs/04-testing/auth-failure-api-results.json").write_text(
                json.dumps(dict(checks=checks, count=len(checks)), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
    print(f"{len(checks)} UC1 failure/rollback checks PASS; isolated fixture removed")


if __name__ == "__main__":
    main()
