"""UC2 real SQL/API tests with labelled demo catalog; removes only own accounts."""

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
from backend.app.services import auth, profile

ROOT = Path(__file__).resolve().parents[1]
engine = development_engine()
accounts = []
clients = []
checks = []
TAG = "profile_" + uuid.uuid4().hex[:10]
password = "Profile test passphrase 2026!"


def check(name, ok):
    checks.append({"id": name, "passed": bool(ok)})
    assert ok, name


def new_client(email=None):
    app = create_app()
    app.state.db_engine = engine
    app.state.owns_db_engine = False
    c = TestClient(app, raise_server_exceptions=False)
    c.__enter__()
    clients.append(c)
    if email is None:
        email = TAG + "_" + str(len(accounts)) + "@example.invalid"
        r = c.post(
            "/api/auth/register",
            json={
                "hoTen": "Profile test",
                "email": email,
                "password": password,
                "confirmPassword": password,
            },
        )
        assert r.status_code == 201, r.text
        accounts.append(r.json()["maTaiKhoan"])
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    c.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    return c, email


def get(c):
    r = c.get("/api/profile")
    assert r.status_code == 200, r.text
    return r.json()


def put(c, kind, data):
    return c.put("/api/profile/" + kind, json=data)


def schema_signature():
    with engine.connect() as cn:
        rows = cn.exec_driver_sql(
            "SELECT o.name,o.type FROM sys.objects o WHERE o.is_ms_shipped=0 ORDER BY o.name,o.type"
        ).all()
        cols = cn.exec_driver_sql(
            "SELECT OBJECT_NAME(object_id),name,system_type_id,max_length,precision,scale,is_nullable FROM sys.columns WHERE object_id IN (SELECT object_id FROM sys.tables WHERE is_ms_shipped=0) ORDER BY object_id,column_id"
        ).all()
    return hashlib.sha256(repr((rows, cols)).encode()).hexdigest()


