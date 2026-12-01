"""UC6.3 live browser with isolated admin/student fixtures plus authorized admin login smoke."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from menu_fixture import MenuFixture, t
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine
from backend.app.services import auth, proposals

engine = development_engine()
f = MenuFixture(engine)
checks = []
errors = []
out = Path("docs/04-testing/moderation-browser")
out.mkdir(parents=True, exist_ok=True)


def check(name, ok):
    checks.append({"id": name, "passed": bool(ok)})
    assert ok, name


def login(page, email, password):
    page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
    page.locator("[name=email]").fill(email)
    page.locator("[name=password]").fill(password)
    page.get_by_role("button", name="Đăng nhập", exact=True).click()
    if email.startswith("admin_") or email == "admin.test@example.com":
        expect(page.locator("#admin-dashboard")).to_be_visible()
        page.locator("#account-menu-toggle").click()
    expect(page.locator("#account-email")).to_have_text(email)


try:
    f.create()
    email = "admin_" + f.email
    identity = auth.register(engine, "Admin browser fixture", email, f.password)["maTaiKhoan"]
    f.accounts.append(identity)
    with engine.begin() as cn:
        cn.execute(
            t("TaiKhoan")
            .update()
            .where(t("TaiKhoan").c.maTaiKhoan == identity)
            .values(vaiTro=auth.ADMIN)
        )
        ids = []
        for suffix in ["từ chối", "duyệt"]:
            ids.append(
                proposals.submit(
                    cn,
                    f.accounts[0],
                    dict(
                        tenMon=f.tag + " " + suffix,
                        loaiChayMan="MAN",
                        buaAn=["SANG"],
                        dungCu=[f.ids["DungCu"]],
                        huongDanCheBien="Nấu chín.",
                        ingredients=[
                            dict(
                                maNguyenLieu=None,
                                maDonVi=None,
                                tenNguyenLieuMoi=f.tag + " mới",
                                tenDonViDeXuat="quả",
                                giaUocTinh=10,
                                soLuong=1,
                            )
                        ],
                    ),
                )["maDeXuat"]
            )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        ctx = browser.new_context(viewport={"width": 390, "height": 844})
        page = ctx.new_page()
        page.on("pageerror", lambda err: errors.append(str(err)))
        login(page, email, f.password)
        page.get_by_role("link", name="Mở quản trị đề xuất", exact=True).click()
        expect(page.locator("#moderation")).to_contain_text(f.tag + " từ chối")
        check("admin_entry", True)
        page.locator("#moderation section").filter(has_text=f.tag + " từ chối").get_by_role(
            "button", name="Xem xét đề xuất"
        ).click()
        form = page.locator(".proposal-form")
        expect(form.locator("[name=tenMon]")).to_have_value(f.tag + " từ chối")
        expect(page.locator("#moderation-submitted")).to_contain_text("Thời điểm gửi:")
        expect(page.locator("#moderation-submitted")).to_contain_text("Việt Nam")
        check("proposal time visible in detail", True)
        check("new ingredient explicitly labelled", "Nguyên liệu đề xuất mới:" in form.inner_text())
        form.locator("[name=tenMon]").fill(f.tag + " chưa lưu")
        with page.expect_popup() as popup_info:
            form.get_by_role("link", name="Bổ sung nguyên liệu (mở thẻ mới)").click()
        popup = popup_info.value
        popup.locator("#ingredient-create").click()
        newform = popup.locator("#ingredient-editor form")
        newform.locator("[name=tenNguyenLieu]").fill(f.tag + " UC7 bridge")
        newform.locator("[name=maNhom]").select_option(str(f.ids["NhomNguyenLieu"]))
        for key in ["maDonViChuan", "maDonViTinhGia"]:
            newform.locator("[name=" + key + "]").select_option(str(f.ids["gram"]))
        newform.locator("[name=giaThamChieu]").fill("20")
        newform.get_by_role("button", name="Lưu nguyên liệu").click()
        expect(popup.locator("#ingredient-editor form")).to_have_count(0)
        popup.close()
        form.get_by_role("button", name="Tải lại danh mục nguyên liệu").click()
        expect(
            form.locator("[name=mapping] option").filter(has_text=f.tag + " UC7 bridge")
        ).to_have_count(1)
        check("UC7 create return refresh", True)
        expect(form.locator("[name=tenMon]")).to_have_value(f.tag + " chưa lưu")
        check("UC7 refresh preserves unsaved parent", True)
        page.once("dialog", lambda dialog: dialog.accept())
        form.get_by_role("button", name="Hủy", exact=True).click()
        expect(page.locator("#moderation")).to_contain_text(f.tag + " từ chối")
        check("cancel_discards_unsaved_changes", True)
        page.locator("#moderation section").filter(has_text=f.tag + " từ chối").get_by_role(
            "button", name="Xem xét đề xuất"
        ).click()
        form = page.locator(".proposal-form")
        form.get_by_role("button", name="Từ chối", exact=True).click()
        dialog = page.locator("dialog[open]")
        dialog.locator("[name=lyDo]").fill("   ")
        dialog.get_by_role("button", name="Xác nhận từ chối").click()
        expect(dialog).to_contain_text("Vui lòng nhập lý do từ chối.")
        check("rejection_reason_required", True)
        dialog.get_by_role("button", name="Hủy", exact=True).click()
        expect(form).to_be_visible()
        check("cancel_reject_keeps_parent", True)
        form.get_by_role("button", name="Từ chối", exact=True).click()
        dialog = page.locator("dialog[open]")
        dialog.locator("[name=lyDo]").fill("Cần bổ sung bước chế biến.")
        dialog.get_by_role("button", name="Xác nhận từ chối").click()
        expect(page.locator("#moderation")).to_contain_text("Đã từ chối đề xuất món ăn")
        check("reject_saved", True)
        page.locator("#moderation section").filter(has_text=f.tag + " duyệt").get_by_role(
            "button", name="Xem xét đề xuất"
        ).click()
        form = page.locator(".proposal-form")
        form.locator("[name=mapping]").select_option(str(f.ids["NguyenLieu"]))
        form.locator("[name=finalQuantity]").fill("50")
        form.locator("[name=finalUnit]").select_option(str(f.ids["gram"]))
        expect(page.locator("#admin-quote")).to_contain_text("5.000 VNĐ")
        check("normalize_and_quote_current_catalog", True)
        for width in [360, 390, 430, 768, 1023, 1024, 1280, 1440]:
            page.set_viewport_size({"width": width, "height": 900})
            check(
                "no_overflow_" + str(width),
                page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            )
            check("admin_six_nav_" + str(width), page.locator(".main-nav a").count() == 6)
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=str(out / f"{width}.png"), full_page=True)
        page.route("**/api/admin/proposals/*/approve", lambda route: route.abort())
        form.get_by_role("button", name="Duyệt và công khai", exact=True).click()
        expect(page.locator("#admin-error")).not_to_be_empty()
        check("save_error_keeps_form", form.locator("[name=finalQuantity]").input_value() == "50")
        page.unroute("**/api/admin/proposals/*/approve")
        form.get_by_role("button", name="Duyệt và công khai", exact=True).click()
        expect(page.locator("#moderation")).to_contain_text(
            "Phê duyệt và công khai món ăn thành công"
        )
        check("approval_success", True)
        studentctx = browser.new_context(viewport={"width": 390, "height": 844})
        student = studentctx.new_page()
        student.on("pageerror", lambda err: errors.append(str(err)))
        login(student, f.email, f.password)
        student.locator(".main-nav [data-route=home]").click()
        expect(student.locator("#home-notifications")).to_contain_text("Cần bổ sung bước chế biến.")
        expect(student.locator("#home-notifications")).to_contain_text(
            "được phê duyệt và công khai"
        )
        check("student_result_notifications", True)
        student.goto("http://127.0.0.1:8000/#/admin")
        expect(student.locator("#role-denied")).to_contain_text(
            "Chức năng này dành cho Quản trị viên."
        )
        check("student_admin_ui_denied", True)
        creds = json.loads(Path(".tmp/admin-test-credentials.json").read_text(encoding="utf-8"))
        smokectx = browser.new_context()
        smoke = smokectx.new_page()
        login(smoke, creds["email"], creds["password"])
        expect(smoke.get_by_role("link", name="Mở quản trị đề xuất", exact=True)).to_be_visible()
        smoke.locator("#logout-button").click()
        expect(smoke.locator("[name=email]")).to_be_visible()
        check("real_admin_login_logout_smoke", True)
        check("no_js_errors", not errors)
        smokectx.close()
        studentctx.close()
        ctx.close()
        browser.close()
finally:
    with engine.begin() as cn:
        bridge_ids = list(
            cn.execute(
                t("NguyenLieu")
                .select()
                .with_only_columns(t("NguyenLieu").c.maNguyenLieu)
                .where(t("NguyenLieu").c.tenNguyenLieu == f.tag + " UC7 bridge")
            ).scalars()
        )
        for bridge_id in bridge_ids:
            cn.execute(
                t("NguyenLieuDonVi")
                .delete()
                .where(t("NguyenLieuDonVi").c.maNguyenLieu == bridge_id)
            )
            cn.execute(t("NguyenLieu").delete().where(t("NguyenLieu").c.maNguyenLieu == bridge_id))
    f.cleanup()
    engine.dispose()
    (out / "results.json").write_text(
        json.dumps(
            {
                "checks": checks,
                "javascriptErrors": errors,
                "scope": "Live SQL/admin/student UI fixture cleanup; actual development admin login/logout only",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
print(len(checks), "moderation browser checks PASS")
