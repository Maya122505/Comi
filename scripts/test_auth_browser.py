"""Live-browser two-device auth test against localhost development; no schema changes."""

import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlalchemy as sa
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine
from backend.app.services.auth import ACCOUNT, SESSION

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/04-testing/auth-browser"
OUT.mkdir(parents=True, exist_ok=True)
email = "browser_" + uuid.uuid4().hex[:12] + "@example.invalid"
password = "Browser passphrase for 2026!"
results = []
errors = []
engine = development_engine()


def check(name, ok):
    results.append(dict(id=name, passed=bool(ok)))
    assert ok, name


def fill_login(page):
    page.locator("[name=email]").fill(email)
    page.locator("[name=password]").fill(password)
    page.get_by_role("button", name="Đăng nhập", exact=True).click()
    expect(page.locator("#account-email")).to_have_text(email)


try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        a = browser.new_context(viewport={"width": 390, "height": 844})
        b = browser.new_context(viewport={"width": 1280, "height": 900})
        p = a.new_page()
        q = b.new_page()
        p.on("pageerror", lambda err: errors.append(str(err)))
        q.on("pageerror", lambda err: errors.append(str(err)))
        p.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        expect(p.locator("#auth-form")).to_be_visible()
        for width in (360, 390, 768, 1024, 1280):
            p.set_viewport_size({"width": width, "height": 900})
            check(
                "no_horizontal_overflow_" + str(width),
                p.locator("html").evaluate("e => e.scrollWidth <= innerWidth"),
            )
            check("five_navigation_items_" + str(width), p.locator(".main-nav a").count() == 5)
            position = p.locator(".main-nav").bounding_box()
            check(
                "nav_layout_" + str(width),
                position["y"] > 500 if width < 1024 else position["x"] == 0,
            )
            p.screenshot(path=str(OUT / f"login-{width}.png"), full_page=True)
        p.set_viewport_size({"width": 390, "height": 844})
        p.locator("#toggle-auth").click()
        p.locator("[name=hoTen]").fill("Sinh viên kiểm thử giao diện")
        p.locator("[name=email]").fill(email)
        p.locator("[name=password]").fill(password)
        p.locator("[name=confirmPassword]").fill(password)
        p.locator("#show-password").check()
        check("show_password_works", p.locator("[name=password]").get_attribute("type") == "text")
        p.get_by_role("button", name="Đăng ký", exact=True).click()
        expect(p.get_by_role("button", name="Đăng nhập", exact=True)).to_be_visible()
        check(
            "register_returns_login",
            p.locator("#auth-message").inner_text().startswith("Đăng ký tài khoản thành công"),
        )
        fill_login(p)
        check("device_a_login", p.locator("#logout-button").is_visible())
        expect(p.locator("#account-menu-toggle")).to_be_visible()
        expect(p.locator("#account-popover")).to_be_hidden()
        p.locator("#account-menu-toggle").click()
        expect(p.locator("#account-popover")).to_be_visible()
        expect(p.locator("#account-popover #account-name")).to_have_text("Sinh viên kiểm thử giao diện")
        expect(p.locator("#account-popover #account-email")).to_have_text(email)
        p.keyboard.press("Escape")
        expect(p.locator("#account-popover")).to_be_hidden()
        check("account_avatar_opens_personal_information", True)
        q.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        fill_login(q)
        check("device_b_login", q.locator("#logout-button").is_visible())
        p.reload(wait_until="networkidle")
        expect(p.locator("#account-email")).to_have_text(email)
        check("device_a_persists_after_b_login", True)
        p.screenshot(path=str(OUT / "signed-in-mobile.png"), full_page=True)
        p.locator("#logout-button").click()
        expect(p.locator("#auth-form")).to_be_visible()
        check("logout_a_returns_form", True)
        q.reload(wait_until="networkidle")
        expect(q.locator("#account-email")).to_have_text(email)
        check("logout_a_keeps_b_active", True)
        q.screenshot(path=str(OUT / "other-device-still-signed-in.png"), full_page=True)
        q.locator("#logout-button").click()
        expect(q.locator("#auth-form")).to_be_visible()
        check("logout_b_works", True)
        check("no_javascript_errors", not errors)
        a.close()
        b.close()
        browser.close()
finally:
    with engine.begin() as cn:
        ids = (
            cn.execute(sa.select(ACCOUNT.c.maTaiKhoan).where(ACCOUNT.c.emailChuanHoa == email))
            .scalars()
            .all()
        )
        if ids:
            cn.execute(SESSION.delete().where(SESSION.c.maTaiKhoan.in_(ids)))
            cn.execute(ACCOUNT.delete().where(ACCOUNT.c.maTaiKhoan.in_(ids)))
    engine.dispose()
    data = dict(
        status="PASS" if results and all(r["passed"] for r in results) and not errors else "FAIL",
        count=len(results),
        checks=results,
        errors=errors,
        scope="Live Edge, two independent browser contexts, real development SQL; test account removed",
    )
    (OUT / "results.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps({k: v for k, v in data.items() if k not in ("checks",)}, ensure_ascii=False))
