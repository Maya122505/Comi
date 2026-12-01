"""Approved student catalog: current/history separation and synchronized favorites."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from menu_fixture import MenuFixture, t
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine
from backend.app.services import auth
from backend.app.services.db_integrity import replace_recipe_version

engine = development_engine()
f = MenuFixture(engine)
checks = []
errors = []
out = Path("docs/04-testing/student-catalog-browser")
out.mkdir(exist_ok=True)
base_url = os.environ.get("MAMPLAN_TEST_BASE_URL", "http://127.0.0.1:8000")


def check(name, value):
    checks.append(dict(id=name, passed=bool(value)))
    assert value, name


try:
    f.create()
    name = f.tag + " Cá kho"
    with engine.begin() as cn:
        replace_recipe_version(
            cn,
            f.ids["MonAn"],
            dict(
                tenMon=name,
                loaiChayMan="MAN",
                huongDanCheBien="Công thức hiện hành cho một người.",
                ngayTao=auth.utcnow(),
            ),
            [dict(maNguyenLieu=f.ids["NguyenLieu"], maDonVi=f.ids["gram"], soLuong=70)],
            [f.ids["DungCu"]],
            ["SANG"],
        )
        for index in range(21):
            dish = cn.execute(
                t("MonAn")
                .insert()
                .values(trangThai="CONG_KHAI", ngayTao=auth.utcnow(), ngayCapNhat=None)
            ).inserted_primary_key[0]
            replace_recipe_version(
                cn,
                dish,
                dict(
                    tenMon=f"{f.tag} món {index:02d}",
                    loaiChayMan="MAN",
                    huongDanCheBien="Công thức kiểm thử.",
                    ngayTao=auth.utcnow(),
                ),
                [dict(maNguyenLieu=f.ids["NguyenLieu"], maDonVi=f.ids["gram"], soLuong=70)],
                [f.ids["DungCu"]],
                ["SANG"],
            )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport=dict(width=390, height=844))
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base_url + "/#/profile", wait_until="networkidle")
        page.locator("[name=email]").fill(f.email)
        page.locator("[name=password]").fill(f.password)
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        expect(page.locator("#account-email")).to_have_text(f.email)
        page.locator(".main-nav [data-route=dishes]").click()
        expect(page.locator("#proposal-open")).to_be_visible()
        check("catalog plus proposals visible", True)
        search = page.locator("#student-catalog-search [name=q]")
        search.fill(f.tag)
        page.get_by_role("button", name="Tìm món", exact=True).click()
        expect(page.locator("#student-catalog-list section")).to_have_count(20)
        expect(page.get_by_role("button", name="Trang sau")).to_be_enabled()
        check("catalog renders at most 20 per page", True)
        page.get_by_role("button", name="Trang sau", exact=True).click()
        expect(page.locator("#student-catalog-list section")).to_have_count(2)
        expect(page.get_by_role("button", name="Trang trước")).to_be_enabled()
        expect(page.get_by_role("button", name="Trang sau")).to_be_disabled()
        check("next page and end boundary", True)
        page.get_by_role("button", name="Trang trước", exact=True).click()
        expect(page.locator("#student-catalog-list section")).to_have_count(20)
        check("previous page", True)
        search.fill(f.tag + " ca kho")
        page.get_by_role("button", name="Tìm món", exact=True).click()
        expect(page.locator("#student-catalog-status")).to_have_text("Không tìm thấy món phù hợp.")
        check("empty search distinct from error", True)
        search.fill(f.tag + " CÁ KHO")
        page.get_by_role("button", name="Tìm món", exact=True).click()
        expect(page.locator("#student-catalog-list h3")).to_have_count(1)
        check("name search works", True)
        card = page.locator("#student-catalog-list section").filter(has_text=name)
        card.get_by_role("button", name="Xem công thức", exact=True).click()
        dialog = page.locator("dialog[open]")
        expect(dialog).to_contain_text("Công thức hiện hành cho một người.")
        check("current recipe detail", True)
        page.route(
            "**/api/dishes/" + str(f.ids["MonAn"]) + "/favorite",
            lambda route: route.fulfill(
                status=503,
                content_type="application/json",
                body='{"error":{"message":"Test favorite unavailable"}}',
            ),
        )
        dialog.get_by_role("button", name="Yêu thích " + name, exact=True).click()
        expect(dialog).to_contain_text("Chưa thể cập nhật món yêu thích.")
        expect(card.locator("[data-catalog-dish]")).to_have_attribute("aria-pressed", "false")
        check("failed favorite preserves previous state", True)
        page.unroute("**/api/dishes/" + str(f.ids["MonAn"]) + "/favorite")
        dialog.get_by_role("button", name="Yêu thích " + name, exact=True).click()
        expect(dialog.get_by_role("button", name="Yêu thích " + name)).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(card.locator("[data-catalog-dish]")).to_have_attribute("aria-pressed", "true")
        check("favorite modal and card synchronized", True)
        dialog.get_by_role("button", name="Đóng", exact=True).click()
        check("close keeps search", search.input_value() == f.tag + " CÁ KHO")
        page.locator(".main-nav [data-route=menu]").click()
        expect(page.locator("#menu-week")).to_be_visible()
        page.locator("#menu-week").fill("2026-11-02")
        page.locator("#menu-week").dispatch_event("change")
        page.locator('#menu-body [data-date="2026-11-02"]').click()
        expect(page.locator("#menu-body [data-dish]")).to_have_count(2)
        expect(page.locator("#menu-body [data-dish]").first).to_have_attribute(
            "aria-pressed", "true"
        )
        check("favorite persists into plan", True)
        page.locator("#menu-body").get_by_role("button", name="Xem công thức").first.click()
        historical = page.locator("dialog[open]")
        expect(historical).to_contain_text("[Test] Món lịch sử")
        expect(historical).to_contain_text("[Test] Chảo cũ")
        check("plan recipe remains historical", True)
        historical.get_by_role("button", name="Đóng", exact=True).click()
        page.locator("#menu-body [data-dish]").first.click()
        expect(page.locator("#menu-body [data-dish]").first).to_have_attribute(
            "aria-pressed", "false"
        )
        expect(page.locator("#menu-body [data-dish]").last).to_have_attribute(
            "aria-pressed", "false"
        )
        check("plan duplicate hearts synchronized", True)
        page.locator(".main-nav [data-route=dishes]").click()
        search = page.locator("#student-catalog-search [name=q]")
        search.fill(f.tag + " CÁ KHO")
        page.get_by_role("button", name="Tìm món", exact=True).click()
        expect(page.locator("#student-catalog-list h3").filter(has_text=name)).to_be_visible()
        card = page.locator("#student-catalog-list section").filter(has_text=name)
        expect(card.locator("[data-catalog-dish]")).to_have_attribute("aria-pressed", "false")
        check("unfavorite returns to catalog", True)
        search.fill(f.tag + " CÁ KHO")
        page.get_by_role("button", name="Tìm món", exact=True).click()
        expect(page.locator("#student-catalog-list h3").filter(has_text=name)).to_be_visible()
        card = page.locator("#student-catalog-list section").filter(has_text=name)
        page.route(
            "**/api/catalog/dishes?**",
            lambda route: route.fulfill(
                status=503,
                content_type="application/json",
                body='{"error":{"message":"Test catalog unavailable"}}',
            ),
        )
        page.get_by_role("button", name="Tìm món", exact=True).click()
        expect(page.locator("#student-catalog-status")).to_contain_text("Chưa thể tải kho món")
        check("error distinct from empty", True)
        page.unroute("**/api/catalog/dishes?**")
        page.get_by_role("button", name="Thử lại kho món", exact=True).click()
        expect(page.locator("#student-catalog-status")).to_contain_text("Trang 1")
        check("catalog retry", True)
        page.route(
            "**/api/catalog/dishes/" + str(f.ids["MonAn"]),
            lambda route: route.fulfill(
                status=503,
                content_type="application/json",
                body='{"error":{"message":"Test recipe unavailable"}}',
            ),
        )
        card.get_by_role("button", name="Xem công thức", exact=True).click()
        dialog = page.locator("dialog[open]")
        expect(dialog.get_by_role("button", name="Thử lại công thức")).to_be_visible()
        page.unroute("**/api/catalog/dishes/" + str(f.ids["MonAn"]))
        dialog.get_by_role("button", name="Thử lại công thức").click()
        expect(dialog).to_contain_text("Công thức hiện hành cho một người.")
        check("recipe retry", True)
        dialog.get_by_role("button", name="Đóng", exact=True).click()
        for width in [320, 360, 375, 390, 430, 768, 1023, 1024, 1280, 1440]:
            page.set_viewport_size(dict(width=width, height=900))
            check(
                "no overflow " + str(width),
                page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            )
            page.screenshot(path=str(out / f"catalog-{width}.png"), full_page=True)
        check("no JS errors", not errors)
        browser.close()
finally:
    f.cleanup()
    engine.dispose()
    (out / "results.json").write_text(
        json.dumps(dict(checks=checks, javascriptErrors=errors), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
print(f"{len(checks)} student catalog browser checks PASS")