result = {
    "database": "MamPlan_Development",
    "scope": "UC2 profile API/SQL; sample catalog preserved; no schema changes",
}
before = schema_signature()
history_key = None
extra_ingredient = None
try:
    anon = TestClient(create_app(), raise_server_exceptions=False)
    anon.app.state.db_engine = engine
    check("profile_requires_session", anon.get("/api/profile").status_code == 401)
    a, email = new_client()
    b, _ = new_client()
    check("new_profile_not_complete", get(a)["complete"] is False)
    tools = a.get("/api/catalog/tools").json()
    ings = a.get("/api/catalog/ingredients", params={"q": "[Mẫu]"}).json()
    with engine.begin() as cn:
        base = dict(
            cn.execute(
                sa.select(profile.table("NguyenLieu")).where(
                    profile.table("NguyenLieu").c.maNguyenLieu == ings[0]["maNguyenLieu"]
                )
            )
            .mappings()
            .one()
        )
        base.pop("maNguyenLieu")
        base.pop("maNghiepVu", None)
        base.update(
            tenNguyenLieu="Fixture memory " + TAG,
            tenNguyenLieuChuanHoa=("fixture memory " + TAG).lower(),
        )
        extra_ingredient = cn.execute(
            profile.table("NguyenLieu").insert().values(**base)
        ).inserted_primary_key[0]
    t = next(x["maDungCu"] for x in tools if x["tenDungCu"].startswith("[Mẫu]"))
    ing = ings[0]["maNguyenLieu"]
    other = ings[1]["maNguyenLieu"]
    check(
        "demo_catalog_labelled",
        all(x["tenNguyenLieu"].startswith("[Mẫu]") for x in ings) and bool(ings),
    )
    check("budget_first_save", put(a, "budget", {"nganSachTuan": "500000"}).status_code == 200)
    check(
        "budget_does_not_default_diet",
        get(a)["nganSachTuan"] == "500000.00" and get(a)["cheDoAn"] is None,
    )
    check(
        "diet_first_save_other_account",
        put(b, "diet", {"cheDoAn": "AN_MAN", "ngayAnChay": []}).status_code == 200,
    )
    check(
        "diet_does_not_default_budget",
        get(b)["nganSachTuan"] is None and get(b)["cheDoAn"] == "AN_MAN",
    )
    for value in (None, 0, -1, "0.5", "10000000000000000", "not a number", True):
        check(
            "invalid_budget_" + str(value),
            put(a, "budget", {"nganSachTuan": value}).status_code == 422,
        )
    check("invalid_budget_no_overwrite", get(a)["nganSachTuan"] == "500000.00")
    check(
        "no_account_injection",
        put(a, "budget", {"nganSachTuan": 1, "maTaiKhoan": accounts[1]}).status_code == 422,
    )
    check("budget_peer_account_unchanged", get(b)["nganSachTuan"] is None)
    check("tools_empty_rejected", put(a, "tools", {"dungCu": []}).status_code == 422)
    check("tools_duplicate_rejected", put(a, "tools", {"dungCu": [t, t]}).status_code == 422)
    check(
        "tools_invalid_rejected",
        put(a, "tools", {"dungCu": [9223372036854770000]}).status_code == 422,
    )
    check("tools_valid", put(a, "tools", {"dungCu": [t]}).status_code == 200)
    check(
        "tools_other_fields_unchanged",
        get(a)["nganSachTuan"] == "500000.00" and get(a)["cheDoAn"] is None,
    )
    check(
        "tools_save_same",
        put(a, "tools", {"dungCu": [t]}).status_code == 200 and len(get(a)["dungCu"]) == 1,
    )
    check(
        "flexible_needs_days",
        put(a, "diet", {"cheDoAn": "CHAY_LINH_HOAT", "ngayAnChay": []}).status_code == 422,
    )
    check(
        "diet_invalid_enum",
        put(a, "diet", {"cheDoAn": "UNKNOWN", "ngayAnChay": []}).status_code == 422,
    )
    dates = ["2026-11-02", "2026-11-10"]
    check(
        "flexible_dates_across_weeks",
        put(a, "diet", {"cheDoAn": "CHAY_LINH_HOAT", "ngayAnChay": dates}).status_code == 200
        and get(a)["ngayAnChay"] == dates,
    )
    check("profile_complete_after_required_data", get(a)["complete"] is True)
    check("login_completeness_consistent", a.get("/api/auth/me").json()["profileComplete"] is True)
    check(
        "switch_diet_clears_dates",
        put(a, "diet", {"cheDoAn": "CHAY_TRUONG", "ngayAnChay": dates}).status_code == 200
        and get(a)["ngayAnChay"] == [],
    )
    check(
        "same_ingredient_two_groups_allowed",
        put(a, "avoid", {"diUng": [ing], "khongMuonAn": [ing]}).status_code == 200
        and get(a)["diUng"][0]["maNguyenLieu"] == get(a)["khongMuonAn"][0]["maNguyenLieu"],
    )
    check(
        "avoid_duplicate_same_group_rejected",
        put(a, "avoid", {"diUng": [ing, ing], "khongMuonAn": []}).status_code == 422,
    )
    check(
        "avoid_invalid_does_not_partially_replace",
        put(a, "avoid", {"diUng": [other], "khongMuonAn": [9223372036854770000]}).status_code == 422
        and get(a)["diUng"][0]["maNguyenLieu"] == ing,
    )
    # Inject a SQL failure after delete, verifying rollback restores both existing lists.
    original = get(a)

    def fail_insert(conn, cursor, statement, parameters, context, executemany):
        if "INSERT INTO dbo.[NguyenLieuCanTranh]" in statement:
            raise sa.exc.OperationalError(statement, None, Exception("TEST_ONLY_INJECTED_FAILURE"))

    sa.event.listen(engine, "before_cursor_execute", fail_insert)
    try:
        response = put(a, "avoid", {"diUng": [other], "khongMuonAn": []})
    finally:
        sa.event.remove(engine, "before_cursor_execute", fail_insert)
    check("sql_failure_returns_503", response.status_code == 503)
    check("rollback_restores_both_avoid_groups", get(a) == original)
    check(
        "empty_both_groups_allowed",
        put(a, "avoid", {"diUng": [], "khongMuonAn": []}).status_code == 200
        and not get(a)["diUng"]
        and not get(a)["khongMuonAn"],
    )
    # History fixture remains unchanged when the profile changes.
    plan = profile.table("ThucDon")
    with engine.begin() as cn:
        history_key = cn.execute(
            plan.insert().values(
                maTaiKhoan=accounts[0],
                ngayBatDauTuan=dt.date(2026, 11, 2),
                nganSachChot=500000,
                ngayXacNhan=auth.utcnow(),
                trangThai="DA_XAC_NHAN",
            )
        ).inserted_primary_key[0]
        historical = dict(
            cn.execute(sa.select(plan).where(plan.c.maThucDon == history_key)).mappings().one()
        )
    put(a, "budget", {"nganSachTuan": "600000"})
    put(a, "diet", {"cheDoAn": "AN_MAN", "ngayAnChay": []})
    with engine.connect() as cn:
        check(
            "historical_plan_not_updated",
            dict(
                cn.execute(sa.select(plan).where(plan.c.maThucDon == history_key)).mappings().one()
            )
            == historical,
        )
    # Two sessions first-save different fields for a third account, concurrently.
    c, emailc = new_client()
    d, _ = new_client(emailc)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(put, c, "budget", {"nganSachTuan": "700000"})
        f2 = pool.submit(put, d, "diet", {"cheDoAn": "AN_MAN", "ngayAnChay": []})
        replies = [f1.result(), f2.result()]
    check("concurrent_first_saves_succeed", all(r.status_code == 200 for r in replies))
    check(
        "concurrent_no_lost_fields",
        get(c)["nganSachTuan"] == "700000.00" and get(c)["cheDoAn"] == "AN_MAN",
    )
    with engine.connect() as cn:
        check(
            "one_profile_per_account",
            cn.execute(
                sa.select(sa.func.count())
                .select_from(profile.PROFILE)
                .where(profile.PROFILE.c.maTaiKhoan == accounts[2])
            ).scalar_one()
            == 1,
        )
    calendar = a.get("/api/calendar/week", params={"start": "2026-02-17"})
    check(
        "calendar_seven_days_monday",
        calendar.status_code == 200
        and len(calendar.json()["days"]) == 7
        and calendar.json()["start"] == "2026-02-16",
    )
    tet = next(day for day in calendar.json()["days"] if day["date"] == "2026-02-17")
    check("calendar_Tet2026", tet["lunar"] == {"day": 1, "month": 1, "year": 2026, "leap": False})
    check("calendar_vietnam_timezone", calendar.json()["timezone"] == "UTC+07:00")
    oldweek = a.get("/api/calendar/week", params={"start": "1800-01-06"})
    check(
        "out_of_lunar_range_explicit_null",
        oldweek.status_code == 200 and all(day["lunar"] is None for day in oldweek.json()["days"]),
    )
    check(
        "lunar_display_does_not_restrict_saved_dates",
        put(a, "diet", {"cheDoAn": "CHAY_LINH_HOAT", "ngayAnChay": ["1800-01-06"]}).status_code
        == 200,
    )
    check(
        "calendar_invalid_date",
        a.get("/api/calendar/week", params={"start": "not-a-date"}).status_code == 422,
    )
    oldcsrf = a.headers.pop("X-CSRF-Token")
    check("csrf_required", put(a, "budget", {"nganSachTuan": 1}).status_code == 403)
    a.headers["X-CSRF-Token"] = oldcsrf
    check(
        "cross_origin_rejected",
        a.put(
            "/api/profile/budget",
            json={"nganSachTuan": 1},
            headers={"Origin": "https://external.invalid"},
        ).status_code
        == 403,
    )
    with engine.begin() as cn:
        cn.execute(
            auth.ACCOUNT.update()
            .where(auth.ACCOUNT.c.maTaiKhoan == accounts[1])
            .values(vaiTro=auth.ADMIN)
        )
    check(
        "admin_cannot_edit_student_profile",
        put(b, "budget", {"nganSachTuan": 1}).status_code == 403,
    )
    check(
        "search_preserves_accents",
        all(
            "cà" in x["tenNguyenLieu"].lower()
            for x in a.get("/api/catalog/ingredients", params={"q": "CÀ"}).json()
        ),
    )
    check(
        "search_sql_wildcard_literal",
        a.get("/api/catalog/ingredients", params={"q": "%"}).json() == [],
    )
    bracket = a.get("/api/catalog/ingredients", params={"q": "[Mẫu]"}).json()
    check(
        "search_sql_brackets_literal",
        bool(bracket) and all("[Mẫu]" in x["tenNguyenLieu"] for x in bracket),
    )
    check("schema_unchanged", schema_signature() == before)
    result["status"] = "PASS"
