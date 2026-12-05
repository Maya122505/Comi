"""API and real Edge checks of updated tool catalog, with exact fixture cleanup."""
import json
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
    from backend.app.development_db import development_engine
    from backend.app.main import create_app
    from backend.app.dung_chung.xac_thuc import dich_vu as auth
    from scripts.lean_test_support import cleanup_fixture
    from scripts.seed_student_recipe_batch import capture, digest
    out = ROOT / 'docs/04-testing/student-tools-20261107'
    assert not (out / 'delivery.json').exists()
    receipt = json.loads((out / 'apply.json').read_text(encoding='utf8'))
    engine = development_engine()
    with engine.connect() as cn:
        before = {n: digest(rows) for n, rows in capture(cn).items()}
    assert before == receipt['after_hashes']
    accounts, checks, errors = ([], [], [])
    tag = 'toolsdelivery_' + uuid.uuid4().hex
    email = tag + '@example.invalid'
    password = uuid.uuid4().hex + '!Test'
    server = None

    def check(name, condition):
        assert condition, name
        checks.append(name)
    try:
        accounts.append(auth.DichVuXacThuc.dang_ky(engine, tag, email, password)['maTaiKhoan'])
        app = create_app()
        app.state.db_engine = engine
        sock = socket.socket()
        sock.bind(('127.0.0.1', 0))
        base = 'http://127.0.0.1:' + str(sock.getsockname()[1])
        server = uvicorn.Server(uvicorn.Config(app, log_level='warning', access_log=False))
        thread = threading.Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
        thread.start()
        deadline = time.monotonic() + 15
        while not server.started:
            assert time.monotonic() < deadline
            time.sleep(0.1)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel='msedge', headless=True)
            ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
            check('login', ctx.request.post(base + '/api/auth/login', data={'email': email, 'password': password}).ok)
            response = ctx.request.get(base + '/api/catalog/tools')
            check('catalog_api', response.ok)
            catalog = response.json()
            check('catalog_ten_items', len(catalog) == 10)
            check('catalog_names_exact', {r['tenDungCu'] for r in catalog} == {r['tenDungCu'] for r in receipt['tools_after']})
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)))
            for width in [320, 390, 768, 1440]:
                page.set_viewport_size({'width': width, 'height': 900})
                page.goto(base + '/#/profile')
                card = page.locator('.profile-card').filter(has=page.get_by_role('heading', name='Dụng cụ nấu nướng', exact=True))
                expect(card).to_be_visible()
                card.get_by_role('button', name='Cấu hình', exact=True).click()
                dialog = page.locator('dialog[open]')
                expect(dialog.locator('input[type="checkbox"]')).to_have_count(10)
                check(f'ten_checkboxes_{width}', dialog.locator('input[type="checkbox"]').count() == 10)
                check(f'no_overflow_{width}', dialog.evaluate('d=>d.getBoundingClientRect().width<=innerWidth && d.scrollWidth<=d.clientWidth+1'))
                for name in receipt['new_names']:
                    expect(dialog.get_by_label(name, exact=True)).to_be_attached()
                if width in [390, 1440]:
                    page.screenshot(path=str(out / f'tools-{width}.png'))
                dialog.get_by_role('button', name='Hủy', exact=True).click()
            card.get_by_role('button', name='Cấu hình', exact=True).click()
            dialog = page.locator('dialog[open]')
            dialog.get_by_label('Nồi chiên không dầu', exact=True).check()
            dialog.get_by_role('button', name='Lưu', exact=True).click()
            expect(dialog).not_to_be_visible()
            current = ctx.request.get(base + '/api/profile').json()
            check('selection_saved', [r['tenDungCu'] for r in current['dungCu']] == ['Nồi chiên không dầu'])
            page.reload()
            card.get_by_role('button', name='Cấu hình', exact=True).click()
            expect(page.locator('dialog[open]').get_by_label('Nồi chiên không dầu', exact=True)).to_be_checked()
            check('selection_persisted_reload', True)
            check('no_js_errors', not errors)
            browser.close()
    finally:
        if server:
            server.should_exit = True
            thread.join(timeout=10)
        cleanup_fixture(engine, accounts, {}, tag)
        with engine.connect() as cn:
            after = {n: digest(rows) for n, rows in capture(cn).items()}
        engine.dispose()
        check('all_26_hashes_match_after_cleanup', before == after)
    report = dict(checks=checks, check_count=len(checks), javascript_errors=errors, after_hashes=after, preservation=True)
    (out / 'delivery.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(dict(checks=len(checks), js_errors=errors, preservation=True)))
if __name__ == '__main__':
    main()
