"""Live admin recipe lifecycle with private SQL fixtures and viewport checks."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from menu_fixture import MenuFixture, t
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine
from backend.app.services import auth

engine = development_engine()
f = MenuFixture(engine)
checks = []
errors = []
out = Path("docs/04-testing/dish-catalog-browser")
out.mkdir(exist_ok=True)


def check(name, value):
    checks.append(dict(id=name, passed=bool(value)))
    assert value, name


try:
    f.create()
    email = "admin_" + f.email
    aid = auth.register(engine, "Dish browser fixture", email, f.password)["maTaiKhoan"]
    f.accounts.append(aid)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == aid)
            .values(vaiTro=auth.ADMIN)
        )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport=dict(width=390, height=844))
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        page.locator("[name=email]").fill(email)
        page.locator("[name=password]").fill(f.password)
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        page.get_by_role("link", name="Mở danh mục món ăn").click()
        expect(page.locator("#dish-status")).not_to_have_text("Đang tải…")
        check("working admin dishes navigation", page.url.endswith("#/admin/dishes"))
        page.locator("#dish-create").click()
        form = page.locator("#dish-editor form")
        form.locator("[name=tenMon]").fill(f.tag + " newdish")
        form.get_by_text("Sáng", exact=True).check()
        form.locator('input[type=checkbox][value="' + str(f.ids["DungCu"]) + '"]').check()
        form.locator("[name=ingredient]").select_option(str(f.ids["NguyenLieu"]))
        form.locator("[name=unit]").select_option(str(f.ids["gram"]))
        form.locator("[name=soLuong]").fill("50")
        form.locator("[name=huongDanCheBien]").fill("Nấu chín và dùng nóng.")
        expect(page.locator("#dish-quote")).to_contain_text("Dự toán:")
        check("server quote displayed", True)
        form.get_by_text("Sáng", exact=True).uncheck()
        form.locator('input[type=checkbox][value="' + str(f.ids["DungCu"]) + '"]').uncheck()
        form.get_by_role("button", name="Lưu món ăn").click()
        expect(form.get_by_text("Vui lòng bổ sung bữa ăn phù hợp.", exact=True)).to_be_visible()
        expect(form.get_by_text("Vui lòng bổ sung dụng cụ.", exact=True)).to_be_visible()
        check("required errors at each group", True)
        form.get_by_text("Sáng", exact=True).check()
        form.locator('input[type=checkbox][value="' + str(f.ids["DungCu"]) + '"]').check()
        page.once("dialog", lambda d: d.dismiss())
        form.get_by_role("button", name="Hủy", exact=True).click()
        expect(form.locator("[name=tenMon]")).to_have_value(f.tag + " newdish")
        check("cancel keeps unsaved edits", True)
        page.route(
            "**/api/admin/dishes",
            lambda route: (
                route.fulfill(
                    status=503,
                    content_type="application/json",
                    body='{"error":{"message":"Test unavailable"}}',
                )
                if route.request.method == "POST"
                else route.continue_()
            ),
        )
        form.get_by_role("button", name="Lưu món ăn").click()
        expect(form.locator("#dish-error")).to_have_text("Chưa thể lưu món ăn. Vui lòng thử lại.")
        check("failed save keeps form", True)
        page.unroute("**/api/admin/dishes")
        form.get_by_role("button", name="Lưu món ăn").click()
        expect(page.locator("#dish-editor form")).to_have_count(0)
        page.locator("#dish-search [name=q]").fill(f.tag + " newdish")
        page.get_by_role("button", name="Tìm kiếm", exact=True).click()
        expect(page.locator("#dish-list h2")).to_have_count(1)
        expect(page.locator("#dish-list")).to_contain_text("Phiên bản 1")
        check("create publishes version one", True)
        page.get_by_role("button", name="Chỉnh sửa", exact=True).click()
        form = page.locator("#dish-editor form")
        expect(form.locator("[name=soLuong]")).to_have_value("50.000")
        form.locator("[name=huongDanCheBien]").fill("Công thức được cập nhật, giữ phiên bản cũ.")
        form.get_by_role("button", name="Lưu món ăn").click()
        expect(page.locator("#dish-editor form")).to_have_count(0)
        expect(page.locator("#dish-list")).to_contain_text("Phiên bản 2")
        check("edit publishes new version", True)
        page.once("dialog", lambda d: d.dismiss())
        page.get_by_role("button", name="Ngừng phục vụ", exact=True).click()
        expect(page.get_by_role("button", name="Ngừng phục vụ", exact=True)).to_be_enabled()
        check("cancel stop leaves public", True)
        page.once("dialog", lambda d: d.accept())
        page.get_by_role("button", name="Ngừng phục vụ", exact=True).click()
        expect(page.get_by_role("button", name="Kích hoạt", exact=True)).to_be_visible()
        check("stop preserves visible recipe", True)
        page.once("dialog", lambda d: d.accept())
        page.get_by_role("button", name="Kích hoạt", exact=True).click()
        expect(page.get_by_role("button", name="Ngừng phục vụ", exact=True)).to_be_visible()
        expect(page.locator("#dish-list")).to_contain_text("Phiên bản 2")
        check("activate same version", True)
        page.get_by_role("button", name="Chỉnh sửa", exact=True).click()
        form = page.locator("#dish-editor form")
        for width in [360, 390, 430, 768, 1023, 1024, 1280, 1440]:
            page.set_viewport_size(dict(width=width, height=900))
            check(
                "no form overflow " + str(width),
                page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            )
            page.screenshot(path=str(out / f"editor-{width}.png"), full_page=True)
        check("no JS errors", not errors)
        browser.close()
finally:
    f.cleanup()
    engine.dispose()
    (out / "results.json").write_text(
        json.dumps(dict(checks=checks, javascriptErrors=errors), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
print(f"{len(checks)} dish browser checks PASS")
