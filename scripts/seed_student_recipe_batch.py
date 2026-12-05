"""Guarded additive development seed through services; no DDL or deletion.

Rehearsal rolls back catalog and tagged test history. Apply requires its matching
receipt and a verified COPY_ONLY backup. Published historical recipes are never
updated; existing ingredient reference prices/factors are the explicit scope.
"""
import argparse
import datetime as dt
import hashlib
import json
import sys
import time
import uuid
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
import sqlalchemy as sa
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# noqa: E402
from backend.app.development_db import development_engine
# noqa: E402
from backend.app.models import metadata
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.quan_tri_vien.quan_ly_mon_an import dich_vu as dish_catalog
from backend.app.quan_tri_vien.quan_ly_nguyen_lieu import dich_vu as ingredient_catalog
from backend.app.sinh_vien.thuc_don import dich_vu as menus
from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning
from backend.app.sinh_vien.ho_so import dich_vu as profile
from backend.app.sinh_vien.di_cho import dich_vu as shopping
# noqa: E402
INPUT = ROOT / 'docs/05-data/student-recipes-batch-01.json'
OUT = ROOT / 'docs/04-testing/student-recipes-batch-01'

def t(name):
    return metadata.tables['dbo.' + name]

def digest(rows):
    values = sorted((json.dumps(dict(r), ensure_ascii=False, sort_keys=True, default=str) for r in rows))
    return hashlib.sha256('\n'.join(values).encode()).hexdigest()

def capture(cn):
    assert cn.exec_driver_sql('SELECT DB_NAME()').scalar_one() == 'Comi_Development'
    assert cn.exec_driver_sql('SELECT version_num FROM dbo.alembic_version').scalar_one() in {'20261106_0013', '20261107_0014'}
    return {obj.name: [dict(r) for r in cn.execute(sa.select(obj)).mappings().all()] for obj in metadata.sorted_tables}

def schema_hash(cn):
    return digest(cn.exec_driver_sql("SELECT TABLE_NAME,COLUMN_NAME,DATA_TYPE,IS_NULLABLE,NUMERIC_PRECISION,NUMERIC_SCALE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='dbo' ORDER BY TABLE_NAME,ORDINAL_POSITION").mappings().all())

def preserved(before, after, allowed_ingredients=()):
    allowed = set(allowed_ingredients)
    checks = {}
    for name, old_rows in before.items():
        obj = t(name)
        keys = [c.name for c in obj.primary_key]
        current = {tuple((r[k] for k in keys)): r for r in after[name]}
        old = [r for r in old_rows if name not in {'NguyenLieu', 'NguyenLieuDonVi'} or r['maNguyenLieu'] not in allowed]
        assert all((tuple((r[k] for k in keys)) in current for r in old)), (name, 'missing original key')
        assert digest(old) == digest([current[tuple((r[k] for k in keys))] for r in old]), (name, 'modified original rows')
        checks[name] = {'original_rows_preserved': len(old), 'match': True}
    return checks

def seed(cn, data):
    units = {r['kyHieu']: r['maDonVi'] for r in cn.execute(sa.select(t('DonVi'))).mappings().all()}
    groups = {r['tenNhom']: r['maNhom'] for r in cn.execute(sa.select(t('NhomNguyenLieu'))).mappings().all()}
    tools = {r['tenDungCu']: r['maDungCu'] for r in cn.execute(sa.select(t('DungCu'))).mappings().all() if r['trangThai'] == 'DANG_SU_DUNG'}
    old = {r['tenNguyenLieu']: r for r in cn.execute(sa.select(t('NguyenLieu'))).mappings().all()}
    existing_names = set(cn.execute(sa.select(t('PhienBanMon').c.tenMon)).scalars().all())
    assert not existing_names.intersection((r['name'] for r in data['recipes'])), 'Recipe already exists; do not duplicate seed'
    ids = {name: old[name]['maNguyenLieu'] for name in data.get('reuse_ingredients', []) if old[name]['trangThai'] == 'DANG_SU_DUNG'}
    changed = []
    for item in data['ingredients']:
        name = item['name']
        old_row = old.get(name)
        if old_row:
            assert old_row['trangThai'] == 'DANG_SU_DUNG'
            assert old_row['maDonViChuan'] == units[item['standard_unit']]
        payload = dict(tenNguyenLieu=name, maNhom=groups[item['group']], maDonViChuan=units[item['standard_unit']], maDonViTinhGia=units[item['price_unit']], giaThamChieu=Decimal(item['price']), factors=[dict(maDonVi=units[u], heSoQuyDoi=Decimal(f)) for u, f in item['factors'].items()])
        if old_row:
            payload['expectedToken'] = ingredient_catalog.DichVuNguyenLieu(cn).lay_chi_tiet(old_row['maNguyenLieu'])['token']
            changed.append(old_row['maNguyenLieu'])
        result = ingredient_catalog.DichVuNguyenLieu(cn).luu(payload, old_row['maNguyenLieu'] if old_row else None)
        ids[name] = result['maNguyenLieu']
    results, payloads = ([], [])
    for r in data['recipes']:
        payload = dict(tenMon=r['name'], loaiMon=r['loaiMon'], loaiChayMan=r['loaiChayMan'], huongDanCheBien=r['instructions'], dungCu=[tools[n] for n in r['tools']], buaAn=r['meals'], ingredients=[dict(maNguyenLieu=ids[x['ingredient']], maDonVi=units[x['unit']], soLuong=Decimal(x['quantity'])) for x in r['ingredients']])
        result = dish_catalog.DichVuMonAn(cn).luu(payload)
        assert result['quote']['complete'] and Decimal(result['quote']['tongDuKien']) > 0
        results.append({'code': r['code'], 'name': r['name'], 'maMon': result['maMon'], 'maPhienBan': result['maPhienBan'], 'cost_one_person': result['quote']['tongDuKien']})
        payloads.append(payload)
    return (ids, changed, results, payloads)

