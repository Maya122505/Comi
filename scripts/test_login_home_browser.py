"""UC1 destinations and actual student home data; isolated private plan fixture."""

import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from menu_fixture import MenuFixture, t
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine
from backend.app.services import profile

engine = development_engine()
f = MenuFixture(engine)
checks = []
errors = []
out = Path("docs/04-testing/login-home-browser")
out.mkdir(exist_ok=True)


def check(name, ok):
    checks.append(dict(id=name, passed=bool(ok)))
    assert ok, name


def login(page):
    page.locator("[name=email]").fill(f.email)
    page.locator("[name=password]").fill(f.password)
    page.get_by_role("button", name="Đăng nhập", exact=True).click()


try:
    f.create()
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()
    monday = today - dt.timedelta(days=today.weekday())
    with engine.begin() as cn:
        cn.execute(
            t("ThucDon")
            .update()
            .where(t("ThucDon").c.maThucDon == f.ids["ThucDon"])
            .values(ngayBatDauTuan=monday)
        )
        cn.execute(
            t("BuaAn").update().where(t("BuaAn").c.maBuaAn.in_(f.meals)).values(ngayAn=today)
        )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport=dict(width=390, height=844))
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        login(page)
        expect(page.locator("#account-email")).to_have_text(f.email)
        check("incomplete remains profile", page.url.endswith("#/profile"))
        page.locator("#logout-button").click()
        expect(page.locator("[name=email]")).to_be_visible()
        with engine.begin() as cn:
            profile.save(cn, f.accounts[0], "budget", {"nganSachTuan": 800000})
            profile.save(cn, f.accounts[0], "tools", {"dungCu": [f.ids["DungCu"]]})
            profile.save(cn, f.accounts[0], "diet", {"cheDoAn": "AN_MAN", "ngayAnChay": []})
        login(page)
        expect(page.locator("#home-budget")).to_contain_text("800.000")
        check("complete routes home", page.url.endswith("#/home"))
        check(
            "authenticated user has no login prompt", not page.locator(".preview-note").is_visible()
        )
        expect(page.locator("#home-today")).to_contain_text("[Test] Món lịch sử")
        check(
            "home uses historical recipe",
            "[Test] Món mới" not in page.locator("#home-today").inner_text(),
        )
        check(
            "profile budget distinct from frozen budget",
            "Hồ sơ" in page.locator("#home-budget-status").inner_text(),
        )
        expect(page.locator("#home-today")).to_contain_text("Không tự nấu theo kế hoạch")
        check("unplanned meal explicit", True)
        page.locator(".main-nav [data-route=profile]").click()
        expect(page.locator("#account-email")).to_have_text(f.email)
        check("complete user can open profile explicitly", True)
        page.route(
            "**/api/profile",
            lambda route: route.fulfill(
                status=503,
                content_type="application/json",
                body='{"error":{"message":"Test profile unavailable"}}',
            ),
        )
        page.locator(".main-nav [data-route=home]").click()
        expect(page.locator("#home-budget")).to_have_text("Chưa tải được ngân sách")
        check(
            "budget error not missing profile",
            "Chưa thiết lập" not in page.locator("#home-budget").inner_text(),
        )
        page.unroute("**/api/profile")
        page.get_by_role("button", name="Thử lại ngân sách").click()
        expect(page.locator("#home-budget")).to_contain_text("800.000")
        check("budget retry recovers", True)
        page.route(
            "**/api/menus/week?**",
            lambda route: route.fulfill(
                status=503,
                content_type="application/json",
                body='{"error":{"message":"Test menu unavailable"}}',
            ),
        )
        page.reload(wait_until="networkidle")
        expect(page.locator("#home-today")).to_contain_text("Chưa thể tải thực đơn hôm nay")
        check(
            "menu failure not empty plan",
            "chưa có thực đơn" not in page.locator("#home-today").inner_text(),
        )
        page.unroute("**/api/menus/week?**")
        page.get_by_role("button", name="Thử lại thực đơn", exact=True).click()
        expect(page.locator("#home-today")).to_contain_text("[Test] Món lịch sử")
        check("menu retry recovers", True)
        for width in [360, 390, 430, 768, 1023, 1024, 1280, 1440]:
            page.set_viewport_size(dict(width=width, height=900))
            check(
                "no overflow " + str(width),
                page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            )
            check("student five nav " + str(width), page.locator(".main-nav a").count() == 5)
            page.screenshot(path=str(out / f"home-{width}.png"), full_page=True)
        # Existing session at application entry uses the destination without asking for credentials.
        page.goto("http://127.0.0.1:8000/", wait_until="networkidle")
        expect(page.locator("#home-budget")).to_contain_text("800.000")
        check("existing session entry home", True)
        page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        page.locator("#logout-button").click()
        expect(page.locator("[name=email]")).to_be_visible()

        def unknown_profile(route):
            response = route.fetch()
            body = response.json()
            body.update(profileComplete=None, profileLoadError=True, destination=None)
            route.fulfill(response=response, json=body)

        page.route("**/api/auth/login", unknown_profile)
        page.route(
            "**/api/profile",
            lambda route: route.fulfill(
                status=503,
                content_type="application/json",
                body='{"error":{"message":"Test profile unavailable"}}',
            ),
        )
        login(page)
        expect(page.locator("#account-email")).to_have_text(f.email)
        expect(page.locator("#auth-message")).to_contain_text("Chưa thể tải thông tin hồ sơ")
        expect(page.locator("#profile-editor [role=alert]")).to_be_visible()
        check("unknown profile remains authenticated with retry", page.url.endswith("#/profile"))
        page.unroute("**/api/auth/login")
        page.unroute("**/api/profile")
        page.locator("#profile-editor").get_by_role("button", name="Thử lại", exact=True).click()
        expect(page.locator("#profile-editor .profile-card")).to_have_count(4)
        check(
            "profile retry without reauthentication",
            page.locator("#account-email").inner_text() == f.email,
        )
        check("no JS errors", not errors)
        browser.close()
finally:
    f.cleanup()
    engine.dispose()
    (out / "results.json").write_text(
        json.dumps(dict(checks=checks, javascriptErrors=errors), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
print(f"{len(checks)} login/home browser checks PASS")
