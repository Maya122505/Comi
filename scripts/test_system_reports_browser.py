"""Live report UI, period/error preservation, export download and responsive layout."""

import json
import sys
from pathlib import Path
from zipfile import ZipFile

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
out = Path("docs/04-testing/system-reports-browser")
out.mkdir(exist_ok=True)


def check(name, value):
    checks.append(dict(id=name, passed=bool(value)))
    assert value, name


try:
    f.create()
    email = "admin_" + f.email
    aid = auth.register(engine, "Report browser fixture", email, f.password)["maTaiKhoan"]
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
        page.get_by_role("link", name="Mở báo cáo hệ thống").click()
        expect(page.locator("#report-applied")).to_be_visible()
        check("admin report route", page.url.endswith("#/admin/reports"))
        check("default month", page.locator("[name=first]").input_value().endswith("-01"))
        check("state charts", page.locator("#report-result meter").count() == 4)
        initial_applied = page.locator("#report-applied").inner_text()
        queries = []
        page.on(
            "request",
            lambda req: queries.append(req.url) if "/api/admin/reports?" in req.url else None,
        )
        page.locator("[name=first]").fill("")
        page.get_by_role("button", name="Xem báo cáo").click()
        expect(page.locator("#report-feedback")).to_have_text(
            "Vui lòng chọn đầy đủ khoảng thời gian"
        )
        check(
            "missing date blocks query and preserves applied report",
            not queries and page.locator("#report-applied").inner_text() == initial_applied,
        )
        page.locator("[name=first]").fill("2020-02-02")
        page.locator("[name=last]").fill("2020-01-01")
        page.get_by_role("button", name="Xem báo cáo").click()
        expect(page.locator("#report-feedback")).to_contain_text("Ngày bắt đầu không được sau")
        check("reversed dates block query", not queries)
        page.locator("[name=last]").fill("9999-12-31")
        page.get_by_role("button", name="Xem báo cáo").click()
        expect(page.locator("#report-feedback")).to_contain_text("Ngày kết thúc không được sau")
        check(
            "future date blocks query and keeps displayed period",
            not queries and page.locator("#report-applied").inner_text() == initial_applied,
        )
        page.locator("[name=first]").fill("1901-01-01")
        page.locator("[name=last]").fill("1901-01-02")
        page.get_by_role("button", name="Xem báo cáo").click()
        expect(page.locator("#report-result")).to_contain_text(
            "Chưa có dữ liệu trong khoảng thời gian đã chọn"
        )
        check("empty report explicit", True)
        applied = page.locator("#report-applied").inner_text()
        page.route(
            "**/api/admin/reports?**",
            lambda route: route.fulfill(
                status=503,
                content_type="application/json",
                body='{"error":{"message":"Test unavailable"}}',
            ),
        )
        page.locator("[name=first]").fill("1901-02-01")
        page.locator("[name=last]").fill("1901-02-02")
        page.get_by_role("button", name="Xem báo cáo").click()
        expect(page.locator("#report-feedback")).to_contain_text("Chưa thể tải báo cáo")
        check(
            "failed filter keeps applied period",
            page.locator("#report-applied").inner_text() == applied,
        )
        check(
            "failed filter keeps draft dates",
            page.locator("[name=first]").input_value() == "1901-02-01",
        )
        page.unroute("**/api/admin/reports?**")
        page.route(
            "**/api/admin/reports/export",
            lambda route: route.fulfill(
                status=503,
                content_type="application/json",
                body='{"error":{"message":"Test export unavailable"}}',
            ),
        )
        page.locator("#report-export").click()
        expect(page.locator("#report-feedback")).to_contain_text("Chưa thể xuất báo cáo")
        check("failed export keeps result", page.locator("#report-applied").inner_text() == applied)
        page.unroute("**/api/admin/reports/export")
        with page.expect_download() as pending:
            page.locator("#report-export").click()
        download = pending.value
        check(
            "download uses applied not draft dates",
            download.suggested_filename == "MamPlan-1901-01-01-1901-01-02.xlsx",
        )
        temp = Path(".tmp/report-browser-download.xlsx")
        download.save_as(str(temp))
        with ZipFile(temp) as z:
            check("download is XLSX", z.testzip() is None and "xl/workbook.xml" in z.namelist())
        for width in [360, 390, 430, 768, 1023, 1024, 1280, 1440]:
            page.set_viewport_size(dict(width=width, height=900))
            check(
                "no overflow " + str(width),
                page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            )
            page.screenshot(path=str(out / f"report-{width}.png"), full_page=True)
        check("no javascript errors", not errors)
        browser.close()
finally:
    f.cleanup()
    engine.dispose()
    (out / "results.json").write_text(
        json.dumps(dict(checks=checks, javascriptErrors=errors), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
print(f"{len(checks)} report browser checks PASS")
