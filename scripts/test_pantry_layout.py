"""Pantry sections and controls: actual SPA, isolated API fixtures, no SQL writes."""

import copy
import json
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

GROUPS = [('Đậu và hạt', 1), ('Gia vị', 17), ('Ngũ cốc và bột', 5),
          ('Nước dùng', 1), ('Rau củ quả và nấm', 2), ('Thủy sản', 1)]
STOCK = []
for group, count in GROUPS:
    for number in range(count):
        STOCK.append(dict(maNguyenLieu=f'NL{len(STOCK)+1}', tenNguyenLieu=f'{group} {number+1}', tenNhom=group))
ADDED = dict(maNguyenLieu='NL99', tenNguyenLieu='Trứng', tenNhom='Trứng và sữa')
SEEDED = dict(maNguyenLieu='NL100', tenNguyenLieu='Muối', tenNhom='Gia vị')


def main():
    checks = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='msedge', headless=True)
        for width in (320, 360, 440, 1440):
            for case in ('normal', 'empty', 'load-error', 'long-text'):
                state = dict(stock=copy.deepcopy(STOCK) if case != 'empty' else [], fail=case == 'load-error')
                if case == 'long-text':
                    state['stock'][0]['tenNguyenLieu'] = 'Nguyên liệu có tên dài ' * 6
                    state['stock'][0]['tenNhom'] = 'Nhóm nguyên liệu có tên dài cần xuống dòng trên màn hình nhỏ'
                ctx = browser.new_context(viewport=dict(width=width, height=900))
                page = ctx.new_page()
                errors = []
                page.on('pageerror', lambda e: errors.append(str(e)))

                def api(route):
                    path = urlsplit(route.request.url).path
                    method = route.request.method
                    status = 200
                    if path == '/api/auth/me':
                        data = dict(account=dict(maTaiKhoan=123, hoTen='Fixture', email='fixture@example.invalid', vaiTro='SINH_VIEN'), csrfToken='fixture', destination='home', profileComplete=True)
                    elif path == '/api/health':
                        data = dict(status='ok', database='not_checked')
                    elif path == '/api/pantry':
                        if method == 'GET' and state['fail']:
                            status, data = 503, dict(error=dict(message='Lỗi tải Kho thử nghiệm.'))
                        else:
                            if method == 'PUT':
                                assert route.request.post_data_json == dict(maNguyenLieu='NL99')
                                state['stock'].append(ADDED)
                            data = dict(items=state['stock'])
                    elif path.startswith('/api/pantry/') and method == 'DELETE':
                        state['stock'] = [x for x in state['stock'] if x['maNguyenLieu'] != path.rsplit('/', 1)[-1]]
                        data = dict(items=state['stock'])
                    elif path == '/api/pantry/seed-basics':
                        state['stock'].append(SEEDED)
                        data = dict(items=state['stock'], addedCount=1, message='Fixture seed')
                    elif path == '/api/catalog/ingredients':
                        data = [ADDED]
                    elif path == '/api/catalog/dishes':
                        data = dict(items=[], totalPages=1, hasMore=False, total=0)
                    elif path == '/api/menus/week':
                        data = dict(days=[], plan=None)
                    else:
                        data = dict(items=[])
                    route.fulfill(status=status, content_type='application/json', body=json.dumps(data))

                ctx.route('**/api/**', api)
                page.goto('http://127.0.0.1:8000/#/pantry', wait_until='networkidle')
                container = page.locator('.pantry-page-card')
                expect(container.locator(':scope > .pantry-section')).to_have_count(3)
                assert 'card' not in container.get_attribute('class').split()
                if case == 'load-error':
                    expect(page.get_by_text('Lỗi tải Kho thử nghiệm.', exact=True)).to_be_visible()
                    state['fail'] = False
                    page.get_by_role('button', name='Thử tải lại Kho').click()
                initial = len(state['stock'])
                expect(page.locator('#pantry-saved-count')).to_have_text(str(initial))
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width, case)
                seed = page.locator('#pantry-seed-basics')
                expect(seed).to_be_visible()
                assert seed.evaluate('e=>getComputedStyle(e).color') == page.locator('.pantry-catalog-add h2').evaluate('e=>getComputedStyle(e).color')
                if initial:
                    first = page.locator('details.pantry-group').first
                    summary = first.locator('summary')
                    summary.click()
                    expect(first).to_have_attribute('open', '')
                    summary.hover()
                    assert summary.evaluate('e=>getComputedStyle(e).backgroundColor') != 'rgb(231, 165, 69)'
                    expect(first.locator('.pantry-chip-del').first).to_be_visible()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    summary.click()
                page.locator('#pantry-catalog-input').fill('Trứng')
                page.get_by_role('button', name='+ Lưu Trứng', exact=True).click()
                expect(page.locator('#pantry-saved-count')).to_have_text(str(initial+1))
                if page.locator('.floating-next-close').count():
                    page.locator('.floating-next-close').click()
                added_group = page.locator('details.pantry-group').filter(has=page.get_by_role('heading', name='Trứng và sữa', exact=True))
                if added_group.get_attribute('open') is None:
                    added_group.locator('summary').click()
                expect(page.get_by_role('button', name='Xóa Trứng', exact=True)).to_be_visible()
                page.get_by_role('button', name='Xóa Trứng', exact=True).click()
                expect(page.locator('#pantry-saved-count')).to_have_text(str(initial))
                seed.click()
                expect(page.locator('#pantry-saved-count')).to_have_text(str(initial+1))
                if page.locator('.floating-next-close').count():
                    page.locator('.floating-next-close').click()
                page.locator('#pantry-search').click()
                expect(page.locator('#pantry-results')).to_be_visible()
                page.locator('#pantry-results-close').click()
                expect(page.locator('#pantry-results')).to_be_hidden()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                if width >= 960:
                    add = page.locator('.pantry-catalog-add').bounding_box()
                    saved = page.locator('.pantry-saved-section').bounding_box()
                    suggested = page.locator('.pantry-suggestions-card').bounding_box()
                    assert saved['x'] > add['x'] and abs(saved['y']-add['y']) < 2
                    assert 10 <= suggested['y']-(add['y']+add['height']) <= 24, (add, suggested)
                assert not errors, errors
                checks.append(dict(width=width, case=case, passed=True))
                ctx.close()
        browser.close()
    print(json.dumps(dict(checks=checks, count=len(checks), database_writes=0, screenshots=0)))


if __name__ == '__main__':
    main()
