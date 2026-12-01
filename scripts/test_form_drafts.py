"""Real SQL/Edge refresh coverage for editable forms; exact fixture cleanup."""

import argparse
import datetime as dt
import json
import socket
import sys
import threading
import time
import uuid
from decimal import Decimal
from pathlib import Path

import sqlalchemy as sa

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import uvicorn
    from playwright.sync_api import expect, sync_playwright

    from backend.app.main import create_app
    from backend.app.services import auth, menus, planning, profile, proposals, shopping
    from scripts.lean_test_support import cleanup_fixture
    from scripts.seed_student_recipe_batch import capture, development_engine, digest, t

    out = ROOT / "docs/04-testing/form-drafts-20261107"
    parser = argparse.ArgumentParser()
    parser.add_argument("--extended", action="store_true")
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    extended = args.extended or args.final
    if extended:
        out = ROOT / "docs/04-testing/form-drafts-20261107-extended"
    if args.final:
        out = ROOT / "docs/04-testing/form-drafts-20261107-final"
    out.mkdir(parents=True, exist_ok=True)
    assert not (out / "results.json").exists()
    engine = development_engine()
    accounts = []
    errors = []
    checks = []
    server = None
    with engine.connect() as cn:
        before = {n: digest(v) for n, v in capture(cn).items()}
    tag = "drafts_" + uuid.uuid4().hex[:10]
    password = uuid.uuid4().hex + "!Test"

    def check(name, value=True):
        assert value, name
        checks.append(name)

    try:
        for i in range(3):
            accounts.append(
                auth.register(engine, tag, tag + str(i) + "@example.invalid", password)[
                    "maTaiKhoan"
                ]
            )
        with engine.begin() as cn:
            cn.execute(
                t("TaiKhoan")
                .update()
                .where(t("TaiKhoan").c.maTaiKhoan.in_(accounts[1:]))
                .values(vaiTro=auth.ADMIN)
            )
            profile.save(
                cn, accounts[0], "budget", {"nganSachTuan": Decimal("1000000"), "soNguoiAn": 1}
            )
            profile.save(
                cn, accounts[0], "tools", {"dungCu": [5, 6, 7, 8, 304, 305, 306, 481, 482, 483]}
            )
            profile.save(cn, accounts[0], "diet", {"cheDoAn": "AN_MAN", "ngayAnChay": []})
            start = menus.week_start()
            future = (start + dt.timedelta(days=7)).isoformat()
            preview = planning.preview(
                cn,
                accounts[0],
                start,
                [
                    {"date": start, "loaiBua": k, "count": 1, "types": ["XAO"]}
                    for k in ["TRUA", "TOI"]
                ],
            )
            plan = planning.confirm(cn, accounts[0], preview["proof"])["maThucDon"]
            mids = list(
                cn.execute(
                    sa.select(t("BuaAn").c.maBuaAn).where(t("BuaAn").c.maThucDon == plan)
                ).scalars()
            )
            shopping.create(cn, accounts[0], plan, None, mids[:1])
            proposals.submit(
                cn,
                accounts[0],
                dict(
                    tenMon=tag + " proposal",
                    loaiChayMan="MAN",
                    huongDanCheBien="Fixture draft review",
                    buaAn=["TRUA"],
                    dungCu=[6, 8],
                    ingredients=[dict(maNguyenLieu="NL5", maDonVi=7, soLuong=Decimal("50"))],
                ),
            )
        app = create_app()
        app.state.db_engine = engine
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        base = "http://127.0.0.1:" + str(sock.getsockname()[1])
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
        thread = threading.Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
        thread.start()
        deadline = time.monotonic() + 15
        while not server.started:
            assert time.monotonic() < deadline
            time.sleep(0.1)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 1000})
            page = context.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))

            def login(index):
                old = context.request.get(base + "/api/auth/me")
                if old.ok:
                    assert context.request.post(
                        base + "/api/auth/logout",
                        headers={"X-CSRF-Token": old.json()["csrfToken"], "Origin": base},
                    ).ok
                assert context.request.post(
                    base + "/api/auth/login",
                    data={"email": tag + str(index) + "@example.invalid", "password": password},
                ).ok

            def go(route):
                page.goto(base + "/#/" + route)

            def reload_value(selector, value):
                page.reload()
                expect(page.locator(selector)).to_have_value(value)

            login(0)
            go("profile")
            page.locator("[data-edit=budget]").click()
            page.locator("dialog [name=nganSachTuan]").fill("765000")
            reload_value("dialog [name=nganSachTuan]", "765000")
            check("budget_reopens_and_restores")
            page.locator("dialog").get_by_role("button", name="Hủy", exact=True).click()
            page.reload()
            expect(page.locator("dialog[open]")).to_have_count(0)
            check("cancel_discards_profile_draft")
            page.locator("[data-edit=budget]").click()
            page.locator("dialog [name=nganSachTuan]").fill("1000000")
            page.locator("dialog").get_by_role("button", name="Lưu", exact=True).click()
            expect(page.locator("dialog[open]")).to_have_count(0)
            page.reload()
            expect(page.locator("dialog[open]")).to_have_count(0)
            check("successful_profile_save_clears_draft")
            page.locator("[data-edit=tools]").click()
            page.locator('dialog input[value="5"]').uncheck()
            page.reload()
            expect(page.locator('dialog input[value="5"]')).not_to_be_checked()
            check("tools_restore")
            page.locator("dialog").get_by_role("button", name="Hủy", exact=True).click()
            page.locator("[data-edit=diet]").click()
            page.locator("[name=cheDoAn][value=CHAY_LINH_HOAT]").check()
            expect(page.locator(".calendar-day")).to_have_count(7)
            day = page.locator(".calendar-day input").first
            date = day.get_attribute("value")
            day.check()
            page.reload()
            expect(page.locator("[name=cheDoAn][value=CHAY_LINH_HOAT]")).to_be_checked()
            expect(page.locator('.calendar-day input[value="' + date + '"]')).to_be_checked()
            check("diet_and_calendar_restore")
            page.locator("dialog").get_by_role("button", name="Hủy", exact=True).click()
            page.locator("[data-edit=avoid]").click()
            page.locator("[data-group=diUng] input").fill("cà chua")
            page.locator("[data-group=diUng] .ingredient-results button").first.click()
            page.reload()
            expect(page.locator("[data-group=diUng] .ingredient-chip")).to_have_count(1)
            check("avoid_selection_restores")
            page.locator("dialog").get_by_role("button", name="Hủy", exact=True).click()
            go("menu")
            expect(page.locator("#menu-week")).to_be_enabled()
            page.locator("#menu-week").fill(future)
            page.locator("#menu-week").dispatch_event("change")
            expect(page.locator("#menu-create")).to_be_enabled()
            page.locator("#menu-create").click()
            expect(page.locator("[data-meal]")).to_have_count(21)
            box = page.locator("[data-meal]").nth(1)
            key = box.get_attribute("data-meal")
            box.check()
            page.locator('[data-rice-amount="' + key + '"]').fill("0.5")
            page.reload()
            expect(page.locator('[data-meal="' + key + '"]')).to_be_checked()
            expect(page.locator('[data-rice-amount="' + key + '"]')).to_have_value("0.5")
            check("planning_config_auto_resumes")
            page.locator("#planning-generate").click()
            expect(page.locator("#preview-save")).to_be_visible()
            old_name = page.locator(".preview-dish strong").first.inner_text()
            page.reload()
            expect(page.locator("#preview-save")).to_be_visible()
            expect(page.locator(".preview-dish strong").first).to_have_text(old_name)
            check("preview_restores_after_server_validation")
            if extended:
                page.route(
                    "**/api/planning/restore",
                    lambda r: r.fulfill(
                        status=503, json={"error": {"message": "Temporary fixture failure"}}
                    ),
                )
                page.reload()
                expect(page.get_by_role("button", name="Thử lại", exact=True)).to_be_visible()
                check(
                    "network_failure_keeps_preview_draft",
                    page.evaluate(
                        "Object.entries(sessionStorage).some(([k,v])=>k.endsWith(':planning')&&JSON.parse(v).value.model?.proof)"
                    ),
                )
                page.unroute("**/api/planning/restore")
                page.get_by_role("button", name="Thử lại", exact=True).click()
                expect(page.locator("#preview-save")).to_be_visible()
                check("retry_restores_preview")
                page.route(
                    "**/api/planning/restore",
                    lambda r: r.fulfill(status=409, json={"error": {"message": "Stale fixture"}}),
                )
                page.reload()
                expect(page.locator("#planning-generate")).to_be_visible()
                expect(page.locator('[data-rice-amount="' + key + '"]')).to_have_value("0.5")
                check("stale_preview_keeps_config_without_auto_confirm")
                page.unroute("**/api/planning/restore")
                page.locator("#planning-generate").click()
                expect(page.locator("#preview-save")).to_be_visible()
            page.locator("#preview-cancel").click()
            go("dishes")
            page.locator("#proposal-open").click()
            page.locator(".proposal-form [name=tenMon]").fill("Unfinished proposal")
            page.locator(".proposal-form").get_by_role(
                "button", name="Thêm nguyên liệu", exact=True
            ).click()
            page.locator(".proposal-row [name=nguyenLieu]").first.fill("đậu hũ")
            page.locator(".proposal-row [name=soLuong]").first.fill("25")
            page.locator(".proposal-row [name=maDonVi]").first.select_option("8")
            page.reload()
            expect(page.locator(".proposal-form [name=tenMon]")).to_have_value(
                "Unfinished proposal"
            )
            expect(page.locator(".proposal-row")).to_have_count(2)
            expect(page.locator(".proposal-row [name=soLuong]").first).to_have_value("25")
            check("proposal_and_dynamic_rows_restore")
            expect(page.locator(".proposal-row [name=maDonVi]").first).to_have_value("8")
            check("dependent_ingredient_unit_restores")
            page.locator(".proposal-form").get_by_role(
                "button", name="Đề xuất nguyên liệu mới", exact=True
            ).click()
            page.locator("dialog [name=tenNguyenLieuMoi]").fill("Draft ingredient")
            page.reload()
            expect(page.locator("dialog [name=tenNguyenLieuMoi]")).to_have_value("Draft ingredient")
            check("nested_new_ingredient_restore")
            page.locator("dialog").get_by_role("button", name="Hủy", exact=True).click()
            page.locator(".proposal-form").get_by_role("button", name="Hủy", exact=True).click()
            go("shopping")
            expect(page.locator("#shopping-create")).to_be_enabled()
            page.locator("#shopping-create").click()
            page.locator("dialog fieldset input").first.check()
            page.reload()
            expect(page.locator("dialog fieldset input").first).to_be_checked()
            check("shopping_create_restores")
            page.locator("dialog").get_by_role("button", name="Hủy", exact=True).click()
            page.get_by_role("button", name="Ghi tiền đã chi", exact=True).click()
            page.locator("dialog [name=tongThucChi]").fill("12345")
            page.reload()
            expect(page.locator("dialog [name=tongThucChi]")).to_have_value("12345")
            check("actual_expense_restores")
            page.locator("dialog").get_by_role("button", name="Hủy", exact=True).click()
            login(1)
            go("admin/dishes")
            page.locator("#dish-create").click()
            page.locator("#dish-editor [name=tenMon]").fill("Draft admin dish")
            page.locator("#dish-editor").get_by_role(
                "button", name="Thêm nguyên liệu", exact=True
            ).click()
            page.locator("#dish-editor [name=soLuong]").nth(1).fill("33")
            page.locator("#dish-editor [name=ingredient]").first.select_option("NL5")
            page.locator("#dish-editor [name=unit]").first.select_option("7")
            page.locator("#dish-editor [name=soLuong]").first.fill("12")
            page.reload()
            expect(page.locator("#dish-editor [name=tenMon]")).to_have_value("Draft admin dish")
            expect(page.locator("#dish-editor .proposal-row")).to_have_count(2)
            expect(page.locator("#dish-editor [name=soLuong]").nth(1)).to_have_value("33")
            check("admin_dish_rows_restore")
            expect(page.locator("#dish-editor [name=ingredient]").first).to_have_value("NL5")
            expect(page.locator("#dish-editor [name=unit]").first).to_have_value("7")
            check("admin_dish_dependent_unit_restores")
            go("admin/ingredients")
            page.locator("#ingredient-create").click()
            page.locator("[name=tenNguyenLieu]").fill("Draft catalog ingredient")
            page.locator("#add-factor").click()
            page.locator(".ingredient-factor input").fill("1.25")
            page.reload()
            expect(page.locator("[name=tenNguyenLieu]")).to_have_value("Draft catalog ingredient")
            expect(page.locator(".ingredient-factor input")).to_have_value("1.25")
            check("admin_ingredient_factors_restore")
            go("admin/proposals")
            page.get_by_role("button", name="Xem xét đề xuất").filter(
                has_text="Xem xét"
            ).last.click()
            page.locator("[name=huongDanCheBien]").fill("Review in progress")
            page.reload()
            expect(page.locator("[name=huongDanCheBien]")).to_have_value("Review in progress")
            check("moderation_editor_restore")
            page.get_by_role("button", name="Từ chối", exact=True).click()
            page.locator("dialog [name=lyDo]").fill("Unfinished reason")
            page.reload()
            expect(page.locator("dialog [name=lyDo]")).to_have_value("Unfinished reason")
            check("rejection_dialog_restore")
            login(2)
            go("admin/dishes")
            check(
                "different_account_cannot_restore_admin_drafts",
                page.locator("#dish-editor [name=tenMon]").count() == 0,
            )
            # Explicit UI logout clears every tab-local account draft.
            go("profile")
            expect(page.locator("#shell-logout")).to_be_visible()
            page.locator("#shell-logout").click()
            expect(page.locator("#auth-form")).to_be_visible()
            check(
                "logout_clears_storage",
                page.evaluate(
                    "Object.keys(sessionStorage).filter(k=>k.startsWith('mamplan:draft:')).every(k=>k.includes(':guest:'))"
                ),
            )
            page.locator("[name=email]").fill("draft@example.invalid")
            page.locator("[name=password]").fill("DO_NOT_PERSIST_PASSWORD")
            page.locator("#show-password").check()
            page.reload()
            expect(page.locator("[name=email]")).to_have_value("draft@example.invalid")
            expect(page.locator("[name=password]")).to_have_value("")
            check(
                "password_never_persisted",
                not page.evaluate(
                    "JSON.stringify(sessionStorage).includes('DO_NOT_PERSIST_PASSWORD')"
                ),
            )
            if extended:
                page.locator("#toggle-auth").click()
                page.locator("[name=hoTen]").fill("Register draft")
                page.locator("[name=email]").fill("registerdraft@example.invalid")
                page.reload()
                expect(page.locator("[name=hoTen]")).to_have_value("Register draft")
                expect(page.locator("[name=email]")).to_have_value("registerdraft@example.invalid")
                check("registration_mode_and_public_fields_restore")
            check("no_javascript_errors", not errors)
            context.close()
            browser.close()
    finally:
        if server:
            server.should_exit = True
            thread.join(timeout=10)
        cleanup_fixture(engine, accounts, {}, tag)
        with engine.connect() as cn:
            after = {n: digest(v) for n, v in capture(cn).items()}
        engine.dispose()
        check("all26hashes_match_after_cleanup", before == after)
    (out / "results.json").write_text(
        json.dumps(
            dict(checks=checks, count=len(checks), js_errors=errors, preserved=True), indent=2
        ),
        encoding="utf8",
    )
    print(json.dumps(dict(checks=len(checks), js_errors=errors, preserved=True)))


if __name__ == "__main__":
    main()
