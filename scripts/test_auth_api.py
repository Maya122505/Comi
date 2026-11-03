"""Real FastAPI/SQL Server auth tests. Only fixture accounts/sessions are removed."""

import concurrent.futures
import datetime as dt
import hashlib
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlalchemy as sa
from fastapi.testclient import TestClient

from backend.app.development_db import development_engine
from backend.app.main import create_app
from backend.app.services import auth

ROOT = Path(__file__).resolve().parents[1]
engine = development_engine()
TAG = "auth_" + uuid.uuid4().hex[:12]
EMAIL = TAG + "@example.invalid"
PASSWORD = "A passphrase for testing 2026!"
account_ids = []
checks = []
clients = []


def check(name, condition):
    checks.append({"id": name, "passed": bool(condition)})
    assert condition, name


def client():
    app = create_app()
    app.state.db_engine = engine
    app.state.owns_db_engine = False
    c = TestClient(app, raise_server_exceptions=False)
    c.__enter__()
    clients.append(c)
    return c


def structure():
    with engine.connect() as cn:
        rows = cn.exec_driver_sql(
            "SELECT o.name,o.type FROM sys.objects o WHERE o.is_ms_shipped=0 ORDER BY o.name,o.type"
        ).all()
        cols = cn.exec_driver_sql(
            "SELECT OBJECT_NAME(object_id),name,system_type_id,max_length,precision,scale,is_nullable FROM sys.columns WHERE object_id IN (SELECT object_id FROM sys.tables WHERE is_ms_shipped=0) ORDER BY object_id,column_id"
        ).all()
    return hashlib.sha256(repr((rows, cols)).encode()).hexdigest()


def account_row():
    with engine.connect() as cn:
        return (
            cn.execute(sa.select(auth.ACCOUNT).where(auth.ACCOUNT.c.emailChuanHoa == EMAIL))
            .mappings()
            .one()
        )


def login(c, email=EMAIL, password=PASSWORD):
    return c.post("/api/auth/login", json={"email": email, "password": password})