def independent_cost(cn, lines, people):
    total = 0
    for line in lines:
        ing = ingredient_catalog.DichVuNguyenLieu(cn).lay_chi_tiet(line['maNguyenLieu'])
        factors = {f['maDonVi']: Fraction(f['heSoQuyDoi']) for f in ing['factors']}
        raw = Fraction(line['soLuong']) * people * factors[line['maDonVi']] * Fraction(ing['giaThamChieu']) / factors[ing['maDonViTinhGia']]
        total += (2 * raw.numerator + raw.denominator) // (2 * raw.denominator)
    return Decimal(total)

def test_batch(cn, data, ids, results, payloads):
    checks = []

    def check(name, condition):
        assert condition, name
        checks.append(name)
    before = capture(cn)
    nested = cn.begin_nested()
    try:
        tag = 'studentbatch_' + uuid.uuid4().hex
        account = cn.execute(t('TaiKhoan').insert().values(hoTen=tag, email=tag + '@example.invalid', matKhauHash=auth.DichVuXacThuc.bam_mat_khau(uuid.uuid4().hex), vaiTro=auth.STUDENT, trangThai=auth.ACTIVE, soLanDangNhapSai=0, ngayTao=auth.DichVuXacThuc.gio_utc())).inserted_primary_key[0]
        profile.DichVuHoSo(cn).luu(account, 'budget', {'nganSachTuan': Decimal('1000000'), 'soNguoiAn': 1})
        tool_ids = sorted({v for p in payloads for v in p['dungCu']})
        profile.DichVuHoSo(cn).luu(account, 'tools', {'dungCu': tool_ids})
        profile.DichVuHoSo(cn).luu(account, 'diet', {'cheDoAn': 'AN_MAN', 'ngayAnChay': []})
        profile.DichVuHoSo(cn).luu(account, 'avoid', {'diUng': [], 'khongMuonAn': []})
        ctx = planning.DichVuLapThucDon(cn).tao_ngu_canh(account, time.monotonic() + 20)
        for result, payload in zip(results, payloads):
            vid = result['maPhienBan']
            check(result['code'] + '_eligible', vid in ctx['templates'])
            check(result['code'] + '_independent_total', independent_cost(cn, payload['ingredients'], 1) == ctx['templates'][vid]['cost'] == Decimal(result['cost_one_person']))
        profile.DichVuHoSo(cn).luu(account, 'budget', {'nganSachTuan': Decimal('1000000'), 'soNguoiAn': 3})
        ctx3 = planning.DichVuLapThucDon(cn).tao_ngu_canh(account, time.monotonic() + 20)
        for result, payload in zip(results, payloads):
            check(result['code'] + '_three_people_before_rounding', independent_cost(cn, payload['ingredients'], 3) == ctx3['templates'][result['maPhienBan']]['cost'])
        profile.DichVuHoSo(cn).luu(account, 'budget', {'nganSachTuan': Decimal('1000000'), 'soNguoiAn': 1})
        start = menus.DichVuThucDon.dau_tuan()
        ctx = planning.DichVuLapThucDon(cn).tao_ngu_canh(account, time.monotonic() + 20)
        assert len(results) <= 14, 'Split larger test fixtures across weeks'
        meals = []
        used_slots = set()
        for result, payload in zip(results, payloads):
            date, meal = next(((start + dt.timedelta(days=offset), meal) for offset in range(7) for meal in payload['buaAn'] if (start + dt.timedelta(days=offset), meal) not in used_slots))
            used_slots.add((date, meal))
            meals.append(dict(date=date.isoformat(), loaiBua=meal, count=1, versions=[result['maPhienBan']], types=[payload['loaiMon']]))
        preview = planning.DichVuLapThucDon.du_lieu_xem_truoc(ctx, account, start, meals)
        plan_id = planning.DichVuLapThucDon(cn).xac_nhan(account, preview['proof'])['maThucDon']
        saved = menus.DichVuThucDon(cn).doc_tuan(account, start)
        check('confirmed_total_is_sum_lines', Decimal(saved['plan']['tongDuToan']) == sum((Decimal(r['cost_one_person']) for r in results)))
        meal_ids = list(cn.execute(sa.select(t('BuaAn').c.maBuaAn).where(t('BuaAn').c.maThucDon == plan_id)).scalars().all())
        batch = shopping.DichVuDiCho(cn).tao(account, plan_id, None, meal_ids)['maDotMua']
        detail = shopping.DichVuDiCho(cn).lay_chi_tiet(account, batch)
        check('shopping_sum_source_snapshots', detail['tongDuToan'] == saved['plan']['tongDuToan'])
        check('one_checklist_per_ingredient', detail['total'] == len({x['maNguyenLieu'] for x in detail['ingredients']}))
        unit_labels = dict(cn.execute(sa.select(t('DonVi').c.maDonVi, t('DonVi').c.kyHieu)).all())
        expected_units = {unit_labels[line['maDonVi']] for payload in payloads for line in payload['ingredients']}
        check('source_units_preserved', {s['kyHieuDonViChot'] for x in detail['ingredients'] for s in x['sources']} == expected_units)
        frozen = [dict(r) for r in cn.execute(sa.select(t('NguyenLieuKeHoach')).where(t('NguyenLieuKeHoach').c.maBuaAn.in_(meal_ids))).mappings().all()]
        first_ingredient = payloads[0]['ingredients'][0]['maNguyenLieu']
        cn.execute(t('NguyenLieu').update().where(t('NguyenLieu').c.maNguyenLieu == first_ingredient).values(giaThamChieu=Decimal('999999')))
        changed_recipe = dish_catalog.DichVuMonAn(cn).luu(payloads[0] | {'tenMon': 'Fixture new recipe version', 'expectedToken': dish_catalog.DichVuMonAn(cn).lay_chi_tiet(results[0]['maMon'])['token']}, results[0]['maMon'])
        check('new_version_keeps_old_reference', changed_recipe['maPhienBan'] != results[0]['maPhienBan'])
        check('historical_total_after_catalog_change', menus.DichVuThucDon(cn).doc_tuan(account, start)['plan']['tongDuToan'] == saved['plan']['tongDuToan'] and shopping.DichVuDiCho(cn).lay_chi_tiet(account, batch)['tongDuToan'] == detail['tongDuToan'])
        check('historical_snapshot_rows_unchanged', digest(frozen) == digest(cn.execute(sa.select(t('NguyenLieuKeHoach')).where(t('NguyenLieuKeHoach').c.maBuaAn.in_(meal_ids))).mappings().all()))
        profile.DichVuHoSo(cn).luu(account, 'diet', {'cheDoAn': 'CHAY_TRUONG', 'ngayAnChay': []})
        vegetarian = planning.DichVuLapThucDon(cn).tao_ngu_canh(account, time.monotonic() + 20)
        pool = planning.DichVuLapThucDon.mon_hop_le(vegetarian, meals[0])
        check('vegetarian_excludes_meat_seasoning', all((x['loaiChayMan'] == 'CHAY' for x in pool)) and (not {r['maPhienBan'] for r, p in zip(results, payloads) if p['loaiChayMan'] == 'MAN'}.intersection((x['maPhienBan'] for x in pool))))
        if data.get('verify_diets'):
            day = start + dt.timedelta(days=1)
            following = day + dt.timedelta(days=1)
            profile.DichVuHoSo(cn).luu(account, 'diet', {'cheDoAn': 'CHAY_LINH_HOAT', 'ngayAnChay': [day], 'ngayKhongAnChay': [following]})
            flexible = planning.DichVuLapThucDon(cn).tao_ngu_canh(account, time.monotonic() + 20)
            for result, payload in zip(results, payloads):
                meal = {'date': day.isoformat(), 'loaiBua': payload['buaAn'][0]}
                expected = payload['loaiChayMan'] == 'CHAY'
                for label, context, date, visible in (('normal', ctx, day, True), ('vegetarian', vegetarian, day, expected), ('flex_vegetarian_day', flexible, day, expected), ('flex_normal_day', flexible, following, True)):
                    candidates = planning.DichVuLapThucDon.mon_hop_le(context, meal | {'date': date.isoformat()})
                    check(f"{result['code']}_{label}", any((row['maMon'] == result['maMon'] for row in candidates)) == visible)
        profile.DichVuHoSo(cn).luu(account, 'diet', {'cheDoAn': 'AN_MAN', 'ngayAnChay': []})
        profile.DichVuHoSo(cn).luu(account, 'avoid', {'diUng': [first_ingredient], 'khongMuonAn': []})
        avoid = planning.DichVuLapThucDon(cn).tao_ngu_canh(account, time.monotonic() + 20)
        check('ingredient_avoid_filters_new_dish', changed_recipe['maPhienBan'] not in avoid['templates'])
    finally:
        nested.rollback()
    after = capture(cn)
    check('all_26_tables_restored_after_fixture_rollback', all((digest(before[n]) == digest(after[n]) for n in before)))
    return checks

