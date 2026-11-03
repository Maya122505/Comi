"""UC2 remaining alternative/exception flows, live Edge and private SQL fixtures."""

import datetime as dt
import json
import sys
import uuid
from pathlib import Path

import sqlalchemy as sa
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from backend.app.development_db import development_engine
    from backend.app.services import auth, profile

    engine = development_engine()
    key = None
    checks = []
    completed = False

    def check(name, ok):
        checks.append(dict(id=name, passed=bool(ok)))
        assert ok, name

    def stored():
        with engine.begin() as cn:
            return profile.current(cn, key)

    try:
        email = "profile_edge_" + uuid.uuid4().hex + "@example.invalid"
        password = "Profile edge fixture passphrase2026!"
        key = auth.register(engine, "UC2 edge fixture", email, password)["maTaiKhoan"]
        with engine.begin() as cn:
            tool = cn.execute(sa.select(profile.table("DungCu").c.maDungCu).limit(1)).scalar_one()
            ingredient = cn.execute(
                sa.select(profile.table("NguyenLieu").c.maNguyenLieu).limit(1)
            ).scalar_one()
            profile.save(cn, key, "budget", {"nganSachTuan": 500000})
            profile.save(cn, key, "tools", {"dungCu": [tool]})
            profile.save(cn, key, "avoid", {"diUng": [ingredient], "khongMuonAn": [ingredient]})
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
            page.locator("[name=email]").fill(email)
            page.locator("[name=password]").fill(password)
            page.get_by_role("button", name="Đăng nhập", exact=True).click()
            expect(page.locator("[data-edit=diet]")).to_be_visible()

            def open_editor(kind):
                page.locator(f"[data-edit={kind}]").click()
                dialog = page.locator("dialog")
                expect(dialog).to_be_visible()
                return dialog

            # Diet validation with no saved selection, then flexible with zero dates.
            dialog = open_editor("diet")
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            expect(dialog.locator(".editor-error")).to_have_text("Vui lòng chọn chế độ ăn.")
            check("diet_missing_mode_keeps_unset_persisted", stored()["cheDoAn"] is None)
            dialog.get_by_label("Ăn chay linh hoạt", exact=True).check()
            expect(dialog.locator(".calendar-day")).to_have_count(7)
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            expect(dialog.locator(".editor-error")).to_have_text(
                "Vui lòng chọn ít nhất một ngày ăn chay hoặc lựa chọn chế độ ăn khác."
            )
            check("flexible_empty_dates_not_saved", stored()["cheDoAn"] is None)
            picker = dialog.locator(".week-picker")
            picker.fill("2026-11-02")
            picker.dispatch_event("change")
            expect(dialog.locator(".calendar-status")).to_contain_text("2026-11-02")
            dialog.locator(".calendar-day input").nth(0).check()
            dialog.locator(".calendar-day input").nth(1).check()
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            expect(dialog).to_have_count(0)
            check(
                "two_flexible_dates_saved", stored()["ngayAnChay"] == ["2026-11-02", "2026-11-03"]
            )
            dialog = open_editor("diet")
            expect(dialog.locator(".calendar-day input").first).to_be_checked()
            dialog.locator(".calendar-day input").first.uncheck()
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            expect(dialog).to_have_count(0)
            check("uncheck_one_date_persisted", stored()["ngayAnChay"] == ["2026-11-03"])
            dialog = open_editor("diet")
            expect(dialog.locator(".calendar-selected")).to_contain_text("1 ngày")
            expect(dialog.locator(".calendar-day input:checked")).to_have_count(1)
            check(
                "uncheck_one_date_reload",
                dialog.locator(".calendar-day input:checked").count() == 1,
            )
            dialog.get_by_role("button", name="Hủy", exact=True).click()

            # Each cancel leaves the complete persisted profile unchanged.
            for kind in ["tools", "diet", "avoid"]:
                before = stored()
                dialog = open_editor(kind)
                if kind == "tools":
                    expect(dialog.locator(".editor-fields input:checked")).to_have_count(1)
                    dialog.locator(".editor-fields input:checked").uncheck()
                elif kind == "diet":
                    dialog.get_by_label("Ăn mặn", exact=True).check()
                else:
                    for group in ["diUng", "khongMuonAn"]:
                        dialog.locator(f"[data-group={group}] .ingredient-chip").click()
                dialog.get_by_role("button", name="Hủy", exact=True).click()
                expect(dialog).to_have_count(0)
                check(kind + "_cancel_preserves_whole_profile", stored() == before)

            # A failed search cannot add a catalog row or a free-form chip.
            dialog = open_editor("avoid")
            before = stored()
            with engine.connect() as cn:
                count_before = cn.execute(
                    sa.select(sa.func.count()).select_from(profile.table("NguyenLieu"))
                ).scalar_one()
            group = dialog.locator("[data-group=diUng]")
            group.get_by_placeholder("Nhập tên nguyên liệu").fill("missing_" + uuid.uuid4().hex)
            expect(group.locator(".ingredient-results")).to_have_text(
                "Không tìm thấy nguyên liệu phù hợp."
            )
            check("no_search_result_adds_no_chip", group.locator(".ingredient-chip").count() == 1)
            with engine.connect() as cn:
                check(
                    "no_search_result_does_not_create_catalog",
                    cn.execute(
                        sa.select(sa.func.count()).select_from(profile.table("NguyenLieu"))
                    ).scalar_one()
                    == count_before,
                )
            check("no_search_result_does_not_change_profile", stored() == before)
            for name in ["diUng", "khongMuonAn"]:
                dialog.locator(f"[data-group={name}] .ingredient-chip").click()
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            expect(dialog).to_have_count(0)
            check(
                "clear_both_groups_saved_from_ui",
                not stored()["diUng"] and not stored()["khongMuonAn"],
            )

            # Server-side invalid-selection responses keep the editor and persisted state.
            for kind, message in [
                ("tools", "Danh sách dụng cụ đã thay đổi. Vui lòng tải lại và kiểm tra lựa chọn"),
                ("avoid", "Danh sách nguyên liệu không hợp lệ. Vui lòng kiểm tra lại."),
            ]:
                before = stored()
                dialog = open_editor(kind)
                if kind == "tools":
                    expect(dialog.locator(".editor-fields input:checked")).to_have_count(1)
                url = "**/api/profile/" + kind
                page.route(
                    url,
                    lambda route: route.fulfill(
                        status=422, json={"error": {"message": "fixture invalid selection"}}
                    ),
                )
                dialog.get_by_role("button", name="Lưu", exact=True).click()
                expect(dialog.locator(".editor-error")).to_have_text(message)
                check(kind + "_invalid_selection_message_and_editor_kept", dialog.is_visible())
                check(kind + "_invalid_selection_keeps_persisted_data", stored() == before)
                page.unroute(url)
                dialog.get_by_role("button", name="Hủy", exact=True).click()
                expect(dialog).to_have_count(0)

            # A session expiring while a dialog is open must reject the write and show login.
            before = stored()
            dialog = open_editor("tools")
            expect(dialog.locator(".editor-fields input:checked")).to_have_count(1)
            with engine.begin() as cn:
                cn.execute(
                    auth.SESSION.update()
                    .where(auth.SESSION.c.maTaiKhoan == key)
                    .values(
                        thoiDiemTao=auth.utcnow() - dt.timedelta(hours=25),
                        thoiDiemHetHan=auth.utcnow() - dt.timedelta(hours=1),
                    )
                )
            dialog.get_by_role("button", name="Lưu", exact=True).click()
            expect(page.locator("#auth-form")).to_be_visible()
            check("expired_session_during_editor_denies_write", stored() == before)
            check(
                "expired_session_removes_private_editor", page.locator("[data-edit]").count() == 0
            )
            expect(page.locator("#auth-message")).to_have_text(
                "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại"
            )
            check("expired_session_explained_on_login_form", True)
            page.reload(wait_until="networkidle")
            expect(page.locator("#auth-form")).to_be_visible()
            check(
                "expired_notice_consumed_not_repeated_on_reload",
                page.locator("#auth-message").inner_text() == "",
            )
            completed = True
            browser.close()
    finally:
        try:
            if key is not None:
                with engine.begin() as cn:
                    ids = list(
                        cn.execute(
                            sa.select(profile.PROFILE.c.maHoSo).where(
                                profile.PROFILE.c.maTaiKhoan == key
                            )
                        ).scalars()
                    )
                    for obj in [profile.TOOLS, profile.DAYS, profile.AVOID]:
                        cn.execute(obj.delete().where(obj.c.maHoSo.in_(ids)))
                    cn.execute(profile.PROFILE.delete().where(profile.PROFILE.c.maTaiKhoan == key))
                    cn.execute(auth.SESSION.delete().where(auth.SESSION.c.maTaiKhoan == key))
                    cn.execute(auth.ACCOUNT.delete().where(auth.ACCOUNT.c.maTaiKhoan == key))
        finally:
            engine.dispose()
            (ROOT / "docs/04-testing/profile-edge-browser-results.json").write_text(
                json.dumps(
                    dict(status="PASS" if completed else "FAIL", count=len(checks), checks=checks),
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
    print(f"{len(checks)} UC2 edge browser/SQL checks PASS; private fixture cleaned")


if __name__ == "__main__":
    main()
