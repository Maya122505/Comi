"""UC5 SQL/API regression; fixture scoped, no schema/data changes to user accounts."""

import datetime as dt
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
from backend.app.services import auth, profile, shopping

engine = development_engine()
f = MenuFixture(engine)
checks = []
clients = []


def check(name, ok):
    checks.append({"id": name, "passed": bool(ok)})
    assert ok, name


def client(email=None):
    app = create_app()
    app.state.db_engine = engine
    app.state.owns_db_engine = False
    c = TestClient(app, raise_server_exceptions=False)
    c.__enter__()
    clients.append(c)
    if email:
        r = c.post("/api/auth/login", json={"email": email, "password": f.password})
        assert r.status_code == 200, r.text
    return c


def week(c):
    r = c.get("/api/statistics/week?start=2026-11-04")
    assert r.status_code == 200, r.text
    return r.json()


try:
    f.create()
    a = client(f.email)
    anon = client()
    check("anonymous_denied", anon.get("/api/statistics/week").status_code == 401)
    other = "other_" + f.email
    f.accounts.append(auth.register(engine, "Other stats", other, f.password)["maTaiKhoan"])
    b = client(other)
    check("ownership_no_other_plan", week(b)["plan"] is None)
    r = a.get("/api/statistics/week?start=bad")
    check("invalid_week", r.status_code == 422)
    check("upper_week_boundary", a.get("/api/statistics/week?start=9999-12-31").status_code == 422)
    for month in ["bad", "2026-13", "2026-1", "0000-01", "2026-01-01"]:
        check(
            "invalid_month_" + month,
            a.get("/api/statistics/month", params={"month": month}).status_code == 422,
        )
    check("max_month_supported", a.get("/api/statistics/month?month=9999-12").status_code == 200)
    check("min_month_supported", a.get("/api/statistics/month?month=0001-01").status_code == 200)
    with engine.begin() as cn:
        profile.save(cn, f.accounts[0], "budget", {"nganSachTuan": 900000})
    d = week(a)
    check("normalized_week", d["start"] == "2026-11-02" and d["end"] == "2026-11-08")
    check("frozen_budget_not_profile", float(d["plan"]["nganSachChot"]) == 500000)
    check("frozen_plan_estimate", float(d["plan"]["tongDuToan"]) == 1334)
    check(
        "no_batch_keeps_budget",
        d["totalBatches"] == 0 and d["unallocatedMeals"] == 2 and d["plan"] is not None,
    )
    check("no_batch_actual_null", d["tongThucChi"] is None and d["chenhLech"] is None)
    check(
        "no_plan_no_budget_fallback",
        a.get("/api/statistics/week?start=2026-11-16").json()["plan"] is None,
    )
    with engine.begin() as cn:
        first = shopping.create(
            cn, f.accounts[0], f.ids["ThucDon"], "First", "2020-01-01", [f.meals[0]]
        )["maDotMua"]
    d = week(a)
    check("unallocated_meal_count", d["unallocatedMeals"] == 1)
    check(
        "unrecorded_not_zero",
        d["tongThucChi"] is None
        and d["batches"][0]["tongThucChi"] is None
        and d["recordedBatches"] == 0,
    )
    with engine.begin() as cn:
        shopping.actual(cn, f.accounts[0], first, 0, "2020-01-31")
    d = week(a)
    check(
        "recorded_zero_is_data",
        float(d["tongThucChi"]) == 0
        and float(d["chenhLech"]) == 500000
        and d["recordedBatches"] == 1,
    )
    with engine.begin() as cn:
        second = shopping.create(
            cn, f.accounts[0], f.ids["ThucDon"], "Second", "2030-01-01", [f.meals[1]]
        )["maDotMua"]
    d = week(a)
    check(
        "partial_recorded",
        d["recordedBatches"] == 1
        and d["totalBatches"] == 2
        and next(r for r in d["batches"] if r["maDotMua"] == second)["tongThucChi"] is None,
    )
    with engine.begin() as cn:
        shopping.actual(cn, f.accounts[0], second, 600000, "2020-02-01")
    d = week(a)
    check(
        "negative_budget_difference",
        float(d["tongThucChi"]) == 600000 and float(d["chenhLech"]) == -100000,
    )
    check("estimate_parent_once", sum(float(r["tongDuToan"]) for r in d["batches"]) == 1334)
    check("all_allocated", d["unallocatedMeals"] == 0)
    jan = a.get("/api/statistics/month?month=2020-01").json()
    feb = a.get("/api/statistics/month?month=2020-02").json()
    check(
        "month_actual_date_not_plan_week",
        len(jan["batches"]) == 1 and float(jan["tongThucChi"]) == 0,
    )
    check(
        "month_boundary_inclusive_exclusive",
        len(feb["batches"]) == 1 and float(feb["tongThucChi"]) == 600000,
    )
    check("month_no_budget_or_difference", "plan" not in feb and "chenhLech" not in feb)
    check("daily_chart_values", feb["days"] == [{"date": "2020-02-01", "tongThucChi": "600000.00"}])
    with engine.begin() as cn:
        shopping.actual(cn, f.accounts[0], second, 1200, "2020-01-31")
    d = week(a)
    jan = a.get("/api/statistics/month?month=2020-01").json()
    check("actual_update_overwrites", float(d["tongThucChi"]) == 1200 and len(d["batches"]) == 2)
    check(
        "month_regroup_after_update",
        len(jan["days"]) == 1 and float(jan["days"][0]["tongThucChi"]) == 1200,
    )
    check(
        "previous_month_value_removed",
        a.get("/api/statistics/month?month=2020-02").json()["tongThucChi"] is None,
    )
    # A second week, same historical actual day: monthly totals cross plan weeks.
    with engine.begin() as cn:
        plan = cn.execute(
            t("ThucDon")
            .insert()
            .values(
                maTaiKhoan=f.accounts[0],
                ngayBatDauTuan=dt.date(2026, 11, 9),
                nganSachChot=500000,
                ngayXacNhan=auth.utcnow(),
                trangThai="DA_XAC_NHAN",
            )
        ).inserted_primary_key[0]
        meal = cn.execute(
            t("BuaAn")
            .insert()
            .values(maThucDon=plan, ngayAn=dt.date(2026, 11, 9), loaiBua="SANG", daNau=False)
        ).inserted_primary_key[0]
        item = cn.execute(
            t("MonTrongBua").insert().values(maBuaAn=meal, maPhienBan=f.versions[0], soLuongPhan=1)
        ).inserted_primary_key[0]
        source = dict(
            cn.execute(
                sa.select(t("NguyenLieuKeHoach")).where(
                    t("NguyenLieuKeHoach").c.maMonTrongBua == f.items[0]
                )
            )
            .mappings()
            .one()
        )
        source.pop("maNLKeHoach")
        source["maMonTrongBua"] = item
        cn.execute(t("NguyenLieuKeHoach").insert().values(**source))
        meal2 = cn.execute(
            t("BuaAn")
            .insert()
            .values(maThucDon=plan, ngayAn=dt.date(2026, 11, 9), loaiBua="TRUA", daNau=False)
        ).inserted_primary_key[0]
        item2 = cn.execute(
            t("MonTrongBua").insert().values(maBuaAn=meal2, maPhienBan=f.versions[0], soLuongPhan=1)
        ).inserted_primary_key[0]
        source["maMonTrongBua"] = item2
        cn.execute(t("NguyenLieuKeHoach").insert().values(**source))
        third = shopping.create(cn, f.accounts[0], plan, "Other week", "2020-01-01", [meal, meal2])[
            "maDotMua"
        ]
        shopping.actual(cn, f.accounts[0], third, 300, "2020-01-31")
    jan = a.get("/api/statistics/month?month=2020-01").json()
    third_row = next(r for r in jan["batches"] if r["maDotMua"] == third)
    check(
        "multi_source_parent_estimate_not_fanout",
        float(third_row["tongDuToan"]) == 1334 and float(third_row["tongThucChi"]) == 300,
    )
    check("month_cross_weeks", len(jan["batches"]) == 3 and float(jan["tongThucChi"]) == 1500)
    check("week_not_cross_weeks", float(week(a)["tongThucChi"]) == 1200)
    check(
        "other_owner_month_private",
        b.get("/api/statistics/month?month=2020-01").json()["tongThucChi"] is None,
    )
    check(
        "no_store_header", a.get("/api/statistics/week").headers.get("Cache-Control") == "no-store"
    )
finally:
    for c in clients:
        c.__exit__(None, None, None)
    f.cleanup()
    engine.dispose()
    Path("docs/04-testing/statistics-api-results.json").write_text(
        json.dumps(
            {"checks": checks, "scope": "UC5 real SQL/API; private fixture cleaned; no DDL"},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
print(len(checks), "UC5 API checks PASS")
