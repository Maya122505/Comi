"""Current two-actor backend contract, authorization, edge and transaction checks.

Uses own tagged accounts/catalog rows; never migrates, resets or seeds user plans.
"""

import argparse
import concurrent.futures
import datetime as dt
import json
import re
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import sqlalchemy as sa
    from fastapi.testclient import TestClient

    from backend.app.development_db import development_engine
    from backend.app.main import create_app
    from backend.app.models import metadata
    from backend.app.services import auth, menus
    from scripts.deploy_lean_schema import rehearsal_engine, source_hash
    from scripts.lean_test_support import cleanup_fixture

    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=["rehearsal", "main"], default="rehearsal")
    args = parser.parse_args()
    engine = development_engine() if args.target == "main" else rehearsal_engine()
    tag = "actors_" + uuid.uuid4().hex[:10]
    accounts, clients, checks, failures = [], [], [], []
    ids = {}
    password = "Private temporary fixture passphrase!"

    def t(name):
        return metadata.tables["dbo." + name]

    def check(name, value, detail=None):
        checks.append({"name": name, "passed": bool(value)})
        if not value:
            failures.append({"name": name, "detail": detail})

    def client():
        app = create_app()
        app.state.db_engine = engine
        c = TestClient(app, raise_server_exceptions=False)
        clients.append(c)
        return c

    def send(c, method, path, body=None, csrf=True, headers=None):
        h = dict(headers or {})
        if csrf and method != "GET" and c.cookies.get(auth.COOKIE):
            me = c.get("/api/auth/me")
            if me.status_code == 200:
                h["X-CSRF-Token"] = me.json()["csrfToken"]
        content = None
        if body is not None:
            h["Content-Type"] = "application/json"
            content = json.dumps(body, ensure_ascii=True).encode()
        return c.request(method, path, content=content, headers=h)

    def ok(c, method, path, body=None, expected=200):
        r = send(c, method, path, body)
        if r.status_code != expected:
            raise AssertionError((method, path, r.status_code, r.text[:200]))
        return r.json() if expected != 204 else None

    try:
        with engine.connect() as cn:
            assert (
                cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
                == "20261114_0015"
            )
        roles = [auth.ADMIN, auth.ADMIN, auth.STUDENT, auth.STUDENT]
        for index, role in enumerate(roles):
            email = f"{tag}_{index}@example.invalid"
            key = auth.register(engine, tag, email, password)["maTaiKhoan"]
            accounts.append(key)
            with engine.begin() as cn:
                cn.execute(
                    t("TaiKhoan")
                    .update()
                    .where(t("TaiKhoan").c.maTaiKhoan == key)
                    .values(vaiTro=role)
                )
            c = client()
            ok(c, "POST", "/api/auth/login", {"email": email, "password": password})
        admin, admin2, student, other = clients[:4]
        anon = client()
        with engine.begin() as cn:
            ids["group"] = cn.execute(
                t("NhomNguyenLieu").insert().values(tenNhom=tag)
            ).inserted_primary_key[0]
            ids["unit"] = cn.execute(
                t("DonVi").insert().values(tenDonVi=tag, kyHieu="g", nhomDoLuong="KHOI_LUONG")
            ).inserted_primary_key[0]
            ids["tool"] = cn.execute(
                t("DungCu").insert().values(tenDungCu=tag, trangThai="DANG_SU_DUNG")
            ).inserted_primary_key[0]
        ingredient = dict(
            tenNguyenLieu=tag,
            maNhom=ids["group"],
            maDonViChuan=ids["unit"],
            maDonViTinhGia=ids["unit"],
            giaThamChieu="100",
            factors=[],
        )
        ing = ok(admin, "POST", "/api/admin/ingredients", ingredient, expected=201)
        ids["ing"] = ing["maNguyenLieu"]
        recipe = dict(
            tenMon=tag + " món",
            loaiChayMan="CHAY",
            huongDanCheBien="Nấu chín.",
            buaAn=["TRUA"],
            dungCu=[ids["tool"]],
            ingredients=[dict(maNguyenLieu=ids["ing"], maDonVi=ids["unit"], soLuong="2")],
        )
        dish = ok(admin, "POST", "/api/admin/dishes", recipe, expected=201)
        ids["dish"] = dish["maMon"]
        for suffix, body in [
            ("budget", {"nganSachTuan": "1000000"}),
            ("tools", {"dungCu": [ids["tool"]]}),
            ("diet", {"cheDoAn": "CHAY_TRUONG", "ngayAnChay": []}),
        ]:
            ok(student, "PUT", "/api/profile/" + suffix, body)
        start = menus.week_start()
        generate = {
            "start": str(start),
            "meals": [{"date": str(start), "loaiBua": "TRUA", "count": 1}],
        }
        preview = ok(student, "POST", "/api/planning/preview", generate)
        confirmed = ok(
            student, "POST", "/api/planning/confirm", {"proof": preview["proof"]}, expected=201
        )
        ids["plan"] = confirmed["maThucDon"]
        week = ok(student, "GET", "/api/menus/week")
        meal = next(m for d in week["days"] for m in d["meals"])
        ids["meal"] = meal["maBuaAn"]
        batchbody = {"maThucDon": ids["plan"], "tenDot": tag, "meals": [ids["meal"]]}
        batch = ok(student, "POST", "/api/shopping/batches", batchbody, expected=201)
        ids["batch"] = batch["maDotMua"]
        proposal = ok(student, "POST", "/api/proposals", recipe, expected=201)
        count_response = admin.get("/api/admin/proposals?countOnly=true")
        check(
            "admin_pending_count_matches_list",
            count_response.status_code == 200
            and count_response.json() == {"count": len(ok(admin, "GET", "/api/admin/proposals"))},
        )
        check(
            "admin_pending_count_no_personal_data",
            set(count_response.json()) == {"count"}
            and count_response.headers.get("cache-control") == "no-store",
        )
        check(
            "student_pending_count_forbidden",
            student.get("/api/admin/proposals?countOnly=true").status_code == 403,
        )
        check(
            "anonymous_pending_count_unauthorized",
            anon.get("/api/admin/proposals?countOnly=true").status_code == 401,
        )
        check(
            "admin_pending_count_invalid_flag",
            admin.get("/api/admin/proposals?countOnly=invalid").status_code == 422,
        )
        pid = proposal["maDeXuat"]
        approval = recipe | {"mapping": [{"soDong": 1, "maNguyenLieu": ids["ing"]}]}
        positive = "9223372036854775807"  # Valid absent BIGINT, safe for authorization probes.
        purchasepath = f"/api/shopping/batches/{ids['batch']}"
        student_cases = [
            ("GET", "/api/profile", None),
            ("PUT", "/api/profile/budget", {"nganSachTuan": "1"}),
            ("PUT", "/api/profile/tools", {"dungCu": [ids["tool"]]}),
            ("PUT", "/api/profile/diet", {"cheDoAn": "AN_MAN"}),
            ("PUT", "/api/profile/avoid", {"diUng": [], "khongMuonAn": []}),
            ("GET", "/api/catalog/tools", None),
            ("GET", "/api/catalog/ingredients", None),
            ("GET", "/api/calendar/week", None),
            ("GET", "/api/catalog/dishes", None),
            ("GET", f"/api/catalog/dishes/{ids['dish']}", None),
            ("GET", "/api/menus/week", None),
            ("GET", f"/api/meals/{ids['meal']}/recipes/{dish['maPhienBan']}", None),
            ("PUT", f"/api/meals/{ids['meal']}/cooked", {"daNau": True}),
            ("GET", "/api/shopping/week", None),
            ("POST", "/api/shopping/batches", batchbody),
            ("GET", purchasepath, None),
            ("PUT", purchasepath + f"/ingredients/{ids['ing']}", {"daMua": True}),
            ("PUT", purchasepath + "/actual", {"tongThucChi": "0", "ngayMuaThucTe": str(start)}),
            ("GET", "/api/statistics/week", None),
            ("GET", "/api/statistics/month", None),
            ("GET", "/api/proposals/options", None),
            ("GET", "/api/proposals", None),
            ("POST", "/api/proposals/quote", {"ingredients": recipe["ingredients"]}),
            ("POST", "/api/proposals", recipe),
            ("GET", "/api/notifications", None),
            ("POST", f"/api/notifications/{positive}/read", None),
            ("POST", "/api/planning/preview", generate),
            ("POST", "/api/planning/confirm", {"proof": preview["proof"]}),
            ("POST", "/api/planning/restore", {"proof": preview["proof"]}),
            (
                "POST",
                "/api/planning/alternatives",
                {"proof": preview["proof"], "mealIndex": 0, "slotIndex": 0},
            ),
            (
                "POST",
                "/api/planning/swap",
                {
                    "proof": preview["proof"],
                    "mealIndex": 0,
                    "slotIndex": 0,
                    "maPhienBan": dish["maPhienBan"],
                },
            ),
        ]
        admin_cases = [
            ("GET", "/api/admin/options", None),
            ("GET", "/api/admin/proposals", None),
            ("GET", f"/api/admin/proposals/{pid}", None),
            ("POST", "/api/admin/quote", approval),
            ("POST", f"/api/admin/proposals/{pid}/approve", approval),
            ("POST", f"/api/admin/proposals/{pid}/reject", {"lyDo": "Không phù hợp"}),
            ("GET", "/api/admin/ingredients/meta", None),
            ("GET", "/api/admin/ingredients", None),
            ("GET", f"/api/admin/ingredients/{ids['ing']}", None),
            ("GET", f"/api/admin/ingredients/{ids['ing']}/impact", None),
            ("POST", "/api/admin/ingredients", ingredient),
            (
                "PUT",
                f"/api/admin/ingredients/{ids['ing']}",
                ingredient | {"expectedToken": ing["token"]},
            ),
            ("POST", f"/api/admin/ingredients/{ids['ing']}/stop", {"expectedToken": ing["token"]}),
            ("GET", "/api/admin/dishes", None),
            ("GET", f"/api/admin/dishes/{ids['dish']}", None),
            ("POST", "/api/admin/dishes", recipe),
            ("POST", "/api/admin/dishes/tools", {"tenDungCu": tag + " tool"}),
            ("POST", "/api/admin/dishes/quote", recipe),
            ("PUT", f"/api/admin/dishes/{ids['dish']}", recipe | {"expectedToken": dish["token"]}),
            ("POST", f"/api/admin/dishes/{ids['dish']}/stop", {"expectedToken": dish["token"]}),
            ("POST", f"/api/admin/dishes/{ids['dish']}/activate", {"expectedToken": dish["token"]}),
            ("GET", "/api/admin/reports", None),
            ("POST", "/api/admin/reports/export", {"token": "invalid"}),
        ]
        for role, cases, wrong, own in [
            ("student", student_cases, admin, student),
            ("admin", admin_cases, student, admin),
        ]:
            for method, path, body in cases:
                r = send(anon, method, path, body)
                check("anonymous:" + method + path, r.status_code == 401, r.status_code)
                r = send(wrong, method, path, body)
                check("wrong_actor:" + method + path, r.status_code == 403, r.status_code)
                # Non-mutating quotes are exempt from CSRF; all state changes require it.
                if method != "GET" and not path.endswith("/quote"):
                    r = send(own, method, path, body, csrf=False)
                    check("csrf:" + method + path, r.status_code == 403, r.status_code)
        public = {
            ("POST", "/api/auth/login"),
            ("POST", "/api/auth/register"),
            ("GET", "/api/health"),
            ("GET", "/api/auth/me"),
            ("POST", "/api/auth/logout"),
        }
        expected = {
            (method.upper(), path)
            for path, methods in create_app().openapi()["paths"].items()
            for method in methods
        } - public
        covered = set()
        for method, path, _ in student_cases + admin_cases:
            matches = {
                (m, p)
                for m, p in expected
                if m == method and re.fullmatch(re.sub(r"\{[^}]+\}", "[^/]+", p), path)
            }
            if (method, path) in matches:
                matches = {(method, path)}
            check("unambiguous_operation:" + method + path, len(matches) == 1)
            covered.update(matches)
        check("all_54_protected_operations_covered", covered == expected and len(covered) == 54)
        for method, path, body in [
            ("GET", purchasepath, None),
            ("PUT", purchasepath + "/actual", {"tongThucChi": "0", "ngayMuaThucTe": str(start)}),
            ("PUT", purchasepath + f"/ingredients/{ids['ing']}", {"daMua": True}),
            ("GET", f"/api/meals/{ids['meal']}/recipes/{dish['maPhienBan']}", None),
            ("PUT", f"/api/meals/{ids['meal']}/cooked", {"daNau": True}),
        ]:
            r = send(other, method, path, body)
            check("other_owner:" + method + path, r.status_code == 404, r.status_code)
        r = send(other, "POST", "/api/planning/confirm", {"proof": preview["proof"]})
        check("proof_owner", r.status_code == 403, r.status_code)
        # Malformed values must be rejected before reaching SQL Server or changing data.
        huge = "9223372036854775808"
        for c, path in [
            (student, "/api/catalog/dishes/"),
            (student, "/api/meals/"),
            (admin, "/api/admin/dishes/"),
            (admin, "/api/admin/proposals/"),
            (student, "/api/shopping/batches/"),
        ]:
            suffix = "/recipes/1" if path == "/api/meals/" else ""
            r = send(c, "GET", path + huge + suffix)
            check("bigint_overflow:" + path, r.status_code == 422, r.status_code)
        r = send(student, "GET", "/api/catalog/dishes?page=999999999999999999999999999")
        check("pagination_overflow", r.status_code == 422, r.status_code)
        r = send(admin, "GET", "/api/admin/ingredients?group=" + huge)
        check("filter_bigint_overflow", r.status_code == 422, r.status_code)
        for name, path, body in [
            ("body_bigint", "/api/profile/tools", {"dungCu": [int(huge)]}),
            ("budget_bool", "/api/profile/budget", {"nganSachTuan": True}),
            ("date_numeric", "/api/profile/diet", {"cheDoAn": "CHAY_LINH_HOAT", "ngayAnChay": [0]}),
            ("readonly_role", "/api/profile/budget", {"nganSachTuan": "1", "vaiTro": auth.ADMIN}),
        ]:
            r = send(student, "PUT", path, body)
            check(name, r.status_code == 422, r.status_code)
        badrecipe = recipe | {"tenMon": "bad\ud800"}
        r = send(student, "POST", "/api/proposals", badrecipe)
        check("invalid_unicode_name", r.status_code == 422, r.status_code)
        r = send(student, "POST", "/api/proposals", recipe | {"huongDanCheBien": "bad\ud800"})
        check("invalid_unicode_instructions", r.status_code == 422, r.status_code)
        # No role injection, cross-origin mutation or raw credential leakage.
        r = send(
            anon,
            "POST",
            "/api/auth/register",
            {
                "email": tag + "@example.invalid",
                "password": password,
                "confirmPassword": password,
                "hoTen": tag,
                "vaiTro": auth.ADMIN,
            },
        )
        check("registration_role_injection", r.status_code == 422 and password not in r.text)
        r = send(
            student,
            "PUT",
            "/api/profile/budget",
            {"nganSachTuan": "1"},
            headers={"Origin": "https://untrusted.invalid"},
        )
        check("cross_origin_denied", r.status_code == 403)

        # Atomic profile update failure must not delete the old tool selection.
        def fail_tool(cn, cursor, sql, parameters, context, many):
            if sql.lstrip().upper().startswith("INSERT INTO DBO.[HOSODUNGCU]"):
                raise sa.exc.SQLAlchemyError("Injected test failure")

        sa.event.listen(engine, "before_cursor_execute", fail_tool)
        try:
            r = send(student, "PUT", "/api/profile/tools", {"dungCu": [ids["tool"]]})
        finally:
            sa.event.remove(engine, "before_cursor_execute", fail_tool)
        check("profile_failure_503", r.status_code == 503, r.status_code)
        current = ok(student, "GET", "/api/profile")
        check(
            "profile_delete_insert_rollback",
            [v["maDungCu"] for v in current["dungCu"]] == [ids["tool"]],
        )

        # Two admins must not process the same proposal twice.
        def approve(c):
            return send(c, "POST", f"/api/admin/proposals/{pid}/approve", approval)

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(approve, [admin, admin2]))
        check(
            "two_admins_one_approval",
            sorted(r.status_code for r in results) == [200, 409],
            [r.status_code for r in results],
        )
        with engine.connect() as cn:
            check(
                "one_result_notification",
                cn.scalar(
                    sa.select(sa.func.count())
                    .select_from(t("ThongBao"))
                    .where(t("ThongBao").c.maDeXuat == pid)
                )
                == 1,
            )
        notification = ok(student, "GET", "/api/notifications")[0]
        r = send(other, "POST", f"/api/notifications/{notification['maThongBao']}/read")
        check("other_notification_owner", r.status_code == 404)
        # 0008: version/status token still rejects concurrent recipe edits.
        before_edit = ok(admin, "GET", f"/api/admin/dishes/{ids['dish']}")

        def edit_same_version(c):
            return send(
                c,
                "PUT",
                f"/api/admin/dishes/{ids['dish']}",
                recipe | {"expectedToken": before_edit["token"]},
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            edits = list(pool.map(edit_same_version, [admin, admin2]))
        check(
            "dish_two_admin_edits_one_winner_without_timestamp",
            sorted(r.status_code for r in edits) == [200, 409],
        )
        after_edit = ok(admin, "GET", f"/api/admin/dishes/{ids['dish']}")
        check(
            "dish_version_changes_token_without_timestamp",
            after_edit["maPhienBan"] != before_edit["maPhienBan"]
            and after_edit["token"] != before_edit["token"],
        )
        history = ok(
            student, "GET", f"/api/meals/{ids['meal']}/recipes/{before_edit['maPhienBan']}"
        )
        check(
            "dish_concurrent_edit_preserves_plan_history",
            history["tenMon"] == before_edit["tenMon"],
        )
        # Recipe child INSERT failure must restore the old current version and token.
        old_dish = ok(admin, "GET", f"/api/admin/dishes/{ids['dish']}")

        def fail_recipe(cn, cursor, sql, parameters, context, many):
            if sql.lstrip().upper().startswith("INSERT INTO DBO.[CONGTHUCNGUYENLIEU]"):
                raise sa.exc.SQLAlchemyError("Injected recipe child failure")

        sa.event.listen(engine, "before_cursor_execute", fail_recipe)
        try:
            r = send(
                admin,
                "PUT",
                f"/api/admin/dishes/{ids['dish']}",
                recipe | {"expectedToken": old_dish["token"]},
            )
        finally:
            sa.event.remove(engine, "before_cursor_execute", fail_recipe)
        check("recipe_failure_503", r.status_code == 503, r.status_code)
        restored = ok(admin, "GET", f"/api/admin/dishes/{ids['dish']}")
        check(
            "version_expiry_insert_rollback",
            restored["maPhienBan"] == old_dish["maPhienBan"]
            and restored["token"] == old_dish["token"],
        )
        # Notification is deliberately post-commit: failure cannot undo the decision.
        p2 = ok(student, "POST", "/api/proposals", recipe, expected=201)

        def fail_notification(cn, cursor, sql, parameters, context, many):
            if sql.lstrip().upper().startswith("INSERT INTO DBO.[THONGBAO]"):
                raise sa.exc.SQLAlchemyError("Injected notification failure")

        sa.event.listen(engine, "before_cursor_execute", fail_notification)
        try:
            r = send(
                admin,
                "POST",
                f"/api/admin/proposals/{p2['maDeXuat']}/reject",
                {"lyDo": "Không phù hợp"},
            )
        finally:
            sa.event.remove(engine, "before_cursor_execute", fail_notification)
        check(
            "notification_failure_decision_committed",
            r.status_code == 200 and r.json()["notificationSaved"] is False,
        )
        mine = ok(student, "GET", "/api/proposals")["items"]
        item = next(row for row in mine if row["maDeXuat"] == str(p2["maDeXuat"]))
        check(
            "sender_can_read_decision_without_notification",
            item["trangThaiDuyet"] == "TU_CHOI" and item["lyDoTuChoi"] == "Không phù hợp",
        )
        check(
            "proposal_history_scoped_to_sender",
            all(
                row["maDeXuat"] != item["maDeXuat"]
                for row in ok(other, "GET", "/api/proposals")["items"]
            ),
        )
        with engine.connect() as cn:
            check(
                "rejection_persists_after_notification_failure",
                cn.scalar(
                    sa.select(t("DeXuatMon").c.trangThaiDuyet).where(
                        t("DeXuatMon").c.maDeXuat == p2["maDeXuat"]
                    )
                )
                == "TU_CHOI",
            )
        # Lockout counters commit even though login returns an error.
        for attempt in range(5):
            r = send(
                anon,
                "POST",
                "/api/auth/login",
                {"email": f"{tag}_3@example.invalid", "password": "wrong fixture password"},
            )
            check(
                "login_failed_attempt_" + str(attempt + 1),
                r.status_code == (423 if attempt == 4 else 401),
                r.status_code,
            )
        r = send(
            anon,
            "POST",
            "/api/auth/login",
            {"email": f"{tag}_3@example.invalid", "password": password},
        )
        check("correct_password_denied_during_lock", r.status_code == 423)
        with engine.begin() as cn:
            record = (
                cn.execute(
                    sa.select(t("TaiKhoan")).where(t("TaiKhoan").c.maTaiKhoan == accounts[3])
                )
                .mappings()
                .one()
            )
            check(
                "failed_counter_committed",
                record["soLanDangNhapSai"] == 5 and record["khoaDangNhapDen"] is not None,
            )
            cn.execute(
                t("TaiKhoan")
                .update()
                .where(t("TaiKhoan").c.maTaiKhoan == accounts[3])
                .values(khoaDangNhapDen=auth.utcnow() - dt.timedelta(minutes=1))
            )
        r = send(
            anon,
            "POST",
            "/api/auth/login",
            {"email": f"{tag}_3@example.invalid", "password": password},
        )
        check("login_recovers_after_expired_lock", r.status_code == 200)
        # Account status and role must be re-read on each request with the same signed cookie.
        with engine.begin() as cn:
            cn.execute(
                t("TaiKhoan")
                .update()
                .where(t("TaiKhoan").c.maTaiKhoan == accounts[1])
                .values(vaiTro=auth.STUDENT)
            )
        check(
            "role_downgrade_existing_cookie",
            send(admin2, "GET", "/api/admin/reports").status_code == 403,
        )
        with engine.begin() as cn:
            cn.execute(
                t("TaiKhoan")
                .update()
                .where(t("TaiKhoan").c.maTaiKhoan == accounts[1])
                .values(vaiTro=auth.ADMIN)
            )
        with engine.begin() as cn:
            cn.execute(
                t("TaiKhoan")
                .update()
                .where(t("TaiKhoan").c.maTaiKhoan == accounts[2])
                .values(trangThai="NGUNG_HOAT_DONG")
            )
        r = send(student, "GET", "/api/profile")
        check("disabled_account_existing_token", r.status_code == 401, r.status_code)
        with engine.begin() as cn:
            cn.execute(
                t("TaiKhoan")
                .update()
                .where(t("TaiKhoan").c.maTaiKhoan == accounts[2])
                .values(trangThai="HOAT_DONG")
            )
    finally:
        cleanup_fixture(engine, accounts, ids, tag)
        for c in clients:
            c.close()
        engine.dispose()
    report = {
        "passed": not failures,
        "checks": checks,
        "failures": failures,
        "source_hash": source_hash(),
        "target": args.target,
    }
    (ROOT / f"docs/04-testing/backend-actors-{args.target}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(
        json.dumps(
            {"passed": len(checks) - len(failures), "failed": len(failures), "failures": failures},
            ensure_ascii=True,
        )
    )
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
