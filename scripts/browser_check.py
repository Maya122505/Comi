"""Real browser checks of the Phase 2 shell; no business-data mutations."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/04-testing/phase-2-browser"
LABELS = ["Trang chủ", "Thực đơn", "Món ăn", "Đi chợ", "Hồ sơ"]
WIDTHS = [360, 390, 430, 768, 1023, 1024, 1025, 1280, 1440]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--channel", default="msedge")
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    results, errors = [], []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=args.channel, headless=True)
        page = browser.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        for width in WIDTHS:
            page.set_viewport_size({"width": width, "height": 900})
            page.goto(args.url, wait_until="networkidle")
            links = page.locator("nav[aria-label='Điều hướng chính'] a")
            assert links.all_text_contents() == LABELS
            for index, route in enumerate(["home", "menu", "dishes", "shopping", "profile"]):
                links.nth(index).click()
                page.wait_for_url(f"**/#/{route}")
                expect(links.nth(index)).to_have_attribute("aria-current", "page")
                assert page.locator("h1").count() == 1
                assert page.locator("html").evaluate("e => e.scrollWidth <= window.innerWidth")
                geometry = page.evaluate("""() => {
                  const nav = document.querySelector('.main-nav').getBoundingClientRect();
                  const main = document.querySelector('main').getBoundingClientRect();
                  window.scrollTo(0, document.body.scrollHeight);
                  const content = document.querySelector('#page-content').getBoundingClientRect();
                  return {nav: {x:nav.x,y:nav.y,width:nav.width,height:nav.height,bottom:nav.bottom},
                    mainX:main.x, contentBottom:content.bottom, viewport:window.innerHeight};
                }""")
                if width < 1024:
                    assert abs(geometry["nav"]["bottom"] - 900) < 2
                    assert geometry["contentBottom"] <= geometry["nav"]["y"] + 1
                else:
                    assert geometry["nav"]["x"] == 0
                    assert geometry["mainX"] >= geometry["nav"]["width"]
                results.append({"width": width, "route": route, "status": "PASS"})
            page.goto(args.url + "/#/home", wait_until="networkidle")
            expect(links.nth(0)).to_have_attribute("aria-current", "page")
            page.mouse.move(0, 0)
            page.screenshot(path=str(OUTPUT / f"home-{width}.png"), full_page=width >= 1024)

        # Untrusted hash is never interpolated into HTML.
        page.goto(args.url + "/#/<img%20src=x%20onerror=alert(1)>")
        expect(page.get_by_role("heading", name="Không tìm thấy trang")).to_be_visible()
        assert page.locator("#page-content img").count() == 0
        results.append({"test": "unknown-hash-safe", "status": "PASS"})

        page.route("**/api/health", lambda route: route.abort())
        page.reload(wait_until="networkidle")
        assert page.locator("#connection-alert").is_visible()
        page.unroute("**/api/health")
        page.get_by_role("button", name="Thử lại", exact=True).click()
        page.locator("#connection-alert").wait_for(state="hidden")
        results.append({"test": "network-error-and-retry", "status": "PASS"})

        # Long copy, zoom-like large font and touch emulation.
        page.set_viewport_size({"width": 360, "height": 740})
        page.goto(args.url + "/#/profile", wait_until="networkidle")
        page.evaluate("""() => {
          document.documentElement.style.fontSize='24px';
          document.querySelector('.page-heading p:last-child').textContent = 'Nội dung dài để kiểm tra bố cục. '.repeat(30);
        }""")
        assert page.locator("html").evaluate("e => e.scrollWidth <= window.innerWidth")
        results.append({"test": "long-content", "status": "PASS"})
        page.goto(args.url, wait_until="networkidle")
        page.keyboard.press("Tab")
        assert page.locator(":focus").inner_text() == "Đến nội dung chính"
        page.keyboard.press("Enter")
        assert page.locator("#main-content").evaluate("e => e === document.activeElement")
        results.append({"test": "keyboard-skip-link", "status": "PASS"})
        context = browser.new_context(
            viewport={"width": 390, "height": 844},
            is_mobile=True,
            has_touch=True,
            device_scale_factor=2,
        )
        phone = context.new_page()
        phone.goto(args.url, wait_until="networkidle")
        phone.get_by_role("navigation").get_by_role("link", name="Hồ sơ", exact=True).tap()
        expect(phone.get_by_role("heading", name="Hồ sơ ăn uống")).to_be_visible()
        results.append({"test": "mobile-touch", "status": "PASS"})
        context.close()
        browser.close()
    assert not errors, errors
    report = {
        "status": "PASS",
        "browser_channel": args.channel,
        "checks": results,
        "page_errors": errors,
        "count": len(results),
    }
    (OUTPUT / "results.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({"status": report["status"], "count": report["count"]}))


if __name__ == "__main__":
    main()
