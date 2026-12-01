"""Actual SPA in headless Edge with isolated API fixtures; no SQL writes or screenshots."""

import copy
import datetime as dt
import functools
import json
import re
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PROFILE = dict(nganSachTuan="500000", soNguoiAn=1, cheDoAn="AN_MAN",
               dungCu=[dict(maDungCu=1, tenDungCu="Nồi")], ngayAnChay=[],
               ngayKhongAnChay=[], diUng=[], khongMuonAn=[], complete=False)
INGREDIENT = dict(maNguyenLieu="NL1", tenNguyenLieu="Trứng", tenNhom="Trứng và sữa")


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_GET(self):
        try:
            super().do_GET()
        except (ConnectionAbortedError, BrokenPipeError):
            # A context can close while its final static request is in flight.
            pass


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(ROOT / "frontend")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    checks = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            for width in (320, 360, 440, 1440):
                for choice in ("no", "yes", "existing", "failed-save", "failed-load", "normal-pantry", "repeat-edit", "pending-save"):
                    state = dict(profile=copy.deepcopy(PROFILE), pantry=[], fail_save=choice == "failed-save", fail_load=choice == "failed-load")
                    if choice in ("existing", "repeat-edit"):
                        state["pantry"] = [INGREDIENT]
                    if choice == "repeat-edit":
                        state["profile"]["complete"] = True
                    context = browser.new_context(viewport=dict(width=width, height=844))
                    page = context.new_page()
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))

                    def api(route):
                        path = urlsplit(route.request.url).path
                        method = route.request.method
                        data, status = {}, 200
                        if path == "/api/health":
                            data = dict(status="ok", database="not_checked")
                        elif path == "/api/auth/me":
                            data = dict(account=dict(maTaiKhoan=123, hoTen="Fixture", email="fixture@example.invalid", vaiTro="SINH_VIEN"), csrfToken="fixture", destination="profile", profileComplete=state["profile"]["complete"])
                        elif path == "/api/profile":
                            data = state["profile"]
                        elif path.startswith("/api/profile/"):
                            state["profile"].update(route.request.post_data_json)
                            if path.endswith("/diet"):
                                state["profile"]["complete"] = True
                            data = state["profile"]
                        elif path == "/api/catalog/tools":
                            data = PROFILE["dungCu"]
                        elif path == "/api/catalog/ingredients":
                            data = [INGREDIENT]
                        elif path == "/api/pantry":
                            if method == "PUT" and choice == "pending-save" and not state.get("released"):
                                state["held"] = route
                                return
                            if method == "PUT" and state["fail_save"]:
                                status, data = 503, dict(error=dict(message="Không lưu được nguyên liệu thử nghiệm."))
                            elif method == "GET" and state["fail_load"]:
                                status, data = 503, dict(error=dict(message="Không tải được Kho thử nghiệm."))
                            else:
                                if method == "PUT":
                                    assert route.request.post_data_json == {"maNguyenLieu": "NL1"}
                                    state["pantry"] = [INGREDIENT]
                                data = dict(items=state["pantry"])
                        elif path == "/api/menus/week":
                            data = dict(start="2026-12-07", plan=None, days=[])
                        elif path == "/api/calendar/week":
                            start = dt.date(2026, 12, 7)
                            data = dict(start=str(start), end=str(start + dt.timedelta(days=6)), days=[dict(date=str(start + dt.timedelta(days=i)), lunar=None) for i in range(7)])
                        elif path == "/api/notifications":
                            data = dict(items=[])
                        route.fulfill(status=status, content_type="application/json", body=json.dumps(data))

                    context.route("**/api/**", api)
                    target = "pantry" if choice == "normal-pantry" else "profile?quick=1"
                    page.goto(f"http://127.0.0.1:{server.server_port}/#/{target}")
                    if choice != "normal-pantry":
                        expect(page.locator(".quick-tools-list input")).to_be_checked()
                        page.locator("#quick-setup-save").click()
                        if choice == "repeat-edit":
                            expect(page.locator("#floating-next-guide")).to_be_visible()
                            expect(page.locator(".pantry-setup-question")).to_have_count(0)
                            expect(page.locator(".quick-setup-dialog")).to_have_count(0)
                            checks.append([width, choice, "PASS"])
                            context.close()
                            continue
                        expect(page.locator(".pantry-setup-question")).to_be_visible()
                        assert "quick=1" not in page.url
                        assert page.locator(".quick-setup-dialog").count() == 0
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                        assert page.locator(".pantry-setup-question").evaluate("el => { const r = el.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }")
                        if choice == "no":
                            page.locator("[data-setup-no]").click()
                            expect(page).to_have_url(re.compile(r"#/menu\?open=plan$"))
                        else:
                            page.locator("[data-setup-yes]").click()
                            expect(page.locator(".pantry-setup-footer")).to_be_visible()
                            finish = page.get_by_role("button", name="Xong, lập thực đơn", exact=True)
                            if choice == "failed-load":
                                expect(finish).to_be_disabled()
                                expect(page.get_by_text("Không tải được Kho thử nghiệm.", exact=True)).to_be_visible()
                                state["fail_load"] = False
                                page.get_by_role("button", name="Thử tải lại Kho").click()
                            expect(finish).to_be_enabled()
                            if choice != "existing":
                                page.locator("#pantry-catalog-input").fill("Trứng")
                                page.get_by_role("button", name="+ Lưu Trứng", exact=True).click()
                                if choice == "pending-save":
                                    expect(finish).to_be_disabled()
                                    assert "#/pantry?setup=1" in page.url
                                    state["released"] = True
                                    state["pantry"] = [INGREDIENT]
                                    state["held"].fulfill(status=200, content_type="application/json", body=json.dumps(dict(items=state["pantry"])))
                                if choice == "failed-save":
                                    expect(page.get_by_text("Không lưu được nguyên liệu thử nghiệm.", exact=True)).to_be_visible()
                                    assert not state["pantry"]
                                    state["fail_save"] = False
                                    page.get_by_role("button", name="+ Lưu Trứng", exact=True).click()
                            expect(page.locator("#pantry-saved-count")).to_have_text("1")
                            expect(page.locator("#floating-next-guide")).to_have_count(0)
                            expect(finish).to_be_enabled()
                            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                            finish.click()
                            expect(page).to_have_url(re.compile(r"#/menu\?open=plan$"))
                    else:
                        expect(page.locator("#pantry-catalog-input")).to_be_visible()
                        expect(page.locator(".pantry-setup-footer")).to_have_count(0)
                    assert not errors, errors
                    checks.append([width, choice, "PASS"])
                    context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print(json.dumps(dict(cases=checks, count=len(checks), database_writes=0, screenshots=0), ensure_ascii=False))


if __name__ == "__main__":
    main()
