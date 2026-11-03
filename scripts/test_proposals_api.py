"""UC3.2 real SQL/API tests with private fixtures."""

import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlalchemy as sa
from fastapi.testclient import TestClient
from menu_fixture import MenuFixture, t

from backend.app.development_db import development_engine
from backend.app.main import create_app

engine = development_engine()
f = MenuFixture(engine)
checks = []


def check(name, ok):
    checks.append({"id": name, "passed": bool(ok)})
    assert ok, name


def post_proposal(c, body):
    return c.post("/api/proposals", json=body | {"clientRequestId": str(uuid.uuid4())})


try:
    f.create()
    app = create_app()
    app.state.db_engine = engine
    app.state.owns_db_engine = False
    with TestClient(app, raise_server_exceptions=False) as c:
        check("anonymous_denied", c.get("/api/proposals/options").status_code == 401)
        login = c.post("/api/auth/login", json={"email": f.email, "password": f.password})
        c.headers["X-CSRF-Token"] = login.json()["csrfToken"]
        options = c.get("/api/proposals/options")
        check("options_active", options.status_code == 200)
        existing = {"maNguyenLieu": f.ids["NguyenLieu"], "maDonVi": f.ids["gram"], "soLuong": "50"}
        new = {
            "tenNguyenLieuMoi": f.tag + " mới",
            "tenDonViDeXuat": "quả",
            "giaUocTinh": "2.50",
            "soLuong": "1",
        }
        body = {
            "tenMon": "Món đề xuất thử",
            "loaiChayMan": "MAN",
            "buaAn": ["SANG", "TRUA"],
            "dungCu": [f.ids["DungCu"]],
            "huongDanCheBien": "Rửa và nấu chín.",
            "ingredients": [existing, new],
        }
        r = c.post("/api/proposals/quote", json={"ingredients": body["ingredients"]})
        check("quote_complete", r.status_code == 200 and r.json()["complete"])
        # Fixture currentprice99999, 50g/k1000=>4999.95 HALF_UP5000; new2.50=>3.
        check("quote_half_up_per_line", float(r.json()["tongDuKien"]) == 5003)
        with engine.connect() as cn:
            before_catalog = cn.scalar(sa.select(sa.func.count()).select_from(t("MonAn")))
        r = post_proposal(c, body)
        check("submit_created", r.status_code == 201)
        identity = r.json()["maDeXuat"]
        with engine.connect() as cn:
            row = (
                cn.execute(sa.select(t("DeXuatMon")).where(t("DeXuatMon").c.maDeXuat == identity))
                .mappings()
                .one()
            )
            check(
                "pending_owned_unprocessed",
                row["trangThaiDuyet"] == "CHO_DUYET"
                and row["maNguoiGui"] == f.accounts[0]
                and row["maNguoiDuyet"] is None
                and row["maMonSauDuyet"] is None
                and row["maPhienBanSauDuyet"] is None,
            )
            rows = (
                cn.execute(
                    sa.select(t("DeXuatThanhPhan")).where(
                        t("DeXuatThanhPhan").c.maDeXuat == identity
                    )
                )
                .mappings()
                .all()
            )
            check(
                "existing_raw_quantity_unit_preserved",
                rows[0]["maDonViDaChon"] == f.ids["gram"]
                and float(rows[0]["soLuong"]) == 50
                and rows[0]["kyHieuDonViDaChon"] == "GMOI",
            )
            check(
                "new_input_not_mapped",
                rows[1]["maNguyenLieuDaChon"] is None
                and rows[1]["maNguyenLieuSauDuyet"] is None
                and rows[1]["tenDonViDeXuat"] == "quả",
            )
            check(
                "catalog_not_published",
                cn.scalar(sa.select(sa.func.count()).select_from(t("MonAn"))) == before_catalog,
            )
            check(
                "plan_snapshot_unchanged",
                cn.scalar(
                    sa.select(sa.func.sum(t("NguyenLieuKeHoach").c.thanhTienChot)).where(
                        t("NguyenLieuKeHoach").c.maMonTrongBua.in_(f.items)
                    )
                )
                == 1334,
            )
        for name, changes in [
            ("name_blank", {"tenMon": "   "}),
            ("missing_meals", {"buaAn": []}),
            ("missing_tools", {"dungCu": []}),
            ("instructions_blank", {"huongDanCheBien": " "}),
            ("no_ingredients", {"ingredients": []}),
            ("invalid_diet", {"loaiChayMan": "OTHER"}),
            ("duplicate_existing", {"ingredients": [existing, existing]}),
            ("quantity_zero", {"ingredients": [existing | {"soLuong": 0}]}),
            ("quantity_scale", {"ingredients": [existing | {"soLuong": "0.0001"}]}),
            ("quantity_bool", {"ingredients": [existing | {"soLuong": True}]}),
            ("wrong_unit", {"ingredients": [existing | {"maDonVi": -1}]}),
            ("both_input_sources", {"ingredients": [existing | new]}),
            ("new_negative_price", {"ingredients": [new | {"giaUocTinh": -1}]}),
            ("client_override", {"trangThaiDuyet": "DA_DUYET"}),
        ]:
            check(name, post_proposal(c, body | changes).status_code == 422)
        from decimal import ROUND_HALF_UP, Decimal, localcontext

        large = new | {"soLuong": "999999999999999.999", "giaUocTinh": "9999999999999999.99"}
        with localcontext() as ctx:
            ctx.prec = 80
            exact = (Decimal(large["soLuong"]) * Decimal(large["giaUocTinh"])).quantize(
                Decimal(1), rounding=ROUND_HALF_UP
            )
        huge = c.post("/api/proposals/quote", json={"ingredients": [large]})
        check(
            "large_estimate_exact_not_context_rounded",
            huge.status_code == 200 and huge.json()["tongDuKien"] == str(exact),
        )
        rejected = post_proposal(c, body | {"ingredients": [new | {"tenNguyenLieuMoi": f.tag}]})
        check(
            "existing_name_must_use_catalog",
            rejected.status_code == 422
            and rejected.json()["error"]["code"] == "EXISTING_INGREDIENT_REQUIRED",
        )
        bad = post_proposal(c, body | {"ingredients": [existing | {"soLuong": 0}]})
        check(
            "field_errors_sanitized",
            bad.status_code == 422
            and "Định lượng" in bad.json()["error"]["message"]
            and "input" not in bad.json()["error"],
        )
        with engine.begin() as cn:
            cn.execute(
                t("NguyenLieu")
                .update()
                .where(t("NguyenLieu").c.maNguyenLieu == f.ids["NguyenLieu"])
                .values(giaThamChieu=None)
            )
        r = c.post("/api/proposals/quote", json={"ingredients": [existing, new]})
        check(
            "incomplete_quote_no_partial_total",
            r.status_code == 200 and r.json()["tongDuKien"] is None and not r.json()["complete"],
        )
        r = post_proposal(c, body)
        check(
            "missing_price_still_submits",
            r.status_code == 201 and r.json()["quote"]["tongDuKien"] is None,
        )
        with engine.begin() as cn:
            cn.execute(
                t("DungCu")
                .update()
                .where(t("DungCu").c.maDungCu == f.ids["DungCu"])
                .values(trangThai="NGUNG_SU_DUNG")
            )
        check("inactive_tool_rejected", post_proposal(c, body).status_code == 422)
        with engine.begin() as cn:
            cn.execute(
                t("DungCu")
                .update()
                .where(t("DungCu").c.maDungCu == f.ids["DungCu"])
                .values(trangThai="DANG_SU_DUNG")
            )

        def fail_leaf(conn, cursor, statement, parameters, context, executemany):
            if statement.lstrip().upper().startswith("INSERT INTO") and "DeXuatBua" in statement:
                raise RuntimeError("fault injection")

        with engine.connect() as cn:
            before = cn.scalar(
                sa.select(sa.func.count())
                .select_from(t("DeXuatMon"))
                .where(t("DeXuatMon").c.maNguoiGui == f.accounts[0])
            )
        sa.event.listen(engine, "before_cursor_execute", fail_leaf)
        try:
            check("failure_returns_error", post_proposal(c, body).status_code == 500)
        finally:
            sa.event.remove(engine, "before_cursor_execute", fail_leaf)
        with engine.connect() as cn:
            check(
                "transaction_rollback_no_partial",
                cn.scalar(
                    sa.select(sa.func.count())
                    .select_from(t("DeXuatMon"))
                    .where(t("DeXuatMon").c.maNguoiGui == f.accounts[0])
                )
                == before,
            )
        token = c.headers.pop("X-CSRF-Token")
        check("csrf_required", post_proposal(c, body).status_code == 403)
        c.headers["X-CSRF-Token"] = token
finally:
    f.cleanup()
    engine.dispose()
    Path("docs/04-testing/proposals-api-results.json").write_text(
        json.dumps(
            {
                "checks": checks,
                "scope": "UC3.2 SQL/API; fixture cleaned; no catalog publication/schema changes",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
print(len(checks), "proposal API checks PASS")