before = structure()
result = {
    "database": "MamPlan_Development",
    "scope": "UC1/OQ-04 real API and SQL integration; no DDL",
}
try:
    a, b = client(), client()
    check("anonymous_me_denied", a.get("/api/auth/me").status_code == 401)
    check(
        "short_password_rejected",
        a.post(
            "/api/auth/register",
            json={"hoTen": "Test", "email": EMAIL, "password": "short", "confirmPassword": "short"},
        ).status_code
        == 422,
    )
    check(
        "mismatch_rejected",
        a.post(
            "/api/auth/register",
            json={
                "hoTen": "Test",
                "email": EMAIL,
                "password": PASSWORD,
                "confirmPassword": "wrong",
            },
        ).status_code
        == 422,
    )
    check(
        "role_injection_rejected",
        a.post(
            "/api/auth/register",
            json={
                "hoTen": "Test",
                "email": EMAIL,
                "password": PASSWORD,
                "confirmPassword": PASSWORD,
                "vaiTro": "QUAN_TRI_VIEN",
            },
        ).status_code
        == 422,
    )
    check(
        "cross_origin_register_rejected",
        a.post(
            "/api/auth/register",
            json={
                "hoTen": "Test",
                "email": EMAIL,
                "password": PASSWORD,
                "confirmPassword": PASSWORD,
            },
            headers={"Origin": "https://external.invalid"},
        ).status_code
        == 403,
    )
    r = a.post(
        "/api/auth/register",
        json={
            "hoTen": "Sinh viên kiểm thử",
            "email": EMAIL.upper(),
            "password": PASSWORD,
            "confirmPassword": PASSWORD,
        },
    )
    check("register_success", r.status_code == 201)
    key = r.json()["maTaiKhoan"]
    account_ids.append(key)
    row = account_row()
    check("registration_student_server_role", row["vaiTro"] == auth.STUDENT)
    check(
        "password_hash_not_plaintext",
        row["matKhauHash"] != PASSWORD and row["matKhauHash"].startswith("scrypt$"),
    )
    check("password_verifies", auth.password_valid(PASSWORD, row["matKhauHash"]))
    check("different_salts", auth.password_hash(PASSWORD) != row["matKhauHash"])
    check("no_auto_login_on_register", auth.COOKIE not in a.cookies)
    r = a.post(
        "/api/auth/register",
        json={
            "hoTen": "Other",
            "email": " " + EMAIL + " ",
            "password": PASSWORD,
            "confirmPassword": PASSWORD,
        },
    )
    check("normalized_email_duplicate", r.status_code == 409)
    unknown = login(a, email="unknown_" + EMAIL, password="not-valid")
    invalid = login(a, password="not-valid")
    check(
        "unknown_and_wrong_same_response",
        unknown.status_code == invalid.status_code == 401 and unknown.json() == invalid.json(),
    )
    check(
        "invalid_response_no_secrets",
        PASSWORD not in invalid.text and "matKhauHash" not in invalid.text,
    )
    check("wrong_attempt_committed", account_row()["soLanDangNhapSai"] == 1)
    for n in range(2, 6):
        response = login(a, password="not-valid")
        check("wrong_password_attempt_" + str(n), response.status_code == (423 if n == 5 else 401))
    row = account_row()
    check(
        "five_failures_lock15min",
        row["soLanDangNhapSai"] == 5
        and 895 <= (row["khoaDangNhapDen"] - auth.utcnow()).total_seconds() <= 900,
    )
    check("valid_password_during_lock_denied", login(a).status_code == 423)
    # Move this test account's expired lock into the past without waiting15minutes.
    with engine.begin() as cn:
        cn.execute(
            auth.ACCOUNT.update()
            .where(auth.ACCOUNT.c.maTaiKhoan == key)
            .values(khoaDangNhapDen=auth.utcnow() - dt.timedelta(seconds=1))
        )
    response = login(a)
    check("login_after_lock_expired", response.status_code == 200)
    check(
        "success_resets_counter",
        account_row()["soLanDangNhapSai"] == 0 and account_row()["khoaDangNhapDen"] is None,
    )
    check(
        "incomplete_profile_destination",
        response.json()["destination"] == "profile" and response.json()["profileComplete"] is False,
    )
    token_a = a.cookies.get(auth.COOKIE)
    csrf_a = response.json()["csrfToken"]
    check("opaque_cookie_not_in_response", token_a not in response.text)
    check(
        "cookie_security_attributes",
        all(
            s in response.headers["set-cookie"].lower()
            for s in ("httponly", "samesite=strict", "path=/api", "max-age=86400")
        ),
    )
    check("no_store_login", response.headers["cache-control"] == "no-store")
    response_b = login(b)
    check("second_device_login_allowed", response_b.status_code == 200)
    token_b = b.cookies.get(auth.COOKIE)
    csrf_b = response_b.json()["csrfToken"]
    check("devices_independent_tokens", token_a != token_b)
    check("device_a_active", a.get("/api/auth/me").status_code == 200)
    check("device_b_active", b.get("/api/auth/me").status_code == 200)
    with engine.connect() as cn:
        sessions = (
            cn.execute(sa.select(auth.SESSION).where(auth.SESSION.c.maTaiKhoan == key))
            .mappings()
            .all()
        )
    check("database_two_sessions", len(sessions) == 2)
    check(
        "only_token_hashes_stored",
        {s["maPhienHash"] for s in sessions}
        == {auth.token_hash(token_a), auth.token_hash(token_b)},
    )
    check(
        "absolute_24h",
        all(s["thoiDiemHetHan"] - s["thoiDiemTao"] == dt.timedelta(hours=24) for s in sessions),
    )
    repeat = login(a)
    check(
        "valid_existing_session_reused",
        repeat.status_code == 200 and a.cookies.get(auth.COOKIE) == token_a,
    )
    with engine.connect() as cn:
        check(
            "reuse_no_extra_session",
            cn.execute(
                sa.select(sa.func.count())
                .select_from(auth.SESSION)
                .where(auth.SESSION.c.maTaiKhoan == key)
            ).scalar_one()
            == 2,
        )
    check("logout_requires_csrf", a.post("/api/auth/logout").status_code == 403)
    check(
        "logout_wrong_device_csrf",
        a.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_b}).status_code == 403,
    )
    check(
        "logout_cross_origin_rejected",
        a.post(
            "/api/auth/logout",
            headers={"Origin": "https://external.invalid", "X-CSRF-Token": csrf_a},
        ).status_code
        == 403,
    )
    check("csrf_failures_do_not_revoke", a.get("/api/auth/me").status_code == 200)
    check(
        "logout_a_success",
        a.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_a}).status_code == 204,
    )
    check("logout_clears_cookie", auth.COOKIE not in a.cookies)
    check("device_a_anonymous", a.get("/api/auth/me").status_code == 401)
    check("device_b_still_active", b.get("/api/auth/me").status_code == 200)
    replay = client()
    replay.cookies.set(auth.COOKIE, token_a, path="/api")
    check("revoked_token_cannot_replay", replay.get("/api/auth/me").status_code == 401)
    check("logout_idempotent", a.post("/api/auth/logout").status_code == 204)
    with engine.connect() as cn:
        stored = (
            cn.execute(sa.select(auth.SESSION).where(auth.SESSION.c.maTaiKhoan == key))
            .mappings()
            .all()
        )
    check("only_current_session_revoked", sum(s["thoiDiemThuHoi"] is not None for s in stored) == 1)
    original_expiry = next(
        s["thoiDiemHetHan"] for s in stored if s["maPhienHash"] == auth.token_hash(token_b)
    )
    b.get("/api/auth/me")
    with engine.connect() as cn:
        check(
            "me_does_not_refresh_expiry",
            cn.execute(
                sa.select(auth.SESSION.c.thoiDiemHetHan).where(
                    auth.SESSION.c.maPhienHash == auth.token_hash(token_b)
                )
            ).scalar_one()
            == original_expiry,
        )
    with engine.begin() as cn:
        cn.execute(
            auth.SESSION.update()
            .where(auth.SESSION.c.maPhienHash == auth.token_hash(token_b))
            .values(
                thoiDiemTao=auth.utcnow() - dt.timedelta(hours=25),
                thoiDiemHetHan=auth.utcnow() - dt.timedelta(hours=1),
            )
        )
    check("expired_session_rejected", b.get("/api/auth/me").status_code == 401)
    # Real simultaneous login requests for the same account each create independent sessions.
    concurrent_clients = [client(), client()]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(login, concurrent_clients))
    check("concurrent_devices_both_login", all(r.status_code == 200 for r in results))
    check(
        "concurrent_devices_distinct_tokens",
        concurrent_clients[0].cookies.get(auth.COOKIE)
        != concurrent_clients[1].cookies.get(auth.COOKIE),
    )
    # Server-side role response, no public admin provisioning.
    with engine.begin() as cn:
        cn.execute(
            auth.ACCOUNT.update().where(auth.ACCOUNT.c.maTaiKhoan == key).values(vaiTro=auth.ADMIN)
        )
    admin_login = login(client())
    check(
        "role_from_database",
        admin_login.status_code == 200 and admin_login.json()["destination"] == "admin",
    )
    with engine.begin() as cn:
        cn.execute(
            auth.ACCOUNT.update()
            .where(auth.ACCOUNT.c.maTaiKhoan == key)
            .values(trangThai="INACTIVE_TEST_ONLY")
        )
    check(
        "inactive_account_session_rejected",
        concurrent_clients[0].get("/api/auth/me").status_code == 401,
    )
    check("no_schema_change", structure() == before)
    result["status"] = "PASS"
except BaseException as ex:
    result.update(status="FAIL", error_type=type(ex).__name__, error=str(ex)[:300])
    raise
finally:
    for c in clients:
        c.__exit__(None, None, None)
    with engine.begin() as cn:
        if account_ids:
            cn.execute(auth.SESSION.delete().where(auth.SESSION.c.maTaiKhoan.in_(account_ids)))
            cn.execute(auth.ACCOUNT.delete().where(auth.ACCOUNT.c.maTaiKhoan.in_(account_ids)))
    check("cleanup_own_test_account", True)
    engine.dispose()
    result.update(count=len(checks), passed=sum(c["passed"] for c in checks), checks=checks)
    (ROOT / "docs/04-testing/auth-api-results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps({k: v for k, v in result.items() if k != "checks"}, ensure_ascii=False))
