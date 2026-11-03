"""UC3.3 errors, selections and late reads: private SQL fixture and live browser."""

import json
import sys
from pathlib import Path

import sqlalchemy as sa
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def main():
    from menu_fixture import MenuFixture, t

    from backend.app.development_db import development_engine

    engine = development_engine()
    fixture = MenuFixture(engine)
    checks, errors = [], []
    completed = False

    def check(name, ok):
        checks.append(dict(id=name, passed=bool(ok)))
        assert ok, name

    def favorites():
        with engine.connect() as cn:
            return cn.execute(
                sa.select(sa.func.count())
                .select_from(t("YeuThich"))
                .where(t("YeuThich").c.maTaiKhoan == fixture.accounts[0])
            ).scalar_one()

    try:
        fixture.create()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
            page.locator("[name=email]").fill(fixture.email)
            page.locator("[name=password]").fill(fixture.password)
            page.get_by_role("button", name="Đăng nhập", exact=True).click()
            expect(page.locator("#account-email")).to_have_text(fixture.email)
            page.locator(".main-nav [data-route=menu]").click()
            expect(page.locator("#menu-week")).to_be_visible()

            def week(date):
                page.locator("#menu-week").evaluate(
                    "(el, value) => { el.value = value; el.dispatchEvent(new Event('change', { bubbles: true })); }",
                    date,
                )

            week("2026-11-02")
            expect(page.locator(".menu-summary")).to_be_visible()
            page.route("**/api/menus/week*", lambda route: route.abort())
            week("2026-11-09")
            expect(page.locator("#menu-body")).to_contain_text("Chưa thể tải thực đơn")
            page.locator("[data-tab=week]").evaluate("e => e.click()")
            check(
                "failed_week_tab_cannot_restore_previous_week_data",
                page.locator(".menu-summary").count() == 0
                and "Chưa thể tải thực đơn" in page.locator("#menu-body").inner_text(),
            )
            check(
                "failed_week_actions_disabled",
                page.locator("#menu-create").is_disabled()
                and page.locator("[data-tab=week]").is_disabled(),
            )
            page.unroute("**/api/menus/week*")
            page.locator("#menu-body").get_by_role("button", name="Thử lại", exact=True).click()
            expect(page.locator("#menu-body")).to_contain_text("Bạn chưa có thực đơn cho tuần này.")
            check(
                "retry_reads_requested_week_not_previous_week",
                page.locator("#menu-week").input_value() == "2026-11-09",
            )

            week("2026-11-02")
            expect(page.locator(".menu-summary")).to_be_visible()
            expect(page.locator("#menu-period")).to_have_text("Tuần từ 2026-11-02 đến 2026-11-08")
            check("week_range_visible", True)
            page.locator('[data-date="2026-11-03"]').click()
            check(
                "unplanned_day_has_three_no_meals_and_no_checkboxes",
                page.locator(".meal-card").count() == 3
                and page.locator("[data-cooked]").count() == 0
                and all(
                    page.locator(".meal-card").nth(i).inner_text().endswith("Không")
                    for i in range(3)
                ),
            )
            page.locator('[data-date="2026-11-02"]').click()
            page.route("**/api/menu-items/*/recipe", lambda route: route.abort())
            page.get_by_role("button", name="Xem công thức", exact=True).first.click()
            expect(page.locator("dialog")).to_contain_text("Chưa thể tải công thức")
            page.locator("dialog").get_by_role("button", name="Đóng", exact=True).click()
            expect(page.locator("dialog")).to_have_count(0)
            check(
                "close_failed_recipe_keeps_week_day_and_tab",
                page.locator("#menu-week").input_value() == "2026-11-02"
                and page.locator('[data-date="2026-11-02"]').get_attribute("aria-pressed") == "true"
                and page.locator("[data-tab=day]").get_attribute("aria-pressed") == "true",
            )
            page.unroute("**/api/menu-items/*/recipe")
            page.get_by_role("button", name="Xem công thức", exact=True).first.click()
            expect(page.locator("dialog .recipe-body")).to_contain_text(
                "[Test] Nguyên liệu cũ: 50.000 g"
            )
            expect(page.locator("dialog .recipe-body")).to_contain_text("Các bước chế biến cũ.")
            check("recipe_uses_source_quantity_and_historical_instructions", True)
            page.locator("dialog").get_by_role("button", name="Đóng", exact=True).click()
            page.locator("[data-tab=week]").click()
            expect(page.locator("[data-dish]")).to_have_count(2)
            hearts = page.locator("[data-dish]")
            page.route("**/api/dishes/*/favorite", lambda route: route.abort())
            hearts.first.click()
            expect(page.locator("#menu-message")).to_have_text(
                "Chưa thể cập nhật món yêu thích. Vui lòng thử lại."
            )
            check(
                "failed_favorite_keeps_all_hearts_false_and_database_empty",
                all(hearts.nth(i).get_attribute("aria-pressed") == "false" for i in range(2))
                and favorites() == 0,
            )
            page.unroute("**/api/dishes/*/favorite")
            hearts.first.click()
            expect(hearts.nth(1)).to_have_attribute("aria-pressed", "true")
            check("favorite_retry_updates_both_positions_once", favorites() == 1)
            page.route("**/api/dishes/*/favorite", lambda route: route.abort())
            hearts.first.click()
            expect(page.locator("#menu-message")).to_have_text(
                "Chưa thể cập nhật món yêu thích. Vui lòng thử lại."
            )
            check(
                "failed_unfavorite_keeps_all_hearts_true_and_database_row",
                all(hearts.nth(i).get_attribute("aria-pressed") == "true" for i in range(2))
                and favorites() == 1,
            )
            page.unroute("**/api/dishes/*/favorite")
            hearts.first.click()
            expect(hearts.nth(1)).to_have_attribute("aria-pressed", "false")
            check("unfavorite_retry_removes_only_favorite_link", favorites() == 0)
            pending_favorite = []
            page.route("**/api/dishes/*/favorite", lambda route: pending_favorite.append(route))
            with page.expect_request("**/api/dishes/*/favorite"):
                hearts.first.click()
            expect(hearts.first).to_be_disabled()
            page.locator("[data-tab=day]").click()
            page.locator("[data-tab=week]").click()
            check(
                "favorite_pending_remains_disabled_after_tab_change",
                all(hearts.nth(i).is_disabled() for i in range(2)),
            )
            assert len(pending_favorite) == 1
            pending_favorite[0].continue_()
            expect(hearts.nth(1)).to_have_attribute("aria-pressed", "true")
            expect(hearts.first).to_be_enabled()
            check(
                "favorite_response_syncs_newly_rendered_positions",
                favorites() == 1
                and all(hearts.nth(i).get_attribute("aria-pressed") == "true" for i in range(2)),
            )
            page.unroute("**/api/dishes/*/favorite")
            hearts.first.click()
            expect(hearts.first).to_have_attribute("aria-pressed", "false")
            pending_cooked = []
            page.route("**/api/meals/*/cooked", lambda route: pending_cooked.append(route))
            box = page.locator("[data-cooked]").first
            with page.expect_request("**/api/meals/*/cooked"):
                box.click()
            expect(box).to_be_disabled()
            check("pending_cooked_not_shown_as_saved", not box.is_checked())
            page.locator("[data-tab=day]").click()
            page.locator("[data-tab=week]").click()
            check(
                "cooked_pending_remains_disabled_after_tab_change",
                box.is_disabled() and not box.is_checked(),
            )
            assert len(pending_cooked) == 1
            pending_cooked[0].continue_()
            expect(box).to_be_checked()
            expect(box).to_be_enabled()
            check("cooked_response_updates_newly_rendered_checkbox", True)
            page.unroute("**/api/meals/*/cooked")
            expect(box).to_be_enabled()
            box.click()
            expect(box).not_to_be_checked()
            expect(box).to_be_enabled()
            with engine.connect() as cn:
                meals = cn.execute(
                    sa.select(sa.func.count())
                    .select_from(t("BuaAn"))
                    .where(t("BuaAn").c.maThucDon == fixture.ids["ThucDon"])
                ).scalar_one()
                flag = cn.execute(
                    sa.select(t("BuaAn").c.daNau).where(t("BuaAn").c.maBuaAn == fixture.meals[0])
                ).scalar_one()
            check("cooked_uncheck_updates_same_meal_no_new_rows", meals == 2 and flag is False)

            # Return an older request after the newer selected week has loaded.
            held = []
            page.route("**/api/menus/week?start=2026-11-16", lambda route: held.append(route))
            with page.expect_request("**/api/menus/week?start=2026-11-16"):
                week("2026-11-16")
            with page.expect_response("**/api/menus/week?start=2026-11-09"):
                week("2026-11-09")
            expect(page.locator("#menu-period")).to_have_text("Tuần từ 2026-11-09 đến 2026-11-15")
            assert len(held) == 1
            with page.expect_response("**/api/menus/week?start=2026-11-16"):
                held[0].continue_()
            page.wait_for_load_state("networkidle")
            check(
                "late_previous_week_response_does_not_change_selected_week",
                page.locator("#menu-week").input_value() == "2026-11-09"
                and page.locator("#menu-period").inner_text()
                == "Tuần từ 2026-11-09 đến 2026-11-15",
            )
            check(
                "late_response_keeps_current_empty_state",
                "Bạn chưa có thực đơn" in page.locator("#menu-body").inner_text()
                and page.locator(".menu-summary").count() == 0,
            )
            check("no_javascript_errors", not errors)
            completed = True
            browser.close()
    finally:
        try:
            fixture.cleanup()
        finally:
            engine.dispose()
            (ROOT / "docs/04-testing/menu-edge-browser-results.json").write_text(
                json.dumps(
                    dict(
                        status="PASS" if completed else "FAIL",
                        count=len(checks),
                        checks=checks,
                        errors=errors,
                    ),
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
    print(f"{len(checks)} UC3.3 edge browser/API/SQL checks PASS; private fixtures cleaned")


if __name__ == "__main__":
    main()
