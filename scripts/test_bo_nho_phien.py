"""Kiểm tra cache/phiên bằng SPA thật và API fixture, không truy cập SQL."""

import mimetypes
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

GOC = Path(__file__).resolve().parents[1]

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    page = browser.new_context().new_page()
    counts = Counter()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err) + " " + str(err.stack)))
    people = 1
    authenticated = True
    ttl = 3600
    failure = None

    def handle(route):
        path = urlsplit(route.request.url).path
        if path.startswith("/api/"):
            counts[path] += 1
            global authenticated
            if path == failure:
                return route.fulfill(status=503, json={"error": {"message": "Server unavailable"}})
            if path == "/api/auth/login":
                authenticated = True
            if path == "/api/auth/logout":
                authenticated = False
                return route.fulfill(status=204)
            if not authenticated and path != "/api/health":
                return route.fulfill(status=401, json={"error": {"message": "Expired"}})
            payload = {
                "/api/auth/me": {
                    "account": {
                        "maTaiKhoan": 12,
                        "vaiTro": "SINH_VIEN",
                        "hoTen": "Test",
                        "email": "fixture@example.test",
                    },
                    "expiresAt": (datetime.now(timezone.utc) + timedelta(seconds=ttl)).isoformat(),
                    "csrfToken": "test",
                    "destination": "home",
                },
                "/api/health": {"status": "ok", "database": "not_checked"},
                "/api/profile": {
                    "complete": False,
                    "soNguoiAn": people,
                    "dungCu": [],
                    "diUng": [],
                    "khongMuonAn": [],
                    "ngayAnChay": [],
                },
                "/api/pantry": {"items": []},
                "/api/feedback": {"review": None},
                "/api/notifications": [],
                "/api/favorites": {"favorites": []},
                "/api/menus/week": {"plan": None, "days": []},
                "/api/shopping/week": {"plan": None, "batches": []},
                "/api/catalog/dishes": {"items": [], "total": 0},
            }
            return route.fulfill(
                json=payload.get("/api/auth/me" if path == "/api/auth/login" else path, {})
            )
        file = (GOC / "frontend") / (path.lstrip("/") or "index.html")
        if not file.is_file():
            return route.fulfill(status=404, body="")
        mime = (
            {".js": "application/javascript", ".css": "text/css", ".html": "text/html"}.get(
                file.suffix
            )
            or mimetypes.guess_type(file.name)[0]
            or "application/octet-stream"
        )
        route.fulfill(path=file, content_type=mime)

    page.context.route("**/*", handle)
    page.goto("http://127.0.0.1:8130/#/home", wait_until="networkidle")
    assert counts["/api/auth/me"] == counts["/api/profile"] == counts["/api/notifications"] == 1, (
        counts,
        errors,
        page.locator("body").inner_text(),
    )
    seen = {"home"}
    for screen in ["shopping", "menu", "dishes", "statistics", "profile", "pantry", "settings"] + [
        "shopping",
        "menu",
        "dishes",
        "statistics",
        "profile",
        "pantry",
        "settings",
        "home",
    ]:
        counts.clear()
        page.evaluate('(screen)=>location.hash="/"+screen', screen)
        page.wait_for_function(
            "document.title !== 'Comi - Trang chủ'"
        ) if screen == "shopping" else None
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(180)
        assert counts["/api/auth/me"] == 0 and counts["/api/notifications"] == 0, (screen, counts)
        if screen in seen:
            assert sum(counts.values()) == 0, (screen, counts)
        seen.add(screen)
        print(screen, dict(counts))

    def api(path, method="GET"):
        return page.evaluate(
            """async ([path, method])=>{
            const duongDan = new URL('/js/dung_chung/ket_noi/yeu_cau_api.js', location.href);
            duongDan.search = new URL(document.querySelector('script[type=module]').src).search;
            const api = await import(duongDan.href);
            return api.yeu_cau_du_lieu(path,{method});
        }""",
            [path, method],
        )

    people = 3
    assert api("/profile")["soNguoiAn"] == 1
    api("/favorites/7/toggle", "POST")
    counts.clear()
    api("/favorites")
    assert api("/profile")["soNguoiAn"] == 1
    assert dict(counts) == {"/api/favorites": 1}, counts
    api("/profile/budget", "PUT")
    assert api("/profile")["soNguoiAn"] == 3
    assert counts["/api/profile"] == 1
    people = 4
    assert api("/profile")["soNguoiAn"] == 3
    counts.clear()
    page.reload(wait_until="networkidle")
    assert api("/profile")["soNguoiAn"] == 4
    assert counts["/api/auth/me"] == 1
    page.evaluate('location.hash="/shopping"')
    page.locator("#shopping-week").wait_for()
    failure = "/api/shopping/week"
    page.reload(wait_until="networkidle")
    page.locator("#logout-button").wait_for()
    assert not page.locator("#auth-form").count()
    failure = None
    authenticated = False
    counts.clear()
    page.evaluate('location.hash="/menu"')
    page.locator("#auth-form").wait_for()
    assert counts["/api/auth/me"] == 0
    page.locator("[name=email]").fill("fixture@example.test")
    page.locator("[name=password]").fill("testfixture")
    page.locator("#auth-form button[type=submit]").click()
    page.locator("#logout-button").wait_for()
    assert counts["/api/auth/login"] == 1 and counts["/api/auth/me"] == 0
    tab = page.context.new_page()
    tab.goto("http://127.0.0.1:8130/#/shopping", wait_until="networkidle")
    assert counts["/api/auth/me"] == 1
    tab.locator("#logout-button").click()
    page.locator("#auth-form").wait_for()
    tab.locator("#auth-form").wait_for()
    authenticated = True
    failure = "/api/auth/me"
    page.reload(wait_until="networkidle")
    page.locator("#retry-session").wait_for()
    failure = None
    ttl = 2
    page.locator("#retry-session").click()
    page.locator("#logout-button").wait_for()
    page.locator("#auth-form").wait_for(timeout=7000)
    assert not errors, errors
    browser.close()
    print(
        "PASS: warm routes, reload, new tab, login, remote 401, logout across tabs, 503/retry, idle expiry"
    )
