"""UC3.1 real development API/SQL tests; own fixture plans only."""

import concurrent.futures
import datetime as dt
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
from backend.app.services import auth, menus, planning

ROOT = Path(__file__).resolve().parents[1]
engine = development_engine()
fixture = MenuFixture(engine)
clients = []
checks = []
start = menus.week_start() + dt.timedelta(days=14)


def check(name, ok):
    checks.append({"id": name, "passed": bool(ok)})
    assert ok, name


def client(email):
    app = create_app()
    app.state.db_engine = engine
    app.state.owns_db_engine = False
    c = TestClient(app, raise_server_exceptions=False)
    c.__enter__()
    clients.append(c)
    r = c.post("/api/auth/login", json={"email": email, "password": fixture.password})
    assert r.status_code == 200
    c.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    return c


def request(count=1, kind="SANG", day=None):
    return {
        "start": start.isoformat(),
        "meals": [{"date": (day or start).isoformat(), "loaiBua": kind, "count": count}],
    }


def budget(c, value):
    return c.put("/api/profile/budget", json={"nganSachTuan": str(value)})


def generate(c, payload=None):
    return c.post("/api/planning/preview", json=payload or request())


def signature():
    with engine.connect() as c:
        rows = c.exec_driver_sql(
            "SELECT name,type FROM sys.objects WHERE is_ms_shipped=0 ORDER BY name,type"
        ).all()
    return hashlib.sha256(repr(rows).encode()).hexdigest()


