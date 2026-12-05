"""Guarded development catalog refresh; no schema change or historical edits."""
import argparse
import copy
import json
import sys
import uuid
from pathlib import Path
import sqlalchemy as sa
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# noqa: E402
from backend.app.development_db import development_engine
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.quan_tri_vien.quan_ly_mon_an import dich_vu as dish_catalog
from backend.app.sinh_vien.ho_so import dich_vu as profile
# noqa: E402
# noqa: E402
from scripts.seed_student_recipe_batch import backup, capture, digest, preserved, schema_hash, t
NEW = ['Nồi chiên không dầu', 'Lò vi sóng', 'Máy xay sinh tố']
OLD_ID = 305
OLD_NAME = 'Nồi đất chịu nhiệt'
NEW_NAME = 'Nồi đất'
OUT = ROOT / 'docs/04-testing/student-tools-20261107'

def exercise(cn, ids):
    checks = []

    def check(name, condition):
        assert condition, name
        checks.append(name)
    before = capture(cn)
    tx = cn.begin_nested()
    try:
        for name in NEW:
            try:
                dish_catalog.DichVuMonAn(cn).them_dung_cu(name)
            except auth.AuthError as e:
                check('duplicate_' + name, e.status == 409)
            else:
                raise AssertionError('Duplicate tool accepted')
        try:
            dish_catalog.DichVuMonAn(cn).them_dung_cu('   ')
        except auth.AuthError as e:
            check('blank_rejected', e.status == 422)
        tag = 'toolscatalog_' + uuid.uuid4().hex
        account = cn.execute(t('TaiKhoan').insert().values(hoTen=tag, email=tag + '@example.invalid', matKhauHash=auth.DichVuXacThuc.bam_mat_khau(uuid.uuid4().hex), vaiTro=auth.STUDENT, trangThai=auth.ACTIVE, soLanDangNhapSai=0, ngayTao=auth.DichVuXacThuc.gio_utc())).inserted_primary_key[0]
        profile.DichVuHoSo(cn).luu(account, 'tools', {'dungCu': list(ids.values())})
        current = profile.DichVuHoSo(cn).lay_hien_tai(account)
        check('new_tools_selectable_in_profile', {r['maDungCu'] for r in current['dungCu']} == set(ids.values()))
        check('tools_do_not_complete_missing_budget_diet', not current['complete'])
        ingredient = cn.execute(sa.select(t('NguyenLieu').c.maNguyenLieu).where(t('NguyenLieu').c.tenNguyenLieu == 'cà tím')).scalar_one()
        unit = cn.execute(sa.select(t('DonVi').c.maDonVi).where(t('DonVi').c.kyHieu == 'g')).scalar_one()
        payload = dict(tenMon=tag, loaiMon='KHAC', loaiChayMan='CHAY', huongDanCheBien='Fixture kiểm tra snapshot dụng cụ; không phải công thức sử dụng. Toàn bộ fixture được rollback.', dungCu=[ids[NEW[0]]], buaAn=['TRUA'], ingredients=[dict(maNguyenLieu=ingredient, maDonVi=unit, soLuong=100)])
        recipe = dish_catalog.DichVuMonAn(cn).luu(payload)
        snapshot = cn.execute(sa.select(t('MonDungCu')).where(t('MonDungCu').c.maPhienBan == recipe['maPhienBan'])).mappings().one()
        check('new_version_captures_tool_name', snapshot['tenDungCuChot'] == NEW[0])
        cn.execute(t('DungCu').update().where(t('DungCu').c.maDungCu == ids[NEW[0]]).values(tenDungCu=tag))
        frozen = cn.execute(sa.select(t('MonDungCu')).where(t('MonDungCu').c.maPhienBan == recipe['maPhienBan'])).mappings().one()
        check('catalog_rename_keeps_published_snapshot', dict(frozen) == dict(snapshot))
    finally:
        tx.rollback()
    check('all_26_tables_match_after_fixture_rollback', all((digest(rows) == digest(capture_rows) for rows, capture_rows in zip(before.values(), capture(cn).values()))))
    return checks

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['rehearse', 'apply'], required=True)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    destination = OUT / (args.mode + '.json')
    assert not destination.exists(), 'Do not rerun or overwrite receipts'
    if args.mode == 'apply':
        receipt = json.loads((OUT / 'rehearse.json').read_text(encoding='utf8'))
        assert receipt['rollback_verified'] and receipt['new_names'] == NEW
    engine = development_engine()
    try:
        with engine.connect() as cn:
            before = capture(cn)
            sh = schema_hash(cn)
        bk = backup(engine) if args.mode == 'apply' else None
        with engine.connect() as cn:
            tx = cn.begin()
            try:
                rows = cn.execute(sa.select(t('DungCu')).with_hint(t('DungCu'), 'WITH (TABLOCKX,HOLDLOCK)', dialect_name='mssql')).mappings().all()
                names = {r['tenDungCu'] for r in rows}
                assert len(rows) == 7 and (not names.intersection(NEW))
                old = next((r for r in rows if r['maDungCu'] == OLD_ID))
                assert old['tenDungCu'] == OLD_NAME and NEW_NAME not in names
                for name in ['MonDungCu', 'DeXuatDungCu']:
                    assert cn.execute(sa.select(sa.func.count()).select_from(t(name)).where(t(name).c.maDungCu == OLD_ID)).scalar_one() == 0
                cn.execute(t('DungCu').update().where(t('DungCu').c.maDungCu == OLD_ID).values(tenDungCu=NEW_NAME))
                ids = {name: dish_catalog.DichVuMonAn(cn).them_dung_cu(name)['maDungCu'] for name in NEW}
                checks = exercise(cn, ids)
                after = capture(cn)
                expected = copy.deepcopy(before)
                next((r for r in expected['DungCu'] if r['maDungCu'] == OLD_ID))['tenDungCu'] = NEW_NAME
                preservation = preserved(expected, after)
                assert len(after['DungCu']) == 10 and schema_hash(cn) == sh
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
        report = dict(mode=args.mode, database='Comi_Development', revision='20261106_0013', schema_unchanged=True, backup=bk, new_names=NEW, new_ids=ids, renamed=dict(maDungCu=OLD_ID, old=OLD_NAME, new=NEW_NAME), deleted=[], checks=checks, rollback_verified=True, preservation=preservation, before_hashes={n: digest(r) for n, r in before.items()}, after_hashes={n: digest(r) for n, r in final.items()}, tools_after=final['DungCu'])
        destination.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf8')
        print(json.dumps(dict(mode=args.mode, checks=len(checks), tools=len(final['DungCu']), new_ids=ids), ensure_ascii=False))
    finally:
        engine.dispose()
if __name__ == '__main__':
    main()
