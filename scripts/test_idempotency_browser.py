"""Lost response after real commit, reload/frozen retry, explicit new and read status."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlalchemy as sa
from menu_fixture import MenuFixture, t
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine
from backend.app.services import auth

engine = development_engine()
f = MenuFixture(engine)
checks = []
errors = []
sent = []
out = Path("docs/04-testing/idempotency-browser")
out.mkdir(exist_ok=True)


def check(name, ok):
    checks.append(dict(id=name, passed=bool(ok)))
    assert ok, name


def fill(page, suffix):
    page.locator("#proposal-open").click()
    form = page.locator("#proposal-editor form")
    form.locator("[name=tenMon]").fill(f.tag + suffix)
    form.locator("[name=huongDanCheBien]").fill("Frozen recipe instructions.")
    form.locator("[name=buaAn][value=SANG]").check()
    form.locator(f'[name=dungCu][value="{f.ids["DungCu"]}"]').check()
    form.locator("[name=maNguyenLieu]").select_option(str(f.ids["NguyenLieu"]))
    form.locator("[name=soLuong]").fill("50")
    return form


def saved(page):
    return page.evaluate(
        "JSON.parse(sessionStorage.getItem(Object.keys(sessionStorage).find(k=>k.startsWith('mamplan:proposal-attempt:')))||'null')"
    )


def count():
    with engine.connect() as cn:
        return cn.scalar(
            sa.select(sa.func.count())
            .select_from(t("DeXuatMon"))
            .where(t("DeXuatMon").c.maNguoiGui == f.accounts[0])
        )


try:
    f.create()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport=dict(width=390, height=844))
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        page.locator("[name=email]").fill(f.email)
        page.locator("[name=password]").fill(f.password)
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        expect(page.locator("#account-email")).to_have_text(f.email)
        page.locator(".main-nav [data-route=dishes]").click()
        expect(page.locator("#proposal-open")).to_be_visible()
        form = fill(page, " lost response")

        def committed_then_lost(route):
            response = route.fetch()
            assert response.status == 201, response.text()
            sent.append((route.request.post_data_json, response.json()))
            route.abort()

        page.route("**/api/proposals", committed_then_lost)
        form.get_by_role("button", name="Gửi đề xuất", exact=True).click()
        expect(page.get_by_role("button", name="Thử lại yêu cầu vừa gửi")).to_be_enabled()
        check("server committed despite lost response", count() == 1)
        attempt = saved(page)
        check(
            "key and frozen payload persisted",
            attempt["key"] == sent[0][0]["clientRequestId"]
            and attempt["body"]["tenMon"] == f.tag + " lost response",
        )
        identity = sent[0][1]["maDeXuat"]
        page.unroute("**/api/proposals")
        with engine.begin() as cn:
            cn.execute(
                t("DeXuatMon")
                .update()
                .where(t("DeXuatMon").c.maDeXuat == identity)
                .values(trangThaiDuyet="TU_CHOI", lyDoTuChoi="Fixture processed.")
            )
            cn.execute(
                t("NguyenLieu")
                .update()
                .where(t("NguyenLieu").c.maNguyenLieu == f.ids["NguyenLieu"])
                .values(giaThamChieu=None)
            )
        page.reload(wait_until="networkidle")
        expect(page.get_by_role("button", name="Thử lại yêu cầu vừa gửi")).to_be_enabled()
        check("reload preserves same request key", saved(page)["key"] == attempt["key"])
        page.get_by_role("button", name="Thử lại yêu cầu vừa gửi").click()
        expect(page.locator("#proposal-success")).to_contain_text("Trạng thái hiện tại: Từ chối")
        check("replay does not create duplicate", count() == 1)
        check("successful replay clears draft", saved(page) is None)
        form = fill(page, " pending new")
        page.route("**/api/proposals", lambda route: route.abort())
        form.get_by_role("button", name="Gửi đề xuất", exact=True).click()
        expect(page.get_by_role("button", name="Tạo đề xuất mới", exact=True)).to_be_visible()
        pending = saved(page)
        page.once("dialog", lambda d: d.dismiss())
        page.get_by_role("button", name="Tạo đề xuất mới", exact=True).click()
        check("cancel new keeps old request", saved(page)["key"] == pending["key"])
        page.once("dialog", lambda d: d.accept())
        page.get_by_role("button", name="Tạo đề xuất mới", exact=True).click()
        expect(page.locator("#proposal-editor [name=tenMon]")).to_have_value("")
        check("explicit new clears previous attempt", saved(page) is None)
        form = page.locator("#proposal-editor form")
        form.locator("[name=tenMon]").fill(f.tag + " second")
        form.locator("[name=huongDanCheBien]").fill("New request.")
        form.locator("[name=buaAn][value=SANG]").check()
        form.locator(f'[name=dungCu][value="{f.ids["DungCu"]}"]').check()
        form.locator("[name=maNguyenLieu]").select_option(str(f.ids["NguyenLieu"]))
        form.locator("[name=soLuong]").fill("50")
        page.unroute("**/api/proposals")
        form.get_by_role("button", name="Gửi đề xuất", exact=True).click()
        expect(page.locator("#proposal-success")).to_contain_text("Gửi đề xuất món ăn thành công")
        check("explicit new creates separate proposal", count() == 2)
        form = fill(page, " storage failure")
        page.evaluate(
            "() => { window.originalSetItem=Storage.prototype.setItem;Storage.prototype.setItem=function(){throw new DOMException('blocked','SecurityError')}; }"
        )
        form.get_by_role("button", name="Gửi đề xuất", exact=True).click()
        expect(page.locator("#proposal-error")).to_contain_text("Chưa gửi")
        check("storage failure sends nothing", count() == 2)
        page.evaluate("() => { Storage.prototype.setItem=window.originalSetItem; }")
        page.route("**/api/proposals", lambda route: route.abort())
        form.get_by_role("button", name="Gửi đề xuất", exact=True).click()
        expect(page.get_by_role("button", name="Thử lại yêu cầu vừa gửi")).to_be_enabled()
        for width in [360, 390, 430, 768, 1023, 1024, 1280, 1440]:
            page.set_viewport_size(dict(width=width, height=900))
            check(
                "pending UI no overflow " + str(width),
                page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            )
            page.screenshot(path=str(out / f"pending-{width}.png"), full_page=True)
        page.unroute("**/api/proposals")
        page.locator(".main-nav [data-route=profile]").click()
        expect(page.locator("#logout-button")).to_be_visible()
        page.locator("#logout-button").click()
        expect(page.locator("[name=email]")).to_be_visible()
        check("logout clears tab attempts", saved(page) is None)
        with engine.begin() as cn:
            notification = cn.execute(
                t("ThongBao")
                .insert()
                .values(
                    maTaiKhoan=f.accounts[0],
                    maDeXuat=identity,
                    noiDung="[Test] Explicit read.",
                    ngayTao=auth.utcnow(),
                    daDoc=False,
                )
            ).inserted_primary_key[0]
        page.locator("[name=email]").fill(f.email)
        page.locator("[name=password]").fill(f.password)
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        expect(page.locator("#account-email")).to_have_text(f.email)
        page.locator(".main-nav [data-route=home]").click()
        expect(page.get_by_role("button", name="Đánh dấu đã đọc")).to_be_visible()
        with engine.connect() as cn:
            check(
                "opening home does not mark read",
                cn.scalar(
                    sa.select(t("ThongBao").c.daDoc).where(
                        t("ThongBao").c.maThongBao == notification
                    )
                )
                is False,
            )
        page.route("**/api/notifications/*/read", lambda route: route.abort())
        page.get_by_role("button", name="Đánh dấu đã đọc").click()
        expect(page.get_by_role("button", name="Đánh dấu đã đọc")).to_be_enabled()
        check("read error retains unread action", True)
        page.unroute("**/api/notifications/*/read")
        page.get_by_role("button", name="Đánh dấu đã đọc").click()
        expect(page.get_by_role("button", name="Đánh dấu đã đọc")).to_have_count(0)
        expect(page.locator("#home-notifications")).to_contain_text("Đã đọc")
        check("explicit read saved", True)
        page.reload(wait_until="networkidle")
        expect(page.locator("#home-notifications")).to_contain_text("Đã đọc")
        check("read persists after reload", True)
        check("no JS errors", not errors)
        browser.close()
finally:
    f.cleanup()
    engine.dispose()
    (out / "results.json").write_text(
        json.dumps(dict(checks=checks, javascriptErrors=errors), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
print(f"{len(checks)} durable retry/read browser checks PASS")
