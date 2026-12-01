"""Real Edge browser on an isolated rehearsal server and tagged test accounts."""

import argparse
import json
import re
import socket
import sys
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import uvicorn
    from playwright.sync_api import expect, sync_playwright

    from backend.app.main import create_app
    from backend.app.models import metadata
    from backend.app.services import auth
    from scripts.deploy_lean_schema import rehearsal_engine, source_hash
    from scripts.lean_test_support import cleanup_fixture

    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=["rehearsal", "main"], default="rehearsal")
    args = parser.parse_args()
    from backend.app.development_db import development_engine

    engine = development_engine() if args.target == "main" else rehearsal_engine()
    tag = "leanui_" + uuid.uuid4().hex[:8]
    accounts = []
    ids = {}
    checks = []
    errors = []

    def t(name):
        return metadata.tables["dbo." + name]

    def check(name, value=True):
        if not value:
            raise AssertionError(name)
        checks.append({"name": name, "passed": True})

    def check_dialog_sizes(page, name):
        original = page.viewport_size
        dialog = page.locator("dialog[open]")
        expect(dialog).to_be_visible()
        for width in (320, 768, 1440):
            page.set_viewport_size({"width": width, "height": 844})
            check(
                f"responsive_dialog_{name}_{width}",
                dialog.evaluate("""e => {
                    const r = e.getBoundingClientRect();
                    const footer = e.querySelector('.student-dialog-footer').getBoundingClientRect();
                    return r.left >= -1 && r.right <= innerWidth + 1 && r.top >= -1
                        && r.bottom <= innerHeight + 1 && e.scrollWidth <= e.clientWidth + 1
                        && footer.top >= 0 && footer.bottom <= innerHeight + 1;
                }"""),
            )
        page.set_viewport_size(original)

    password = "Temporary browser fixture passphrase!"
    emails = [tag + f"{i}@example.invalid" for i in range(2)]
    for email in emails:
        accounts.append(auth.register(engine, tag, email, password)["maTaiKhoan"])
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == accounts[0])
            .values(vaiTro=auth.ADMIN)
        )
        ids["group"] = cn.execute(
            t("NhomNguyenLieu").insert().values(tenNhom=tag)
        ).inserted_primary_key[0]
        ids["unit"] = cn.execute(
            t("DonVi").insert().values(tenDonVi=tag, kyHieu="g", nhomDoLuong="KHOI_LUONG")
        ).inserted_primary_key[0]
        ids["tool"] = cn.execute(
            t("DungCu").insert().values(tenDungCu=tag, trangThai="DANG_SU_DUNG")
        ).inserted_primary_key[0]
    app = create_app()
    app.state.db_engine = engine
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
    thread = threading.Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started:
        if time.monotonic() > deadline:
            raise RuntimeError("Browser rehearsal server not ready")
        time.sleep(0.1)
    out = ROOT / (
        "docs/04-testing/lean-browser"
        if args.target == "rehearsal"
        else "docs/04-testing/lean-browser-main"
    )
    out.mkdir(parents=True, exist_ok=True)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            adminctx = browser.new_context(viewport={"width": 1440, "height": 1000})
            studentctx = browser.new_context(viewport={"width": 390, "height": 844})
            admin = adminctx.new_page()
            student = studentctx.new_page()
            for page in (admin, student):
                page.on("pageerror", lambda err: errors.append(str(err)))

            def api(ctx, method, path, body=None):
                headers = {}
                if method != "GET":
                    headers["X-CSRF-Token"] = ctx.request.get(base + "/api/auth/me").json()[
                        "csrfToken"
                    ]
                r = ctx.request.fetch(
                    base + "/api" + path, method=method, data=body, headers=headers
                )
                if not r.ok:
                    raise AssertionError((path, r.status, r.text()[:300]))
                return r.json() if r.status != 204 else None

            def login(page, email):
                page.goto(base + "/#/profile")
                page.locator("#auth-form [name=email]").fill(email)
                page.locator("#auth-form [name=password]").fill(password)
                page.locator("#auth-form button[type=submit]").click()
                expect(
                    page.locator("#logout-button")
                ).to_be_visible()

            guestctx = browser.new_context(viewport={"width": 1366, "height": 900})
            guest = guestctx.new_page()
            guest.on("pageerror", lambda err: errors.append(str(err)))
            for width in (320, 360, 375, 390, 430, 768, 1023, 1024, 1280, 1366, 1440, 1920):
                guest.set_viewport_size({"width": width, "height": 900})
                for route in ("home", "profile", "register"):
                    guest.goto(base + "/#/" + route)
                    expect(
                        guest.locator(".guest-hero" if route == "home" else "#auth-form")
                    ).to_be_visible()
                    check(
                        f"guest_no_private_navigation_{route}_{width}",
                        not guest.locator(".main-nav").is_visible()
                        and guest.locator("#home-budget").count() == 0,
                    )
                    check(
                        f"guest_fits_{route}_{width}",
                        guest.evaluate("document.documentElement.scrollWidth<=innerWidth"),
                    )
                    check(
                        f"guest_header_no_overlap_{route}_{width}",
                        guest.locator(".brand").evaluate(
                            "e=>e.getBoundingClientRect().right<=document.querySelector('.guest-header-links').getBoundingClientRect().left"
                        ),
                    )
                    if width in (390, 1366):
                        guest.screenshot(
                            path=str(out / f"guest-{route}-{width}.png"), full_page=True
                        )
            guest.goto(base + "/#/profile")
            form = guest.locator("#auth-form")
            form.locator("[name=email]").fill("guest@example.invalid")
            form.locator("[name=password]").fill(password)
            guest.locator("#show-password").check()
            check(
                "guest_password_toggle",
                form.locator("[name=password]").get_attribute("type") == "text",
            )
            guest.route(
                "**/api/auth/login",
                lambda route: route.fulfill(
                    status=503, json={"error": {"message": "Chưa thể đăng nhập."}}
                ),
            )
            form.locator("button[type=submit]").click()
            expect(guest.locator("#auth-message")).to_contain_text("Chưa thể đăng nhập")
            check(
                "guest_login_failure_preserves_input",
                form.locator("[name=email]").input_value() == "guest@example.invalid"
                and form.locator("[name=password]").input_value() == password
                and form.locator("button[type=submit]").is_enabled(),
            )
            guest.unroute("**/api/auth/login")
            guest.goto(base + "/#/register")
            form = guest.locator("#auth-form")
            form.locator("[name=hoTen]").fill(tag + " guest")
            form.locator("[name=email]").fill(tag + "guest@example.invalid")
            form.locator("[name=password]").fill(password)
            form.locator("[name=confirmPassword]").fill(password + " mismatch")
            form.locator("button[type=submit]").click()
            expect(guest.locator("#auth-message")).to_contain_text("chưa trùng khớp")
            check(
                "guest_confirmation_mismatch_stays_register",
                form.locator("[name=hoTen]").is_visible(),
            )
            form.locator("[name=confirmPassword]").fill(password)
            with guest.expect_response(
                lambda r: r.url.endswith("/api/auth/register") and r.request.method == "POST"
            ) as created:
                form.locator("button[type=submit]").click()
            response = created.value
            check("guest_register_real_api", response.status == 201)
            accounts.append(response.json()["maTaiKhoan"])
            expect(guest.locator("#auth-message")).to_contain_text("Đăng ký tài khoản thành công")
            expect(guest.locator("#auth-form [name=hoTen]")).to_have_count(0)
            guest.locator("#auth-form [name=email]").fill(tag + "guest@example.invalid")
            guest.locator("#auth-form [name=password]").fill(password)
            guest.locator("#auth-form button[type=submit]").click()
            expect(guest.locator("#profile-editor")).to_be_visible()
            check(
                "guest_register_login_destination",
                guest.locator("body").get_attribute("data-role") == "student"
                and guest.locator(".main-nav").is_visible(),
            )
            guest.locator("#logout-button").click()
            expect(guest.locator("#auth-form")).to_be_visible()
            check(
                "guest_logout_returns_clean_auth",
                guest.locator(".guest-auth-layout").is_visible()
                and not guest.locator(".main-nav").is_visible(),
            )
            guestctx.close()

            login(admin, emails[0])
            expect(admin.locator("#admin-dashboard")).to_be_visible()
            check("admin_shell")
            admin.goto(base + "/#/admin/ingredients")
            expect(admin.locator("#ingredient-list section").first).to_be_visible()
            pager = admin.locator("#ingredient-list + .admin-pagination")
            if pager.get_by_role("button", name="Trang sau", exact=True).count():
                first_page_name = admin.locator("#ingredient-list h2").first.inner_text()
                pager.get_by_role("button", name="Trang sau", exact=True).click()
                check(
                    "admin_ingredient_paging_changes_rows",
                    admin.locator("#ingredient-list h2").first.inner_text() != first_page_name,
                )
                pager.get_by_role("button", name="Trang trước", exact=True).click()
                check(
                    "admin_ingredient_paging_returns_first",
                    admin.locator("#ingredient-list h2").first.inner_text() == first_page_name,
                )
            admin.locator("#ingredient-create").click()
            form = admin.locator("#ingredient-editor form")
            form.locator("[name=tenNguyenLieu]").fill(tag + " RAU")
            form.locator("[name=maNhom]").select_option(str(ids["group"]))
            for field in ("maDonViChuan", "maDonViTinhGia"):
                form.locator("[name=" + field + "]").select_option(str(ids["unit"]))
            form.locator("[name=giaThamChieu]").fill("100")
            form.locator("button.auth-primary").click()
            expect(admin.locator(".admin-toast")).to_contain_text(
                "Thêm nguyên liệu thành công"
            )
            ing = api(adminctx, "GET", "/admin/ingredients?q=" + tag)[0]
            ids["ing"] = ing["maNguyenLieu"]
            check("admin_create_NL_key", ids["ing"].startswith("NL"))
            admin.goto(base + "/#/admin/dishes")
            admin.locator("#dish-create").click()
            form = admin.locator("#dish-editor form")
            form.locator("[name=tenMon]").fill(tag + " món")
            form.get_by_label("Tên dụng cụ mới", exact=True).fill(tag + " dụng cụ thêm")
            form.get_by_role("button", name="Thêm dụng cụ", exact=True).click()
            expect(
                form.get_by_role("status").filter(has_text="Đã thêm dụng cụ và chọn cho món này.")
            ).to_be_visible()
            extra = (
                form.locator("label.shopping-check")
                .filter(has_text=tag + " dụng cụ thêm")
                .locator("input")
            )
            ids["tool_extra"] = int(extra.input_value())
            expect(extra).to_be_checked()
            expect(form.locator("[name=tenMon]")).to_have_value(tag + " món")
            extra.uncheck()
            check("admin_add_tool_preserves_recipe")
            form.locator("[name=loaiChayMan]").select_option("CHAY")
            form.locator("[name=loaiMon]").select_option("CANH")
            form.locator("input[type=checkbox][value=TRUA]").check()
            form.locator("input[type=checkbox][value=SANG]").check()
            form.locator("input[type=checkbox][value=TOI]").check()
            form.locator(f'input[type=checkbox][value="{ids["tool"]}"]').check()
            form.locator("select[name=ingredient]").select_option(ids["ing"])
            form.locator("select[name=unit]").select_option(str(ids["unit"]))
            form.locator("[name=soLuong]").fill("2")
            form.locator("[name=huongDanCheBien]").fill("Rửa sạch và nấu chín.")
            form.get_by_role("button", name="Lưu món ăn", exact=True).click()
            expect(admin.locator(".admin-toast")).to_contain_text("Thêm món ăn thành công")
            check("admin_recipe_string_ingredient_key")
            admin.locator("#dish-search [name=q]").fill(tag)
            admin.locator("#dish-search button").click()
            expect(admin.locator("#dish-list section")).to_have_count(1)
            admin.locator("#dish-list").get_by_role(
                "button", name="Ngừng phục vụ", exact=True
            ).click()
            expect(admin.locator("dialog[open]")).to_contain_text("thực đơn đã xác nhận")
            admin.locator("dialog[open]").get_by_role("button", name="Quay lại", exact=True).click()
            expect(admin.locator("dialog[open]")).to_have_count(0)
            check(
                "admin_cancel_stop_preserves_public",
                api(adminctx, "GET", "/admin/dishes?q=" + tag)[0]["trangThai"] == "CONG_KHAI",
            )
            for width in (320, 768, 1440):
                admin.set_viewport_size({"width": width, "height": 900})
                admin.locator("#dish-list").get_by_role(
                    "button", name="Chỉnh sửa", exact=True
                ).click()
                expect(admin.locator("#dish-editor form [name=tenMon]")).to_have_value(tag + " món")
                admin.screenshot(path=str(out / f"admin-dish-editor-{width}.png"), full_page=True)
                check(
                    f"admin_edit_form_fits_{width}",
                    admin.evaluate("document.documentElement.scrollWidth<=innerWidth"),
                )
                admin.locator("#dish-editor [name=tenMon]").fill(tag + " chưa lưu")
                admin.locator("#dish-editor").get_by_role("button", name="Hủy", exact=True).click()
                modal = admin.locator("dialog[open]")
                expect(modal).to_contain_text("Bỏ các thay đổi")
                check(
                    f"admin_confirm_fits_{width}",
                    modal.evaluate(
                        "e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight&&e.scrollWidth<=e.clientWidth}"
                    ),
                )
                admin.screenshot(path=str(out / f"admin-confirm-{width}.png"))
                modal.get_by_role("button", name="Xác nhận", exact=True).click()
                expect(admin.locator("#dish-editor form")).to_have_count(0)
            admin.set_viewport_size({"width": 1440, "height": 1000})

            admin.locator("#dish-list").get_by_role(
                "button", name="Ngừng phục vụ", exact=True
            ).click()
            admin.locator("dialog[open]").get_by_role("button", name="Xác nhận", exact=True).click()
            expect(
                admin.locator("#dish-list").get_by_role("button", name="Kích hoạt", exact=True)
            ).to_be_visible()
            check(
                "admin_stop_public_dish",
                api(adminctx, "GET", "/admin/dishes?q=" + tag)[0]["trangThai"] == "NGUNG_PHUC_VU",
            )
            admin.locator("#dish-list").get_by_role("button", name="Kích hoạt", exact=True).click()
            admin.locator("dialog[open]").get_by_role("button", name="Xác nhận", exact=True).click()
            expect(
                admin.locator("#dish-list").get_by_role("button", name="Ngừng phục vụ", exact=True)
            ).to_be_visible()
            check(
                "admin_reactivate_dish",
                api(adminctx, "GET", "/admin/dishes?q=" + tag)[0]["trangThai"] == "CONG_KHAI",
            )
            admin.locator("#dish-list").get_by_role(
                "button", name="Ngừng phục vụ", exact=True
            ).click()
            admin.goto(base + "/#/admin")
            expect(admin.locator("dialog[open]")).to_have_count(0)
            check(
                "admin_route_cancels_confirmation",
                api(adminctx, "GET", "/admin/dishes?q=" + tag)[0]["trangThai"] == "CONG_KHAI",
            )
            dish = dict(
                tenMon=tag + " món hai",
                loaiChayMan="CHAY",
                loaiMon="KHO",
                huongDanCheBien="Nấu chín.",
                buaAn=["SANG", "TRUA", "TOI"],
                dungCu=[ids["tool"]],
                ingredients=[{"maNguyenLieu": ids["ing"], "maDonVi": ids["unit"], "soLuong": "3"}],
            )
            api(adminctx, "POST", "/admin/dishes", dish)
            login(student, emails[1])
            expect(student.locator("#profile-editor")).to_be_visible()
            check("student_login")
            student.locator('[data-edit="budget"]').click()
            expect(student.locator("dialog[open] input[name=nganSachTuan]")).to_be_visible()
            student.locator("dialog[open] input[name=nganSachTuan]").fill("500.000")
            expect(student.locator("dialog[open] .auth-copy")).to_contain_text("71.428")
            check("budget_live_daily_floor_hint")
            student.locator("dialog[open] input[name=soNguoiAn]").fill("3")
            expect(student.locator("dialog[open] .auth-copy")).to_contain_text("3 khẩu phần")
            check("budget_people_hint_total_not_per_person")

            check(
                "compact_profile_dialog_fits",
                student.locator("dialog[open]").evaluate("e=>e.scrollWidth<=e.clientWidth"),
            )
            student.screenshot(path=str(out / "profile-budget-dialog-390.png"))
            student.locator("dialog[open]").get_by_role("button", name="Hủy", exact=True).click()
            student.locator('[data-edit="diet"]').click()
            lunar_modal = student.locator("dialog[open]")
            lunar_modal.locator('input[value="CHAY_LINH_HOAT"]').check()
            lunar_modal.locator(".week-picker").fill("2024-02-19")
            lunar_modal.locator(".week-picker").dispatch_event("change")
            lunar_day = lunar_modal.locator('.calendar-day input[value="2024-02-24"]')
            expect(lunar_day).to_be_checked()
            check("lunar_default_15_checked")
            lunar_day.uncheck()
            lunar_modal.locator(".week-picker").fill("2024-03-18")
            lunar_modal.locator(".week-picker").dispatch_event("change")
            expect(lunar_modal.locator('.calendar-day input[value="2024-03-24"]')).to_be_checked()
            check("lunar_next_month_default_unaffected")
            lunar_modal.locator(".week-picker").fill("2024-02-19")
            lunar_modal.locator(".week-picker").dispatch_event("change")
            expect(
                lunar_modal.locator('.calendar-day input[value="2024-02-24"]')
            ).not_to_be_checked()
            check("lunar_unsaved_uncheck_survives_week_switch")
            lunar_modal.get_by_role("button", name="Lưu", exact=True).click()
            expect(student.locator("dialog[open]")).to_have_count(0)
            student.reload()
            student.locator('[data-edit="diet"]').click()
            lunar_modal = student.locator("dialog[open]")
            lunar_modal.locator(".week-picker").fill("2024-02-19")
            lunar_modal.locator(".week-picker").dispatch_event("change")
            expect(
                lunar_modal.locator('.calendar-day input[value="2024-02-24"]')
            ).not_to_be_checked()
            check("lunar_saved_uncheck_persists_reload")
            lunar_modal.get_by_role("button", name="Hủy", exact=True).click()
            student.locator('[data-edit="budget"]').click()
            student.locator("dialog[open] [name=nganSachTuan]").fill("1.500.000")
            student.locator("dialog[open] [name=soNguoiAn]").fill("3")
            student.locator("dialog[open]").get_by_role("button", name="Lưu", exact=True).click()
            expect(student.locator("dialog[open]")).to_have_count(0)
            toast = student.locator("#profile-feedback")
            expect(toast).to_contain_text("Cấu hình ngân sách thành công!")
            for toast_width in (320, 390, 768, 1440):
                student.set_viewport_size({"width": toast_width, "height": 844})
                check(
                    "profile_toast_bottom_right_" + str(toast_width),
                    toast.evaluate(
                        "e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return s.position==='fixed' && r.left>=0 && r.right<=innerWidth && innerWidth-r.right<=24 && r.top>=0 && r.bottom<innerHeight && (innerWidth>=1024 ? innerHeight-r.bottom===24 : r.bottom<=document.querySelector('.main-nav').getBoundingClientRect().top) && s.backgroundColor==='rgb(237, 249, 240)'}"
                    ),
                )
            student.screenshot(path=str(out / "profile-toast-1440.png"))
            toast.get_by_role("button", name="Đóng thông báo").click()
            expect(toast).to_be_hidden()
            check("profile_toast_dismiss")
            student.reload()
            student.locator('[data-edit="budget"]').click()
            expect(student.locator("dialog[open] [name=soNguoiAn]")).to_have_value("3")
            check("budget_people_saved_reload")
            student.locator("dialog[open]").get_by_role("button", name="Hủy", exact=True).click()
            for width in (320, 768, 1440):
                student.set_viewport_size({"width": width, "height": 844})
                for kind in ("budget", "tools", "diet", "avoid"):
                    student.locator(f'[data-edit="{kind}"]').click()
                    modal = student.locator("dialog[open]")
                    expect(modal.locator(".student-dialog-header")).to_be_visible()
                    expect(modal.locator(".student-dialog-footer")).to_be_visible()
                    check(
                        f"dialog_frame_{kind}_{width}",
                        modal.evaluate(
                            "e=>{const r=e.getBoundingClientRect(),f=e.querySelector('.student-dialog-footer').getBoundingClientRect();return Math.abs((r.left+r.right)/2-innerWidth/2)<2&&r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight&&f.bottom<=innerHeight&&e.scrollWidth<=e.clientWidth}"
                        ),
                    )
                    if kind == "diet":
                        modal.locator('input[value="CHAY_LINH_HOAT"]').check()
                        expect(modal.locator(".calendar-days label")).to_have_count(7)
                        modal.locator(".student-dialog-body").evaluate(
                            "e=>e.scrollTop=e.scrollHeight"
                        )
                        check(
                            f"dialog_calendar_footer_{width}",
                            modal.locator(".student-dialog-footer").evaluate(
                                "e=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight}"
                            ),
                        )
                    student.screenshot(path=str(out / f"dialog-{kind}-{width}.png"))
                    modal.get_by_role("button", name="Đóng cửa sổ", exact=True).click()
                    expect(student.locator("dialog[open]")).to_have_count(0)
                check(
                    f"dialog_return_focus_{width}",
                    student.locator('[data-edit="avoid"]').evaluate(
                        "e=>document.activeElement===e"
                    ),
                )
            student.set_viewport_size({"width": 390, "height": 844})
            student.locator("#notifications-toggle").click()
            expect(student.locator("#notifications-panel")).to_contain_text("Bạn chưa có thông báo")
            check(
                "header_notification_empty", not student.locator(".notification-badge").is_visible()
            )
            student.keyboard.press("Escape")
            api(studentctx, "PUT", "/profile/budget", {"nganSachTuan": "1000000"})
            api(studentctx, "PUT", "/profile/tools", {"dungCu": [ids["tool"]]})
            api(studentctx, "PUT", "/profile/diet", {"cheDoAn": "CHAY_TRUONG", "ngayAnChay": []})
            student.goto(base + "/#/menu")
            student.locator("#menu-create").click()
            expect(student.locator("#planning-days input[type=number]")).to_have_count(21)
            expect(student.locator("input[data-rice]:checked")).to_have_count(21)
            student.locator("input[data-rice]").evaluate_all(
                "boxes=>boxes.forEach(box=>{box.checked=false;box.dispatchEvent(new Event('change'));})"
            )
            for planning_width in [320, 390, 768, 1024, 1280, 1366, 1440, 1920]:
                student.set_viewport_size({"width": planning_width, "height": 900})
                check(
                    "planning_grid_no_overflow_" + str(planning_width),
                    student.evaluate("document.documentElement.scrollWidth<=innerWidth"),
                )
                check(
                    "planning_grid_21_counts_" + str(planning_width),
                    student.locator("#planning-days input[type=number]").count() == 21,
                )
                check(
                    "planning_one_day_view_" + str(planning_width),
                    student.locator("[data-config-day]").count() == 7
                    and student.locator("#planning-days > section:visible").count() == 1,
                )
                student.screenshot(
                    path=str(out / f"planning-config-{planning_width}.png"), full_page=True
                )
            student.set_viewport_size({"width": 390, "height": 844})
            quick_day = student.locator(".planning-day").first
            quick_counts = quick_day.locator("input[type=number]")
            quick_counts.nth(1).fill("2")
            quick_day.locator(".planning-select-day").click()
            expect(quick_day.locator("input[data-meal]:checked")).to_have_count(3)
            check("quick_day_preserves_counts", quick_counts.nth(1).input_value() == "2")
            quick_day.locator("input[data-meal]").first.uncheck()
            expect(quick_day.locator(".planning-select-day")).to_have_attribute(
                "aria-pressed", "false"
            )
            quick_day.locator(".planning-select-day").click()
            expect(quick_day.locator("input[data-meal]:checked")).to_have_count(3)
            quick_day.locator(".planning-select-day").click()
            expect(quick_day.locator("input[data-meal]:checked")).to_have_count(0)
            check("quick_day_toggle_and_partial_selection")
            first = student.locator("#planning-days input[data-meal]").nth(1)
            key = first.get_attribute("data-meal")
            count_input = student.locator(f'[data-count="{key}"]')
            expect(count_input).to_be_enabled()
            count_input.fill("2")
            student.locator("#planning-generate").click()
            expect(student.locator("#planning-feedback")).to_contain_text("chưa chọn bữa nào")
            check("count_edit_without_selecting_does_not_select_meal", not first.is_checked())
            first.check()
            first.uncheck()
            expect(count_input).to_be_enabled()
            check("count_keeps_value_after_uncheck", count_input.input_value() == "2")
            first.check()
            for invalid in ("", "0", "1.5"):
                count_input.fill(invalid)
                student.locator("#planning-generate").click()
                expect(student.locator("#planning-feedback")).to_contain_text("số nguyên từ 1")
                check(
                    "selected_invalid_count_rejected_" + (invalid or "empty"),
                    count_input.input_value() == invalid,
                )
            count_input.fill("2")
            other_box = student.locator("#planning-days input[data-meal]").first
            other_key = other_box.get_attribute("data-meal")
            student.locator(f'[data-count="{other_key}"]').fill("0")
            for width in (390, 1366):
                student.set_viewport_size({"width": width, "height": 900})
                count_input.fill("3")
                count_input.fill("2")
                check(
                    f"count_editable_{width}",
                    count_input.input_value() == "2"
                    and student.evaluate("document.documentElement.scrollWidth<=innerWidth"),
                )
            type_row = first.locator("xpath=../..")
            type_row.locator("summary").click()
            type_row.locator("select").nth(0).select_option("CANH")
            type_row.locator("select").nth(1).select_option("KHO")
            check("optional_type_controls_visible", type_row.locator("select").count() == 2)
            with student.expect_request(
                lambda r: r.url.endswith("/api/planning/preview") and r.method == "POST"
            ) as sent:
                student.locator("#planning-generate").click()
            payload = sent.value.post_data_json
            check("requested_types_sent", payload["meals"][0]["types"] == ["CANH", "KHO"])
            expect(student.locator("#preview-meals strong").first).to_be_visible()
            check(
                "only_selected_meal_count_sent",
                len(payload["meals"]) == 1 and payload["meals"][0]["count"] == 2,
            )
            student.locator("#preview-edit").click()
            expect(count_input).to_have_value("2")
            check(
                "count_preview_back_preserves_values",
                not other_box.is_checked()
                and student.locator(f'[data-count="{other_key}"]').input_value() == "0",
            )
            student.locator(f'[data-count="{other_key}"]').fill("1")
            student.set_viewport_size({"width": 390, "height": 844})
            student.screenshot(path=str(out / "planning-editable-count-390.png"), full_page=True)
            first.check()
            for meal_box in student.locator("#planning-days input[data-meal]").all():
                date = meal_box.get_attribute("data-meal").split(":")[0]
                student.locator(f'[data-config-day="{date}"]').click()
                meal_box.check()
            student.locator("[data-config-day]").first.click()
            student.locator(f'[data-count="{key}"]').fill("2")
            student.locator("#planning-generate").click()
            expect(student.locator("#preview-meals strong").first).to_be_visible()
            expect(student.locator("[data-preview-date]")).to_have_count(7)
            expect(student.locator("#preview-meals .preview-meal")).to_have_count(3)
            check("preview_metrics_labeled", student.locator(".preview-budget dt").count() == 3)
            second_preview_day = student.locator("[data-preview-date]").nth(1)
            second_date = second_preview_day.get_attribute("data-preview-date")
            second_preview_day.click()
            expect(student.locator("#preview-meals [data-swap]").first).to_have_attribute(
                "data-swap", "3:0"
            )
            check("preview_day_uses_original_meal_index")
            old_name = student.locator("#preview-meals strong").first.inner_text()
            student.locator("#preview-meals [data-swap]").first.click()
            check_dialog_sizes(student, "swap")
            student.locator("dialog[open] .replacement-choices button").first.click()
            expect(student.locator("dialog[open]")).to_have_count(0)
            expect(student.locator(f'[data-preview-date="{second_date}"]')).to_have_attribute(
                "aria-pressed", "true"
            )
            check(
                "preview_swap_keeps_day_and_changes_recipe",
                student.locator("#preview-meals strong").first.inner_text() != old_name,
            )
            student.locator("[data-preview-date]").first.click()
            expect(student.locator("#preview-meals .preview-dish")).to_have_count(4)
            for preview_width in [320, 390, 768, 1024, 1280, 1366, 1440, 1920]:
                student.set_viewport_size({"width": preview_width, "height": 900})
                check(
                    "preview_no_overflow_" + str(preview_width),
                    student.evaluate("document.documentElement.scrollWidth<=innerWidth"),
                )
                check(
                    "preview_three_meals_" + str(preview_width),
                    student.locator("#preview-meals .preview-meal").count() == 3,
                )
                student.screenshot(
                    path=str(out / f"planning-preview-{preview_width}.png"), full_page=True
                )
            student.set_viewport_size({"width": 390, "height": 844})
            student.locator("#preview-save").click()
            check_dialog_sizes(student, "confirm_plan")
            student.locator("dialog[open]").get_by_role(
                "button", name="Xác nhận", exact=True
            ).click()
            expect(student.locator("#menu-message")).to_contain_text("Lưu thực đơn tuần thành công")
            check("browser_generate_confirm_two_dishes")
            student.locator('[data-tab="week"]').click()
            student.get_by_role("button", name="Xem công thức", exact=False).first.click()
            expect(student.locator("dialog[open] .recipe-body")).to_contain_text("chín")
            check_dialog_sizes(student, "historical_recipe")
            check(
                "compact_recipe_dialog_fits",
                student.locator("dialog[open]").evaluate("e=>e.scrollWidth<=e.clientWidth"),
            )
            student.screenshot(path=str(out / "historical-recipe-dialog-390.png"))
            student.locator("dialog[open]").get_by_role("button", name="Đóng", exact=True).click()
            check("browser_composite_recipe")
            multi = student.locator(".meal-card").nth(1)
            expect(multi.locator(".menu-dish")).to_have_count(2)
            multi.locator(".menu-dish button").first.click()
            expect(student.locator("dialog[open] .meal-recipe-part.student-recipe")).to_have_count(
                1
            )
            check(
                "meal_recipe_single_source",
                student.locator("dialog[open] .meal-recipe-part h3").count() == 1,
            )
            student.locator("dialog[open]").get_by_role("button", name="Đóng", exact=True).click()

            check("no_favorite_UI", student.locator(".favorite-button").count() == 0)
            student.goto(base + "/#/shopping")
            student.locator("#shopping-create").click()
            dialog = student.locator("dialog[open]")
            check_dialog_sizes(student, "create_batch")
            dialog.locator(".student-dialog-body").evaluate("e=>e.scrollTop=e.scrollHeight")
            check(
                "batch_long_dialog_actions_visible",
                dialog.locator(".student-dialog-footer").evaluate(
                    "e=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight}"
                ),
            )
            student.screenshot(path=str(out / "create-batch-dialog-390.png"))
            expect(dialog.locator("[name=tenDot]")).to_have_value(re.compile(r"Tuần .* · Đợt 1"))
            dialog.locator("fieldset input[type=checkbox]").first.check()
            check("planned_date_removed", dialog.locator("[name=ngayDuKienMua]").count() == 0)
            dialog.get_by_role("button", name="Tạo danh sách", exact=True).click()
            expect(student.locator("#shopping-progress")).to_be_visible()
            check("browser_create_batch")
            student.locator("details.shopping-ingredient-group").first.evaluate("e=>e.open=true")
            student.locator("[data-ingredient]").first.select_option("AVAILABLE")
            expect(student.locator("#shopping-progress")).to_contain_text("Đã có 1")
            student.reload()
            expect(student.locator("[data-ingredient]").first).to_have_value("AVAILABLE")
            check("availability_reload_persisted")
            student.locator(".shopping-state-filters button").filter(has_text="Tất cả").click()
            student.locator("details.shopping-ingredient-group").first.evaluate("e=>e.open=true")
            student.locator("[data-ingredient]").first.select_option("NEEDED")
            expect(student.locator("#shopping-progress")).to_contain_text("Cần mua 1")
            check("availability_back_to_needed")

            student.locator("details.shopping-ingredient-group").first.evaluate("e=>e.open=true")
            student.locator("[data-ingredient]").first.select_option("PURCHASED")
            expect(student.locator("#shopping-progress")).to_contain_text("Đã mua 1/1")
            check("browser_checklist")
            student.get_by_role("button", name="Ghi tiền đã chi", exact=True).click()
            dialog = student.locator("dialog[open]")
            check_dialog_sizes(student, "record_expense")
            dialog.locator("[name=tongThucChi]").fill("0")
            dialog.locator("[name=ngayMuaThucTe]").fill(time.strftime("%Y-%m-%d"))
            check("compact_actual_dialog_fits", dialog.evaluate("e=>e.scrollWidth<=e.clientWidth"))
            student.screenshot(path=str(out / "actual-dialog-390.png"))
            dialog.locator("button.auth-primary").click()
            expect(student.locator("#shopping-message")).to_contain_text(
                "Ghi nhận tổng tiền thành công"
            )
            student.get_by_role("button", name="Cập nhật chi tiêu", exact=True).click()
            expect(student.locator("dialog[open] [name=tongThucChi]")).to_have_value("0")
            student.locator("dialog[open]").get_by_role("button", name="Hủy", exact=True).click()
            check(
                "shopping_main_only_extra_estimate",
                student.locator(".shopping-item-cost").count() == 0
                and student.locator("#shopping-extra-amount").count() == 1
                and "Dự toán đợt mua" in student.locator(".shopping-detail-summary").inner_text(),
            )
            check("browser_zero_actual")
            # A second batch must be reachable without losing the selected batch context.
            student.locator("#shopping-create").click()
            dialog = student.locator("dialog[open]")
            expect(dialog.locator("[name=tenDot]")).to_have_value(re.compile(r"Tuần .* · Đợt 2"))
            for meal_box in dialog.locator("fieldset input[type=checkbox]").all()[:2]:
                meal_box.check()
            dialog.get_by_role("button", name="Tạo danh sách", exact=True).click()
            expect(student.locator(".shopping-detail-heading h2")).to_have_text(
                re.compile(r"Tuần .* · Đợt 2")
            )
            check(
                "batch_sidebar_no_money",
                student.locator(".shopping-batch-option .batch-amounts").count() == 0,
            )
            expect(student.locator("#shopping-batch-select option")).to_have_count(2)
            check(
                "multiple_batches_stay_visible",
                student.locator(".shopping-batch-option").count() == 2,
            )
            first_batch_id = student.locator("#shopping-batch-select option").first.get_attribute(
                "value"
            )
            student.locator("#shopping-batch-select").select_option(first_batch_id)
            expect(student.locator(".shopping-detail-heading h2")).to_have_text(
                re.compile(r"Tuần .* · Đợt 1")
            )
            expect(student.locator("[data-ingredient]").first).to_have_value("PURCHASED")
            student.get_by_role("button", name="Cập nhật chi tiêu", exact=True).click()
            expect(student.locator("dialog[open] [name=tongThucChi]")).to_have_value("0")
            student.locator("dialog[open]").get_by_role("button", name="Hủy", exact=True).click()
            check("batch_switch_preserves_checklist_and_zero", True)
            student.locator("button.shopping-allocation").click()
            expect(student.locator("#shopping-allocated-meals")).to_be_visible()
            check_dialog_sizes(student, "allocated_meals")
            student.locator("dialog[open]").get_by_role("button", name="Đóng", exact=True).click()
            check("allocation_details_still_accessible", True)
            student.get_by_role("button", name="Cập nhật chi tiêu", exact=True).click()
            student.locator("dialog[open] [name=tongThucChi]").fill("777")
            student.goto(base + "/#/statistics")
            expect(student.locator(".spending-primary strong")).to_have_text("0 VNĐ")
            expect(student.locator(".spending-primary")).to_contain_text("Đã ghi tiền 1/2 đợt mua")
            student.locator(".spending-plan summary").click()
            expect(student.locator(".spending-plan")).to_contain_text("Dự toán thực đơn")
            student.get_by_role("link", name=re.compile(r"Ghi tiền đã chi cho .*Đợt 2")).click()
            expect(student.locator(".shopping-detail-heading h2")).to_have_text(
                re.compile(r"Tuần .* · Đợt 2")
            )
            expect(student.locator("dialog[open] [name=tongThucChi]")).to_have_value("")
            student.locator("dialog[open]").get_by_role("button", name="Hủy", exact=True).click()
            student.locator("#shopping-batch-select").select_option(first_batch_id)
            expect(student.locator("dialog[open] [name=tongThucChi]")).to_have_value("777")
            student.locator("dialog[open]").get_by_role("button", name="Hủy", exact=True).click()
            check("expense_draft_isolated_by_batch")
            check("browser_statistics")
            student.route(
                "**/api/proposals/options",
                lambda route: route.fulfill(
                    status=503, json={"error": {"message": "Chưa tải được danh mục đề xuất."}}
                ),
            )
            student.goto(base + "/#/dishes")
            expect(student.locator("#student-catalog-list h3").first).to_be_visible()
            expect(student.locator("#catalog-proposals")).to_contain_text("Chưa tải được danh mục")
            check("catalog_survives_proposal_options_error", True)
            student.get_by_role("button", name="Đề xuất của tôi", exact=True).click()
            history = student.locator("dialog[open]")
            expect(history.get_by_text("Bạn chưa gửi đề xuất nào.")).to_be_visible()
            history.get_by_role("button", name="Đóng", exact=True).click()
            check("proposal_history_survives_options_error")
            student.unroute("**/api/proposals/options")
            student.locator("#catalog-proposals").get_by_role(
                "button", name="Thử lại", exact=True
            ).click()
            expect(student.locator(".catalog-header-actions #proposal-open")).to_be_visible()
            check("proposal_retry_restores_header_action", True)
            check("catalog_21_items", student.locator("#student-catalog-list h3").count() == 21)
            student.get_by_role("button", name="Trang sau", exact=True).click()
            expect(student.locator("#student-catalog-pagination span")).to_have_text("2")
            check("catalog_next_page")
            student.locator("#student-catalog-search [name=q]").fill(tag)
            student.locator("#student-catalog-search button").click()
            expect(student.locator("#student-catalog-pagination span")).to_have_text("1")
            expect(student.locator("#student-catalog-status")).to_be_empty()
            check("search_resets_page")
            student.locator("#proposal-open").click()
            form = student.locator("#proposal-editor form")
            form.locator("[name=nguyenLieu]").fill("Nguyên liệu chưa có")
            form.get_by_role("button", name="Đề xuất nguyên liệu mới", exact=True).click()
            check_dialog_sizes(student, "new_proposal_ingredient")
            student.locator("dialog[open]").get_by_role("button", name="Hủy", exact=True).click()
            form.locator("[name=nguyenLieu]").fill("")
            form.locator("[name=tenMon]").fill(tag + " đề xuất")
            form.locator("[name=loaiMon]").select_option("CANH")
            form.locator("[name=buaAn][value=TRUA]").check()
            form.locator(f'[name=dungCu][value="{ids["tool"]}"]').check()
            form.locator("[name=nguyenLieu]").fill(tag + " rau")
            expect(form.locator("[name=maNguyenLieu]")).to_have_value(ids["ing"])
            form.locator("[name=maDonVi]").select_option(str(ids["unit"]))
            form.locator("[name=soLuong]").fill("2")
            form.locator("[name=huongDanCheBien]").fill("Rửa và nấu chín.")
            check(
                "compact_proposal_form_fits",
                student.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            )
            expect(student.locator("#proposal-quote")).to_contain_text("Chi phí dự kiến")
            student.evaluate("document.activeElement?.blur(); window.scrollTo(0, 0)")
            student.screenshot(path=str(out / "proposal-form-390.png"), full_page=True)
            for proposal_width in [320, 390, 768, 1024, 1366, 1440, 1920]:
                student.set_viewport_size({"width": proposal_width, "height": 900})
                check(
                    "proposal_editor_no_overflow_" + str(proposal_width),
                    student.evaluate("document.documentElement.scrollWidth<=innerWidth"),
                )
                check(
                    "proposal_actions_compact_" + str(proposal_width),
                    form.locator(".proposal-ingredient-actions button").first.evaluate(
                        "e=>e.getBoundingClientRect().width<250"
                    ),
                )
                if proposal_width >= 1100:
                    check(
                        "proposal_fields_single_row_" + str(proposal_width),
                        form.locator(".proposal-row").first.evaluate(
                            "e=>new Set([...e.querySelectorAll(':scope > label')].map(x=>Math.round(x.getBoundingClientRect().bottom))).size===1"
                        ),
                    )
                student.screenshot(
                    path=str(out / f"proposal-form-{proposal_width}.png"), full_page=True
                )
            student.set_viewport_size({"width": 390, "height": 844})
            def lose_submission_response(route):
                if route.request.method != "POST":
                    route.continue_()
                    return
                response = route.fetch()
                assert response.status == 201
                route.abort()

            student.route("**/api/proposals", lose_submission_response)
            form.locator("button[type=submit]").click()
            expect(student.locator("#proposal-error")).to_contain_text("Chưa xác định")
            student.unroute("**/api/proposals", lose_submission_response)
            student.reload()
            expect(student.locator("#proposal-editor button[type=submit]")).to_be_disabled()
            retry = student.get_by_role("button", name="Cho phép gửi lại", exact=True)
            expect(retry).to_be_hidden()
            student.get_by_role("button", name="Kiểm tra đề xuất đã gửi", exact=True).click()
            history = student.locator("dialog[open]")
            expect(history.locator("section").filter(has_text=tag + " đề xuất")).to_have_count(1)
            check_dialog_sizes(student, "proposal_history")
            expect(history.locator("section").filter(has_text=tag + " đề xuất")).to_contain_text(
                "Chờ duyệt"
            )
            history.get_by_role("button", name="Đóng", exact=True).click()
            expect(retry).to_be_visible()
            expect(student.locator("#proposal-editor button[type=submit]")).to_be_disabled()
            student.locator("#proposal-editor").get_by_role("button", name="Hủy", exact=True).click()
            check("browser_lost_submission_response_visible_in_history_after_reload")
            private_items = api(studentctx, "GET", "/catalog/dishes?q=" + tag)["items"]
            own_private = next(r for r in private_items if r["tenMon"] == tag + " đề xuất")
            check("browser_submission_creates_private", own_private["trangThai"] == "RIENG_TU")
            check(
                "browser_private_recipe_readable",
                api(studentctx, "GET", f"/catalog/dishes/{own_private['maMon']}")["tenMon"]
                == tag + " đề xuất",
            )
            admin.goto(base + "/#/admin/proposals")
            card = admin.locator("#moderation section").filter(
                has=admin.get_by_role("heading", name=tag + " đề xuất", exact=True)
            )
            card.get_by_role("button", name="Xem xét đề xuất", exact=True).click()
            form = admin.locator("#moderation form")
            expect(form.locator("[name=mapping]")).to_have_value(ids["ing"])
            expect(form.locator(".proposal-row").first.locator("p").first).to_contain_text("· 2 ")
            formatted = admin.evaluate(
                """async () => {
                    const module = await import('/js/moderation.js?v=20261118-quantity-display');
                    return ['1.000', '1.500', '1.250', '1.005', '500.000']
                        .map(module.formatSourceQuantity);
                }"""
            )
            check(
                "browser_moderation_source_quantity_format",
                formatted == ["1", "1,5", "1,25", "1,005", "500"],
            )
            for width in (320, 768, 1440):
                admin.set_viewport_size({"width": width, "height": 900})
                form.get_by_role("button", name="Từ chối", exact=True).click()
                modal = admin.locator("dialog[open]")
                expect(modal.locator("textarea")).to_be_visible()
                check(
                    f"admin_reject_dialog_fits_{width}",
                    modal.evaluate(
                        "e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight&&e.scrollWidth<=e.clientWidth}"
                    ),
                )
                admin.screenshot(path=str(out / f"admin-reject-{width}.png"))
                modal.get_by_role("button", name="Đóng cửa sổ", exact=True).click()
            admin.set_viewport_size({"width": 1440, "height": 1000})
            form.get_by_role("button", name="Duyệt và công khai", exact=True).click()
            expect(admin.locator(".admin-toast")).to_contain_text("Phê duyệt và công khai")
            check("browser_moderation_raw_source")
            student.get_by_role("button", name="Đề xuất của tôi", exact=True).click()
            history = student.locator("dialog[open]")
            expect(history.locator("section").filter(has_text=tag + " đề xuất")).to_contain_text(
                "Đã công khai"
            )
            check("browser_proposal_history_shows_approval")
            history.get_by_role("button", name="Đóng", exact=True).click()
            student.goto(base + "/#/home")
            expect(student.locator("#notifications-toggle .notification-badge")).to_have_text("1")
            check("notification_card_removed", student.locator("#home-notifications").count() == 0)
            check(
                "admin_no_student_notifications",
                admin.locator("#notifications-toggle").count() == 0,
            )
            student.locator("#notifications-toggle").click()
            expect(student.locator("#notifications-panel")).to_contain_text("phê duyệt")
            check(
                "open_does_not_mark_read",
                "Chưa đọc" in student.locator("#notifications-list").inner_text(),
            )
            student.keyboard.press("Escape")
            expect(student.locator("#notifications-panel")).not_to_be_visible()
            check(
                "notification_escape_returns_focus",
                student.locator("#notifications-toggle").evaluate(
                    "e => e === document.activeElement"
                ),
            )
            student.locator("#notifications-toggle").click()
            student.route(
                "**/api/notifications/*/read",
                lambda route: route.fulfill(
                    status=503, json={"error": {"message": "Chưa thể lưu thông báo. Thử lại."}}
                ),
            )
            student.locator("#notifications-panel").get_by_role(
                "button", name="Đánh dấu đã đọc", exact=True
            ).click()
            expect(student.locator(".notification-feedback")).to_contain_text("Chưa thể lưu")
            check(
                "read_failure_keeps_unread",
                student.locator(".notification-badge").inner_text() == "1",
            )
            student.unroute("**/api/notifications/*/read")
            student.locator("#notifications-panel").get_by_role(
                "button", name="Đánh dấu đã đọc", exact=True
            ).click()
            expect(student.locator("#notifications-panel")).to_contain_text("Đã đọc")
            expect(student.locator("#notifications-toggle .notification-badge")).not_to_be_visible()
            student.locator("#notifications-panel").get_by_role(
                "button", name="Đóng", exact=True
            ).click()
            check(
                "notification_count_updates",
                student.locator("#notifications-toggle").get_attribute("aria-label")
                == "Thông báo, 0 chưa đọc",
            )
            check("browser_mark_read_without_date")
            student.route(
                "**/api/notifications",
                lambda route: route.fulfill(
                    status=503, json={"error": {"message": "Chưa tải được thông báo."}}
                ),
            )
            student.locator("#notifications-toggle").click()
            expect(student.locator("#notifications-panel [role=alert]")).to_contain_text(
                "Chưa tải được"
            )
            student.unroute("**/api/notifications")
            student.locator("#notifications-panel").get_by_role(
                "button", name="Thử lại", exact=True
            ).click()
            expect(student.locator("#notifications-list")).to_contain_text("Đã đọc")
            check("notification_load_retry", True)
            student.locator("#welcome-title").click()
            expect(student.locator("#notifications-panel")).not_to_be_visible()
            check("notification_outside_close", True)
            admin.goto(base + "/#/admin/reports")
            expect(admin.locator("#report-result")).to_contain_text("Đề xuất theo trạng thái")
            expect(admin.locator("#system-reports")).to_contain_text("Phạm vi: Toàn thời gian")
            expect(admin.locator(".admin-report-table tbody tr")).to_have_count(4)
            check("report_no_date_filter", admin.locator("input[type=date]").count() == 0)
            check(
                "report_no_favorites",
                "yêu thích" not in admin.locator("#report-result").inner_text(),
            )
            with admin.expect_download() as download:
                admin.locator("#report-export").click()
            download.value.save_as(str(out / "report.xlsx"))
            check("browser_excel_download")
            for account_page, role in ((student, "student"),):
                original = account_page.viewport_size
                for account_width in (320, 768, 1440):
                    account_page.set_viewport_size({"width": account_width, "height": 844})
                    account_page.locator("#account-menu-toggle").click()
                    popover = account_page.locator("#account-popover")
                    expect(popover).to_be_visible()
                    check(
                        f"responsive_account_{role}_{account_width}",
                        popover.evaluate("""e => {
                            const r = e.getBoundingClientRect();
                            return r.left >= -1 && r.right <= innerWidth + 1
                                && r.top >= -1 && r.bottom <= innerHeight + 1;
                        }"""),
                    )
                    account_page.locator("#account-menu-toggle").click()
                    expect(popover).to_be_hidden()
                account_page.set_viewport_size(original)
            for width in [
                320,
                360,
                375,
                390,
                430,
                768,
                1023,
                1024,
                1099,
                1100,
                1279,
                1280,
                1366,
                1440,
                1920,
            ]:
                student.set_viewport_size({"width": width, "height": 900})
                student.goto(base + "/#/home")
                expect(student.locator("#home-budget")).not_to_have_text("Ngân sách của bạn")
                expect(student.locator(".home-meal-row")).to_have_count(3)
                check(
                    f"home_approved_structure_{width}",
                    student.locator("#page-content > .home-budget-panel").count() == 1
                    and student.locator(".home-intro").count() == 1
                    and student.locator(".home-menu-section").count() == 1
                    and student.locator(".home-dashboard-grid").count() == 0,
                )
                check(
                    f"home_meal_labels_no_cooked_state_{width}",
                    student.locator(".home-meal-state").count() == 0
                    and student.locator("#home-today .meal-diet").count() == 3
                    and student.locator("#home-today .home-dish button").count()
                    == student.locator("#home-today .home-dish").count(),
                )
                check(
                    "responsive_" + str(width),
                    student.evaluate("document.documentElement.scrollWidth<=innerWidth"),
                )
                check("five_student_nav_" + str(width), student.locator(".main-nav a").count() == 5)
                check(
                    "header_actions_fit_" + str(width),
                    student.evaluate("""() => {
                    const rects=['.brand','#notifications-toggle','#account-menu-toggle','#logout-button'].map(s=>document.querySelector(s).getBoundingClientRect());
                    return rects.every((r,i)=>r.left>=0&&r.right<=innerWidth&&(i===0||rects[i-1].right<=r.left));
                }"""),
                )
                student.locator("#notifications-toggle").click()
                expect(student.locator("#notifications-list")).to_contain_text("Đã đọc")
                check(
                    "notification_panel_fits_" + str(width),
                    student.locator("#notifications-panel").evaluate(
                        "e=>{const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth&&r.bottom<=innerHeight}"
                    ),
                )
                student.screenshot(path=str(out / f"notifications-{width}.png"))
                student.keyboard.press("Escape")
                student.evaluate("document.activeElement?.blur(); window.scrollTo(0, 0)")
                expect(student.locator(".topbar")).to_be_visible()
                check(
                    "header_top_" + str(width), student.locator(".topbar").bounding_box()["y"] == 0
                )
                student.screenshot(path=str(out / f"student-{width}.png"), full_page=True)
                for page, routes, role in (
                    (student, ["profile", "menu", "dishes", "shopping", "statistics"], "student"),
                    (
                        admin,
                        [
                            "admin",
                            "admin/proposals",
                            "admin/dishes",
                            "admin/ingredients",
                            "admin/reports",
                            "profile",
                        ],
                        "admin",
                    ),
                ):
                    page.set_viewport_size({"width": width, "height": 900})
                    for route in routes:
                        page.goto(base + "/#/" + route)
                        ready = {
                            "profile": "#account-name"
                            if role == "admin"
                            else "#profile-editor .profile-card",
                            "menu": ".menu-day-picker",
                            "dishes": "#student-catalog-list h3",
                            "shopping": "#shopping-body section",
                            "statistics": "#statistics-body h2",
                            "admin": "#admin-dashboard h1",
                            "admin/proposals": "#moderation .card",
                            "admin/dishes": "#dish-list section",
                            "admin/ingredients": "#ingredient-list section",
                            "admin/reports": "#report-result h2",
                        }[route]
                        expect(page.locator(ready).first).to_be_visible()
                        if role == "student":
                            check(
                                f"student_body_17_{route}_{width}",
                                page.evaluate("getComputedStyle(document.body).fontSize==='17px'"),
                            )
                            if route == "dishes":
                                expect(
                                    page.locator(".catalog-header-actions #proposal-open")
                                ).to_be_visible()
                                columns = page.locator("#student-catalog-list").evaluate(
                                    "e=>getComputedStyle(e).gridTemplateColumns.split(' ').length"
                                )
                                check(
                                    "catalog_grid_" + str(width),
                                    columns == (1 if width <= 600 else 2 if width < 1200 else 3),
                                )
                                check(
                                    "catalog_white_cards_" + str(width),
                                    page.locator(".catalog-dish").first.evaluate(
                                        "e=>getComputedStyle(e).backgroundColor==='rgb(255, 255, 255)'"
                                    ),
                                )
                            elif route == "menu":
                                check(
                                    "seven_days_one_row_" + str(width),
                                    page.locator(".menu-day-picker").evaluate(
                                        "e=>new Set([...e.children].map(x=>Math.round(x.getBoundingClientRect().top))).size===1"
                                    ),
                                )
                                check(
                                    "meal_columns_" + str(width),
                                    page.locator(".menu-day").first.evaluate(
                                        "e=>getComputedStyle(e).gridTemplateColumns.split(' ').length"
                                    )
                                    == (1 if width < 768 else 3),
                                )
                                check(
                                    "menu_workspace_columns_" + str(width),
                                    page.locator(".menu-workspace").evaluate(
                                        "e=>getComputedStyle(e).gridTemplateColumns.split(' ').length"
                                    )
                                    == 1,
                                )
                                check(
                                    "menu_controls_next_to_schedule_" + str(width),
                                    page.locator(".menu-content-panel [data-tab]").count() == 2,
                                )
                                check(
                                    "recipe_heading_same_row_" + str(width),
                                    page.locator(".menu-dish:has(button)").first.evaluate(
                                        "e=>{const a=e.querySelector('strong').getBoundingClientRect(),b=e.querySelector('button').getBoundingClientRect();return a.top<b.bottom && b.top<a.bottom && b.right<=e.getBoundingClientRect().right+1}"
                                    ),
                                )
                                if width == 1440:
                                    check(
                                        "menu_removed_controls",
                                        page.locator(
                                            "#menu-plan-state, #menu-summary, [data-cooked]"
                                        ).count()
                                        == 0,
                                    )
                                    page.locator('[data-tab="week"]').click()
                                    expect(
                                        page.locator(".menu-day-list[data-mode=week] .menu-day")
                                    ).to_have_count(7)
                                    check(
                                        "desktop_full_week_has_21_meals",
                                        page.locator(".menu-day-list .meal-card").count() == 21,
                                    )
                                    page.evaluate(
                                        "document.activeElement?.blur(); window.scrollTo(0, 0)"
                                    )
                                    page.screenshot(
                                        path=str(out / "student-menu-week-1440.png"), full_page=True
                                    )
                                    page.locator('[data-tab="day"]').click()
                            elif route == "shopping":
                                expect(page.locator("#shopping-progress")).to_be_visible()
                                page.locator(".shopping-state-filters button").filter(has_text="Tất cả").click()
                                page.locator(
                                    "details.shopping-ingredient-group > summary"
                                ).first.click()
                                check(
                                    "shopping_master_detail_" + str(width),
                                    page.locator(".shopping-layout").evaluate(
                                        "e=>getComputedStyle(e).gridTemplateColumns.split(' ').length"
                                    )
                                    == 1,
                                )
                                check(
                                    "shopping_selection_control_" + str(width),
                                    page.locator(
                                        ".shopping-topbar #shopping-batch-select"
                                    ).is_visible(),
                                )
                                if width == 1440:
                                    page.locator("#shopping-batch-select").select_option(index=1)
                                    expect(
                                        page.locator(".shopping-detail-heading h2")
                                    ).to_have_text(re.compile(r"Tuần .* · Đợt 2"))
                                    expect(page.locator("[data-ingredient]").first).to_have_value(
                                        "NEEDED"
                                    )
                                    page.locator(
                                        "details.shopping-ingredient-group > summary"
                                    ).first.click()
                                    page.locator(
                                        ".shopping-ingredient details summary"
                                    ).first.click()
                                    expect(page.locator(".shopping-source").first).to_be_visible()
                                    check(
                                        "desktop_batch_sources_expand",
                                        page.locator(".shopping-source").count() >= 2,
                                    )
                                    page.evaluate(
                                        "document.activeElement?.blur(); window.scrollTo(0, 0)"
                                    )
                                    page.screenshot(
                                        path=str(out / "student-shopping-sources-1440.png"),
                                        full_page=True,
                                    )
                                    page.locator("#shopping-batch-select").select_option(index=0)
                                    expect(
                                        page.locator(".shopping-detail-heading h2")
                                    ).to_have_text(re.compile(r"Tuần .* · Đợt 1"))
                                    expect(page.locator("[data-ingredient]").first).to_have_value(
                                        "PURCHASED"
                                    )
                                    check("desktop_batch_switch_keeps_state", True)
                            elif route == "profile":
                                check(
                                    "compact_profile_cards_" + str(width),
                                    max(
                                        page.locator(".profile-card").evaluate_all(
                                            "es=>es.map(e=>e.getBoundingClientRect().height)"
                                        )
                                    )
                                    < 200,
                                )
                        else:
                            if route in ("admin/dishes", "admin/ingredients"):
                                selector = (
                                    "#dish-list" if route.endswith("dishes") else "#ingredient-list"
                                )
                                check(
                                    f"admin_catalog_grid_{route}_{width}",
                                    page.locator(selector).evaluate(
                                        "e=>getComputedStyle(e).gridTemplateColumns.split(' ').length"
                                    )
                                    == (1 if width < 768 else 2),
                                )
                                check(
                                    f"admin_catalog_page_size_{route}_{width}",
                                    page.locator(selector + " > section").count() <= 20,
                                )
                            check(
                                f"admin_body_compact_{route}_{width}",
                                page.evaluate("getComputedStyle(document.body).fontSize==='17px'"),
                            )
                        check(
                            f"responsive_{role}_{route}_{width}",
                            page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
                        )
                        if width in (390, 1280, 1366, 1440):
                            page.evaluate("document.activeElement?.blur(); window.scrollTo(0, 0)")
                            page.screenshot(
                                path=str(out / f"{role}-{route.replace('/', '-')}-{width}.png"),
                                full_page=True,
                            )
            student.goto(base + "/#/home")
            student.goto(base + "/#/home")
            student.route(
                "**/api/menus/week?*",
                lambda route: route.fulfill(
                    status=503, json={"error": {"message": "Lỗi thử nghiệm thực đơn"}}
                ),
            )
            student.reload()
            expect(student.locator("#home-today")).to_contain_text("Chưa thể tải thực đơn hôm nay")
            expect(student.locator("#home-budget")).to_have_text("1.000.000 VNĐ")
            check("home_today_error_keeps_budget")
            student.unroute("**/api/menus/week?*")
            student.locator("#home-today").get_by_role(
                "button", name="Thử lại thực đơn", exact=True
            ).click()
            expect(student.locator(".home-meal-row")).to_have_count(3)
            check("home_today_retry_recovers")
            api(studentctx, "PUT", "/profile/budget", {"nganSachTuan": "9999999999999999"})
            student.set_viewport_size({"width": 320, "height": 900})
            student.reload()
            expect(student.locator("#home-budget")).to_have_text("9.999.999.999.999.999 VNĐ")

            check(
                "long_budget_not_truncated",
                student.locator("#home-budget").evaluate("e=>e.scrollWidth<=e.clientWidth"),
            )
            check(
                "long_budget_page_fits",
                student.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            )
            student.evaluate("document.activeElement?.blur(); window.scrollTo(0, 0)")
            student.screenshot(path=str(out / "long-budget-320.png"))
            expect(student.locator("#logout-button")).to_be_visible()
            student.locator("#logout-button").click()
            expect(student.locator("#auth-form")).to_be_visible()
            check("browser_logout")
            check("no_JS_errors", not errors)
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        sock.close()
        cleanup_fixture(engine, accounts, ids, tag)
        engine.dispose()
    report = {"passed": True, "checks": checks, "source_hash": source_hash(), "errors": errors}
    (out / "results.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(
        json.dumps(
            {
                "checks_passed": len(checks),
                "js_errors": len(errors),
                "cleanup": "exact fixture keys",
            }
        )
    )


if __name__ == "__main__":
    main()
