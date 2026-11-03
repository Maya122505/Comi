"""Live profile UI CRUD on development; own account cleaned, approved samples retained."""

import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlalchemy as sa
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine
from backend.app.services import auth, profile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/04-testing/profile-browser"
OUT.mkdir(parents=True, exist_ok=True)
email = "profile_browser_" + uuid.uuid4().hex[:10] + "@example.invalid"
password = "Profile browser passphrase2026!"
engine = development_engine()
checks = []
errors = []
completed = False


def check(name, ok):
    checks.append({"id": name, "passed": bool(ok)})
    assert ok, name


try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        page.locator("#toggle-auth").click()
        page.locator("[name=hoTen]").fill("Người thử hồ sơ")
        page.locator("[name=email]").fill(email)
        page.locator("[name=password]").fill(password)
        page.locator("[name=confirmPassword]").fill(password)
        page.get_by_role("button", name="Đăng ký", exact=True).click()
        expect(page.get_by_role("button", name="Đăng nhập", exact=True)).to_be_visible()
        page.locator("[name=email]").fill(email)
        page.locator("[name=password]").fill(password)
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        expect(page.locator("[data-edit=budget]")).to_be_visible()
        check("four_profile_editors", page.locator("[data-edit]").count() == 4)
        page.locator("[data-edit=budget]").click()
        dialog = page.locator("dialog")
        expect(dialog).to_be_visible()
        dialog.locator("[type=submit]").click()
        expect(dialog.locator(".editor-error")).to_contain_text("Vui lòng nhập")
        check("budget_empty_stays_open", dialog.is_visible())
        dialog.locator("input").fill("500.000")
        dialog.get_by_role("button", name="Lưu", exact=True).click()
        expect(dialog).to_have_count(0)
        expect(page.locator("#profile-editor")).to_contain_text("500.000")
        check("budget_saved_real_api", True)
        page.locator("[data-edit=budget]").click()
        dialog = page.locator("dialog")
        dialog.locator("input").fill("900.000")
        dialog.get_by_role("button", name="Hủy", exact=True).click()
        check(
            "cancel_keeps_saved_budget",
            "900.000" not in page.locator("#profile-editor").inner_text(),
        )
        page.route("**/api/catalog/tools", lambda route: route.abort())
        page.locator("[data-edit=tools]").click()
        dialog = page.locator("dialog")
        expect(dialog.get_by_role("button", name="Thử lại", exact=True)).to_be_visible()
        check("catalog_load_failure_retry_available", dialog.locator("[type=submit]").is_disabled())
        page.unroute("**/api/catalog/tools")
        dialog.get_by_role("button", name="Thử lại", exact=True).click()
        dialog = page.locator("dialog")
        expect(dialog.get_by_label("[Mẫu] Nồi", exact=True)).to_be_visible()
        dialog.get_by_role("button", name="Lưu", exact=True).click()
        expect(dialog.locator(".editor-error")).to_contain_text("ít nhất")
        check("tools_empty_stays_open", dialog.is_visible())
        dialog.get_by_label("[Mẫu] Nồi", exact=True).check()
        dialog.get_by_role("button", name="Lưu", exact=True).click()
        expect(page.locator("#profile-editor")).to_contain_text("[Mẫu] Nồi")
        check("tools_save", True)
        page.locator("[data-edit=diet]").click()
        dialog = page.locator("dialog")
        dialog.get_by_label("Ăn chay trường", exact=True).check()
        dialog.get_by_label("Ăn chay linh hoạt", exact=True).check()
        expect(dialog.locator(".calendar-day")).to_have_count(7)
        picker = dialog.locator(".week-picker")
        picker.fill("2026-11-02")
        picker.dispatch_event("change")
        expect(dialog.locator(".calendar-status")).to_contain_text("2026-11-02")
        expect(dialog.locator(".calendar-day small").first).to_contain_text("Âm:")
        dialog.locator(".calendar-day input").first.check()
        picker.fill("2026-11-09")
        picker.dispatch_event("change")
        expect(dialog.locator(".calendar-status")).to_contain_text("2026-11-09")
        dialog.locator(".calendar-day input").first.check()
        picker.fill("2026-11-02")
        picker.dispatch_event("change")
        expect(dialog.locator(".calendar-status")).to_contain_text("2026-11-02")
        expect(dialog.locator(".calendar-day input").first).to_be_checked()
        check("flexible_week_switch_keeps_draft_days", True)
        page.screenshot(path=str(OUT / "flexible-calendar-mobile.png"))
        dialog.get_by_role("button", name="Lưu", exact=True).click()
        expect(page.locator("#profile-editor")).to_contain_text("Ăn chay linh hoạt")
        check("flexible_calendar_saved", True)
        page.locator("[data-edit=diet]").click()
        dialog = page.locator("dialog")
        expect(dialog.locator(".calendar-selected")).to_contain_text("2 ngày")
        check("flexible_dates_reload", True)
        dialog.get_by_label("Ăn chay trường", exact=True).check()
        dialog.get_by_role("button", name="Lưu", exact=True).click()
        expect(page.locator("#profile-editor")).to_contain_text("Ăn chay trường")
        check("diet_nonflex_save", True)
        page.locator("[data-edit=avoid]").click()
        dialog = page.locator("dialog")
        for group in ("diUng", "khongMuonAn"):
            section = dialog.locator(f"[data-group={group}]")
            section.get_by_placeholder("Nhập tên nguyên liệu").fill("Cà")
            section.locator(".ingredient-results").get_by_role(
                "button", name="[Mẫu] Cà chua", exact=True
            ).click()
            expect(section.locator(".ingredient-chip")).to_have_count(1)
        dialog.get_by_role("button", name="Lưu", exact=True).click()
        expect(page.locator("#profile-editor")).to_contain_text("Dị ứng: 1 · Không muốn ăn: 1")
        check("avoid_cross_group_same_ingredient", True)
        page.reload(wait_until="networkidle")
        expect(page.locator("#profile-editor")).to_contain_text("500.000")
        expect(page.locator("#profile-editor")).to_contain_text("Dị ứng: 1 · Không muốn ăn: 1")
        check("profile_persists_reload", True)
        # UC2 save failures: keep the draft, disable actions while pending, then retry.
        failure_messages = {
            "budget": "Chưa thể lưu ngân sách. Vui lòng thử lại.",
            "tools": "Chưa thể cập nhật dụng cụ nấu nướng. Vui lòng thử lại",
            "diet": "Chưa thể cập nhật chế độ ăn. Vui lòng thử lại.",
            "avoid": "Chưa thể cập nhật nguyên liệu cần tránh. Vui lòng thử lại.",
        }
        success_messages = {
            "budget": "Cập nhật ngân sách thành công!",
            "tools": "Cập nhật dụng cụ nấu nướng thành công",
            "diet": "Cập nhật chế độ ăn thành công!",
            "avoid": "Cập nhật nguyên liệu cần tránh thành công!",
        }
        for kind in failure_messages:
            before_profile = page.request.get("http://127.0.0.1:8000/api/profile").json()
            page.locator(f"[data-edit={kind}]").click()
            dialog = page.locator("dialog")
            expect(dialog).to_be_visible()
            if kind == "budget":
                dialog.locator("input").fill("")
                dialog.locator("[type=submit]").click()
                check(
                    "empty_budget_focus_returns_to_input",
                    dialog.locator("input").evaluate("e => document.activeElement === e"),
                )
                dialog.locator("input").fill("0")
                dialog.locator("[type=submit]").click()
                expect(dialog.locator(".editor-error")).to_have_text(
                    "Ngân sách phải là số lớn hơn 0"
                )
                check("invalid_budget_message_matches_srs", True)
                dialog.locator("input").fill("600.000")
            elif kind == "tools":
                expect(dialog.get_by_label("[Mẫu] Nồi", exact=True)).to_be_checked()
            elif kind == "diet":
                dialog.get_by_label("Ăn mặn", exact=True).check()
            else:
                section = dialog.locator("[data-group=diUng]")
                section.get_by_placeholder("Nhập tên nguyên liệu").fill("Cà")
                selected_result = section.locator(".ingredient-results").get_by_role(
                    "button", name="[Mẫu] Cà chua · Đã chọn", exact=True
                )
                expect(selected_result).to_be_disabled()
                check(
                    "selected_ingredient_explicit_label_and_no_duplicate",
                    section.locator(".ingredient-chip").count() == 1,
                )
                section.locator(".ingredient-chip").click()
            draft = dialog.locator("input").evaluate_all(
                "els => els.map(e => ({name:e.name,value:e.value,checked:e.checked}))"
            )
            pending = []
            url = "**/api/profile/" + kind
            page.route(url, lambda route: pending.append(route))
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            expect(dialog.locator(".editor-error")).to_have_text("Đang lưu…")
            check(
                kind + "_save_button_displays_pending",
                dialog.locator("[type=submit]").inner_text() == "Đang lưu…",
            )
            check(
                kind + "_pending_disables_both_actions",
                all(
                    dialog.locator(".editor-actions button").nth(i).is_disabled() for i in range(2)
                ),
            )
            # Wait for the intercepted fetch without sleeping or changing server data.
            page.wait_for_timeout(20) if not pending else None
            assert len(pending) == 1
            pending[0].fulfill(status=503, json={"error": {"message": "Generic fixture failure"}})
            expect(dialog.locator(".editor-error")).to_have_text(failure_messages[kind])
            check(
                kind + "_failure_keeps_dialog_and_draft",
                dialog.is_visible()
                and dialog.locator("input").evaluate_all(
                    "els => els.map(e => ({name:e.name,value:e.value,checked:e.checked}))"
                )
                == draft,
            )
            check(
                kind + "_failure_no_success_or_db_change",
                page.request.get("http://127.0.0.1:8000/api/profile").json() == before_profile,
            )
            expect(dialog.get_by_role("button", name="Lưu", exact=True)).to_be_enabled()
            page.unroute(url)
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            expect(dialog).to_have_count(0)
            expect(page.locator("#profile-feedback")).to_have_text(success_messages[kind])
            check(kind + "_retry_succeeds_with_specific_feedback", True)
        for width in (360, 390, 768, 1024, 1280):
            page.set_viewport_size({"width": width, "height": 900})
            check(
                "no_overflow_" + str(width),
                page.locator("html").evaluate("e=>e.scrollWidth<=innerWidth"),
            )
            page.locator("[data-edit=budget]").click()
            dialog = page.locator("dialog")
            box = dialog.bounding_box()
            check(
                "dialog_fits_" + str(width),
                box["x"] >= 0 and box["x"] + box["width"] <= width and box["height"] <= 900,
            )
            page.screenshot(path=str(OUT / f"budget-{width}.png"))
            dialog.get_by_role("button", name="Hủy", exact=True).click()
        page.screenshot(path=str(OUT / "saved-profile.png"), full_page=True)
        page.locator("#logout-button").click()
        expect(page.locator("#auth-form")).to_be_visible()
        expect(page.locator("[data-edit]")).to_have_count(0)
        check("logout_hides_profile_data", True)
        check("no_js_errors", not errors)
        completed = True
        context.close()
        browser.close()
