"""Real development SQL/API/Edge rice flow; exact fixture cleanup, no schema changes."""

import argparse
import json
import socket
import sys
import threading
import time
import uuid
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import uvicorn
    from playwright.sync_api import expect, sync_playwright

    from backend.app.main import create_app
    from backend.app.services import auth, menus, profile
    from scripts.lean_test_support import cleanup_fixture
    from scripts.seed_student_recipe_batch import capture, development_engine, digest

    out = ROOT / "docs/04-testing/rice-side-20261107"
    parser = argparse.ArgumentParser()
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--auto", action="store_true")
    args = parser.parse_args()
    suffix = "-auto" if args.auto else "-final" if args.final else ""
    destination = out / ("delivery" + suffix + ".json")
    assert not destination.exists()
    engine = development_engine()
    with engine.connect() as cn:
        before = {n: digest(v) for n, v in capture(cn).items()}
    tag = "ricedelivery_" + uuid.uuid4().hex
    password = uuid.uuid4().hex + "!Test"
    accounts = []
    errors = []
    checks = []
    server = None

    def check(name, value):
        assert value, name
        checks.append(name)

    try:
        account = auth.register(engine, tag, tag + "@example.invalid", password)["maTaiKhoan"]
        accounts.append(account)
        with engine.begin() as cn:
            profile.save(cn, account, "budget", dict(nganSachTuan=Decimal("1000000"), soNguoiAn=3))
            profile.save(
                cn, account, "tools", {"dungCu": [5, 6, 7, 8, 304, 305, 306, 481, 482, 483]}
            )
            profile.save(cn, account, "diet", {"cheDoAn": "AN_MAN", "ngayAnChay": []})
            start = menus.week_start().isoformat()
        app = create_app()
        app.state.db_engine = engine
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        base = "http://127.0.0.1:" + str(sock.getsockname()[1])
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
        thread = threading.Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
        thread.start()
        deadline = time.monotonic() + 15
        while not server.started:
            assert time.monotonic() < deadline
            time.sleep(0.1)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            check(
                "login",
                context.request.post(
                    base + "/api/auth/login",
                    data={"email": tag + "@example.invalid", "password": password},
                ).ok,
            )
            csrf = context.request.get(base + "/api/auth/me").json()["csrfToken"]
            payload = {
                "start": start,
                "meals": [{"date": start, "loaiBua": "TRUA", "count": 1, "riceTins": "0.5"}],
            }
            check(
                "rice_request_requires_csrf",
                context.request.post(base + "/api/planning/preview", data=payload).status == 403,
            )
            for invalid in ["0", "-1", "NaN", "0.0000001", True]:
                bad = {"start": start, "meals": [dict(payload["meals"][0], riceTins=invalid)]}
                check(
                    "invalid_rice_" + str(invalid),
                    context.request.post(
                        base + "/api/planning/preview",
                        data=bad,
                        headers={"X-CSRF-Token": csrf, "Origin": base},
                    ).status
                    == 422,
                )
            expensive = {
                "start": start,
                "meals": [dict(payload["meals"][0], riceTins="1000", types=["XAO"])],
            }
            check(
                "rice_cannot_exceed_budget",
                context.request.post(
                    base + "/api/planning/preview",
                    data=expensive,
                    headers={"X-CSRF-Token": csrf, "Origin": base},
                ).status
                == 409,
            )
            if args.auto:
                for kind in ["MON_TINH_BOT", "MON_NUOC"]:
                    req = {
                        "start": start,
                        "meals": [dict(payload["meals"][0], types=[kind], riceTins="1")],
                    }
                    res = context.request.post(
                        base + "/api/planning/preview",
                        data=req,
                        headers={"X-CSRF-Token": csrf, "Origin": base},
                    )
                    check("staple_preview_" + kind, res.ok)
                    model = res.json()
                    check(
                        "staple_no_extra_rice_" + kind,
                        model["meals"][0]["rice"] is None
                        and model["meals"][0]["riceSkippedForStaple"],
                    )
                    check(
                        "staple_total_only_main_" + kind,
                        Decimal(model["tongDuToan"])
                        == sum(Decimal(d["chiPhi"]) for d in model["meals"][0]["dishes"]),
                    )
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base + "/#/menu")
            expect(page.locator("#menu-create")).to_be_enabled()
            page.locator("#menu-create").click()
            expect(page.locator("input[data-rice]")).to_have_count(21)
            check("rice_checked_by_default", page.locator("input[data-rice]:checked").count() == 21)
            day = page.locator(".planning-day").first
            meal = day.locator("input[data-meal]").nth(1)
            key = meal.get_attribute("data-meal")
            rice = page.locator('input[data-rice="' + key + '"]')
            meal.check()
            expect(rice).to_be_checked()
            amount = page.locator('input[data-rice-amount="' + key + '"]')
            expect(amount).to_have_value("1")
            amount.fill("")
            expect(meal).to_be_checked()
            page.locator("#planning-generate").click()
            expect(page.locator("#planning-feedback")).to_contain_text("số lon")
            amount = page.locator('input[data-rice-amount="' + key + '"]')
            amount.fill("0,5")
            options = day.locator(".planning-meal").nth(1).locator(".planning-type-options")
            options.locator("summary").click()
            options.locator("select").select_option("XAO")
            for width in [320, 390, 768, 1440]:
                page.set_viewport_size({"width": width, "height": 900})
                check(
                    "config_no_overflow_" + str(width),
                    page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),
                )
                page.screenshot(path=str(out / f"config-{width}{suffix}.png"), full_page=True)
            with page.expect_response(
                lambda r: r.url.endswith("/api/planning/preview") and r.request.method == "POST"
            ) as generated:
                page.locator("#planning-generate").click()
            response = generated.value
            check("preview_success", response.ok)
            model = response.json()
            check("rice_125g_for_three_people", Decimal(model["meals"][0]["rice"]["grams"]) == 125)
            check(
                "one_main_plus_rice",
                len(model["meals"][0]["dishes"]) == 1 and model["meals"][0]["count"] == 1,
            )
            total = Decimal(model["meals"][0]["rice"]["chiPhi"]) + sum(
                Decimal(d["chiPhi"]) for d in model["meals"][0]["dishes"]
            )
            check(
                "preview_daily_total_includes_rice",
                Decimal(model["duToanTheoNgay"][start]) == total,
            )
            for width in [320, 390, 768, 1440]:
                page.set_viewport_size({"width": width, "height": 900})
                expect(page.locator(".preview-rice")).to_contain_text("0,5 lon")
                check(
                    "preview_no_overflow_" + str(width),
                    page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),
                )
                page.screenshot(path=str(out / f"preview-{width}{suffix}.png"), full_page=True)
            page.locator("#preview-edit").click()
            expect(page.locator('input[data-rice="' + key + '"]')).to_be_checked()
            expect(page.locator('input[data-rice-amount="' + key + '"]')).to_have_value("0,5")
            page.locator("#planning-generate").click()
            expect(page.locator("#preview-save")).to_be_visible()
            page.locator("#preview-save").click()
            page.locator("#confirm-save").click()
            expect(page.locator("#menu-message")).to_contain_text("thành công")
            page.reload()
            expect(page.locator("#menu-create")).to_be_hidden()
            saved = context.request.get(base + "/api/menus/week", params={"start": start}).json()
            meal_saved = next(m for d in saved["days"] for m in d["meals"])
            check(
                "persisted_one_main_and_one_rice",
                len(meal_saved["dishes"]) == 2
                and sum(d["isRice"] for d in meal_saved["dishes"]) == 1,
            )
            rice_saved = next(d for d in meal_saved["dishes"] if d["isRice"])
            check("persisted_quantity", Decimal(rice_saved["rice"]["grams"]) == 125)
            recipe = context.request.get(
                base + f"/api/meals/{meal_saved['maBuaAn']}/recipes/{rice_saved['maPhienBan']}"
            ).json()
            check(
                "rice_recipe_frozen_quantity", Decimal(recipe["ingredients"][0]["soLuong"]) == 125
            )
            check("no_javascript_errors", not errors)
            context.close()
            browser.close()
    finally:
        if server:
            server.should_exit = True
            thread.join(timeout=10)
        cleanup_fixture(engine, accounts, {}, tag)
        with engine.connect() as cn:
            after = {n: digest(v) for n, v in capture(cn).items()}
        engine.dispose()
        check("all26hashes_preserved_after_cleanup", before == after)
    destination.write_text(
        json.dumps(
            dict(checks=checks, count=len(checks), javascript_errors=errors, hashes=after), indent=2
        ),
        encoding="utf8",
    )
    print(json.dumps(dict(checks=len(checks), errors=errors, preservation=before == after)))


if __name__ == "__main__":
    main()