except BaseException as ex:
    result.update(status="FAIL", error_type=type(ex).__name__, error=str(ex)[:300])
    raise
finally:
    for c in clients:
        c.__exit__(None, None, None)
    with engine.begin() as cn:
        if history_key:
            cn.execute(
                profile.table("ThucDon")
                .delete()
                .where(profile.table("ThucDon").c.maThucDon == history_key)
            )
        keys = (
            cn.execute(
                sa.select(profile.PROFILE.c.maHoSo).where(
                    profile.PROFILE.c.maTaiKhoan.in_(accounts)
                )
            )
            .scalars()
            .all()
        )
        for obj in (profile.TOOLS, profile.DAYS, profile.AVOID):
            cn.execute(obj.delete().where(obj.c.maHoSo.in_(keys)))
        cn.execute(profile.PROFILE.delete().where(profile.PROFILE.c.maTaiKhoan.in_(accounts)))
        cn.execute(auth.SESSION.delete().where(auth.SESSION.c.maTaiKhoan.in_(accounts)))
        cn.execute(auth.ACCOUNT.delete().where(auth.ACCOUNT.c.maTaiKhoan.in_(accounts)))
    if extra_ingredient:
        with engine.begin() as cn:
            cn.execute(
                profile.table("NguyenLieu")
                .delete()
                .where(profile.table("NguyenLieu").c.maNguyenLieu == extra_ingredient)
            )
    engine.dispose()
    result.update(count=len(checks), passed=sum(c["passed"] for c in checks), checks=checks)
    (ROOT / "docs/04-testing/profile-api-results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps({k: v for k, v in result.items() if k != "checks"}, ensure_ascii=False))
