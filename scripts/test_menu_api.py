"""UC3.3 integration tests against unchanged development schema."""

import concurrent.futures
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlalchemy as sa
from fastapi.testclient import TestClient
from menu_fixture import MenuFixture, t

from backend.app.development_db import development_engine
from backend.app.main import create_app
from backend.app.services import auth

ROOT = Path(__file__).resolve().parents[1]
engine = development_engine()
fixture = MenuFixture(engine)
checks = []
clients = []


def check(name, ok):
    checks.append(dict(id=name, passed=bool(ok)))
    assert ok, name


def client(email=None):
    app = create_app()
    app.state.db_engine = engine
    app.state.owns_db_engine = False
    c = TestClient(app, raise_server_exceptions=False)
    c.__enter__()
    clients.append(c)
    if email is not None:
        r = c.post("/api/auth/login", json={"email": email, "password": fixture.password})
        assert r.status_code == 200, r.text
        c.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    return c


def signature():
    with engine.connect() as cn:
        r = cn.exec_driver_sql(
            "SELECT o.name,o.type FROM sys.objects o WHERE o.is_ms_shipped=0 ORDER BY o.name,o.type"
        ).all()
    return hashlib.sha256(repr(r).encode()).hexdigest()


result = {
    "scope": "UC3.3 real development SQL/API; temporary historical plan fixture only, no user plan created"
}
before = signature()
try:
    fixture.create()
    a = client(fixture.email)
    anon = client()
    check("anonymous_denied", anon.get("/api/menus/week").status_code == 401)
    other_email = "other_" + fixture.email
    fixture.accounts.append(
        auth.register(engine, "Other fixture", other_email, fixture.password)["maTaiKhoan"]
    )
    b = client(other_email)
    r = a.get("/api/menus/week", params={"start": "2026-11-04"})
    check("week_normalized_monday", r.status_code == 200 and r.json()["start"] == "2026-11-02")
    data = r.json()
    check("seven_days_returned", len(data["days"]) == 7)
    check("two_planned_meals_only", sum(len(x["meals"]) for x in data["days"]) == 2)
    check("sum_frozen_leafs_not_group_reprice", float(data["plan"]["tongDuToan"]) == 1334)
    check(
        "old_version_name_read",
        data["days"][0]["meals"][0]["dishes"][0]["tenMon"] == "[Test] Món lịch sử",
    )
    check(
        "other_user_no_plan",
        b.get("/api/menus/week", params={"start": "2026-11-02"}).json()["plan"] is None,
    )
    check(
        "empty_week_not_error",
        a.get("/api/menus/week", params={"start": "2026-11-09"}).json()["plan"] is None,
    )
    check("invalid_date_422", a.get("/api/menus/week", params={"start": "bad"}).status_code == 422)
    item = fixture.items[0]
    meal = fixture.meals[0]
    dish = fixture.ids["MonAn"]
    recipe = a.get(f"/api/menu-items/{item}/recipe")
    check("recipe_owned", recipe.status_code == 200)
    check(
        "snapshot_ingredient_label",
        recipe.json()["ingredients"][0]["tenNguyenLieu"] == "[Test] Nguyên liệu cũ",
    )
    check("snapshot_unit_not_current", recipe.json()["ingredients"][0]["donVi"] == "g")
    check("snapshot_tool_not_current", recipe.json()["tools"] == ["[Test] Chảo cũ"])
    check(
        "old_instructions_not_current", recipe.json()["huongDanCheBien"] == "Các bước chế biến cũ."
    )
    check(
        "recipe_not_accessible_by_other_account",
        b.get(f"/api/menu-items/{item}/recipe").status_code == 404,
    )
    check(
        "cook_other_account_denied",
        b.put(f"/api/meals/{meal}/cooked", json={"daNau": True}).status_code == 404,
    )
    check(
        "cook_strict_boolean",
        a.put(f"/api/meals/{meal}/cooked", json={"daNau": "yes"}).status_code == 422,
    )
    check(
        "cook_extra_account_denied",
        a.put(
            f"/api/meals/{meal}/cooked", json={"daNau": True, "maTaiKhoan": fixture.accounts[1]}
        ).status_code
        == 422,
    )
    check(
        "mark_cooked",
        a.put(f"/api/meals/{meal}/cooked", json={"daNau": True}).json()["daNau"] is True,
    )
    check(
        "unmark_cooked",
        a.put(f"/api/meals/{meal}/cooked", json={"daNau": False}).json()["daNau"] is False,
    )

    def fail(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("UPDATE dbo.[BuaAn]"):
            raise sa.exc.OperationalError(statement, None, Exception("TEST_FAILURE"))

    sa.event.listen(engine, "before_cursor_execute", fail)
    try:
        r = a.put(f"/api/meals/{meal}/cooked", json={"daNau": True})
    finally:
        sa.event.remove(engine, "before_cursor_execute", fail)
    check("failed_cook_503", r.status_code == 503)
    with engine.connect() as c:
        check(
            "failed_cook_preserves_old_flag",
            c.execute(
                sa.select(t("BuaAn").c.daNau).where(t("BuaAn").c.maBuaAn == meal)
            ).scalar_one()
            is False,
        )
    for _ in range(2):
        check(
            "favorite_idempotent_" + str(_),
            a.put(f"/api/dishes/{dish}/favorite", json={"yeuThich": True}).status_code == 200,
        )
    with engine.connect() as c:
        check(
            "favorite_no_duplicate",
            c.execute(
                sa.select(sa.func.count())
                .select_from(t("YeuThich"))
                .where(t("YeuThich").c.maTaiKhoan == fixture.accounts[0])
            ).scalar_one()
            == 1,
        )
    data = a.get("/api/menus/week", params={"start": "2026-11-02"}).json()
    check(
        "favorite_all_positions_match",
        all(d["yeuThich"] for day in data["days"] for m in day["meals"] for d in m["dishes"]),
    )
    check(
        "favorite_account_isolated",
        b.put(f"/api/dishes/{dish}/favorite", json={"yeuThich": False}).status_code == 200
        and a.get("/api/menus/week", params={"start": "2026-11-02"}).json()["days"][0]["meals"][0][
            "dishes"
        ][0]["yeuThich"],
    )
    check(
        "unfavorite",
        a.put(f"/api/dishes/{dish}/favorite", json={"yeuThich": False}).json()["yeuThich"] is False,
    )
    c = client(fixture.email)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(
            pool.map(
                lambda cl: cl.put(f"/api/dishes/{dish}/favorite", json={"yeuThich": True}), [a, c]
            )
        )
    check("concurrent_favorite_idempotent", all(r.status_code == 200 for r in replies))
    csrf = a.headers.pop("X-CSRF-Token")
    check(
        "cook_csrf_required",
        a.put(f"/api/meals/{meal}/cooked", json={"daNau": True}).status_code == 403,
    )
    a.headers["X-CSRF-Token"] = csrf
    check(
        "favorite_unknown_404",
        a.put("/api/dishes/9223372036854770000/favorite", json={"yeuThich": True}).status_code
        == 404,
    )
    data = a.get("/api/menus/week", params={"start": "2026-11-02"}).json()
    check(
        "mutations_do_not_change_snapshot_total",
        float(data["plan"]["tongDuToan"]) == 1334 and float(data["plan"]["nganSachChot"]) == 500000,
    )
    check("schema_unchanged", signature() == before)
    result["status"] = "PASS"
except BaseException as ex:
    result.update(status="FAIL", error_type=type(ex).__name__, error=str(ex)[:300])
    raise
finally:
    for c in clients:
        c.__exit__(None, None, None)
    fixture.cleanup()
    engine.dispose()
    result.update(count=len(checks), passed=sum(x["passed"] for x in checks), checks=checks)
    (ROOT / "docs/04-testing/menu-api-results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps({k: v for k, v in result.items() if k != "checks"}))
