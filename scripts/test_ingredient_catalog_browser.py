"""Live UC7 browser workflow and responsive checks; private fixture only."""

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


def check(name, ok):
    checks.append(dict(id=name, passed=bool(ok)))
    assert ok, name


try:
    f.create()
    email = "admin_" + f.email
    aid = auth.register(engine, "UC7 browser fixture", email, f.password)["maTaiKhoan"]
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
        page.get_by_role("link", name="Mở danh mục nguyên liệu").click()
        expect(page.locator("#ingredient-status")).not_to_have_text("Đang tải…")
        check("working admin catalog", page.url.endswith("#/admin/ingredients"))
        page.locator("#ingredient-create").click()
        form = page.locator("#ingredient-editor form")
        form.locator("[name=tenNguyenLieu]").fill(f.tag + " browser")
        form.locator("[name=maNhom]").select_option(str(f.ids["NhomNguyenLieu"]))
        for key in ["maDonViChuan", "maDonViTinhGia"]:
            form.locator("[name=" + key + "]").select_option(str(f.ids["gram"]))
        form.locator("[name=giaThamChieu]").fill("100")
        form.locator("[name=tenNguyenLieu]").fill("   ")
        form.get_by_role("button", name="Lưu nguyên liệu").click()
        check(
            "blank name error uses field Vietnamese message",
            "Vui lòng bổ sung Tên nguyên liệu"
            in form.locator("[name=tenNguyenLieu]").evaluate("e => e.validationMessage"),
        )
        form.locator("[name=tenNguyenLieu]").fill(f.tag + " browser")
        form.locator("[name=giaThamChieu]").fill("0")
        form.get_by_role("button", name="Lưu nguyên liệu").click()
        check(
            "price error follows SRS",
            form.locator("[name=giaThamChieu]").evaluate("e => e.validationMessage")
            == "Vui lòng nhập giá tham chiếu lớn hơn 0",
        )
        form.locator("[name=giaThamChieu]").fill("100")
        page.once("dialog", lambda d: d.dismiss())
        form.get_by_role("button", name="Hủy", exact=True).click()
        expect(form.locator("[name=tenNguyenLieu]")).to_have_value(f.tag + " browser")
        check("cancel dismissed keeps draft", True)
        page.route(
            "**/api/admin/ingredients",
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
        form.get_by_role("button", name="Lưu nguyên liệu").click()
        expect(form.locator("[role=alert]")).to_have_text("Chưa thể lưu thay đổi. Vui lòng thử lại")
        expect(form.locator("[name=tenNguyenLieu]")).to_have_value(f.tag + " browser")
        check("server failure preserves draft", True)
        page.unroute("**/api/admin/ingredients")
        form.get_by_role("button", name="Lưu nguyên liệu").click()
        expect(page.locator("#ingredient-editor form")).to_have_count(0)
        page.locator("#ingredient-search [name=q]").fill(f.tag + " browser")
        page.get_by_role("button", name="Tìm kiếm", exact=True).click()
        expect(page.locator("#ingredient-list h2")).to_have_count(1)
        check("created code visible", "NL" in page.locator("#ingredient-list h2").inner_text())
        page.get_by_role("button", name="Cập nhật", exact=True).click()
        form = page.locator("#ingredient-editor form")
        form.locator("[name=giaThamChieu]").fill("150")
        form.get_by_role("button", name="Lưu nguyên liệu").click()
        expect(page.locator("#ingredient-editor form")).to_have_count(0)
        expect(page.locator("#ingredient-list")).to_contain_text("150")
        check("update live price", True)
        page.once("dialog", lambda d: d.accept())
        page.get_by_role("button", name="Ngừng sử dụng", exact=True).click()
        expect(page.locator("#ingredient-list")).to_contain_text("Ngừng sử dụng")
        expect(page.get_by_role("button", name="Ngừng sử dụng", exact=True)).to_have_count(0)
        check("stop checklist state", True)
        out = Path("docs/04-testing/ingredient-browser")
        out.mkdir(exist_ok=True)
        for width in [360, 390, 430, 768, 1023, 1024, 1280, 1440]:
            page.set_viewport_size(dict(width=width, height=900))
            check(
                "no overflow " + str(width),
                page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            )
            page.screenshot(path=str(out / f"catalog-{width}.png"), full_page=True)
        check("no JS errors", not errors)
        browser.close()
finally:
    with engine.begin() as cn:
        ids = list(
            cn.execute(
                t("NguyenLieu")
                .select()
                .with_only_columns(t("NguyenLieu").c.maNguyenLieu)
                .where(t("NguyenLieu").c.tenNguyenLieu == f.tag + " browser")
            ).scalars()
        )
        for identity in ids:
            cn.execute(
                t("NguyenLieuDonVi").delete().where(t("NguyenLieuDonVi").c.maNguyenLieu == identity)
            )
            cn.execute(t("NguyenLieu").delete().where(t("NguyenLieu").c.maNguyenLieu == identity))
    f.cleanup()
    engine.dispose()
    Path("docs/04-testing/ingredient-catalog-browser-results.json").write_text(
        json.dumps(dict(checks=checks, errors=errors), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
print(f"{len(checks)} checks PASS")
