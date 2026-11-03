"""UC6.3 real SQL/API, role boundaries, concurrency, atomicity and notification failure."""

import concurrent.futures
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlalchemy as sa
from fastapi.testclient import TestClient
from menu_fixture import MenuFixture, t
from sqlalchemy.exc import SQLAlchemyError

from backend.app.development_db import development_engine
from backend.app.main import create_app
from backend.app.services import auth, proposals

engine = development_engine()
f = MenuFixture(engine)
checks = []
clients = []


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
    if email:
        r = c.post("/api/auth/login", json={"email": email, "password": f.password})
        assert r.status_code == 200, r.text
        c.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    return c


def submit():
    with engine.begin() as cn:
        return proposals.submit(
            cn,
            f.accounts[0],
            {
                "tenMon": f.tag + " đề xuất",
                "loaiChayMan": "MAN",
                "huongDanCheBien": "Nấu chín.",
                "buaAn": ["SANG"],
                "dungCu": [f.ids["DungCu"]],
                "ingredients": [
                    {
                        "maNguyenLieu": None,
                        "maDonVi": None,
                        "tenNguyenLieuMoi": f.tag + " mới",
                        "tenDonViDeXuat": "quả",
                        "soLuong": 1,
                        "giaUocTinh": 10,
                    }
                ],
            },
        )["maDeXuat"]


def payload(c, identity):
    d = c.get(f"/api/admin/proposals/{identity}")
    assert d.status_code == 200, d.text
    return {
        "tenMon": f.tag + " chuẩn hóa",
        "loaiChayMan": "MAN",
        "huongDanCheBien": "Hướng dẫn đã chuẩn hóa.",
        "buaAn": ["SANG", "TRUA"],
        "dungCu": [f.ids["DungCu"]],
        "ingredients": [
            {"maNguyenLieu": f.ids["NguyenLieu"], "maDonVi": f.ids["gram"], "soLuong": "50"}
        ],
        "mapping": [
            {
                "maThanhPhanDX": d.json()["ingredients"][0]["maThanhPhanDX"],
                "maNguyenLieu": f.ids["NguyenLieu"],
            }
        ],
    }