finally:
    with engine.begin() as cn:
        ids = (
            cn.execute(
                sa.select(auth.ACCOUNT.c.maTaiKhoan).where(auth.ACCOUNT.c.emailChuanHoa == email)
            )
            .scalars()
            .all()
        )
        profiles = (
            cn.execute(
                sa.select(profile.PROFILE.c.maHoSo).where(profile.PROFILE.c.maTaiKhoan.in_(ids))
            )
            .scalars()
            .all()
        )
        for obj in (profile.TOOLS, profile.DAYS, profile.AVOID):
            cn.execute(obj.delete().where(obj.c.maHoSo.in_(profiles)))
        cn.execute(profile.PROFILE.delete().where(profile.PROFILE.c.maTaiKhoan.in_(ids)))
        cn.execute(auth.SESSION.delete().where(auth.SESSION.c.maTaiKhoan.in_(ids)))
        cn.execute(auth.ACCOUNT.delete().where(auth.ACCOUNT.c.maTaiKhoan.in_(ids)))
    engine.dispose()
    data = {
        "status": "PASS" if completed and all(c["passed"] for c in checks) else "FAIL",
        "count": len(checks),
        "checks": checks,
        "errors": errors,
    }
    (OUT / "results.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps({k: v for k, v in data.items() if k != "checks"}))
