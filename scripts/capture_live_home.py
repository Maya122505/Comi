import json
import sys
import uuid
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import sqlalchemy as sa
from backend.app.development_db import development_engine
from backend.app.services.auth import ACCOUNT

artifact_dir = Path(r"C:\Users\ADMIN\.gemini\antigravity\brain\942d9014-ebfb-4c27-b148-469f5ed33dcb")

email = "live_home_" + uuid.uuid4().hex[:10] + "@example.invalid"
password = "Passphrase!2026LiveHome"
engine = development_engine()

try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)

        # Context: Mobile (390 x 844)
        m_ctx = browser.new_context(viewport={"width": 390, "height": 844})
        p = m_ctx.new_page()
        p.goto("http://127.0.0.1:8000/#/profile", wait_until="networkidle")

        # Register
        p.locator("#toggle-auth").click()
        p.locator("[name=hoTen]").fill("Sinh viên MămPlan")
        p.locator("[name=email]").fill(email)
        p.locator("[name=password]").fill(password)
        p.locator("[name=confirmPassword]").fill(password)
        p.get_by_role("button", name="Đăng ký", exact=True).click()
        p.wait_for_timeout(500)

        # Login
        p.locator("[name=email]").fill(email)
        p.locator("[name=password]").fill(password)
        p.get_by_role("button", name="Đăng nhập", exact=True).click()
        p.wait_for_timeout(1500)

        # Go to home
        p.goto("http://127.0.0.1:8000/#/home", wait_until="networkidle")
        p.wait_for_timeout(1500)

        # Mobile Screenshot
        mobile_img = artifact_dir / "home_live_mobile.png"
        p.screenshot(path=str(mobile_img), full_page=True)
        print("Captured Mobile screenshot to:", mobile_img)

        # Desktop (1440 x 900)
        p.set_viewport_size({"width": 1440, "height": 900})
        p.wait_for_timeout(500)
        desktop_img = artifact_dir / "home_live_desktop.png"
        p.screenshot(path=str(desktop_img), full_page=False)
        print("Captured Desktop screenshot to:", desktop_img)

        m_ctx.close()
        browser.close()

finally:
    with engine.begin() as cn:
        ids = (
            cn.execute(sa.select(ACCOUNT.c.maTaiKhoan).where(ACCOUNT.c.email == email))
            .scalars()
            .all()
        )
        if ids:
            try:
                hoso = sa.Table("dbo.HoSoAnUong", sa.MetaData(), autoload_with=engine)
                cn.execute(hoso.delete().where(hoso.c.maTaiKhoan.in_(ids)))
            except Exception:
                pass
            cn.execute(ACCOUNT.delete().where(ACCOUNT.c.maTaiKhoan.in_(ids)))
    engine.dispose()
    print("Cleaned up fixture account successfully")
