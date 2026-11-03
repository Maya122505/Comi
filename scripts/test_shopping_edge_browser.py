"""UC4 field validation, real allocation conflict, cancellation and actual expense update."""

import json
import sys
from decimal import Decimal
from pathlib import Path

import sqlalchemy as sa
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def main():
    from menu_fixture import MenuFixture, t

    from backend.app.development_db import development_engine
    from backend.app.services import shopping

    engine = development_engine()
    f = MenuFixture(engine)
    checks, errors = [], []
    completed = False

    def check(name, ok):
        checks.append(dict(id=name, passed=bool(ok)))
        assert ok, name

    try:
        f.create()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport=dict(width=390, height=844), locale="en-US")
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
            page.locator("[name=email]").fill(f.email)
            page.locator("[name=password]").fill(f.password)
            page.get_by_role("button", name="Đăng nhập", exact=True).click()
            expect(page.locator("#account-email")).to_have_text(f.email)
            page.locator(".main-nav [data-route=shopping]").click()
            expect(page.locator("#shopping-week")).to_be_visible()
            page.locator("#shopping-week").evaluate(
                "el => {el.value='2026-11-02'; el.dispatchEvent(new Event('change'));}"
            )
            expect(page.locator("#shopping-body")).to_contain_text("Bạn chưa tạo đợt mua")
            page.locator("#shopping-create").click()
            dialog = page.locator("dialog[open]")
            dialog.locator("[name=tenDot]").fill("   ")
            dialog.locator("[name=ngayDuKienMua]").fill("2030-01-01")
            dialog.locator("input[type=checkbox]").first.check()
            dialog.get_by_role("button", name="Tạo danh sách").click()
            check(
                "blank_batch_name_validated_before_request",
                dialog.locator("[name=tenDot]").evaluate("e=>e.validationMessage")
                == "Vui lòng nhập tên đợt mua.",
            )
            dialog.get_by_role("button", name="Hủy", exact=True).click()
            with engine.connect() as cn:
                check(
                    "cancel_create_does_not_allocate_meals",
                    cn.execute(
                        sa.select(sa.func.count())
                        .select_from(t("BuaTrongDot"))
                        .where(t("BuaTrongDot").c.maThucDon == f.ids["ThucDon"])
                    ).scalar_one()
                    == 0,
                )
            page.locator("#shopping-create").click()
            dialog = page.locator("dialog[open]")
            dialog.locator("[name=tenDot]").fill("Đợt mua giữ bản nháp")
            dialog.locator("[name=ngayDuKienMua]").fill("2030-01-01")
            for box in dialog.locator("input[type=checkbox]").all():
                box.check()
            with engine.begin() as cn:
                shopping.create(
                    cn,
                    f.accounts[0],
                    f.ids["ThucDon"],
                    "Fixture other device",
                    "2020-01-01",
                    [f.meals[0]],
                )
            dialog.get_by_role("button", name="Tạo danh sách").click()
            expect(dialog.locator("[role=alert]")).to_contain_text("2026-11-02 · Sáng (đã phân bổ)")
            expect(dialog.locator("input[type=checkbox]")).to_have_count(1)
            check(
                "real_conflict_identifies_owned_meal_and_keeps_name_date",
                dialog.locator("[name=tenDot]").input_value() == "Đợt mua giữ bản nháp"
                and dialog.locator("[name=ngayDuKienMua]").input_value() == "2030-01-01",
            )
            dialog.get_by_role("button", name="Tạo danh sách").click()
            expect(page.locator("#shopping-allocated-meals li")).to_have_text(["2026-11-02 · Trưa"])
            check("allocated_meals_visible_in_detail", True)

            def actual_editor(label="Ghi nhận tổng tiền"):
                page.get_by_role("button", name=label, exact=True).click()
                d = page.locator("dialog[open]")
                expect(d).to_be_visible()
                return d

            dialog = actual_editor()
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            check(
                "actual_empty_amount_vietnamese_message",
                dialog.locator("[name=tongThucChi]").evaluate("e=>e.validationMessage")
                == "Vui lòng nhập tổng tiền thực tế của đợt mua.",
            )
            for value in ["-1", "1.5"]:
                dialog.locator("[name=tongThucChi]").fill(value)
                dialog.get_by_role("button", name="Lưu", exact=True).click()
                check(
                    "invalid_actual_" + value,
                    dialog.locator("[name=tongThucChi]").evaluate("e=>e.validationMessage")
                    == "Tổng tiền phải là số nguyên lớn hơn hoặc bằng 0.",
                )
            dialog.locator("[name=tongThucChi]").fill("0")
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            check(
                "actual_missing_date_message",
                dialog.locator("[name=ngayMuaThucTe]").evaluate("e=>e.validationMessage")
                == "Vui lòng chọn ngày mua thực tế.",
            )
            dialog.locator("[name=ngayMuaThucTe]").fill("9999-12-31")
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            check(
                "actual_future_date_message",
                dialog.locator("[name=ngayMuaThucTe]").evaluate("e=>e.validationMessage")
                == "Ngày mua thực tế không hợp lệ.",
            )
            dialog.get_by_role("button", name="Hủy", exact=True).click()
            box = page.locator("[data-ingredient]")
            box.check()
            expect(page.locator("#shopping-progress")).to_have_text("Đã mua 1/1 nguyên liệu")
            dialog = actual_editor()
            dialog.locator("[name=tongThucChi]").fill("999")
            dialog.get_by_role("button", name="Hủy", exact=True).click()
            check(
                "cancel_actual_keeps_checklist_and_unknown_amount",
                box.is_checked()
                and "Thực chi: Chưa ghi nhận" in page.locator("#shopping-body").inner_text(),
            )
            box.uncheck()
            expect(page.locator("#shopping-progress")).to_have_text("Đã mua 0/1 nguyên liệu")
            dialog = actual_editor()
            dialog.locator("[name=tongThucChi]").fill("0")
            dialog.locator("[name=ngayMuaThucTe]").fill("2020-01-01")
            page.route("**/api/shopping/batches/*/actual", lambda route: route.abort())
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            expect(dialog.locator("[role=alert]")).to_have_text(
                "Chưa thể lưu tổng tiền. Vui lòng thử lại."
            )
            check(
                "actual_failure_keeps_zero_and_date",
                dialog.locator("[name=tongThucChi]").input_value() == "0"
                and dialog.locator("[name=ngayMuaThucTe]").input_value() == "2020-01-01",
            )
            page.unroute("**/api/shopping/batches/*/actual")
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            expect(page.locator("dialog[open]")).to_have_count(0)
            expect(page.locator("#shopping-body")).to_contain_text("Thực chi: 0 VNĐ")
            check(
                "zero_recording_does_not_auto_check",
                not page.locator("[data-ingredient]").is_checked(),
            )
            dialog = actual_editor("Cập nhật tổng tiền")
            dialog.locator("[name=tongThucChi]").fill("5")
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            expect(page.locator("#shopping-message")).to_have_text("Cập nhật thành công!")
            expect(page.locator("dialog[open]")).to_have_count(0)
            stats = page.request.get(
                "http://127.0.0.1:8000/api/statistics/week?start=2026-11-02"
            ).json()
            check(
                "actual_update_aggregates_current_value_not_duplicate",
                Decimal(stats["tongThucChi"]) == 5,
            )
            with engine.connect() as cn:
                check(
                    "batch_count_and_history_unchanged",
                    cn.execute(
                        sa.select(sa.func.count())
                        .select_from(t("DotMua"))
                        .where(t("DotMua").c.maThucDon == f.ids["ThucDon"])
                    ).scalar_one()
                    == 2
                    and cn.execute(
                        sa.select(sa.func.sum(t("NguyenLieuKeHoach").c.thanhTienChot)).where(
                            t("NguyenLieuKeHoach").c.maMonTrongBua.in_(f.items)
                        )
                    ).scalar_one()
                    == 1334,
                )
            check("no_javascript_errors", not errors)
            completed = True
            browser.close()
    finally:
        try:
            f.cleanup()
        finally:
            engine.dispose()
            (ROOT / "docs/04-testing/shopping-edge-browser-results.json").write_text(
                json.dumps(
                    dict(
                        status="PASS" if completed else "FAIL",
                        checks=checks,
                        count=len(checks),
                        errors=errors,
                    ),
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
    print(f"{len(checks)} UC4 edge browser/API/SQL checks PASS; private fixtures cleaned")


if __name__ == "__main__":
    main()