try:
    f.create()
    student = client(f.email)
    anon = client(None)
    email = "admin_" + f.email
    adminid = auth.register(engine, "Admin fixture", email, f.password)["maTaiKhoan"]
    f.accounts.append(adminid)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == adminid)
            .values(vaiTro=auth.ADMIN)
        )
    a = client(email)
    email_b = "admin2_" + f.email
    admin_b = auth.register(engine, "Second admin fixture", email_b, f.password)["maTaiKhoan"]
    f.accounts.append(admin_b)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == admin_b)
            .values(vaiTro=auth.ADMIN)
        )
    b = client(email_b)
    check("anonymous_denied", anon.get("/api/admin/proposals").status_code == 401)
    check("student_forbidden", student.get("/api/admin/proposals").status_code == 403)
    check(
        "admin_cannot_write_student_profile",
        a.put("/api/profile/budget", json={"nganSachTuan": 1}).status_code == 403,
    )
    first = submit()
    body = payload(a, first)
    check("pending_list", any(r["maDeXuat"] == first for r in a.get("/api/admin/proposals").json()))
    check(
        "blank_rejection_invalid",
        a.post(f"/api/admin/proposals/{first}/reject", json={"lyDo": "   "}).status_code == 422,
    )
    check(
        "missing_mapping_invalid",
        a.post(f"/api/admin/proposals/{first}/approve", json=body | {"mapping": []}).status_code
        == 422,
    )
    check(
        "unmapped_source_invalid",
        a.post(
            f"/api/admin/proposals/{first}/approve",
            json=body | {"mapping": [body["mapping"][0] | {"maThanhPhanDX": -1}]},
        ).status_code
        == 422,
    )
    token = a.headers.pop("X-CSRF-Token")
    check(
        "csrf_required",
        a.post(f"/api/admin/proposals/{first}/reject", json={"lyDo": "test"}).status_code == 403,
    )
    a.headers["X-CSRF-Token"] = token
    r = a.post(f"/api/admin/proposals/{first}/reject", json={"lyDo": "Cần hướng dẫn rõ hơn."})
    check("reject_success", r.status_code == 200 and r.json()["notificationSaved"])
    check(
        "reject_again_conflict",
        a.post(f"/api/admin/proposals/{first}/reject", json={"lyDo": "retry"}).status_code == 409,
    )
    with engine.connect() as cn:
        row = (
            cn.execute(sa.select(t("DeXuatMon")).where(t("DeXuatMon").c.maDeXuat == first))
            .mappings()
            .one()
        )
        check(
            "rejection_audit",
            row["maNguoiDuyet"] == adminid
            and row["trangThaiDuyet"] == "TU_CHOI"
            and row["lyDoTuChoi"] == "Cần hướng dẫn rõ hơn."
            and row["maMonSauDuyet"] is None,
        )
    second = submit()
    body = payload(a, second)
    with engine.begin() as cn:
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == f.ids["NguyenLieu"])
            .values(giaThamChieu=None)
        )
    check(
        "missing_cost_cannot_approve",
        a.post(f"/api/admin/proposals/{second}/approve", json=body).status_code == 422,
    )
    with engine.begin() as cn:
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == f.ids["NguyenLieu"])
            .values(giaThamChieu=99999)
        )

    def fault(conn, cursor, statement, params, context, executemany):
        if statement.lstrip().upper().startswith("INSERT INTO") and "BuaPhuHop" in statement:
            raise RuntimeError("approval rollback test")

    sa.event.listen(engine, "before_cursor_execute", fault)
    try:
        check(
            "approval_failure_error",
            a.post(f"/api/admin/proposals/{second}/approve", json=body).status_code == 500,
        )
    finally:
        sa.event.remove(engine, "before_cursor_execute", fault)
    check(
        "failed_approval_still_pending", a.get(f"/api/admin/proposals/{second}").status_code == 200
    )
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        responses = list(
            pool.map(lambda c: c.post(f"/api/admin/proposals/{second}/approve", json=body), [a, b])
        )
    check("concurrent_one_winner", sorted(r.status_code for r in responses) == [200, 409])
    result = next(r.json() for r in responses if r.status_code == 200)
    with engine.connect() as cn:
        row = (
            cn.execute(sa.select(t("DeXuatMon")).where(t("DeXuatMon").c.maDeXuat == second))
            .mappings()
            .one()
        )
        check(
            "approved_links_pair",
            row["maMonSauDuyet"] == result["maMon"]
            and row["maPhienBanSauDuyet"] == result["maPhienBan"],
        )
        source = (
            cn.execute(
                sa.select(t("DeXuatThanhPhan")).where(t("DeXuatThanhPhan").c.maDeXuat == second)
            )
            .mappings()
            .one()
        )
        check(
            "original_raw_preserved",
            source["tenDonViDeXuat"] == "quả"
            and source["maNguyenLieuDaChon"] is None
            and source["maNguyenLieuSauDuyet"] == f.ids["NguyenLieu"]
            and source["soLuong"] == 1,
        )
        recipe = (
            cn.execute(
                sa.select(t("CongThucNguyenLieu")).where(
                    t("CongThucNguyenLieu").c.maPhienBan == result["maPhienBan"]
                )
            )
            .mappings()
            .one()
        )
        check(
            "normalized_recipe_saved",
            recipe["maDonVi"] == f.ids["gram"] and recipe["soLuong"] == 50,
        )
        check(
            "notification_once",
            cn.scalar(
                sa.select(sa.func.count())
                .select_from(t("ThongBao"))
                .where(t("ThongBao").c.maDeXuat == second)
            )
            == 1,
        )
        check(
            "historical_plan_unchanged",
            cn.scalar(
                sa.select(sa.func.sum(t("NguyenLieuKeHoach").c.thanhTienChot)).where(
                    t("NguyenLieuKeHoach").c.maMonTrongBua.in_(f.items)
                )
            )
            == 1334,
        )
    third = submit()
    body = payload(a, third)

    def notification_failure(conn, cursor, statement, params, context, executemany):
        if statement.lstrip().upper().startswith("INSERT INTO") and "ThongBao" in statement:
            raise SQLAlchemyError("notification test")

    sa.event.listen(engine, "before_cursor_execute", notification_failure)
    try:
        r = a.post(f"/api/admin/proposals/{third}/approve", json=body)
        check(
            "notification_failure_keeps_success",
            r.status_code == 200 and r.json()["notificationSaved"] is False,
        )
    finally:
        sa.event.remove(engine, "before_cursor_execute", notification_failure)
    check(
        "retry_after_notification_failure_conflict",
        a.post(f"/api/admin/proposals/{third}/approve", json=body).status_code == 409,
    )
    own = student.get("/api/notifications")
    check(
        "student_notification_read",
        own.status_code == 200 and any("Cần hướng dẫn rõ hơn." in r["noiDung"] for r in own.json()),
    )
    outsider_email = "other_" + f.email
    f.accounts.append(
        auth.register(engine, "Other student", outsider_email, f.password)["maTaiKhoan"]
    )
    outsider = client(outsider_email)
    check("notifications_private", outsider.get("/api/notifications").json() == [])
    check("admin_not_student_notification", a.get("/api/notifications").status_code == 403)
    with engine.connect() as cn:
        check(
            "get_notification_does_not_mark_read",
            cn.scalar(
                sa.select(sa.func.count())
                .select_from(t("ThongBao"))
                .where(
                    t("ThongBao").c.maTaiKhoan == f.accounts[0], t("ThongBao").c.daDoc == sa.true()
                )
            )
            == 0,
        )
    check(
        "processed_removed_from_pending",
        all(
            r["maDeXuat"] not in [first, second, third]
            for r in a.get("/api/admin/proposals").json()
        ),
    )
finally:
    for c in clients:
        c.__exit__(None, None, None)
    f.cleanup()
    engine.dispose()
    Path("docs/04-testing/moderation-api-results.json").write_text(
        json.dumps(
            {
                "checks": checks,
                "scope": "UC6.3 SQL/API private admin/student fixtures; cleanup; no schema changes",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
print(len(checks), "moderation API checks PASS")
