"""Live shopping UI tests; private fixture only, no user plan creation."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from menu_fixture import MenuFixture, t
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine

engine = development_engine()
f = MenuFixture(engine)
checks = []
errors = []
out = Path("docs/04-testing/shopping-browser")
out.mkdir(parents=True, exist_ok=True)


def check(name, ok):
    checks.append({"id": name, "passed": bool(ok)})
    assert ok, name


try:
    f.create()
    with engine.begin() as cn:
        cn.execute(
            t("NguyenLieuKeHoach")
            .update()
            .where(t("NguyenLieuKeHoach").c.maMonTrongBua == f.items[1])
            .values(
                tenNguyenLieuChot="[Test] Tên nguồn khác",
                maDonViSoLuongChot=f.ids["kg"],
                kyHieuDonViChot="kg",
                maDonViTinhGiaChot=f.ids["gram"],
                kyHieuDonViTinhGiaChot="g",
                heSoQuyDoiChot=0.001,
                soLuongChot=0.001,
                donGiaChot=667,
            )
        )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        page.locator("[name=email]").fill(f.email)
        page.locator("[name=password]").fill(f.password)
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        expect(page.locator("#account-email")).to_have_text(f.email)
        page.locator(".main-nav [data-route=shopping]").click()
        picker = page.locator("#shopping-week")
        expect(picker).to_be_visible()
        picker.fill("2026-11-09")
        picker.dispatch_event("change")
        expect(page.locator("#shopping-body")).to_contain_text("Bạn chưa có thực đơn đã xác nhận")
        check("empty_week", True)
        picker.fill("2026-11-02")
        picker.dispatch_event("change")
        expect(page.locator("#shopping-body")).to_contain_text("Bạn chưa tạo đợt mua")
        page.locator("#shopping-create").click()
        dialog = page.locator("dialog[open]")
        dialog.locator("[name=tenDot]").fill("Đi chợ thử nghiệm")
        dialog.locator("[name=ngayDuKienMua]").fill("2030-01-01")
        dialog.get_by_role("button", name="Tạo danh sách").click()
        expect(dialog).to_contain_text("Vui lòng chọn ít nhất một bữa")
        check("at_least_one_meal_validation", True)
        for box in dialog.locator("input[type=checkbox]").all():
            box.check()
        dialog.get_by_role("button", name="Tạo danh sách").click()
        expect(page.locator("#shopping-body")).to_contain_text(
            "Nguyên liệu có nhiều tên trong thực đơn"
        )
        check("create_real_batch_future_planned_date", True)
        expect(page.locator("#shopping-body")).to_contain_text("Xem các lượng theo món/bữa")
        check("nullable_summary_not_zero", True)
        checkbox = page.locator("[data-ingredient]")
        check("one_checkbox", checkbox.count() == 1)
        page.get_by_text("Chi tiết theo món/bữa", exact=True).click()
        expect(page.locator(".shopping-source")).to_have_count(2)
        check(
            "source_names_preserved",
            "[Test] Tên nguồn khác" in page.locator("details").inner_text(),
        )
        check(
            "source_recipe_historical", "[Test] Món lịch sử" in page.locator("details").inner_text()
        )
        expect(page.locator("#shopping-body")).to_contain_text("1.334 VNĐ")
        check("frozen_cost_not_reprice", True)
        page.route("**/api/shopping/batches/*/ingredients/*", lambda route: route.abort())
        checkbox.check()
        expect(checkbox).not_to_be_checked()
        check("failed_checkbox_restores", True)
        page.unroute("**/api/shopping/batches/*/ingredients/*")
        checkbox.check()
        expect(page.locator("#shopping-progress")).to_have_text("Đã mua 1/1 nguyên liệu")
        check("checklist_persists", True)
        page.get_by_role("button", name="Ghi nhận tổng tiền", exact=True).click()
        dialog = page.locator("dialog[open]")
        dialog.locator("[name=tongThucChi]").fill("0")
        dialog.locator("[name=ngayMuaThucTe]").fill("2020-01-01")
        page.route("**/api/shopping/batches/*/actual", lambda route: route.abort())
        dialog.get_by_role("button", name="Lưu", exact=True).click()
        expect(dialog.locator("[role=alert]")).not_to_be_empty()
        check(
            "actual_failure_keeps_values", dialog.locator("[name=tongThucChi]").input_value() == "0"
        )
        page.unroute("**/api/shopping/batches/*/actual")
        dialog.get_by_role("button", name="Lưu", exact=True).click()
        expect(page.locator("dialog[open]")).to_have_count(0)
        expect(page.locator("#shopping-body")).to_contain_text("Thực chi: 0 VNĐ")
        check("zero_actual_not_null", True)
        checkbox = page.locator("[data-ingredient]")
        checkbox.uncheck()
        expect(page.locator("#shopping-progress")).to_have_text("Đã mua 0/1 nguyên liệu")
        expect(page.locator("#shopping-body")).to_contain_text("Thực chi: 0 VNĐ")
        check("uncheck_keeps_actual", True)
        page.get_by_role("button", name="Cập nhật tổng tiền", exact=True).click()
        dialog = page.locator("dialog[open]")
        expect(dialog.locator("[name=tongThucChi]")).to_have_value("0")
        dialog.locator("[name=tongThucChi]").fill("9999")
        dialog.get_by_role("button", name="Hủy", exact=True).click()
        expect(page.locator("#shopping-body")).to_contain_text("Thực chi: 0 VNĐ")
        check("cancel_keeps_saved_actual", True)
        for width in [360, 390, 430, 768, 1023, 1024, 1280, 1440]:
            page.set_viewport_size({"width": width, "height": 900})
            check(
                "no_overflow_" + str(width),
                page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
            )
            check("five_navigation_" + str(width), page.locator(".main-nav a").count() == 5)
            page.locator("details").evaluate("el => { el.open = true; }")
            page.locator(".shopping-source").last.evaluate(
                "el => el.scrollIntoView({block: 'end'})"
            )
            if width < 1024:
                source_box = page.locator(".shopping-source").last.bounding_box()
                nav_box = page.locator(".main-nav").bounding_box()
                check(
                    "source_not_hidden_by_bottom_nav_" + str(width),
                    source_box["y"] + source_box["height"] <= nav_box["y"],
                )
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=str(out / f"{width}.png"), full_page=True)
        page.get_by_role("button", name="Về danh sách đợt mua", exact=True).click()
        expect(page.locator("#shopping-create")).to_be_disabled()
        check("all_meals_allocated_no_create", True)
        page.get_by_role("button", name="Xem danh sách", exact=True).click()
        expect(page.locator("#shopping-body")).to_contain_text("Thực chi: 0 VNĐ")
        check("reopen_persistence", True)
        check("no_javascript_errors", not errors)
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
                "scope": "Live SQL/API/UI with temporary mixed snapshot fixture; cleaned",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
print(len(checks), "browser checks PASS")
