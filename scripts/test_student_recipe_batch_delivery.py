"""Real SQL/API/Edge delivery test of the six seeded recipes; exact fixture cleanup."""
import argparse
import hashlib
import json
import socket
import sys
import threading
import time
import uuid
from decimal import Decimal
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
    parser = argparse.ArgumentParser()
    parser.add_argument('--batch', choices=['01', '02', '03'], default='01')
    parser.add_argument('--legacy749', action='store_true')
    args = parser.parse_args()
    out = ROOT / ('docs/04-testing/legacy-recipe-749-correction' if args.legacy749 else f'docs/04-testing/student-recipes-batch-{args.batch}')
    correction_path = out / 'tofu-correction-apply.json'
    destination = out / ('delivery-final.json' if correction_path.exists() else 'delivery.json')
    assert not destination.exists(), 'Preserve existing evidence'
    receipt = json.loads((out / 'apply.json').read_text(encoding='utf8'))
    input_path = ROOT / ('docs/05-data/legacy-recipe-749-correction.json' if args.legacy749 else f'docs/05-data/student-recipes-batch-{args.batch}.json')
    source = json.loads(input_path.read_text(encoding='utf8'))
    assert hashlib.sha256(input_path.read_bytes()).hexdigest() == receipt['input_sha256']
    if correction_path.exists():
        correction = json.loads(correction_path.read_text(encoding='utf8'))
        correction_input = ROOT / f'docs/05-data/student-recipes-batch-{args.batch}-tofu-correction.json'
        assert hashlib.sha256(correction_input.read_bytes()).hexdigest() == correction['input_sha256']
        corrected_source = json.loads(correction_input.read_text(encoding='utf8'))
        overrides = {r['code']: r for r in correction['recipes']}
        source_overrides = {r['code']: r for r in corrected_source['recipes']}
        receipt['recipes'] = [overrides.get(r['code'], r) for r in receipt['recipes']]
        source['recipes'] = [source_overrides.get(r['code'], r) for r in source['recipes']]
    engine = development_engine()
    with engine.connect() as cn:
        before = {n: digest(r) for n, r in capture(cn).items()}
    accounts, checks, errors = ([], [], [])
    tag = 'studentdelivery_' + uuid.uuid4().hex
    password = uuid.uuid4().hex + '!Test'
    server = None

    def check(name, value):
        assert value, name
        checks.append(name)
    try:
        email = tag + '@example.invalid'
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
            assert time.monotonic() < deadline, 'Test server failed to start'
            time.sleep(0.1)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel='msedge', headless=True)
            context = browser.new_context(viewport={'width': 1440, 'height': 900})
            login = context.request.post(base + '/api/auth/login', data={'email': email, 'password': password})
            check('student_login', login.ok)
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            for saved, original in zip(receipt['recipes'], source['recipes']):
                listing = context.request.get(base + '/api/catalog/dishes', params={'q': saved['name']}).json()
                check(saved['code'] + '_api_search', any((r['maMon'] == saved['maMon'] for r in listing['items'])))
                response = context.request.get(base + '/api/catalog/dishes/' + str(saved['maMon']))
                check(saved['code'] + '_api_detail', response.ok)
                data = response.json()
                check(saved['code'] + '_recipe_exact', data['huongDanCheBien'] == original['instructions'] and data['maPhienBan'] == saved['maPhienBan'] and (len(data['ingredients']) == len(original['ingredients'])))
                check(saved['code'] + '_native_units', sorted(((Decimal(str(i['soLuong'])), i['donVi']) for i in data['ingredients'])) == sorted(((Decimal(i['quantity']), i['unit']) for i in original['ingredients'])))
            for width in [320, 390, 768, 1440]:
                page.set_viewport_size({'width': width, 'height': 900})
                page.goto(base + '/#/dishes')
                expect(page.locator('#student-catalog-search')).to_be_visible()
                for saved in receipt['recipes']:
                    page.locator('#student-catalog-search [name=q]').fill(saved['name'])
                    page.locator('#student-catalog-search button').click()
                    card = page.locator('.catalog-dish').filter(has=page.get_by_role('heading', name=saved['name'], exact=True))
                    expect(card).to_be_visible()
                    card.get_by_role('button', name='Xem công thức').click()
                    expect(page.locator('dialog[open] .recipe-reference-note')).to_be_visible()
                    check(f"{saved['code']}_ui_{width}", page.locator('dialog[open]').evaluate('d=>d.getBoundingClientRect().width<=innerWidth && d.scrollWidth<=d.clientWidth+1'))
                    if saved['code'] == receipt['recipes'][-1]['code']:
                        page.screenshot(path=str(out / f'catalog-{width}.png'))
                    page.locator('dialog[open]').get_by_role('button', name='Đóng', exact=True).click()
                check(f'no_page_overflow_{width}', page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
            check('no_javascript_errors', not errors)
            context.close()
            browser.close()
    finally:
        if server:
            server.should_exit = True
            thread.join(timeout=10)
        cleanup_fixture(engine, accounts, {}, tag)
        with engine.connect() as cn:
            after = {n: digest(r) for n, r in capture(cn).items()}
        engine.dispose()
        check('all_26_tables_match_after_cleanup', before == after)
    result = {'checks': checks, 'check_count': len(checks), 'javascript_errors': errors, 'database': 'Comi_Development', 'revision': '20261106_0013', 'preservation': before == after, 'before_hashes': before, 'after_hashes': after}
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps({'checks': len(checks), 'js_errors': errors, 'preservation': before == after}))
if __name__ == '__main__':
    main()
