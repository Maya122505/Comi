"""UC1 field messages, password visibility and failed-login retry in live Edge."""

import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def main():
    checks = []

    def check(name, ok):
        checks.append(dict(id=name, passed=bool(ok)))
        assert ok, name

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 390, "height": 844}, locale="en-US")
        page.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")
        form = page.locator("#auth-form")
        expect(form).to_be_visible()
        email = form.locator("[name=email]")
        password = form.locator("[name=password]")
        submit = form.get_by_role("button", name="Đăng nhập", exact=True)
        sent = []
        page.on(
            "request",
            lambda req: sent.append(req.url) if req.url.endswith("/api/auth/login") else None,
        )
        submit.click()
        check(
            "email_required_vietnamese_in_english_browser",
            email.evaluate("e => e.validationMessage") == "Vui lòng nhập Email",
        )
        email.fill("not-an-email")
        submit.click()
        check(
            "email_invalid_vietnamese",
            email.evaluate("e => e.validationMessage") == "Email không đúng định dạng",
        )
        email.fill("uc1_browser_fixture@example.invalid")
        submit.click()
        check(
            "password_required_vietnamese",
            password.evaluate("e => e.validationMessage") == "Vui lòng nhập mật khẩu",
        )
        check("invalid_form_sends_no_authentication_request", not sent)
        password.fill("Preserve this test passphrase!")
        page.locator("#show-password").check()
        check(
            "show_preserves_value",
            password.get_attribute("type") == "text"
            and password.input_value() == "Preserve this test passphrase!",
        )
        page.locator("#show-password").uncheck()
        check(
            "hide_preserves_value",
            password.get_attribute("type") == "password"
            and password.input_value() == "Preserve this test passphrase!",
        )
        page.route(
            "**/api/auth/login",
            lambda route: route.fulfill(
                status=503,
                json={
                    "error": {"code": "DATABASE_UNAVAILABLE", "message": "generic backend failure"}
                },
            ),
        )
        submit.click()
        expect(page.locator("#auth-message")).to_have_text("Chưa thể đăng nhập. Vui lòng thử lại")
        check("session_failure_message_matches_uc1", True)
        check(
            "failure_keeps_credentials",
            email.input_value() == "uc1_browser_fixture@example.invalid"
            and password.input_value() == "Preserve this test passphrase!",
        )
        check("failure_does_not_enter_protected_ui", page.locator("#logout-button").count() == 0)
        expect(submit).to_be_enabled()
        with page.expect_response("**/api/auth/login"):
            submit.click()
        expect(page.locator("#auth-message")).to_have_text("Chưa thể đăng nhập. Vui lòng thử lại")
        check("retry_sends_new_attempt", len(sent) == 2)
        page.locator("#toggle-auth").click()
        expect(form.locator("[name=confirmPassword]")).to_be_visible()
        form.locator("[name=password]").fill("Another visibility test passphrase!")
        form.locator("[name=confirmPassword]").fill("Another visibility test passphrase!")
        page.locator("#show-password").check()
        check(
            "registration_both_passwords_shown",
            all(
                form.locator(f"[name={n}]").get_attribute("type") == "text"
                for n in ["password", "confirmPassword"]
            ),
        )
        page.locator("#show-password").uncheck()
        check(
            "registration_both_values_preserved_when_hidden",
            all(
                form.locator(f"[name={n}]").get_attribute("type") == "password"
                and form.locator(f"[name={n}]").input_value()
                == "Another visibility test passphrase!"
                for n in ["password", "confirmPassword"]
            ),
        )
        browser.close()
    Path("docs/04-testing/auth-failure-browser-results.json").write_text(
        json.dumps(dict(checks=checks, count=len(checks)), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"{len(checks)} UC1 browser validation/retry checks PASS; no DB writes")


if __name__ == "__main__":
    main()
