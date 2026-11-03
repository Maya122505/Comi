"""Live UC3.3 UI tests with a temporary account/plan fixture, not a user plan."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from menu_fixture import MenuFixture
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/04-testing/menu-browser"
OUT.mkdir(parents=True, exist_ok=True)
engine = development_engine()
fixture = MenuFixture(engine)
checks = []
errors = []
completed = False


def check(name, ok):
    checks.append({"id": name, "passed": bool(ok)})
    assert ok, name


try:
    fixture.create()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        page.locator("[name=email]").fill(fixture.email)
        page.locator("[name=password]").fill(fixture.password)
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        expect(page.locator("#account-email")).to_have_text(fixture.email)
        page.locator(".main-nav [data-route=menu]").click()
        expect(page.locator("#menu-week")).to_be_visible()
        page.locator("#menu-week").fill("2026-11-09")
        page.locator("#menu-week").dispatch_event("change")
        expect(page.locator("#menu-body")).to_contain_text("Bạn chưa có thực đơn cho tuần này.")
        check("real_empty_week", True)
        page.route("**/api/menus/week*", lambda route: route.abort())
        page.locator("#menu-week").fill("2026-11-02")
        page.locator("#menu-week").dispatch_event("change")
        expect(page.locator("#menu-body")).to_contain_text("Chưa thể tải thực đơn")
        check(
            "load_error_not_empty_state",
            "Bạn chưa có" not in page.locator("#menu-body").inner_text(),
        )
        page.unroute("**/api/menus/week*")
        page.locator("#menu-body").get_by_role("button", name="Thử lại", exact=True).click()
        expect(page.locator(".menu-summary")).to_contain_text("1.334")
        page.locator("[data-tab=week]").click()
        check("seven_day_overview", page.locator(".menu-day").count() == 7)
        check("two_cooked_controls_only", page.locator("[data-cooked]").count() == 2)
        hearts = page.locator("[data-dish]")
        hearts.first.click()
        expect(hearts.first).to_have_attribute("aria-pressed", "true")
        expect(hearts.nth(1)).to_have_attribute("aria-pressed", "true")
        check("favorite_updates_every_visible_position", True)
        page.route("**/api/meals/*/cooked", lambda route: route.abort())
        box = page.locator("[data-cooked]").first
        box.click()
        expect(page.locator("#menu-message")).to_contain_text("Chưa thể cập nhật")
        check("failed_cooked_not_shown_saved", not box.is_checked())
        page.unroute("**/api/meals/*/cooked")
        box.click()
        expect(box).to_be_checked()
        check("cooked_saved", True)
        page.route("**/api/menu-items/*/recipe", lambda route: route.abort())
        page.get_by_role("button", name="Xem công thức", exact=True).first.click()
        dialog = page.locator("dialog")
        expect(dialog).to_contain_text("Chưa thể tải công thức")
        check("recipe_error_retry", True)
        page.unroute("**/api/menu-items/*/recipe")
        dialog.get_by_role("button", name="Thử lại", exact=True).click()
        expect(dialog).to_contain_text("Các bước chế biến cũ.")
        expect(dialog).to_contain_text("[Test] Chảo cũ")
        check("historical_recipe_not_current", True)
        page.screenshot(path=str(OUT / "historical-recipe-mobile.png"))
        dialog.get_by_role("button", name="Đóng", exact=True).click()
        expect(page.locator("[data-tab=week]")).to_have_attribute("aria-pressed", "true")
        check(
            "close_recipe_keeps_tab_week", page.locator("#menu-week").input_value() == "2026-11-02"
        )
        for width in (360, 390, 768, 1024, 1280):
            page.set_viewport_size({"width": width, "height": 900})
            check(
                "no_overflow_" + str(width),
                page.locator("html").evaluate("e=>e.scrollWidth<=innerWidth"),
            )
            page.screenshot(path=str(OUT / f"week-{width}.png"), full_page=True)
        page.locator('[data-date="2026-11-02"]').click()
        expect(page.locator("[data-tab=day]")).to_have_attribute("aria-pressed", "true")
        check("overview_day_click_switches_tab", page.locator(".menu-day").count() == 1)
        page.reload(wait_until="networkidle")
        page.locator("#menu-week").fill("2026-11-02")
        page.locator("#menu-week").dispatch_event("change")
        expect(page.locator("[data-cooked]").first).to_be_checked()
        expect(page.locator("[data-dish]").first).to_have_attribute("aria-pressed", "true")
        check("flags_favorites_persist_reload", True)
        check("no_js_errors", not errors)
        completed = True
        context.close()
        browser.close()
finally:
    fixture.cleanup()
    engine.dispose()
    data = {
        "status": "PASS" if completed and all(r["passed"] for r in checks) else "FAIL",
        "count": len(checks),
        "checks": checks,
        "errors": errors,
    }
    (OUT / "results.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps({k: v for k, v in data.items() if k != "checks"}))
