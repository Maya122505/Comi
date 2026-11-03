"""UC4 real API/SQL tests, private fixture; no DDL."""

import concurrent.futures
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
        c.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    return c


try:
    f.create()
    a = client(f.email)
    anon = client()
    check("anonymous_denied", anon.get("/api/shopping/week").status_code == 401)
    other = "other_" + f.email
    f.accounts.append(auth.register(engine, "Other", other, f.password)["maTaiKhoan"])
    b = client(other)
    # Deliberate mutations are private fixture transactions, always rolled back.
    with engine.connect() as cn:
        tx = cn.begin()
        leaves = (
            cn.execute(
                sa.select(t("NguyenLieuKeHoach"))
                .where(t("NguyenLieuKeHoach").c.maMonTrongBua.in_(f.items))
                .order_by(t("NguyenLieuKeHoach").c.maNLKeHoach)
            )
            .mappings()
            .all()
        )
        cn.execute(
            t("NguyenLieuKeHoach")
            .update()
            .where(t("NguyenLieuKeHoach").c.maNLKeHoach == leaves[1]["maNLKeHoach"])
            .values(donGiaChot=20000, thanhTienChot=1000)
        )
        from backend.app.services import shopping

        rows = shopping.aggregate(cn, f.meals)
        check("mixed_basis_null_scalar", rows[0]["donGiaDuKien"] is None)
        check("mixed_basis_sum_source", rows[0]["thanhTienDuKien"] == 1667)
        tx.rollback()
    with engine.connect() as cn:
        tx = cn.begin()
        cn.execute(
            t("NguyenLieuKeHoach")
            .delete()
            .where(t("NguyenLieuKeHoach").c.maMonTrongBua == f.items[0])
        )
        try:
            shopping.aggregate(cn, f.meals)
            check("missing_source_rejected", False)
        except auth.AuthError as error:
            check("missing_source_rejected", error.code == "INCOMPLETE_SHOPPING_SOURCE")
        tx.rollback()
    with engine.connect() as cn:
        tx = cn.begin()
        shopping.create(cn, f.accounts[0], f.ids["ThucDon"], "Rollback", "9999-12-31", f.meals)
        tx.rollback()
    with engine.connect() as cn:
        check(
            "batch_transaction_rollback",
            cn.scalar(
                sa.select(sa.func.count())
                .select_from(t("DotMua"))
                .where(t("DotMua").c.maThucDon == f.ids["ThucDon"])
            )
            == 0,
        )
    with engine.connect() as cn:
        tx = cn.begin()
        leaf_table = t("NguyenLieuKeHoach")
        cn.execute(
            leaf_table.update()
            .where(leaf_table.c.maMonTrongBua == f.items[1])
            .values(
                tenNguyenLieuChot="[Test] Tên khác",
                maDonViSoLuongChot=f.ids["kg"],
                kyHieuDonViChot="kg",
                maDonViTinhGiaChot=f.ids["kg"],
                kyHieuDonViTinhGiaChot="kg",
                heSoQuyDoiChot=1,
                soLuongChot=1,
                donGiaChot=667,
            )
        )
        batch = shopping.create(
            cn, f.accounts[0], f.ids["ThucDon"], "Mixed sources", "2020-01-01", f.meals
        )["maDotMua"]
        detail = shopping.detail(cn, f.accounts[0], batch)
        ingredient = detail["ingredients"][0]
        check(
            "mixed_labels_summary",
            ingredient["isAggregateLabel"]
            and ingredient["displayLabel"] == shopping.AGGREGATE_LABEL,
        )
        check(
            "source_details_complete",
            len(ingredient["sources"]) == 2
            and all("tenMon" in r and "ngayAn" in r for r in ingredient["sources"]),
        )
        check(
            "mixed_units_convert_from_snapshots",
            ingredient["quantitySummary"]["maDonVi"] == f.ids["kg"],
        )
        cn.execute(
            leaf_table.update()
            .where(leaf_table.c.maMonTrongBua == f.items[1])
            .values(
                maDonViTinhGiaChot=f.ids["gram"],
                kyHieuDonViTinhGiaChot="g",
                heSoQuyDoiChot=0.001,
                soLuongChot=0.001,
                donGiaChot=667,
            )
        )
        # Recreate after changing only private fixture snapshots, before confirming any real user data.
        cn.execute(t("NguyenLieuDot").delete().where(t("NguyenLieuDot").c.maDotMua == batch))
        cn.execute(t("BuaTrongDot").delete().where(t("BuaTrongDot").c.maDotMua == batch))
        cn.execute(t("DotMua").delete().where(t("DotMua").c.maDotMua == batch))
        batch = shopping.create(
            cn, f.accounts[0], f.ids["ThucDon"], "No bridge", "2020-01-01", f.meals
        )["maDotMua"]
        detail = shopping.detail(cn, f.accounts[0], batch)
        ingredient = detail["ingredients"][0]
        check(
            "unconvertible_batch_persisted",
            ingredient["quantitySummary"] is None
            and ingredient["soLuong"] is None
            and ingredient["donVi"] is None,
        )
        check("no_summary_price_null", ingredient["donGiaDuKien"] is None)
        check(
            "mixed_units_sum_frozen",
            float(detail["tongDuToan"]) == 1334 and len(ingredient["sources"]) == 2,
        )
        check("one_checklist_for_two_sources", detail["total"] == 1)
        tx.rollback()
    body = {
        "maThucDon": f.ids["ThucDon"],
        "tenDot": "Test batch",
        "ngayDuKienMua": "2020-02-29",
        "meals": f.meals,
    }
    check("other_plan_denied", b.post("/api/shopping/batches", json=body).status_code == 404)
    check(
        "invalid_date",
        a.post("/api/shopping/batches", json=body | {"ngayDuKienMua": "2026-02-29"}).status_code
        == 422,
    )
    check(
        "empty_meals", a.post("/api/shopping/batches", json=body | {"meals": []}).status_code == 422
    )

    def fail_batch_ingredient(conn, cursor, statement, parameters, context, executemany):
        query = getattr(getattr(context, "compiled", None), "statement", None)
        if isinstance(query, sa.sql.dml.Insert) and query.table.name == "NguyenLieuDot":
            raise sa.exc.SQLAlchemyError("private shopping leaf failure")

    sa.event.listen(engine, "before_cursor_execute", fail_batch_ingredient)
    try:
        failed = a.post("/api/shopping/batches", json=body)
    finally:
        sa.event.remove(engine, "before_cursor_execute", fail_batch_ingredient)
    check("batch_leaf_failure_returns503", failed.status_code == 503)
    with engine.connect() as cn:
        check(
            "batch_leaf_failure_rolls_back_batch_and_allocation",
            cn.execute(
                sa.select(sa.func.count())
                .select_from(t("DotMua"))
                .where(t("DotMua").c.maThucDon == f.ids["ThucDon"])
            ).scalar_one()
            == 0
            and cn.execute(
                sa.select(sa.func.count())
                .select_from(t("BuaTrongDot"))
                .where(t("BuaTrongDot").c.maThucDon == f.ids["ThucDon"])
            ).scalar_one()
            == 0,
        )
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda _: a.post("/api/shopping/batches", json=body), range(2)))
    check(
        "allocation_concurrency_one_winner", sorted(r.status_code for r in responses) == [201, 409]
    )
    batch = next(r.json()["maDotMua"] for r in responses if r.status_code == 201)
    url = f"/api/shopping/batches/{batch}"
    r = a.get(url)
    assert r.status_code == 200, r.text
    d = r.json()
    check("sum_frozen_not_reround", int(float(d["tongDuToan"])) == 1334)
    check("actual_initial_null", d["tongThucChi"] is None)
    check("old_snapshot_labels", d["ingredients"][0]["donVi"] == "g")
    check("other_detail_denied", b.get(url).status_code == 404)
    check(
        "all_meals_allocated",
        a.get("/api/shopping/week?start=2026-11-02").json()["unallocatedMeals"] == [],
    )
    ing = f.ids["NguyenLieu"]
    toggle = url + f"/ingredients/{ing}"
    check("checklist_saved", a.put(toggle, json={"daMua": True}).status_code == 200)
    check("strict_boolean", a.put(toggle, json={"daMua": 1}).status_code == 422)
    check(
        "zero_actual_allowed",
        a.put(url + "/actual", json={"tongThucChi": 0, "ngayMuaThucTe": "2020-02-29"}).status_code
        == 200,
    )
    check("uncheck_saved", a.put(toggle, json={"daMua": False}).status_code == 200)
    check("zero_not_null", a.get(url).json()["tongThucChi"] is not None)
    check(
        "future_actual_rejected",
        a.put(url + "/actual", json={"tongThucChi": 50, "ngayMuaThucTe": "9999-12-31"}).status_code
        == 422,
    )
    check(
        "fraction_rejected",
        a.put(
            url + "/actual", json={"tongThucChi": "1.5", "ngayMuaThucTe": "2020-01-01"}
        ).status_code
        == 422,
    )
    check(
        "negative_rejected",
        a.put(url + "/actual", json={"tongThucChi": -1, "ngayMuaThucTe": "2020-01-01"}).status_code
        == 422,
    )
    check(
        "actual_update_not_new_expense",
        a.put(
            url + "/actual", json={"tongThucChi": 1234, "ngayMuaThucTe": "2020-01-01"}
        ).status_code
        == 200,
    )
    r = a.get(url)
    assert r.status_code == 200, r.text
    d = r.json()
    check("actual_does_not_auto_check", d["done"] == 0 and int(float(d["tongThucChi"])) == 1234)
    with engine.connect() as cn:
        check(
            "single_batch",
            cn.scalar(
                sa.select(sa.func.count())
                .select_from(t("DotMua"))
                .where(t("DotMua").c.maThucDon == f.ids["ThucDon"])
            )
            == 1,
        )
        check(
            "history_cost_unchanged",
            cn.scalar(
                sa.select(sa.func.sum(t("NguyenLieuKeHoach").c.thanhTienChot)).where(
                    t("NguyenLieuKeHoach").c.maMonTrongBua.in_(f.items)
                )
            )
            == 1334,
        )
finally:
    for c in clients:
        c.__exit__(None, None, None)
    f.cleanup()
    engine.dispose()
    Path("docs/04-testing/shopping-api-results.json").write_text(
        json.dumps(
            {
                "checks": checks,
                "passed": sum(c["passed"] for c in checks),
                "scope": "Real SQL Server development; private fixture cleaned; no DDL",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
print(f"{len(checks)} checks PASS")
