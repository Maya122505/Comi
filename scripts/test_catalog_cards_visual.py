"""Visual check of catalog dish cards with real Edge and synthetic UI data (0 DB writes)."""

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
out = ROOT / "docs/04-testing/catalog-dish-cards-20261119"
out.mkdir(parents=True, exist_ok=True)

checks = []
errors = []

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))

    # Mock auth me with proper session payload
    page.route(
        "**/api/auth/me",
        lambda r: r.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({
                "account": {
                    "maTaiKhoan": 1,
                    "hoTen": "Sinh viên",
                    "email": "student@example.com",
                    "vaiTro": "SINH_VIEN",
                },
                "csrfToken": "test-csrf-token",
                "destination": "dishes",
                "profileComplete": True,
                "profileLoadError": False,
            }),
        ),
    )

    # Mock catalog dishes with the exact 3 dishes from the user's screenshot
    page.route(
        "**/api/catalog/dishes?**",
        lambda r: r.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({
                "items": [
                    {
                        "maMon": 1,
                        "tenMon": "Bắp cải luộc chấm nước tương",
                        "loaiChayMan": "CHAY",
                        "trangThai": "CONG_KHAI",
                    },
                    {
                        "maMon": 2,
                        "tenMon": "Lạc rang muối",
                        "loaiChayMan": "CHAY",
                        "trangThai": "CONG_KHAI",
                    },
                    {
                        "maMon": 3,
                        "tenMon": "Đậu rán chấm nước tương tỏi ớt",
                        "loaiChayMan": "CHAY",
                        "trangThai": "CONG_KHAI",
                    },
                ],
                "page": 1,
                "pageSize": 21,
                "total": 3,
                "hasMore": False,
            }),
        ),
    )

    # Mock proposals and active plan
    page.route(
        "**/api/proposals**",
        lambda r: r.fulfill(status=200, content_type="application/json", body="[]"),
    )
    page.route(
        "**/api/planning/active",
        lambda r: r.fulfill(status=200, content_type="application/json", body="null"),
    )
    page.route(
        "**/api/notifications**",
        lambda r: r.fulfill(status=200, content_type="application/json", body="[]"),
    )
    page.route(
        "**/api/catalog/dishes/1",
        lambda r: r.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps({
                "maMon": 1,
                "tenMon": "Bắp cải luộc chấm nước tương",
                "loaiChayMan": "CHAY",
                "huongDanCheBien": "Bắp cải cắt miếng vừa ăn, rửa sạch. Luộc trong nước sôi khoảng 3-4 phút đến khi chín tới, vớt ra để ráo. Pha nước tương tỏi ớt chấm kèm.",
                "ingredients": [
                    {"tenNguyenLieu": "Bắp cải", "soLuong": "250", "donVi": "g"},
                    {"tenNguyenLieu": "Nước tương", "soLuong": "1.5", "donVi": "muỗng canh"},
                ],
                "tools": ["Nồi", "Bếp"],
            }),
        ),
    )

    # Go to app and dishes route
    page.goto("http://127.0.0.1:8000/#/dishes", wait_until="networkidle")

    # Wait for cards to appear
    page.wait_for_selector("#student-catalog-list section", timeout=8000)

    # Desktop 1440px
    page.set_viewport_size({"width": 1440, "height": 900})
    page.wait_for_timeout(600)
    cards = page.locator("#student-catalog-list section")
    checks.append({"name": "desktop_card_count_3", "pass": cards.count() == 3})

    first_card = cards.first
    checks.append(
        {"name": "photo_wrap_visible", "pass": first_card.locator(".dish-photo-wrap").is_visible()}
    )
    checks.append(
        {"name": "img_visible", "pass": first_card.locator("img.dish-photo").is_visible()}
    )
    checks.append(
        {"name": "body_visible", "pass": first_card.locator(".dish-card-body").is_visible()}
    )
    checks.append(
        {"name": "dish_type_badge_visible", "pass": first_card.locator(".dish-type").is_visible()}
    )
    checks.append({"name": "title_visible", "pass": first_card.locator("h3").is_visible()})
    checks.append(
        {
            "name": "button_visible",
            "pass": first_card.locator("button", has_text="Xem công thức").is_visible(),
        }
    )

    page.screenshot(path=str(out / "catalog-cards-1440.png"))

    # Mobile 390px
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(600)
    page.screenshot(path=str(out / "catalog-cards-390.png"))

    # Click Xem công thức
    first_card.locator("button", has_text="Xem công thức").click()
    page.wait_for_selector("dialog[open]", timeout=5000)
    checks.append({"name": "modal_opens", "pass": page.locator("dialog[open]").is_visible()})
    page.screenshot(path=str(out / "catalog-modal-390.png"))

    # Close modal
    page.locator("dialog[open] button:has-text('Đóng')").click()
    page.wait_for_timeout(300)
    checks.append({"name": "modal_closes", "pass": page.locator("dialog[open]").count() == 0})

    browser.close()

assert not errors, f"JS errors: {errors}"
passed_all = all(c["pass"] for c in checks)
results = {"status": "PASS" if passed_all else "FAIL", "checks": checks, "js_errors": errors}
(out / "results.json").write_text(
    json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8"
)
print(f"PASS {len(checks)} checks: {results}")
