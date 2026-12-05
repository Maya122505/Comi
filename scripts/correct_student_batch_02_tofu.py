"""Replace the new soup's current version with source-correct soft tofu.

Preserve all previous versions and historical snapshots. Development only.
"""
import argparse
import copy
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path
import sqlalchemy as sa
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# noqa: E402
from backend.app.development_db import development_engine
from backend.app.quan_tri_vien.quan_ly_mon_an import dich_vu as dish_catalog
# noqa: E402
# noqa: E402
from scripts.seed_student_recipe_batch import backup, capture, digest, preserved, schema_hash, seed, t, test_batch

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['rehearse', 'apply'], required=True)
    args = parser.parse_args()
    out = ROOT / 'docs/04-testing/student-recipes-batch-02'
    destination = out / ('tofu-correction-' + args.mode + '.json')
    assert not destination.exists()
    original = (ROOT / 'docs/05-data/student-recipes-batch-02.json').read_bytes()
    source = json.loads(original)
    receipt = json.loads((out / 'apply.json').read_text(encoding='utf8'))
    assert hashlib.sha256(original).hexdigest() == receipt['input_sha256']
    soup = copy.deepcopy(next((r for r in source['recipes'] if r['code'] == 'SV-B12')))
    saved = next((r for r in receipt['recipes'] if r['code'] == 'SV-B12'))
    for line in soup['ingredients']:
        if line['ingredient'] == 'đậu hũ':
            line['ingredient'] = 'đậu hũ non'
    soup['instructions'] = soup['instructions'].replace('đậu cắt miếng', 'đậu hũ non cắt miếng').replace('Cho đậu vào', 'Cho đậu hũ non vào').replace('nấu thêm khoảng3phút', 'nấu thêm khoảng3phút, tránh khuấy mạnh làm nát đậu')
    soup['editorial_note'] += ' Sửa đúng đậu hũ non nguồn, không dùng giá đậu phụ đặc. Thêm hạt nêm nêm cuối tham khảo.25tsp, ngoài1tspướp.'
    for line in soup['ingredients']:
        if line['ingredient'] == 'hạt nêm thịt heo':
            line.update(source_total='1.25', quantity='0.417', rounded=True)
    tofu = dict(name='đậu hũ non', group='Đậu và hạt', standard_unit='g', price_unit='kg', price='30000.00', factors={'g': '1', 'kg': '1000'}, source=dict(product='Đậu hũ non Co.op Select300g', price='9000', pack_quantity='.300', pack_unit='kg', url='https://cooponline.vn/dau-hu-non-coop-select-300g--s250102096', stock_note='Giá web9000đ/gói; trang sản phẩm lúc kiểm tra báo hết hàng, không hứa mua được ngay.'), estimate_note='Đậu non, không đậu rán/đậu trắng đặc.')
    needed = {r['ingredient'] for r in soup['ingredients']}
    data = source | {'recipes': [soup], 'ingredients': [i for i in source['ingredients'] if i['name'] in needed] + [tofu]}
    input_path = ROOT / 'docs/05-data/student-recipes-batch-02-tofu-correction.json'
    encoded = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()
    if input_path.exists():
        assert input_path.read_bytes() == encoded
    else:
        input_path.write_bytes(encoded)
    fingerprint = hashlib.sha256(encoded).hexdigest()
    if args.mode == 'apply':
        rehearsal = json.loads((out / 'tofu-correction-rehearse.json').read_text(encoding='utf8'))
        assert rehearsal['input_sha256'] == fingerprint and rehearsal['rollback_verified']
    engine = development_engine()
    try:
        with engine.connect() as cn:
            before = capture(cn)
            sh = schema_hash(cn)
        assert {n: digest(v) for n, v in before.items()} == receipt['after_hashes'], 'Unexpected data change since original batch; stop for review'
        bk = backup(engine) if args.mode == 'apply' else None
        with engine.connect() as cn:
            tx = cn.begin()
            try:
                ids, changed, _, _ = seed(cn, data | {'recipes': []})
                current = dish_catalog.DichVuMonAn(cn).lay_chi_tiet(saved['maMon'])
                assert current['maPhienBan'] == saved['maPhienBan']
                units = {r['kyHieu']: r['maDonVi'] for r in cn.execute(sa.select(t('DonVi'))).mappings().all()}
                tools = {r['tenDungCu']: r['maDungCu'] for r in cn.execute(sa.select(t('DungCu'))).mappings().all()}
                payload = dict(tenMon=soup['name'], loaiMon=soup['loaiMon'], loaiChayMan=soup['loaiChayMan'], huongDanCheBien=soup['instructions'], expectedToken=current['token'], dungCu=[tools[n] for n in soup['tools']], buaAn=soup['meals'], ingredients=[dict(maNguyenLieu=ids[x['ingredient']], maDonVi=units[x['unit']], soLuong=Decimal(x['quantity'])) for x in soup['ingredients']])
                result = dish_catalog.DichVuMonAn(cn).luu(payload, saved['maMon'])
                results = [dict(code=soup['code'], name=soup['name'], maMon=saved['maMon'], maPhienBan=result['maPhienBan'], cost_one_person=result['quote']['tongDuKien'])]
                checks = test_batch(cn, data, ids, results, [payload])
                after = capture(cn)
                expected = copy.deepcopy(before)
                old_version = next((r for r in expected['PhienBanMon'] if r['maPhienBan'] == saved['maPhienBan']))
                old_version['trangThaiPhienBan'] = 'HET_HIEU_LUC'
                preservation = preserved(expected, after, changed)
                assert schema_hash(cn) == sh and len(after['MonAn']) == len(before['MonAn'])
                assert len(after['PhienBanMon']) == len(before['PhienBanMon']) + 1
                assert digest(before['NguyenLieuKeHoach']) == digest(after['NguyenLieuKeHoach'])
                if args.mode == 'apply':
                    tx.commit()
                else:
                    tx.rollback()
            except BaseException:
                if tx.is_active:
                    tx.rollback()
                raise
        with engine.connect() as cn:
            final = capture(cn)
            assert schema_hash(cn) == sh
        target = after if args.mode == 'apply' else before
        assert all((digest(final[n]) == digest(target[n]) for n in target))
        report = dict(mode=args.mode, input_sha256=fingerprint, backup=bk, checks=checks, recipes=results, rollback_verified=True, preservation=preservation, previous_version=saved['maPhienBan'], only_old_version_status_changed=True, schema_unchanged=True, revision='20261106_0013', counts_before={n: len(v) for n, v in before.items()}, counts_after={n: len(v) for n, v in final.items()}, before_hashes={n: digest(v) for n, v in before.items()}, after_hashes={n: digest(v) for n, v in final.items()})
        destination.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf8')
        print(json.dumps({'mode': args.mode, 'checks': len(checks), 'recipes': results}, ensure_ascii=False))
    finally:
        engine.dispose()
if __name__ == '__main__':
    main()
