"""Live UC5 UI regression with private SQL fixture, no user data modifications."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from menu_fixture import MenuFixture
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine
from backend.app.services import shopping

engine = development_engine()
f = MenuFixture(engine)
checks = []
errors = []
out = Path("docs/04-testing/statistics-browser")
out.mkdir(parents=True, exist_ok=True)


def check(name, value):
    checks.append({"id": name, "passed": bool(value)})
    assert value, name


try:
    f.create()
    with engine.begin() as cn:
        batch = shopping.create(
            cn, f.accounts[0], f.ids["ThucDon"], "Thống kê thử", "2020-01-01", [f.meals[0]]
        )["maDotMua"]
    with engine.begin() as cn:
        shopping.create(
            cn, f.accounts[0], f.ids["ThucDon"], "Đợt chưa ghi tiền", "2020-02-01", [f.meals[1]]
        )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        page.locator("[name=email]").fill(f.email)
        page.locator("[name=password]").fill(f.password)
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        expect(page.locator("#account-email")).to_have_text(f.email)
        page.locator(".main-nav [data-route=home]").click()
        page.get_by_role("link", name="Xem thống kê chi tiêu", exact=True).click()
        expect(page.locator("#statistics-mode")).to_have_value("week")
        check("default_week", True)
        picker = page.locator("#statistics-week")
        picker.fill("2026-11-02")
        picker.dispatch_event("change")
        body = page.locator("#statistics-body")
        expect(body).to_contain_text("500.000 VNĐ")
        expect(body).to_contain_text("1.334 VNĐ")
        check("frozen_budget_estimate", True)
        expect(body).to_contain_text("Thực chi: Chưa ghi nhận")
        check("unknown_actual_not_zero", body.locator("meter").count() == 2)
        with engine.begin() as cn:
            shopping.actual(cn, f.accounts[0], batch, 0, "2020-01-31")
        picker.dispatch_event("change")
        expect(body).to_contain_text("Thực chi: 0 VNĐ")
        check(
            "recorded_zero_chart",
            body.locator("meter").count() == 3
            and body.locator("meter.actual").get_attribute("value") == "0",
        )
        expect(body).to_contain_text("Số liệu chỉ bao gồm các đợt mua đã ghi nhận tổng tiền.")
        check("partial_recording_note", True)
        with engine.begin() as cn:
            shopping.actual(cn, f.accounts[0], batch, 600000, "2020-01-31")
        picker.dispatch_event("change")
        expect(body).to_contain_text("Vượt ngân sách: 100.000 VNĐ")
        check("over_budget", True)
        for width in [360, 390, 430, 768, 1023, 1024, 1280, 1440]:
            page.set_viewport_size({"width": width, "height": 900})
            check(
                "no_overflow_" + str(width),
                page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
            )
            check("five_nav_" + str(width), page.locator(".main-nav a").count() == 5)
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=str(out / f"week-{width}.png"), full_page=True)
        mode = page.locator("#statistics-mode")
        mode.select_option("month")
        month = page.locator("#statistics-month")
        month.fill("2020-01")
        month.dispatch_event("change")
        expect(body).to_contain_text("Tháng 2020-01")
        expect(body).to_contain_text("600.000 VNĐ")
        check("month_uses_actual_date", True)
        check(
            "month_no_budget_difference",
            "Ngân sách kế hoạch" not in body.inner_text()
            and "Chênh lệch ngân sách" not in body.inner_text(),
        )
        check("daily_chart", body.locator("meter").count() == 1)
        page.route("**/api/statistics/month*", lambda route: route.abort())
        month.fill("2020-02")
        month.dispatch_event("change")
        expect(body.locator("[role=alert]")).to_be_visible()
        check("error_removes_stale_data", "600.000 VNĐ" not in body.inner_text())
        check("error_keeps_filter", month.input_value() == "2020-02")
        page.unroute("**/api/statistics/month*")
        body.get_by_role("button", name="Thử lại", exact=True).click()
        expect(body).to_contain_text("Chưa có dữ liệu thực chi được ghi nhận trong tháng này.")
        check("retry_empty_month", body.locator("meter").count() == 0)
        mode.select_option("week")
        picker.fill("2026-11-09")
        picker.dispatch_event("change")
        expect(body).to_contain_text("Bạn chưa có kế hoạch đã xác nhận")
        check("no_plan_no_budget", body.locator("dl").count() == 0)
        held = []
        page.route("**/api/statistics/week?start=2026-11-16", lambda route: held.append(route))
        picker.fill("2026-11-16")
        picker.dispatch_event("change")
        page.wait_for_function(
            'document.querySelector("#statistics-body").textContent.includes("Đang tải")'
        )
        picker.fill("2026-11-02")
        picker.dispatch_event("change")
        expect(body).to_contain_text("500.000 VNĐ")
        for route in held:
            route.continue_()
        page.wait_for_load_state("networkidle")
        expect(body).to_contain_text("Tuần 2026-11-02")
        check("late_response_cannot_replace_current_period", True)
        check("no_js_errors", not errors)
        context.close()
        browser.close()
finally:
    f.cleanup()
    engine.dispose()
    (out / "results.json").write_text(
        json.dumps(
            {
                "checks": checks,
                "javascriptErrors": errors,
                "scope": "UC5 live SQL/API/browser with fixture cleanup",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
print(len(checks), "UC5 browser checks PASS")
