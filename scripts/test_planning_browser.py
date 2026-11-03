"""Full live UC3.1 creation workflow on an isolated test account."""

import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlalchemy as sa
from menu_fixture import MenuFixture, t
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine
from backend.app.services import menus, profile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/04-testing/planning-browser"
OUT.mkdir(parents=True, exist_ok=True)
engine = development_engine()
fixture = MenuFixture(engine)
checks = []
errors = []
completed = False
start = menus.week_start() + dt.timedelta(days=14)


def check(name, ok):
    checks.append(dict(id=name, passed=bool(ok)))
    assert ok, name


def count_plans():
    with engine.connect() as cn:
        return cn.execute(
            sa.select(sa.func.count())
            .select_from(t("ThucDon"))
            .where(
                t("ThucDon").c.maTaiKhoan == fixture.accounts[0],
                t("ThucDon").c.ngayBatDauTuan == start,
            )
        ).scalar_one()


try:
    fixture.create()
    with engine.begin() as cn:
        tools = (
            cn.execute(
                sa.select(t("DungCu").c.maDungCu).where(
                    t("DungCu").c.tenDungCu.in_(["[Mẫu] Chảo", "[Mẫu] Bếp"])
                )
            )
            .scalars()
            .all()
        )
        profile.save(cn, fixture.accounts[0], "budget", {"nganSachTuan": 500000})
        profile.save(cn, fixture.accounts[0], "tools", {"dungCu": tools + [fixture.ids["DungCu"]]})
        profile.save(cn, fixture.accounts[0], "diet", {"cheDoAn": "AN_MAN", "ngayAnChay": []})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        page.locator("[name=email]").fill(fixture.email)
        page.locator("[name=password]").fill(fixture.password)
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        expect(page.locator("#home-budget")).to_contain_text("500.000")
        page.locator(".main-nav [data-route=menu]").click()
        expect(page.locator("#menu-week")).to_be_visible()
        page.locator("#menu-week").fill(str(start))
        page.locator("#menu-week").dispatch_event("change")
        expect(page.locator("#menu-body")).to_contain_text("Bạn chưa có thực đơn")
        # UC3.1 Exception2a: list only the fields actually missing, not all required fields.
        partial = page.request.get("http://127.0.0.1:8000/api/profile").json()
        partial["complete"] = False
        partial["cheDoAn"] = None
        page.route("**/api/profile", lambda route: route.fulfill(json=partial))
        page.locator("#menu-create").click()
        expect(page.locator("#planning-missing")).to_have_text("Thông tin còn thiếu: chế độ ăn.")
        check(
            "incomplete_profile_lists_only_missing_fields",
            page.get_by_role("link", name="Cập nhật hồ sơ", exact=True).is_visible()
            and count_plans() == 0,
        )
        page.unroute("**/api/profile")
        page.reload(wait_until="networkidle")
        page.locator("#menu-week").fill(str(start))
        page.locator("#menu-week").dispatch_event("change")
        expect(page.locator("#menu-body")).to_contain_text("Bạn chưa có thực đơn")
        page.locator("#menu-create").click()
        expect(page.locator("#planning-generate")).to_be_visible()
        check(
            "one_person_no_people_input",
            page.get_by_text("Tạo thực đơn cho một người", exact=True).is_visible(),
        )
        page.locator("#planning-generate").click()
        expect(page.locator("#planning-feedback")).to_contain_text("ít nhất một bữa")
        check("requires_selected_meal", True)
        counts = [1, 3, 2]
        for kind, count in zip(["SANG", "TRUA", "TOI"], counts):
            selector = f"{start}:{kind}"
            page.locator(f'[data-meal="{selector}"]').check()
            inp = page.locator(f'[data-count="{selector}"]')
            check("default_one_" + kind, inp.input_value() == "1")
            check("no_max_" + kind, inp.get_attribute("max") is None)
            inp.fill(str(count))
        first = page.locator(f'[data-count="{start}:SANG"]')
        first.fill("9007199254740993")
        with page.expect_request("**/api/planning/preview") as sent:
            page.locator("#planning-generate").click()
        check(
            "large_count_sent_without_JS_precision_loss",
            '"count":9007199254740993' in sent.value.post_data,
        )
        expect(page.locator("#planning-feedback")).to_contain_text("Chưa đủ món")
        check("impossible_not_silently_reduced", first.input_value() == "9007199254740993")
        first.fill("1")
        page.locator("#planning-generate").click()
        expect(page.locator("#preview-save")).to_be_visible()
        check(
            "exact_counts_preview",
            [
                page.locator("#preview-meals .meal-card").nth(i).locator(".menu-dish").count()
                for i in range(3)
            ]
            == counts,
        )
        check("preview_not_saved", count_plans() == 0)
        for width in [360, 390, 768, 1024, 1280]:
            page.set_viewport_size({"width": width, "height": 900})
            check(
                "preview_no_overflow_" + str(width),
                page.locator("html").evaluate("e=>e.scrollWidth<=innerWidth"),
            )
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=str(OUT / f"preview-{width}.png"), full_page=True)
        page.locator('[data-swap="0:0"]').click()
        dialog = page.locator("dialog")
        expect(dialog.locator(".replacement-choices button").first).to_be_visible()
        dialog.locator(".replacement-choices button").first.click()
        expect(dialog).to_have_count(0)
        check("swap_keeps_counts", page.locator("#preview-meals .menu-dish").count() == 6)
        page.locator("#preview-save").click()
        dialog = page.locator("dialog")
        dialog.get_by_role("button", name="Quay lại", exact=True).click()
        check("back_before_confirm_not_saved", count_plans() == 0)
        page.locator("#preview-edit").click()
        expect(page.locator("#planning-generate")).to_be_visible()
        check(
            "edit_keeps_requested_counts",
            [
                page.locator(f'[data-count="{start}:{kind}"]').input_value()
                for kind in ["SANG", "TRUA", "TOI"]
            ]
            == ["1", "3", "2"],
        )
        page.locator("#planning-generate").click()
        expect(page.locator("#preview-save")).to_be_visible()
        page.locator("#preview-cancel").click()
        expect(page.locator("#menu-create")).to_be_visible()
        check("cancel_not_saved", count_plans() == 0)
        page.locator("#menu-create").click()
        expect(page.locator("#planning-generate")).to_be_visible()
        for kind, count in zip(["SANG", "TRUA", "TOI"], counts):
            page.locator(f'[data-meal="{start}:{kind}"]').check()
            page.locator(f'[data-count="{start}:{kind}"]').fill(str(count))
        page.locator("#planning-generate").click()
        expect(page.locator("#preview-save")).to_be_visible()
        page.locator("#preview-save").click()
        dialog = page.locator("dialog")
        page.route("**/api/planning/confirm", lambda route: route.abort())
        dialog.locator("#confirm-save").click()
        expect(dialog.locator(".confirm-error")).to_have_text(
            "Chưa thể lưu thực đơn. Vui lòng thử lại."
        )
        check(
            "failed_confirm_keeps_preview",
            count_plans() == 0 and page.locator("#preview-save").count() == 1,
        )
        page.unroute("**/api/planning/confirm")
        dialog.locator("#confirm-save").click()
        expect(page.locator(".menu-summary")).to_be_visible()
        check("confirmed_one_plan", count_plans() == 1)
        expect(page.locator("#menu-message")).to_have_text("Lưu thực đơn tuần thành công!")
        check("confirmed_success_notice_matches_srs", True)
        check("redirect_saved_week", page.locator("#menu-week").input_value() == str(start))
        check("saved_menu_has_six_dishes", page.locator(".menu-dish").count() == 6)
        check("existing_plan_cannot_overwrite", page.locator("#menu-create").is_disabled())
        page.screenshot(path=str(OUT / "confirmed-week.png"), full_page=True)
        page.reload(wait_until="networkidle")
        page.locator("#menu-week").fill(str(start))
        page.locator("#menu-week").dispatch_event("change")
        expect(page.locator(".menu-summary")).to_be_visible()
        check("confirmed_plan_persists_reload", page.locator(".menu-dish").count() == 6)
        check("no_js_errors", not errors)
        completed = True
        context.close()
        browser.close()
finally:
    fixture.cleanup()
    engine.dispose()
    result = {
        "status": "PASS" if completed and all(c["passed"] for c in checks) else "FAIL",
        "count": len(checks),
        "checks": checks,
        "errors": errors,
    }
    (OUT / "results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps({k: v for k, v in result.items() if k != "checks"}))