def backup(engine):
    with engine.connect() as cn:
        directory = cn.exec_driver_sql("SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))").scalar_one()
    assert directory
    path = directory.rstrip('\\/') + '\\MamPlan_StudentBatch01_' + dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S') + '_' + uuid.uuid4().hex[:8] + '.bak'
    be = development_engine(autocommit=True)
    try:
        with be.connect() as cn:
            cursor = cn.connection.driver_connection.cursor()
            try:
                cursor.execute('BACKUP DATABASE [Comi_Development] TO DISK = ? WITH COPY_ONLY,CHECKSUM', path)
                while cursor.nextset():
                    pass
                cursor.execute('RESTORE VERIFYONLY FROM DISK = ? WITH CHECKSUM', path)
                while cursor.nextset():
                    pass
            finally:
                cursor.close()
    finally:
        be.dispose()
    return {'path': path, 'verifyonly': True, 'copy_only': True}

def main():
    global INPUT, OUT
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['rehearse', 'apply'], required=True)
    parser.add_argument('--batch', choices=[f'{i:02d}' for i in range(1, 18)], default='01')
    args = parser.parse_args()
    INPUT = ROOT / f'docs/05-data/student-recipes-batch-{args.batch}.json'
    OUT = ROOT / f'docs/04-testing/student-recipes-batch-{args.batch}'
    OUT.mkdir(parents=True, exist_ok=True)
    destination = OUT / (args.mode + '.json')
    assert not destination.exists(), 'Existing receipt: no automatic rerun'
    raw = INPUT.read_bytes()
    data = json.loads(raw)
    fingerprint = hashlib.sha256(raw).hexdigest()
    if args.mode == 'apply':
        receipt = json.loads((OUT / 'rehearse.json').read_text(encoding='utf8'))
        assert receipt['input_sha256'] == fingerprint and receipt['rollback_verified']
    engine = development_engine()
    try:
        with engine.connect() as cn:
            before = capture(cn)
            schema = schema_hash(cn)
            revision = cn.exec_driver_sql('SELECT version_num FROM dbo.alembic_version').scalar_one()
        bk = backup(engine) if args.mode == 'apply' else None
        with engine.connect() as cn:
            tx = cn.begin()
            try:
                # Serialize this additive batch against other catalog writes.
                lock = cn.exec_driver_sql("DECLARE @r int; EXEC @r=sp_getapplock @Resource=N'MamPlanStudentBatch01',@LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=10000; SELECT @r").scalar_one()
                assert lock >= 0
                ids, changed, results, payloads = seed(cn, data)
                checks = test_batch(cn, data, ids, results, payloads)
                after = capture(cn)
                preservation = preserved(before, after, changed)
                assert schema_hash(cn) == schema
                assert len(after['MonAn']) - len(before['MonAn']) == len(results)
                assert len(after['PhienBanMon']) - len(before['PhienBanMon']) == len(results)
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
            assert schema_hash(cn) == schema
            if args.mode == 'rehearse':
                assert all((digest(before[n]) == digest(final[n]) for n in before))
            else:
                preserved(before, final, changed)
                assert all((digest(after[n]) == digest(final[n]) for n in after))
        report = dict(mode=args.mode, input_sha256=fingerprint, database='Comi_Development', revision=revision, schema_unchanged=True, backup=bk, checks=checks, rollback_verified=True, recipes=results, ingredients=ids, existing_ingredients_updated=changed, preservation=preservation, counts_before={n: len(r) for n, r in before.items()}, counts_after={n: len(r) for n, r in final.items()}, fixture_history_persisted=False)
        report['before_hashes'] = {n: digest(r) for n, r in before.items()}
        report['after_hashes'] = {n: digest(r) for n, r in final.items()}
        destination.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf8')
        print(json.dumps({'mode': args.mode, 'checks': len(checks), 'recipes': results, 'receipt': str(destination)}, ensure_ascii=False))
    finally:
        engine.dispose()
if __name__ == '__main__':
    main()