result = {"scope": "UC3.1 development integration, no user confirmed plan or schema change"}
schema = signature()
try:
    fixture.create()
    a = client(fixture.email)
    check("incomplete_profile_denied", generate(a).status_code == 409)
    budget(a, 500000)
    with engine.connect() as cn:
        tools = (
            cn.execute(
                sa.select(t("DungCu").c.maDungCu).where(
                    t("DungCu").c.tenDungCu.in_(["[Mẫu] Chảo", "[Mẫu] Bếp"])
                )
            )
            .scalars()
            .all()
        )
    a.put("/api/profile/tools", json={"dungCu": tools + [fixture.ids["DungCu"]]})
    a.put("/api/profile/diet", json={"cheDoAn": "AN_MAN", "ngayAnChay": []})
    for value in [0, -1, 1.2, True, "2"]:
        check("invalid_count_" + str(value), generate(a, request(value)).status_code == 422)
    check("no_meals_rejected", generate(a, {"start": str(start), "meals": []}).status_code == 422)
    req = request()
    req["meals"].append(dict(req["meals"][0]))
    check("duplicate_meal_rejected", generate(a, req).status_code == 422)
    check(
        "outside_week_rejected",
        generate(a, request(day=start + dt.timedelta(days=7))).status_code == 422,
    )
    check(
        "past_week_rejected",
        generate(
            a,
            {
                "start": str(menus.week_start() - dt.timedelta(days=7)),
                "meals": [
                    {"date": str(menus.week_start() - dt.timedelta(days=7)), "loaiBua": "SANG"}
                ],
            },
        ).status_code
        == 422,
    )
    default = request()
    default["meals"][0].pop("count")
    r = generate(a, default)
    check("default_one", r.status_code == 200 and len(r.json()["meals"][0]["dishes"]) == 1)
    req = {
        "start": str(start),
        "meals": [
            {"date": str(start), "loaiBua": kind, "count": count}
            for kind, count in [("SANG", 1), ("TRUA", 3), ("TOI", 2)]
        ],
    }
    r = generate(a, req)
    check("different_counts_exact", [len(m["dishes"]) for m in r.json()["meals"]] == [1, 3, 2])
    check(
        "distinct_inside_each_meal",
        all(len({d["maMon"] for d in m["dishes"]}) == m["count"] for m in r.json()["meals"]),
    )
    check(
        "preview_does_not_save",
        a.get("/api/menus/week", params={"start": str(start)}).json()["plan"] is None,
    )
    check(
        "no_new_max_count",
        generate(a, request(10000000000000000000000000)).json()["error"]["code"]
        == "NO_FEASIBLE_MENU",
    )
    with engine.begin() as cn:
        cn.execute(
            t("PhienBanMon")
            .update()
            .where(t("PhienBanMon").c.maPhienBan == fixture.versions[-1])
            .values(loaiChayMan="MAN")
        )
    a.put("/api/profile/diet", json={"cheDoAn": "CHAY_TRUONG", "ngayAnChay": []})
    r = generate(a, request(2))
    check(
        "vegetarian_filter",
        r.status_code == 200
        and all(d["loaiChayMan"] == "CHAY" for d in r.json()["meals"][0]["dishes"]),
    )
    a.put("/api/profile/diet", json={"cheDoAn": "CHAY_LINH_HOAT", "ngayAnChay": [str(start)]})
    r = generate(a, request(1))
    check(
        "flexible_day_filter",
        r.status_code == 200 and r.json()["meals"][0]["dishes"][0]["loaiChayMan"] == "CHAY",
    )
    a.put("/api/profile/diet", json={"cheDoAn": "AN_MAN", "ngayAnChay": []})
    with engine.connect() as cn:
        sample_ings = (
            cn.execute(
                sa.select(t("NguyenLieu").c.maNguyenLieu).where(
                    t("NguyenLieu").c.tenNguyenLieuChuanHoa.like("[[]mẫu]%")
                )
            )
            .scalars()
            .all()
        )
    # Exclude all ingredients in the current pool, including this fixture's ingredient.
    a.put(
        "/api/profile/avoid",
        json={"diUng": sample_ings + [fixture.ids["NguyenLieu"]], "khongMuonAn": []},
    )
    check("avoid_all_blocks", generate(a).status_code == 409)
    a.put("/api/profile/avoid", json={"diUng": [], "khongMuonAn": []})
    budget(a, 1)
    check("budget_not_increased", generate(a).status_code == 409)
    budget(a, 500000)
    r = generate(a, request(6))
    check("catalog_count_feasible", r.status_code == 200)
    proof = r.json()["proof"]
    with engine.begin() as cn:
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == fixture.ids["NguyenLieu"])
            .values(giaThamChieu=99998)
        )
    check(
        "price_change_stale_preview",
        a.post("/api/planning/confirm", json={"proof": proof}).json()["error"]["code"]
        == "STALE_PREVIEW",
    )
    with engine.begin() as cn:
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == fixture.ids["NguyenLieu"])
            .values(giaThamChieu=99999)
        )
    r = generate(a, request(2))
    preview = r.json()
    proof = preview["proof"]
    alts = a.post(
        "/api/planning/alternatives", json={"proof": proof, "mealIndex": 0, "slotIndex": 0}
    )
    check("alternatives_available", alts.status_code == 200 and bool(alts.json()["choices"]))
    replacement = alts.json()["choices"][0]["maPhienBan"]
    swap = a.post(
        "/api/planning/swap",
        json={"proof": proof, "mealIndex": 0, "slotIndex": 0, "maPhienBan": replacement},
    )
    check(
        "swap_keeps_exact_count",
        swap.status_code == 200 and len(swap.json()["meals"][0]["dishes"]) == 2,
    )
    check(
        "swap_other_dish_unchanged",
        swap.json()["meals"][0]["dishes"][1] == preview["meals"][0]["dishes"][1],
    )
    duplicate = preview["meals"][0]["dishes"][1]["maPhienBan"]
    check(
        "swap_duplicate_in_meal_denied",
        a.post(
            "/api/planning/swap",
            json={"proof": proof, "mealIndex": 0, "slotIndex": 0, "maPhienBan": duplicate},
        ).status_code
        == 409,
    )
    check(
        "tampered_preview_denied",
        a.post("/api/planning/confirm", json={"proof": proof + "x"}).status_code == 409,
    )
    other = "other_" + fixture.email
    fixture.accounts.append(auth.register(engine, "Other", other, fixture.password)["maTaiKhoan"])
    b = client(other)
    check(
        "other_account_preview_denied",
        b.post("/api/planning/confirm", json={"proof": proof}).status_code == 403,
    )

    def fail(conn, cursor, statement, params, context, executemany):
        if "INSERT INTO dbo.[NguyenLieuKeHoach]" in statement:
            raise sa.exc.OperationalError(statement, None, Exception("TEST_ONLY_FAILURE"))

    sa.event.listen(engine, "before_cursor_execute", fail)
    try:
        failed = a.post("/api/planning/confirm", json={"proof": proof})
    finally:
        sa.event.remove(engine, "before_cursor_execute", fail)
    check("confirm_sql_failure_503", failed.status_code == 503)
    check(
        "confirm_failure_no_partial_plan",
        a.get("/api/menus/week", params={"start": str(start)}).json()["plan"] is None,
    )
    c = client(fixture.email)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(
            pool.map(lambda cl: cl.post("/api/planning/confirm", json={"proof": proof}), [a, c])
        )
    check(
        "concurrent_confirm_one_success_one_conflict",
        sorted(r.status_code for r in replies) == [201, 409],
    )
    saved = a.get("/api/menus/week", params={"start": str(start)}).json()
    check("saved_exact_count", len(saved["days"][0]["meals"][0]["dishes"]) == 2)
    check("unselected_meals_not_persisted", sum(len(day["meals"]) for day in saved["days"]) == 1)
    check(
        "saved_snapshot_total", float(saved["plan"]["tongDuToan"]) == float(preview["tongDuToan"])
    )
    check(
        "duplicate_confirm_not_overwrite",
        a.post("/api/planning/confirm", json={"proof": proof}).status_code == 409,
    )
    # Force only one affordable recipe across 7 meals: repetitions are allowed without reducing counts.
    start2 = start + dt.timedelta(days=7)
    budget(a, 21000)
    req = {
        "start": str(start2),
        "meals": [
            {"date": str(start2 + dt.timedelta(days=i)), "loaiBua": "SANG", "count": 1}
            for i in range(7)
        ],
    }
    repeated = generate(a, req)
    check(
        "repeat_when_needed",
        repeated.status_code == 200
        and len({m["dishes"][0]["maMon"] for m in repeated.json()["meals"]}) == 1,
    )
    check("still_seven_requested_meals", len(repeated.json()["meals"]) == 7)
    import time

    simple_a = {"maPhienBan": 1, "maMon": 1, "cost": 1}
    simple_b = {"maPhienBan": 2, "maMon": 2, "cost": 2}
    flow = planning.unique_week([[simple_a, simple_b], [simple_a]], [1, 1], 3, time.monotonic() + 5)
    check("global_nonrepeat_when_feasible", flow == [[2], [1]])
    check(
        "repetition_needed_when_nonrepeat_exceeds_budget",
        planning.unique_week([[simple_a, simple_b], [simple_a]], [1, 1], 2, time.monotonic() + 5)
        is None,
    )
    budget(a, 500000)
    with engine.connect() as cn:
        pot = cn.execute(
            sa.select(t("DungCu").c.maDungCu).where(t("DungCu").c.tenDungCu == "[Mẫu] Nồi")
        ).scalar_one()
    a.put("/api/profile/tools", json={"dungCu": [pot]})
    check("missing_required_tools_no_solution", generate(a).status_code == 409)
    a.put("/api/profile/tools", json={"dungCu": tools + [fixture.ids["DungCu"]]})
    with engine.begin() as cn:
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == fixture.ids["NguyenLieu"])
            .values(trangThai="NGUNG_SU_DUNG")
        )
    check("inactive_ingredient_excluded", generate(a, request(6)).status_code == 409)
    with engine.begin() as cn:
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == fixture.ids["NguyenLieu"])
            .values(trangThai="DANG_SU_DUNG")
        )
    with engine.begin() as cn:
        cn.execute(
            t("MonAn")
            .update()
            .where(t("MonAn").c.maMon == fixture.ids["MonAn"])
            .values(trangThai="NGUNG_PHUC_VU")
        )
    check("inactive_dish_excluded", generate(a, request(6)).status_code == 409)
    with engine.begin() as cn:
        cn.execute(
            t("MonAn")
            .update()
            .where(t("MonAn").c.maMon == fixture.ids["MonAn"])
            .values(trangThai="CONG_KHAI")
        )
    with engine.begin() as cn:
        cn.execute(
            t("CongThucNguyenLieu")
            .update()
            .where(t("CongThucNguyenLieu").c.maPhienBan == fixture.versions[-1])
            .values(maDonVi=fixture.ids["kg"], soLuong="0.001")
        )
        cn.execute(
            t("NguyenLieuDonVi")
            .update()
            .where(
                t("NguyenLieuDonVi").c.maNguyenLieu == fixture.ids["NguyenLieu"],
                t("NguyenLieuDonVi").c.maDonVi == fixture.ids["kg"],
            )
            .values(heSoQuyDoi="1000.000001")
        )
    check("conversion_precision_not_silently_rounded", generate(a, request(6)).status_code == 409)
    with engine.begin() as cn:
        cn.execute(
            t("CongThucNguyenLieu")
            .update()
            .where(t("CongThucNguyenLieu").c.maPhienBan == fixture.versions[-1])
            .values(maDonVi=fixture.ids["gram"], soLuong=70)
        )
        cn.execute(
            t("NguyenLieuDonVi")
            .update()
            .where(
                t("NguyenLieuDonVi").c.maNguyenLieu == fixture.ids["NguyenLieu"],
                t("NguyenLieuDonVi").c.maDonVi == fixture.ids["kg"],
            )
            .values(heSoQuyDoi=1000)
        )
    original = planning.SEARCH_SECONDS
    planning.SEARCH_SECONDS = -1
    try:
        timed = generate(a)
    finally:
        planning.SEARCH_SECONDS = original
    check(
        "timeout_not_reported_as_no_solution",
        timed.status_code == 503 and timed.json()["error"]["code"] == "PLANNING_TIMEOUT",
    )
    token = a.headers.pop("X-CSRF-Token")
    check("preview_requires_csrf", generate(a).status_code == 403)
    a.headers["X-CSRF-Token"] = token
    extra = request()
    extra["people"] = 2
    check("one_person_not_client_selectable", generate(a, extra).status_code == 422)
    check("schema_unchanged", signature() == schema)
    result["status"] = "PASS"
except BaseException as ex:
    result.update(status="FAIL", error_type=type(ex).__name__, error=str(ex)[:400])
    raise
finally:
    for c in clients:
        c.__exit__(None, None, None)
    fixture.cleanup()
    engine.dispose()
    result.update(count=len(checks), passed=sum(c["passed"] for c in checks), checks=checks)
    (ROOT / "docs/04-testing/planning-api-results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps({k: v for k, v in result.items() if k != "checks"}))
