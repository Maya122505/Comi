"""UC3.2 live SQL/API/browser, temporary private fixtures only."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlalchemy as sa
from menu_fixture import MenuFixture, t
from playwright.sync_api import expect, sync_playwright

from backend.app.development_db import development_engine

engine = development_engine()
f = MenuFixture(engine)
checks = []
errors = []
out = Path("docs/04-testing/proposals-browser")
out.mkdir(parents=True, exist_ok=True)


def check(name, ok):
    checks.append({"id": name, "passed": bool(ok)})
    assert ok, name


try:
    f.create()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        page.locator("[name=email]").fill(f.email)
        page.locator("[name=password]").fill(f.password)
        page.get_by_role("button", name="Đăng nhập", exact=True).click()
        expect(page.locator("#account-email")).to_have_text(f.email)
        page.locator(".main-nav [data-route=menu]").click()
        page.get_by_role("link", name="Đề xuất món mới", exact=True).click()
        page.locator("#proposal-open").click()
        check("entry_from_menu", True)
        form = page.locator("#proposal-editor .proposal-form")
        form.locator("[name=tenMon]").fill("Món thử của sinh viên")
        form.locator("[name=huongDanCheBien]").fill("Rửa sạch, sơ chế và nấu chín.")
        first = form.locator(".proposal-row").first
        first.locator("[name=search]").fill(f.tag.upper())
        expect(first.locator("[name=maNguyenLieu] option")).to_have_count(2)
        check("canonical_server_search", True)
        first.locator("[name=maNguyenLieu]").select_option(str(f.ids["NguyenLieu"]))
        first.locator("[name=soLuong]").fill("50")
        expect(page.locator("#proposal-quote")).to_contain_text("5.000 VNĐ")
        check("server_quote_existing", True)
        form.get_by_role("button", name="Gửi đề xuất", exact=True).click()
        expect(page.locator("#proposal-meals-error")).to_have_text(
            "Vui lòng bổ sung phân loại bữa ăn."
        )
        expect(page.locator("#proposal-tools-error")).to_have_text("Vui lòng bổ sung dụng cụ.")
        check("missing_meals_and_tools_errors_at_each_group", form.is_visible())
        form.locator("[name=buaAn][value=SANG]").check()
        form.locator(f'[name=dungCu][value="{f.ids["DungCu"]}"]').check()
        first.get_by_role("button", name="Bỏ dòng nguyên liệu", exact=True).click()
        expect(page.locator("#proposal-quote")).to_have_text(
            "Vui lòng thêm ít nhất một nguyên liệu."
        )
        form.get_by_role("button", name="Gửi đề xuất", exact=True).click()
        expect(page.locator("#proposal-ingredients-error")).to_have_text(
            "Vui lòng bổ sung nguyên liệu."
        )
        check("missing_ingredients_error_at_group_and_no_total", True)
        form.get_by_role("button", name="Thêm nguyên liệu", exact=True).click()
        first = form.locator(".proposal-row").first
        first.locator("[name=maNguyenLieu]").select_option(str(f.ids["NguyenLieu"]))
        first.locator("[name=soLuong]").fill("50")
        expect(page.locator("#proposal-quote")).to_contain_text("5.000 VNĐ")
        form.get_by_role("button", name="Đề xuất nguyên liệu mới", exact=True).click()
        dialog = page.locator("dialog[open]")
        dialog.locator("[name=tenNguyenLieuMoi]").fill("Nội dung hủy")
        dialog.get_by_role("button", name="Hủy", exact=True).click()
        expect(form.locator(".proposal-row")).to_have_count(1)
        check(
            "cancel_child_keeps_recipe",
            form.locator("[name=tenMon]").input_value() == "Món thử của sinh viên",
        )
        form.get_by_role("button", name="Đề xuất nguyên liệu mới", exact=True).click()
        dialog = page.locator("dialog[open]")
        dialog.locator("[name=tenNguyenLieuMoi]").fill(f.tag + " nguyên liệu mới")
        dialog.locator("[name=tenDonViDeXuat]").fill("   ")
        dialog.locator("[name=giaUocTinh]").fill("2.50")
        dialog.get_by_role("button", name="Thêm vào đề xuất", exact=True).click()
        expect(dialog).to_be_visible()
        dialog.locator("[name=tenDonViDeXuat]").fill("quả")
        check("blank_unit_can_be_corrected", True)
        dialog.locator("[name=giaUocTinh]").fill("2.50")
        dialog.get_by_role("button", name="Thêm vào đề xuất", exact=True).click()
        form.locator(".proposal-row").nth(1).locator("[name=soLuong]").fill("1")
        expect(page.locator("#proposal-quote")).to_contain_text("5.003 VNĐ")
        check("new_ingredient_estimate", True)
        for width in [360, 390, 430, 768, 1023, 1024, 1280, 1440]:
            page.set_viewport_size({"width": width, "height": 900})
            check(
                "no_overflow_" + str(width),
                page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            )
            check("five_nav_" + str(width), page.locator(".main-nav a").count() == 5)
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=str(out / f"{width}.png"), full_page=True)
        form.get_by_role("button", name="Thêm nguyên liệu", exact=True).click()
        third = form.locator(".proposal-row").nth(2)
        third.locator("[name=maNguyenLieu]").select_option(str(f.ids["NguyenLieu"]))
        third.locator("[name=soLuong]").fill("1")
        form.get_by_role("button", name="Gửi đề xuất", exact=True).click()
        expect(page.locator("#proposal-error")).to_contain_text("gộp nguyên liệu")
        check("duplicate_existing_prevents_submit", True)
        third.get_by_role("button", name="Bỏ dòng nguyên liệu", exact=True).click()
        pending_submit = []
        page.route("**/api/proposals", lambda route: pending_submit.append(route))
        with page.expect_request("**/api/proposals"):
            form.get_by_role("button", name="Gửi đề xuất", exact=True).click()
        expect(form.get_by_role("button", name="Đang gửi…", exact=True)).to_be_disabled()
        check("pending_submit_label_and_no_repeated_request", len(pending_submit) == 1)
        pending_submit[0].abort()
        expect(page.locator("#proposal-success")).not_to_be_empty()
        expect(form.get_by_role("button", name="Gửi đề xuất", exact=True)).to_be_disabled()
        check(
            "network_error_keeps_inputs",
            form.locator("[name=tenMon]").input_value() == "Món thử của sinh viên"
            and form.locator(".proposal-row").count() == 2,
        )
        page.unroute("**/api/proposals")
        with engine.begin() as cn:
            cn.execute(
                t("NguyenLieu")
                .update()
                .where(t("NguyenLieu").c.maNguyenLieu == f.ids["NguyenLieu"])
                .values(giaThamChieu=None)
            )
        request_quote = page.request.post(
            "http://127.0.0.1:8000/api/proposals/quote",
            headers={
                "X-CSRF-Token": page.request.get("http://127.0.0.1:8000/api/auth/me").json()[
                    "csrfToken"
                ]
            },
            data={
                "ingredients": [
                    {"maNguyenLieu": f.ids["NguyenLieu"], "maDonVi": f.ids["gram"], "soLuong": "50"}
                ]
            },
        )
        check(
            "incomplete_cost_no_partial_total",
            request_quote.status == 200 and request_quote.json()["complete"] is False,
        )
        page.get_by_role("button", name="Thử lại yêu cầu vừa gửi", exact=True).click()
        expect(page.locator("#proposal-success")).to_contain_text(
            "Món ăn đang chờ quản trị viên xét duyệt."
        )
        check("submit_without_price_success", True)
        expect(page.locator("#proposal-editor .proposal-form")).to_have_count(0)
        with engine.connect() as cn:
            row = (
                cn.execute(
                    sa.select(t("DeXuatMon")).where(t("DeXuatMon").c.maNguoiGui == f.accounts[0])
                )
                .mappings()
                .one()
            )
            check(
                "one_pending_saved",
                row["trangThaiDuyet"] == "CHO_DUYET" and row["maMonSauDuyet"] is None,
            )
        page.locator("#proposal-open").click()
        page.locator("#proposal-editor .proposal-form [name=tenMon]").fill("Hủy biểu mẫu")
        page.locator("#proposal-editor .proposal-form").get_by_role(
            "button", name="Hủy", exact=True
        ).click()
        expect(page.locator("#proposal-editor .proposal-form")).to_have_count(0)
        check("cancel_parent_no_submit", True)
        check("no_js_errors", not errors)
        context.close()
        browser.close()
finally:
    f.cleanup()
    engine.dispose()
    (out / "results.json").write_text(
        json.dumps(
            {
                "checks": checks,
                "javascriptErrors": errors,
                "scope": "UC3.2 liveSQL/API/UI; private fixtures cleaned; no publication/schema changes",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
print(len(checks), "proposal browser checks PASS")
