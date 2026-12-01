"""Current lean API/SQL regression; isolated tagged accounts, exact-key cleanup."""

import argparse
import concurrent.futures
import datetime as dt
import io
import json
import sys
import uuid
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import sqlalchemy as sa
    from fastapi.testclient import TestClient

    from backend.app.main import create_app
    from backend.app.models import metadata
    from backend.app.services import auth, menus
    from scripts.deploy_lean_schema import rehearsal_engine, source_hash

    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=["rehearsal", "main"], default="rehearsal")
    args = parser.parse_args()
    from backend.app.development_db import development_engine

    engine = development_engine() if args.target == "main" else rehearsal_engine()
    tag = "lean_" + uuid.uuid4().hex[:10]
    checks = []
    accounts = []
    ids = {}
    clients = []

    def t(name):
        return metadata.tables["dbo." + name]

    def check(name, value):
        if not value:
            raise AssertionError(name)
        checks.append({"name": name, "passed": True})

    def client():
        app = create_app()
        app.state.db_engine = engine
        c = TestClient(app, raise_server_exceptions=False)
        clients.append(c)
        return c

    def request(c, method, path, body=None, status=200, csrf=True):
        headers = {}
        if csrf and method not in ("GET", "HEAD"):
            me = c.get("/api/auth/me")
            if me.status_code == 200:
                headers["X-CSRF-Token"] = me.json()["csrfToken"]
        r = c.request(method, path, json=body, headers=headers)
        if r.status_code != status:
            raise AssertionError((method, path, r.status_code, r.text[:500]))
        return r.json() if r.status_code != 204 else None

    password = "Temporary lean fixture passphrase!"
    try:
        with engine.connect() as cn:
            check(
                "head0015",
                cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
                == "20261114_0015",
            )
        check(
            "27_tables_116_columns",
            len(metadata.tables) == 27
            and sum(len(v.columns) for v in metadata.tables.values()) == 116,
        )
        users = []
        for index in range(3):
            email = f"{tag}_{index}@example.invalid"
            key = auth.register(engine, tag, email, password)["maTaiKhoan"]
            accounts.append(key)
            users.append(email)
        with engine.begin() as cn:
            cn.execute(
                t("TaiKhoan")
                .update()
                .where(t("TaiKhoan").c.maTaiKhoan == accounts[0])
                .values(vaiTro=auth.ADMIN)
            )
            ids["group"] = cn.execute(
                t("NhomNguyenLieu").insert().values(tenNhom=tag)
            ).inserted_primary_key[0]
            ids["unit"] = cn.execute(
                t("DonVi").insert().values(tenDonVi=tag, kyHieu="g", nhomDoLuong="KHOI_LUONG")
            ).inserted_primary_key[0]
            ids["tool"] = cn.execute(
                t("DungCu").insert().values(tenDungCu=tag, trangThai="DANG_SU_DUNG")
            ).inserted_primary_key[0]
        admin, student, other, device = [client() for _ in range(4)]
        for c, email in [
            (admin, users[0]),
            (student, users[1]),
            (other, users[2]),
            (device, users[1]),
        ]:
            request(
                c,
                "POST",
                "/api/auth/login",
                {"email": email.upper(), "password": password},
                csrf=False,
            )
        tool_path = "/api/admin/dishes/tools"
        request(student, "POST", tool_path, {"tenDungCu": tag + " inline"}, status=403)
        request(admin, "POST", tool_path, {"tenDungCu": tag}, status=403, csrf=False)
        for invalid in ["", "   ", "x" * 201]:
            request(admin, "POST", tool_path, {"tenDungCu": invalid}, status=422)
        created_tool = request(
            admin, "POST", tool_path, {"tenDungCu": "  " + tag + " inline  "}, status=201
        )
        try:
            check("admin_inline_tool_create", created_tool["tenDungCu"] == tag + " inline")
            request(admin, "POST", tool_path, {"tenDungCu": tag + " inline"}, status=409)
            check("admin_inline_tool_duplicate", True)
            check(
                "inline_tool_student_catalog",
                any(
                    x["maDungCu"] == created_tool["maDungCu"]
                    for x in request(student, "GET", "/api/catalog/tools")
                ),
            )
        finally:
            with engine.begin() as cn:
                cn.execute(
                    t("DungCu").delete().where(t("DungCu").c.maDungCu == created_tool["maDungCu"])
                )
        check(
            "independent_signed_tokens",
            student.cookies.get(auth.COOKIE) != device.cookies.get(auth.COOKIE),
        )
        request(student, "GET", "/api/admin/ingredients", status=403)
        check("student_admin_denied", True)
        request(admin, "GET", "/api/profile", status=403)
        check("admin_student_denied", True)
        request(
            student,
            "POST",
            "/api/auth/register",
            {
                "hoTen": tag,
                "email": users[1].upper(),
                "password": password,
                "confirmPassword": password,
            },
            status=409,
            csrf=False,
        )
        check("email_normalized_unique", True)
        ingredient = dict(
            tenNguyenLieu=tag + "  RAU",
            maNhom=ids["group"],
            maDonViChuan=ids["unit"],
            maDonViTinhGia=ids["unit"],
            giaThamChieu="100",
            factors=[],
        )
        ing = request(admin, "POST", "/api/admin/ingredients", ingredient, status=201)
        ids["ing"] = ing["maNguyenLieu"]
        check("NL_primary_key", isinstance(ids["ing"], str) and ids["ing"].startswith("NL"))
        check(
            "canonical_name_single_column",
            ing["tenNguyenLieu"] == tag + " rau"
            and "tenNguyenLieuChuanHoa" not in ing
            and "maNghiepVu" not in ing,
        )
        request(admin, "POST", "/api/admin/ingredients", ingredient, status=409)
        check("ingredient_duplicate_denied", True)
        dish = dict(
            tenMon=tag + " món",
            loaiChayMan="CHAY",
            loaiMon="CANH",
            huongDanCheBien="Rửa sạch và nấu chín.",
            buaAn=["SANG", "TRUA", "TOI"],
            dungCu=[ids["tool"]],
            ingredients=[{"maNguyenLieu": ids["ing"], "maDonVi": ids["unit"], "soLuong": "2"}],
        )
        first = request(admin, "POST", "/api/admin/dishes", dish, status=201)
        ids["dish"] = first["maMon"]
        second = request(
            admin,
            "POST",
            "/api/admin/dishes",
            dish | {"tenMon": tag + " món hai", "loaiMon": "KHO"},
            status=201,
        )
        ids["dish2"] = second["maMon"]
        check("version_without_sequence_number", "soPhienBan" not in first)
        p = request(student, "PUT", "/api/profile/budget", {"nganSachTuan": "1000000"})
        check("independent_incomplete_profile", p["cheDoAn"] is None and not p["complete"])
        request(student, "PUT", "/api/profile/tools", {"dungCu": [ids["tool"]]})
        request(student, "PUT", "/api/profile/diet", {"cheDoAn": "CHAY_TRUONG", "ngayAnChay": []})
        lunar_profile = request(
            student, "PUT", "/api/profile/diet", {"cheDoAn": "CHAY_LINH_HOAT", "ngayAnChay": []}
        )
        check(
            "lunar_defaults_complete_without_explicit_dates",
            lunar_profile["complete"] and lunar_profile["ngayAnChay"] == [],
        )
        request(
            student,
            "PUT",
            "/api/profile/diet",
            {
                "cheDoAn": "CHAY_LINH_HOAT",
                "ngayAnChay": ["2024-02-24"],
                "ngayKhongAnChay": ["2024-02-24"],
            },
            status=422,
        )
        request(
            student,
            "PUT",
            "/api/profile/diet",
            {
                "cheDoAn": "CHAY_LINH_HOAT",
                "ngayAnChay": ["2024-02-11"],
                "ngayKhongAnChay": ["2024-02-24"],
            },
        )
        saved_lunar = request(student, "GET", "/api/profile")
        check(
            "lunar_date_exception_persisted",
            saved_lunar["ngayAnChay"] == ["2024-02-11"]
            and saved_lunar["ngayKhongAnChay"] == ["2024-02-24"],
        )
        from backend.app.services import profile as profile_service

        with engine.connect() as cn:
            tx = cn.begin()
            profile_service.save(
                cn,
                accounts[1],
                "diet",
                {"cheDoAn": "CHAY_LINH_HOAT", "ngayAnChay": [], "ngayKhongAnChay": []},
            )
            tx.rollback()
        check(
            "lunar_save_rollback_preserves_exceptions",
            request(student, "GET", "/api/profile")["ngayKhongAnChay"] == ["2024-02-24"],
        )
        request(student, "PUT", "/api/profile/diet", {"cheDoAn": "CHAY_TRUONG", "ngayAnChay": []})
        check(
            "lunar_switch_diet_clears_exceptions",
            request(student, "GET", "/api/profile")["ngayKhongAnChay"] == [],
        )
        start = menus.week_start()
        body = {"start": str(start), "meals": [{"date": str(start), "loaiBua": "TRUA", "count": 2}]}
        typed_body = body | {"meals": [body["meals"][0] | {"types": ["CANH", "KHO"]}]}
        typed = request(student, "POST", "/api/planning/preview", typed_body)
        check(
            "typed_exact_slots",
            [v["loaiMon"] for v in typed["meals"][0]["dishes"]] == ["CANH", "KHO"],
        )
        choices = request(
            student,
            "POST",
            "/api/planning/alternatives",
            {"proof": typed["proof"], "mealIndex": 0, "slotIndex": 0},
        )
        check(
            "typed_swap_never_other_category",
            all(v["maPhienBan"] == first["maPhienBan"] for v in choices["choices"]),
        )
        for wanted, code in [
            (["CANH"], 422),
            (["BOGUS", None], 422),
            (["CANH", "CANH"], 409),
            (["CANH", "XAO"], 409),
        ]:
            request(
                student,
                "POST",
                "/api/planning/preview",
                body | {"meals": [body["meals"][0] | {"types": wanted}]},
                status=code,
            )
        check("typed_missing_or_duplicate_never_relaxes", True)
        with engine.connect() as cn:
            tx = cn.begin()
            rejected = False
            try:
                cn.execute(
                    t("PhienBanMon")
                    .update()
                    .where(t("PhienBanMon").c.maPhienBan == first["maPhienBan"])
                    .values(loaiMon="INVALID")
                )
            except sa.exc.IntegrityError:
                rejected = True
            finally:
                tx.rollback()
            check("physical_dish_type_check", rejected)
        preview = request(student, "POST", "/api/planning/preview", body)
        with engine.connect() as cn:
            check(
                "preview_does_not_persist_plan_without_status",
                cn.scalar(
                    sa.select(sa.func.count())
                    .select_from(t("ThucDon"))
                    .where(t("ThucDon").c.maTaiKhoan == accounts[1])
                )
                == 0,
            )

        check(
            "exact_distinct_dishes",
            len(preview["meals"][0]["dishes"]) == 2
            and len({d["maMon"] for d in preview["meals"][0]["dishes"]}) == 2,
        )
        check("servings_default_one", preview["soNguoiAn"] == 1)
        old_single_proof = preview["proof"]
        for invalid_people in [0, -1, 1.5, True, "3", None, 2147483648]:
            request(
                student,
                "PUT",
                "/api/profile/budget",
                {"nganSachTuan": "1000000", "soNguoiAn": invalid_people},
                status=422,
            )
        request(student, "PUT", "/api/profile/budget", {"nganSachTuan": "1000000", "soNguoiAn": 3})
        preserved_people = request(
            student, "PUT", "/api/profile/budget", {"nganSachTuan": "1000000"}
        )
        check("servings_legacy_budget_preserves_count", preserved_people["soNguoiAn"] == 3)
        request(student, "POST", "/api/planning/confirm", {"proof": old_single_proof}, status=409)
        check("servings_change_invalidates_proof", True)
        blocked_count = False
        try:
            with engine.begin() as cn:
                profile_service.save(
                    cn, accounts[1], "budget", {"nganSachTuan": Decimal("1"), "soNguoiAn": 0}
                )
        except sa.exc.IntegrityError:
            blocked_count = True
        after_bad_count = request(student, "GET", "/api/profile")
        check(
            "servings_physical_check_atomic_budget",
            blocked_count
            and after_bad_count["soNguoiAn"] == 3
            and Decimal(after_bad_count["nganSachTuan"]) == 1000000,
        )
        with engine.begin() as cn:
            cn.execute(
                t("NguyenLieu")
                .update()
                .where(t("NguyenLieu").c.maNguyenLieu == ids["ing"])
                .values(giaThamChieu=Decimal(".25"))
            )
        request(student, "PUT", "/api/profile/budget", {"nganSachTuan": "1000000", "soNguoiAn": 1})
        small_one = request(student, "POST", "/api/planning/preview", body)
        request(student, "PUT", "/api/profile/budget", {"nganSachTuan": "1000000", "soNguoiAn": 3})
        small_three = request(student, "POST", "/api/planning/preview", body)
        check(
            "servings_money_round_after_scaling",
            Decimal(small_one["tongDuToan"]) == 2 and Decimal(small_three["tongDuToan"]) == 4,
        )
        with engine.begin() as cn:
            cn.execute(
                t("NguyenLieu")
                .update()
                .where(t("NguyenLieu").c.maNguyenLieu == ids["ing"])
                .values(giaThamChieu=Decimal("100"))
            )
        preview = request(student, "POST", "/api/planning/preview", body)
        check(
            "servings_group_budget_not_multiplied",
            preview["soNguoiAn"] == 3 and Decimal(preview["nganSach"]) == 1000000,
        )
        before = Decimal(preview["tongDuToan"])
        check("daily_allowance_exact", preview["nganSachNgay"] == "142857")
        check(
            "daily_preview_within_limit",
            all(
                Decimal(value) <= Decimal(preview["nganSachNgay"])
                for value in preview["duToanTheoNgay"].values()
            ),
        )
        request(student, "PUT", "/api/profile/budget", {"nganSachTuan": str(before)})
        daily_denied = request(student, "POST", "/api/planning/preview", body, status=409)
        check(
            "daily_rejects_week_affordable",
            daily_denied["error"]["code"] == "DAILY_BUDGET_EXCEEDED",
        )
        request(student, "POST", "/api/planning/confirm", {"proof": preview["proof"]}, status=409)
        check("daily_rejects_old_proof_after_budget_change", True)
        request(student, "PUT", "/api/profile/budget", {"nganSachTuan": "1000000"})
        preview = request(student, "POST", "/api/planning/preview", body)

        confirmed = request(
            student, "POST", "/api/planning/confirm", {"proof": preview["proof"]}, status=201
        )
        ids["plan"] = confirmed["maThucDon"]
        request(student, "PUT", "/api/profile/budget", {"nganSachTuan": "1000000", "soNguoiAn": 2})
        saved_group = request(student, "GET", "/api/menus/week?start=" + str(start))
        check(
            "servings_history_preserved_after_profile_change",
            Decimal(saved_group["plan"]["tongDuToan"]) == before,
        )

        with engine.connect() as cn:
            check(
                "week_unique_is_unfiltered",
                cn.exec_driver_sql(
                    "SELECT has_filter FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.ThucDon') AND name='UQ_ThucDon_1'"
                ).scalar_one()
                == 0,
            )
        rejected = False
        try:
            with engine.begin() as cn:
                cn.execute(
                    t("ThucDon")
                    .insert()
                    .values(maTaiKhoan=accounts[1], ngayBatDauTuan=start, nganSachChot=1)
                )
        except sa.exc.IntegrityError:
            rejected = True
        check("physical_duplicate_week_rejected_without_status", rejected)
        from backend.app.services.db_integrity import (
            HistoricalContentError,
            assert_content_editable,
        )

        immutable = False
        try:
            with engine.begin() as cn:
                assert_content_editable(cn, "ThucDon", ids["plan"])
        except HistoricalContentError:
            immutable = True
        check("plan_immutable_without_status", immutable)

        request(student, "POST", "/api/planning/confirm", {"proof": preview["proof"]}, status=409)
        check("no_confirm_overwrite", True)
        week = request(student, "GET", "/api/menus/week?start=" + str(start))
        meal = next(m for day in week["days"] for m in day["meals"])
        ids["meal"] = meal["maBuaAn"]
        version = meal["dishes"][0]["maPhienBan"]
        check("snapshot_total", Decimal(week["plan"]["tongDuToan"]) == before)
        request(student, "GET", f"/api/meals/{ids['meal']}/recipes/{version}")
        request(other, "GET", f"/api/meals/{ids['meal']}/recipes/{version}", status=404)
        check("composite_recipe_ownership", True)
        request(student, "PUT", f"/api/meals/{ids['meal']}/cooked", {"daNau": True})
        check("cooked", True)
        request(
            student, "PUT", f"/api/dishes/{ids['dish']}/favorite", {"yeuThich": True}, status=404
        )
        check("favorite_removed", True)
        batchbody = {"maThucDon": ids["plan"], "meals": [ids["meal"]]}
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            tokens = [c.get("/api/auth/me").json()["csrfToken"] for c in (student, device)]
            futures = [
                pool.submit(
                    c.post, "/api/shopping/batches", json=batchbody, headers={"X-CSRF-Token": token}
                )
                for c, token in zip((student, device), tokens)
            ]
            responses = [f.result() for f in futures]
        check("concurrent_batch_one_winner", sorted(r.status_code for r in responses) == [201, 409])
        ids["batch"] = next(r.json()["maDotMua"] for r in responses if r.status_code == 201)
        batch = request(student, "GET", f"/api/shopping/batches/{ids['batch']}")
        check(
            "automatic_batch_name",
            batch["tenDot"].startswith("Tuần ") and batch["tenDot"].endswith(" · Đợt 1"),
        )
        check("ingredient_group_present", bool(batch["ingredients"][0]["group"]["name"]))
        check(
            "derived_snapshot_batch_total",
            Decimal(batch["tongDuToan"]) == before and len(batch["ingredients"]) == 1,
        )
        check(
            "source_detail",
            len(batch["ingredients"][0]["sources"]) == 2
            and batch["ingredients"][0]["quantitySummary"]["donVi"] == "g",
        )
        request(other, "GET", f"/api/shopping/batches/{ids['batch']}", status=404)
        check("batch_ownership", True)
        check(
            "servings_shopping_not_rescaled",
            Decimal(batch["ingredients"][0]["quantitySummary"]["soLuong"]) == 12,
        )

        request(
            student,
            "PUT",
            f"/api/shopping/batches/{ids['batch']}/ingredients/{ids['ing']}",
            {"daMua": True},
        )
        check("checklist", True)
        state_path = f"/api/shopping/batches/{ids['batch']}/ingredients/{ids['ing']}"
        detail_path = f"/api/shopping/batches/{ids['batch']}"
        request(student, "PUT", state_path, {"daMua": True, "daCoSan": True}, status=422)
        request(other, "PUT", state_path, {"daMua": False, "daCoSan": True}, status=404)
        request(student, "PUT", state_path, {"daMua": False, "daCoSan": True})
        available = request(student, "GET", detail_path)
        check(
            "availability_source_money_preserved",
            Decimal(available["tongDuToan"]) == before
            and Decimal(available["tongCanChiDuKien"]) == 0
            and available["tongThucChi"] is None,
        )
        check(
            "availability_counts",
            available["available"] == 1 and available["done"] == 0 and available["needed"] == 0,
        )
        blocked = False
        try:
            with engine.begin() as cn:
                cn.exec_driver_sql(
                    "UPDATE dbo.NguyenLieuDot SET daMua=1,daCoSan=1 WHERE maDotMua=?",
                    (ids["batch"],),
                )
        except sa.exc.IntegrityError:
            blocked = True
        check("availability_physical_check", blocked)
        with engine.connect() as cn:
            tx = cn.begin()
            cn.exec_driver_sql(
                "UPDATE dbo.NguyenLieuDot SET daMua=1,daCoSan=0 WHERE maDotMua=?", (ids["batch"],)
            )
            tx.rollback()
        check(
            "availability_rollback",
            request(student, "GET", detail_path)["ingredients"][0]["daCoSan"],
        )
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            states = [{"daMua": True, "daCoSan": False}, {"daMua": False, "daCoSan": True}]
            futures = [
                pool.submit(c.put, state_path, json=value, headers={"X-CSRF-Token": token})
                for c, value, token in zip((student, device), states, tokens)
            ]
            check(
                "availability_concurrent_updates",
                all(f.result().status_code == 200 for f in futures),
            )
        final_state = request(student, "GET", detail_path)["ingredients"][0]
        check("availability_concurrent_exclusive", final_state["daMua"] != final_state["daCoSan"])
        request(student, "PUT", state_path, {"daMua": False, "daCoSan": False})
        check("availability_back_to_needed", request(student, "GET", detail_path)["needed"] == 1)
        request(student, "PUT", state_path, {"daMua": True})
        check(
            "legacy_purchase_clears_available",
            not request(student, "GET", detail_path)["ingredients"][0]["daCoSan"],
        )

        today = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()
        request(
            student,
            "PUT",
            f"/api/shopping/batches/{ids['batch']}/actual",
            {"tongThucChi": "1", "ngayMuaThucTe": str(today + dt.timedelta(days=1))},
            status=422,
        )
        check("actual_future_denied", True)
        request(
            student,
            "PUT",
            f"/api/shopping/batches/{ids['batch']}/actual",
            {"tongThucChi": "0", "ngayMuaThucTe": str(today)},
        )
        stats = request(student, "GET", "/api/statistics/week?start=" + str(start))
        check("zero_actual_not_null", Decimal(stats["tongThucChi"]) == 0)
        request(student, "PUT", state_path, {"daMua": False, "daCoSan": True})
        check(
            "availability_keeps_actual_zero",
            Decimal(request(student, "GET", detail_path)["tongThucChi"]) == 0,
        )
        request(student, "PUT", state_path, {"daMua": True})

        request(student, "GET", "/api/statistics/month?month=" + today.isoformat()[:7])
        check("month_statistics", True)
        request(
            admin,
            "PUT",
            f"/api/admin/ingredients/{ids['ing']}",
            ingredient | {"giaThamChieu": "200", "expectedToken": ing["token"]},
        )
        history = request(student, "GET", "/api/menus/week?start=" + str(start))
        check("no_historical_repricing", Decimal(history["plan"]["tongDuToan"]) == before)
        dish = {
            k: v for k, v in dish.items() if k != "loaiMon"
        }  # Raw student proposal DTO is unchanged.
        single_quote = request(
            student, "POST", "/api/proposals/quote", {"ingredients": dish["ingredients"]}
        )
        doubled = [
            r | {"soLuong": str(Decimal(str(r["soLuong"])) * 2)} for r in dish["ingredients"]
        ]
        two_quote = request(
            student, "POST", "/api/proposals/quote", {"ingredients": doubled, "soNguoiCongThuc": 2}
        )
        check(
            "recipe_people_quote_per_person",
            two_quote["tongDuKien"] == single_quote["tongDuKien"]
            and two_quote["soNguoiCongThuc"] == 2
            and Decimal(two_quote["tongCaCongThuc"]) == 2 * Decimal(single_quote["tongCaCongThuc"]),
        )
        request(
            student,
            "POST",
            "/api/proposals/quote",
            {"ingredients": doubled, "soNguoiCongThuc": 0},
            status=422,
        )
        check("recipe_people_backend_validation", True)
        raw = request(student, "POST", "/api/proposals", dish, status=201)
        ids["proposal"] = raw["maDeXuat"]
        replay = request(student, "POST", "/api/proposals", dish, status=201)
        check("new_submission_without_receipt", replay["maDeXuat"] != raw["maDeXuat"])
        detail = request(admin, "GET", f"/api/admin/proposals/{ids['proposal']}")
        check(
            "raw_proposal_six_columns",
            set(detail["ingredients"][0])
            == {
                "maDeXuat",
                "soDong",
                "tenNguyenLieuDeXuat",
                "soLuong",
                "donViDeXuat",
                "giaUocTinh",
            },
        )
        approved = request(
            admin,
            "POST",
            f"/api/admin/proposals/{ids['proposal']}/approve",
            dish | {"mapping": [{"soDong": 1, "maNguyenLieu": ids["ing"]}]},
        )
        ids["approved"] = approved["maMon"]
        request(
            admin,
            "POST",
            f"/api/admin/proposals/{ids['proposal']}/approve",
            dish | {"mapping": [{"soDong": 1, "maNguyenLieu": ids["ing"]}]},
            status=409,
        )
        check("processed_proposal_denied", True)
        request(
            admin,
            "POST",
            f"/api/admin/proposals/{replay['maDeXuat']}/reject",
            {"lyDo": "Chưa phù hợp."},
        )
        check("reject", True)
        notices = request(student, "GET", "/api/notifications")
        check(
            "notifications_without_time",
            len(notices) == 2 and all("ngayTao" not in n for n in notices),
        )
        request(other, "POST", f"/api/notifications/{notices[0]['maThongBao']}/read", status=404)
        request(student, "POST", f"/api/notifications/{notices[0]['maThongBao']}/read")
        check("notification_owner_mark_read", True)
        report = request(admin, "GET", "/api/admin/reports")
        check(
            "all_time_report_without_favorites",
            report["scope"] == "ALL_TIME" and "favorites" not in report and "first" not in report,
        )
        export = admin.post(
            "/api/admin/reports/export",
            json={"token": report["exportToken"]},
            headers={"X-CSRF-Token": admin.get("/api/auth/me").json()["csrfToken"]},
        )
        check(
            "xlsx_export",
            export.status_code == 200 and ZipFile(io.BytesIO(export.content)).testzip() is None,
        )
        edited = request(
            admin,
            "PUT",
            f"/api/admin/dishes/{ids['dish']}",
            dish | {"tenMon": tag + " sửa", "expectedToken": first["token"]},
        )
        check("new_version", edited["maPhienBan"] != first["maPhienBan"])
        old_recipe = request(
            student, "GET", f"/api/meals/{ids['meal']}/recipes/{first['maPhienBan']}"
        )
        check("exact_historical_recipe", old_recipe["tenMon"] == dish["tenMon"])
        stopped = request(
            admin,
            "POST",
            f"/api/admin/dishes/{ids['dish']}/stop",
            {"expectedToken": edited["token"]},
        )
        request(student, "GET", f"/api/catalog/dishes/{ids['dish']}", status=404)
        request(
            admin,
            "POST",
            f"/api/admin/dishes/{ids['dish']}/activate",
            {"expectedToken": stopped["token"]},
        )
        restored_dish = request(admin, "GET", f"/api/admin/dishes/{ids['dish']}")
        check(
            "status_change_invalidates_token_without_timestamp", stopped["token"] != edited["token"]
        )
        check(
            "accepted_status_roundtrip_token_limitation", restored_dish["token"] == edited["token"]
        )
        check("stop_and_activate", True)
        catalog = request(student, "GET", "/api/catalog/dishes?q=" + tag)
        check(
            "catalog_paging",
            catalog["pageSize"] == 21 and all("yeuThich" not in d for d in catalog["items"]),
        )
        with engine.begin() as cn:
            for label, sql in [
                (
                    "positive_quantity",
                    f"UPDATE dbo.NguyenLieuKeHoach SET soLuongChot=0 WHERE maBuaAn={ids['meal']}",
                ),
                (
                    "ingredient_fk",
                    f"UPDATE dbo.NguyenLieuDot SET maNguyenLieu='NL9999999999999999999' WHERE maDotMua={ids['batch']}",
                ),
            ]:
                save = cn.begin_nested()
                rejected = False
                try:
                    cn.exec_driver_sql(sql)
                except sa.exc.IntegrityError:
                    rejected = True
                finally:
                    save.rollback()
                check(label, rejected)
        future = start + dt.timedelta(days=7)
        future_body = {
            "start": str(future),
            "meals": [{"date": str(future), "loaiBua": "TRUA", "count": 2}],
        }
        future_preview = request(student, "POST", "/api/planning/preview", future_body)

        def fail_snapshot(conn, cursor, statement, parameters, context, executemany):
            if (
                statement.lstrip().upper().startswith("INSERT INTO")
                and "NGUYENLIEUKEHOACH" in statement.upper()
            ):
                raise sa.exc.SQLAlchemyError("Injected snapshot failure")

        sa.event.listen(engine, "before_cursor_execute", fail_snapshot)
        try:
            request(
                student,
                "POST",
                "/api/planning/confirm",
                {"proof": future_preview["proof"]},
                status=503,
            )
        finally:
            sa.event.remove(engine, "before_cursor_execute", fail_snapshot)
        with engine.connect() as cn:
            check(
                "confirm_failure_rolls_back_entire_plan",
                cn.scalar(
                    sa.select(sa.func.count())
                    .select_from(t("ThucDon"))
                    .where(
                        t("ThucDon").c.maTaiKhoan == accounts[1],
                        t("ThucDon").c.ngayBatDauTuan == future,
                    )
                )
                == 0,
            )
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            tokens = [c.get("/api/auth/me").json()["csrfToken"] for c in (student, device)]
            futures = [
                pool.submit(
                    c.post,
                    "/api/planning/confirm",
                    json={"proof": future_preview["proof"]},
                    headers={"X-CSRF-Token": token},
                )
                for c, token in zip((student, device), tokens)
            ]
            responses = [f.result() for f in futures]
        check(
            "concurrent_confirm_one_winner", sorted(r.status_code for r in responses) == [201, 409]
        )
        with engine.begin() as cn:
            fixture_batch_tx = cn.begin_nested()
            other_plan = cn.scalar(
                sa.select(t("ThucDon").c.maThucDon).where(
                    t("ThucDon").c.maTaiKhoan == accounts[1],
                    t("ThucDon").c.maThucDon != ids["plan"],
                )
            )
            assert other_plan is not None
            other_batch = cn.execute(
                t("DotMua")
                .insert()
                .values(maThucDon=other_plan, tenDot="cross-plan constraint fixture")
                .returning(t("DotMua").c.maDotMua)
            ).scalar_one()
            save = cn.begin_nested()
            rejected = False
            try:
                cn.execute(
                    t("BuaAn")
                    .update()
                    .where(t("BuaAn").c.maBuaAn == ids["meal"])
                    .values(maDotMua=other_batch)
                )
            except sa.exc.IntegrityError:
                rejected = True
            finally:
                save.rollback()
            check("composite_fk_denies_cross_plan_batch", other_batch is not None and rejected)
            fixture_batch_tx.rollback()
            save = cn.begin_nested()
            rejected = False
            try:
                cn.execute(
                    t("MonTrongBua")
                    .insert()
                    .values(maBuaAn=ids["meal"], maPhienBan=first["maPhienBan"])
                )
            except sa.exc.IntegrityError:
                rejected = True
            finally:
                save.rollback()
            check("weak_entity_duplicate_denied", rejected)
        # Dedicated synthetic conversion fixture; not a real-world spoon-to-gram claim.
        with engine.begin() as cn:
            ids["unit_extra"] = cn.execute(
                t("DonVi")
                .insert()
                .values(tenDonVi=tag + " source", kyHieu="muỗng canh", nhomDoLuong="THE_TICH")
            ).inserted_primary_key[0]
            cn.execute(
                t("NguyenLieuDonVi")
                .insert()
                .values(
                    maNguyenLieu=ids["ing"], maDonVi=ids["unit_extra"], heSoQuyDoi=Decimal("60")
                )
            )
        current_dish = request(admin, "GET", f"/api/admin/dishes/{ids['dish']}")
        source_dish = request(
            admin,
            "PUT",
            f"/api/admin/dishes/{ids['dish']}",
            dish
            | {
                "expectedToken": current_dish["token"],
                "loaiMon": "CANH",
                "ingredients": [
                    {"maNguyenLieu": ids["ing"], "maDonVi": ids["unit_extra"], "soLuong": "0.5"}
                ],
            },
        )
        request(student, "PUT", "/api/profile/budget", {"nganSachTuan": "1000000", "soNguoiAn": 3})
        source_start = str(start + dt.timedelta(days=14))
        source_preview = request(
            student,
            "POST",
            "/api/planning/preview",
            {
                "start": source_start,
                "meals": [{"date": source_start, "loaiBua": "TRUA", "count": 1, "types": ["CANH"]}],
            },
        )
        source_plan = request(
            student, "POST", "/api/planning/confirm", {"proof": source_preview["proof"]}, status=201
        )
        with engine.connect() as cn:
            source_meal = cn.scalar(
                sa.select(t("BuaAn").c.maBuaAn).where(
                    t("BuaAn").c.maThucDon == source_plan["maThucDon"]
                )
            )
        source_recipe = request(
            student, "GET", f"/api/meals/{source_meal}/recipes/{source_dish['maPhienBan']}"
        )
        check(
            "source_unit_recipe_snapshot",
            source_recipe["ingredients"][0]["donVi"] == "muỗng canh"
            and Decimal(source_recipe["ingredients"][0]["soLuong"]) == Decimal("1.5"),
        )
        source_batch = request(
            student,
            "POST",
            "/api/shopping/batches",
            {"maThucDon": source_plan["maThucDon"], "meals": [source_meal]},
            status=201,
        )
        source_batch = request(student, "GET", f"/api/shopping/batches/{source_batch['maDotMua']}")
        check(
            "source_unit_shopping_snapshot",
            source_batch["ingredients"][0]["quantitySummary"]["donVi"] == "muỗng canh"
            and Decimal(source_batch["ingredients"][0]["quantitySummary"]["soLuong"])
            == Decimal("1.5"),
        )
        check(
            "source_units_money_unchanged",
            Decimal(source_batch["tongDuToan"])
            == Decimal(source_preview["tongDuToan"])
            == Decimal("18000"),
        )
        request(student, "POST", "/api/auth/logout", status=403, csrf=False)
        check("logout_requires_csrf", True)
        request(student, "POST", "/api/auth/logout", status=204)
        request(student, "GET", "/api/auth/me", status=401)
        request(device, "GET", "/api/auth/me")
        check("logout_browser_and_other_device", True)
    finally:
        # Never delete by broad user email pattern; only exact fixture identities.
        with engine.begin() as cn:
            plans = list(
                cn.execute(
                    sa.select(t("ThucDon").c.maThucDon).where(
                        t("ThucDon").c.maTaiKhoan.in_(accounts)
                    )
                ).scalars()
            )
            meals = list(
                cn.execute(
                    sa.select(t("BuaAn").c.maBuaAn).where(t("BuaAn").c.maThucDon.in_(plans))
                ).scalars()
            )
            batches = list(
                cn.execute(
                    sa.select(t("DotMua").c.maDotMua).where(t("DotMua").c.maThucDon.in_(plans))
                ).scalars()
            )
            proposals = list(
                cn.execute(
                    sa.select(t("DeXuatMon").c.maDeXuat).where(
                        t("DeXuatMon").c.maNguoiGui.in_(accounts)
                    )
                ).scalars()
            )
            cn.execute(t("ThongBao").delete().where(t("ThongBao").c.maTaiKhoan.in_(accounts)))
            for name in ("DeXuatThanhPhan", "DeXuatDungCu", "DeXuatDungCuMoi", "DeXuatBua"):
                cn.execute(t(name).delete().where(t(name).c.maDeXuat.in_(proposals)))
            cn.execute(
                t("MonAn")
                .update()
                .where(t("MonAn").c.maDeXuatNguon.in_(proposals))
                .values(maDeXuatNguon=None, trangThai="NGUNG_PHUC_VU")
            )
            cn.execute(t("DeXuatMon").delete().where(t("DeXuatMon").c.maDeXuat.in_(proposals)))
            cn.execute(
                t("NguyenLieuDot").delete().where(t("NguyenLieuDot").c.maDotMua.in_(batches))
            )
            cn.execute(
                t("NguyenLieuKeHoach").delete().where(t("NguyenLieuKeHoach").c.maBuaAn.in_(meals))
            )
            cn.execute(t("MonTrongBua").delete().where(t("MonTrongBua").c.maBuaAn.in_(meals)))
            cn.execute(t("BuaAn").delete().where(t("BuaAn").c.maBuaAn.in_(meals)))
            cn.execute(t("DotMua").delete().where(t("DotMua").c.maDotMua.in_(batches)))
            cn.execute(t("ThucDon").delete().where(t("ThucDon").c.maThucDon.in_(plans)))
            dishes = list(
                cn.execute(
                    sa.select(t("MonAn").c.maMon)
                    .join(t("PhienBanMon"), t("PhienBanMon").c.maMon == t("MonAn").c.maMon)
                    .where(t("PhienBanMon").c.tenMon.startswith(tag))
                ).scalars()
            )
            versions = list(
                cn.execute(
                    sa.select(t("PhienBanMon").c.maPhienBan).where(
                        t("PhienBanMon").c.maMon.in_(dishes)
                    )
                ).scalars()
            )
            for name in ("CongThucNguyenLieu", "MonDungCu", "BuaPhuHop"):
                cn.execute(t(name).delete().where(t(name).c.maPhienBan.in_(versions)))
            cn.execute(t("PhienBanMon").delete().where(t("PhienBanMon").c.maPhienBan.in_(versions)))
            cn.execute(t("MonAn").delete().where(t("MonAn").c.maMon.in_(dishes)))
            for name in ("HoSoDungCu", "NgayAnChay", "NguyenLieuCanTranh"):
                cn.execute(
                    t(name)
                    .delete()
                    .where(
                        t(name).c.maHoSo.in_(
                            sa.select(t("HoSoAnUong").c.maHoSo).where(
                                t("HoSoAnUong").c.maTaiKhoan.in_(accounts)
                            )
                        )
                    )
                )
            cn.execute(t("HoSoAnUong").delete().where(t("HoSoAnUong").c.maTaiKhoan.in_(accounts)))
            cn.execute(t("TaiKhoan").delete().where(t("TaiKhoan").c.maTaiKhoan.in_(accounts)))
            if "ing" in ids:
                cn.execute(
                    t("NguyenLieuDonVi")
                    .delete()
                    .where(t("NguyenLieuDonVi").c.maNguyenLieu == ids["ing"])
                )
                cn.execute(
                    t("NguyenLieu").delete().where(t("NguyenLieu").c.maNguyenLieu == ids["ing"])
                )
            for key, name, col in [
                ("tool", "DungCu", "maDungCu"),
                ("unit", "DonVi", "maDonVi"),
                ("unit_extra", "DonVi", "maDonVi"),
                ("group", "NhomNguyenLieu", "maNhom"),
            ]:
                if key in ids:
                    cn.execute(t(name).delete().where(t(name).c[col] == ids[key]))
        for c in clients:
            c.close()
        engine.dispose()
    report = {
        "passed": True,
        "checks": checks,
        "source_hash": source_hash(),
        "database": "Comi_Development" if args.target == "main" else "MamPlan_Lean_Rehearsal_02",
    }
    (ROOT / f"docs/04-testing/lean-api-{args.target}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(json.dumps({"passed": len(checks), "failed": 0, "cleanup": "exact fixture keys"}))


if __name__ == "__main__":
    main()
