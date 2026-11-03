"""UC3.1 alternative/exception flows using real API/SQL and a private fixture."""

import datetime as dt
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
    from backend.app.services import menus, profile

    engine = development_engine()
    fixture = MenuFixture(engine)
    checks, errors = [], []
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
            tools = list(
                cn.execute(
                    sa.select(t("DungCu").c.maDungCu).where(
                        t("DungCu").c.tenDungCu.in_(["[Mẫu] Chảo", "[Mẫu] Bếp"])
                    )
                ).scalars()
            )
            profile.save(cn, fixture.accounts[0], "budget", {"nganSachTuan": 500000})
            profile.save(
                cn, fixture.accounts[0], "tools", {"dungCu": tools + [fixture.ids["DungCu"]]}
            )
            profile.save(cn, fixture.accounts[0], "diet", {"cheDoAn": "AN_MAN", "ngayAnChay": []})
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.on("pageerror", lambda error: errors.append(str(error)))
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
            page.locator("#menu-create").click()
            expect(page.locator("#planning-generate")).to_be_visible()
            page.locator("#planning-cancel").click()
            expect(page.locator("#menu-create")).to_be_visible()
            check("cancel_from_config_creates_no_plan", count_plans() == 0)
            page.locator("#menu-create").click()
            expect(page.locator("#planning-generate")).to_be_visible()
            for kind in ["SANG", "TRUA"]:
                page.locator(f'[data-meal="{start}:{kind}"]').check()
            pending = []
            page.route("**/api/planning/preview", lambda route: pending.append(route))
            with page.expect_request("**/api/planning/preview"):
                page.locator("#planning-generate").click()
            expect(page.locator("#planning-generate")).to_be_disabled()
            expect(page.locator("#planning-week")).to_be_disabled()
            check("generation_pending_disables_generate_and_week", True)
            page.evaluate(
                "document.querySelector('#planning-generate').click(); document.querySelector('#planning-generate').click()"
            )
            check("disabled_generate_repeated_click_sends_only_one_request", len(pending) == 1)
            pending[0].continue_()
            expect(page.locator("#preview-save")).to_be_visible()
            page.unroute("**/api/planning/preview")
            check("preview_does_not_persist", count_plans() == 0)
            original = page.locator("#preview-meals").inner_text()
            original_cost = page.locator(".preview-budget").inner_text()
            page.locator('[data-swap="0:0"]').click()
            dialog = page.locator("dialog")
            expect(dialog.locator(".replacement-choices button").first).to_be_visible()
            dialog.get_by_role("button", name="Đóng", exact=True).click()
            expect(dialog).to_have_count(0)
            check(
                "close_replacements_keeps_all_dishes",
                page.locator("#preview-meals").inner_text() == original,
            )
            check(
                "close_replacements_keeps_estimate",
                page.locator(".preview-budget").inner_text() == original_cost,
            )

            page.locator("#preview-edit").click()
            expect(page.locator("#planning-generate")).to_be_visible()
            page.locator(f'[data-meal="{start}:TRUA"]').uncheck()
            page.locator(f'[data-meal="{start}:TOI"]').check()
            page.locator(f'[data-count="{start}:TOI"]').fill("2")
            page.locator("#planning-generate").click()
            expect(page.locator("#preview-save")).to_be_visible()
            headings = page.locator("#preview-meals .meal-card h3").all_text_contents()
            check(
                "adjusted_schedule_removes_lunch_adds_dinner",
                len(headings) == 2
                and "Sáng" in headings[0]
                and "Tối" in headings[1]
                and all("Trưa" not in x for x in headings),
            )
            check(
                "adjusted_schedule_has_exact_counts",
                [
                    page.locator("#preview-meals .meal-card").nth(i).locator(".menu-dish").count()
                    for i in range(2)
                ]
                == [1, 2],
            )
            before = page.locator("#preview-meals").inner_text()
            before_cost = page.locator(".preview-budget").inner_text()
            with engine.begin() as cn:
                profile.save(cn, fixture.accounts[0], "budget", {"nganSachTuan": 500001})
            page.locator("#preview-save").click()
            with page.expect_response("**/api/planning/confirm") as response:
                page.locator("#confirm-save").click()
            check(
                "stale_profile_confirm_rejected_by_real_backend",
                response.value.status == 409
                and response.value.json()["error"]["code"] == "STALE_PREVIEW",
            )
            expect(page.locator(".confirm-error")).to_have_text(
                "Hồ sơ hoặc dữ liệu công thức/giá đã thay đổi. Vui lòng tạo lại bản xem trước trước khi xác nhận."
            )
            check(
                "stale_confirm_keeps_preview_and_estimate",
                page.locator("#preview-meals").inner_text() == before
                and page.locator(".preview-budget").inner_text() == before_cost,
            )
            expect(page.locator("#confirm-save")).to_be_enabled()
            check("stale_confirm_creates_no_plan", count_plans() == 0)
            page.locator("#confirm-back").click()
            expect(page.locator("dialog")).to_have_count(0)
            check(
                "stale_confirm_back_preserves_preview",
                page.locator("#preview-meals").inner_text() == before,
            )

            # Restrict only the fixture profile, leaving catalogs untouched: exactly one eligible dish.
            with engine.begin() as cn:
                others = list(
                    cn.execute(
                        sa.select(t("NguyenLieu").c.maNguyenLieu).where(
                            t("NguyenLieu").c.maNguyenLieu != fixture.ids["NguyenLieu"]
                        )
                    ).scalars()
                )
                profile.save(cn, fixture.accounts[0], "budget", {"nganSachTuan": 500000})
                profile.save(cn, fixture.accounts[0], "avoid", {"diUng": others, "khongMuonAn": []})
            page.locator("#preview-edit").click()
            expect(page.locator("#planning-generate")).to_be_visible()
            page.locator(f'[data-meal="{start}:TOI"]').uncheck()
            page.locator("#planning-generate").click()
            expect(page.locator("#preview-save")).to_be_visible()
            before = page.locator("#preview-meals").inner_text()
            before_cost = page.locator(".preview-budget").inner_text()
            with page.expect_response("**/api/planning/alternatives") as response:
                page.locator('[data-swap="0:0"]').click()
            check(
                "real_backend_returns_empty_alternatives",
                response.value.status == 200 and response.value.json()["choices"] == [],
            )
            dialog = page.locator("dialog")
            expect(dialog.locator(".replacement-choices")).to_have_text(
                "Chưa có món thay thế đáp ứng các điều kiện của kế hoạch."
            )
            check("empty_alternatives_shows_explanation", True)
            dialog.get_by_role("button", name="Đóng", exact=True).click()
            expect(dialog).to_have_count(0)
            check(
                "empty_alternatives_keeps_dishes_and_total",
                page.locator("#preview-meals").inner_text() == before
                and page.locator(".preview-budget").inner_text() == before_cost,
            )
            page.locator("#preview-cancel").click()
            expect(page.locator("#menu-create")).to_be_visible()
            check("all_edge_flows_leave_no_confirmed_plan", count_plans() == 0)
            check("no_browser_javascript_errors", not errors)
            completed = True
            browser.close()
    finally:
        try:
            fixture.cleanup()
        finally:
            engine.dispose()
            (ROOT / "docs/04-testing/planning-edge-browser-results.json").write_text(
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
    print(f"{len(checks)} UC3.1 edge browser/API/SQL checks PASS; private fixtures cleaned")


if __name__ == "__main__":
    main()
