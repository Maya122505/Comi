"""Role-specific shell regressions on live SQL/auth/UI, private fixtures."""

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
out = Path("docs/04-testing/role-shell-browser")
out.mkdir(parents=True, exist_ok=True)


def check(name, ok):
    checks.append({"id": name, "passed": bool(ok)})
    assert ok, name


def login(page, email):
    page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
    page.locator("[name=email]").fill(email)
    page.locator("[name=password]").fill(f.password)
    page.get_by_role("button", name="Đăng nhập", exact=True).click()


try:
    f.create()
    email = "admin_" + f.email
    identity = auth.register(engine, "Admin shell fixture", email, f.password)["maTaiKhoan"]
    f.accounts.append(identity)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == identity)
            .values(vaiTro=auth.ADMIN)
        )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        ctx = browser.new_context(viewport={"width": 390, "height": 844})
        page = ctx.new_page()
        page.on("pageerror", lambda err: errors.append(str(err)))
        login(page, f.email)
        expect(page.locator("#account-email")).to_have_text(f.email)
        check("student_five_navigation", page.locator(".main-nav a").count() == 5)
        check("student_brand", page.locator(".brand small").inner_text() == "DÀNH CHO SINH VIÊN")
        page.goto("http://127.0.0.1:8000/#/admin/proposals")
        expect(page.locator("#role-denied")).to_be_visible()
        check("student_admin_route_denied", True)
        check(
            "student_backend_still_denied",
            page.request.get("http://127.0.0.1:8000/api/admin/proposals").status == 403,
        )
        page.goto("http://127.0.0.1:8000/#/profile")
        expect(page.locator("#logout-button")).to_be_visible()
        page.locator("#logout-button").click()
        expect(page.locator("[name=email]")).to_be_visible()
        page.locator("[name=email]").fill(email)
        page.locator("[name=password]").fill(f.password)
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        expect(page.locator("#admin-dashboard")).to_be_visible()
        expect(page.locator("#admin-pending-count")).not_to_contain_text("Đang tải")
        check("admin_login_lands_dashboard", page.url.endswith("#/admin"))
        check(
            "admin_no_student_navigation",
            page.locator(
                ".main-nav [data-route=menu],.main-nav [data-route=dishes],.main-nav [data-route=shopping]"
            ).count()
            == 0,
        )
        check("admin_brand", page.locator(".brand small").inner_text() == "QUẢN TRỊ VIÊN")
        check("admin_no_student_hero", page.locator(".hero").count() == 0)
        check("admin_no_student_banner", not page.locator(".preview-note").is_visible())
        check(
            "unfinished_modules_not_fake_links",
            page.locator("#admin-dashboard .admin-module-state").count() == 0
            and page.locator("#admin-dashboard a").count() == 4,
        )
        for width in [360, 390, 430, 768, 1023, 1024, 1280, 1440]:
            page.set_viewport_size({"width": width, "height": 900})
            check(
                "admin_no_overflow_" + str(width),
                page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            )
            check(
                "admin_nav_position_" + str(width),
                page.locator(".main-nav").evaluate("el=>getComputedStyle(el).position")
                == ("fixed" if width >= 1024 else "sticky"),
            )
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=str(out / f"admin-{width}.png"), full_page=True)
        page.goto("http://127.0.0.1:8000/#/home", wait_until="networkidle")
        expect(page.locator("#admin-dashboard")).to_be_visible()
        check("existing_home_bookmark_redirects_admin", page.url.endswith("#/admin"))
        page.goto("http://127.0.0.1:8000/#/menu", wait_until="networkidle")
        expect(page.locator("#admin-dashboard")).to_be_visible()
        check("student_deep_link_not_rendered_for_admin", page.locator("#menus").count() == 0)
        page.locator('.main-nav [data-route="admin/proposals"]').click()
        expect(page.locator("#moderation")).to_be_visible()
        check("moderation_route_available", True)
        page.locator("#admin-account-link").click()
        expect(page.locator("#account-email")).to_have_text(email)
        check(
            "account_page_is_admin_shell",
            page.locator(".page-heading h1").inner_text() == "Tài khoản quản trị",
        )
        page.locator("#shell-logout").click()
        expect(page.locator("[name=email]")).to_be_visible()
        check(
            "header_logout_on_account_clears_admin",
            page.locator(".main-nav a").count() == 5
            and page.locator("#admin-dashboard").count() == 0,
        )
        login(page, email)
        expect(page.locator("#admin-dashboard")).to_be_visible()
        secondctx = browser.new_context()
        second = secondctx.new_page()
        login(second, email)
        expect(second.locator("#admin-dashboard")).to_be_visible()
        page.locator("#shell-logout").click()
        expect(page.locator("[name=email]")).to_be_visible()
        second.reload(wait_until="networkidle")
        expect(second.locator("#admin-dashboard")).to_be_visible()
        check("logout_keeps_other_admin_session", True)
        second.route("**/api/auth/me", lambda route: route.abort())
        second.reload()
        expect(second.locator("#retry-session")).to_be_visible()
        check(
            "session_error_hides_privileged_screen",
            second.locator("#admin-dashboard").count() == 0
            and not second.locator(".main-nav").is_visible(),
        )
        second.unroute("**/api/auth/me")
        second.locator("#retry-session").click()
        expect(second.locator("#admin-dashboard")).to_be_visible()
        check("session_retry_recovers_role", True)
        second.locator("#shell-logout").click()
        expect(second.locator("[name=email]")).to_be_visible()
        check(
            "logout_brand_returns_student",
            second.locator(".brand small").inner_text() == "DÀNH CHO SINH VIÊN",
        )
        check("no_js_errors", not errors)
        secondctx.close()
        ctx.close()
        browser.close()
finally:
    f.cleanup()
    engine.dispose()
    (out / "results.json").write_text(
        json.dumps(
            {
                "checks": checks,
                "javascriptErrors": errors,
                "scope": "Role shell real auth/SQL/browser; fixtures cleaned; no schema changes",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
print(len(checks), "role-shell browser checks PASS")
