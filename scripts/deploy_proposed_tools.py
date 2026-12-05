"""Verify and deploy the approved proposed-tools migration on development."""
import json
import sys
import uuid
from decimal import Decimal
from pathlib import Path
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.development_db import development_engine
from backend.app.dung_chung.xac_thuc import dich_vu as auth
from backend.app.quan_tri_vien.duyet_de_xuat import dich_vu as moderation
from backend.app.sinh_vien.de_xuat_mon import dich_vu as proposals
from scripts.seed_student_recipe_batch import ROOT, backup, digest, t
OLD = '20261107_0014'
NEW = '20261114_0015'

def snapshot(cn):
    return {table.name: digest([dict(row) for row in cn.execute(sa.select(table)).mappings()]) for table in t('TaiKhoan').metadata.tables.values() if table.name != 'DeXuatDungCuMoi'}

def revision(cn):
    return cn.exec_driver_sql('SELECT version_num FROM dbo.alembic_version').scalar_one()

def upgrade(cn):
    config = Config(str(ROOT / 'backend/alembic.ini'))
    config.attributes.update(connection=cn, proposed_tools_backup_verified=True)
    command.upgrade(config, NEW)

def verify_flow(cn):
    accounts = t('TaiKhoan')
    student, admin = [cn.scalar(sa.select(accounts.c.maTaiKhoan).where(accounts.c.vaiTro == role)) for role in ('SINH_VIEN', 'QUAN_TRI_VIEN')]
    tools = t('DungCu')
    tool = cn.scalar(sa.select(tools.c.maDungCu).where(tools.c.trangThai == 'DANG_SU_DUNG'))
    ingredients = t('NguyenLieu')
    ingredient = cn.execute(sa.select(ingredients).where(ingredients.c.tenNguyenLieu == 'cà chua')).mappings().one()
    label = 'Dụng cụ kiểm thử ' + uuid.uuid4().hex[:8]
    payload = dict(tenMon=label, loaiMon='XAO', loaiChayMan='CHAY', huongDanCheBien='Rửa cà chua và nấu chín.', buaAn=['TRUA'], dungCu=[], dungCuMoi=[label], ingredients=[dict(maNguyenLieu=ingredient['maNguyenLieu'], maDonVi=ingredient['maDonViChuan'], soLuong=Decimal('100'), tenNguyenLieuMoi=None, tenDonViDeXuat=None, giaUocTinh=None)])
    result = proposals.DichVuDeXuatMon(cn).gui_de_xuat(student, payload)
    identity = result['maDeXuat']
    assert not result['privateReady']
    detail = moderation.DichVuDuyetDeXuat(cn).lay_chi_tiet(identity)
    assert detail['dungCuMoi'] == [label]
    approval = payload | dict(dungCu=[tool], mapping=[dict(soDong=detail['ingredients'][0]['soDong'], maNguyenLieu=ingredient['maNguyenLieu'])])
    try:
        moderation.DichVuDuyetDeXuat(cn).duyet(admin, identity, approval)
    except auth.AuthError as error:
        assert error.code == 'INVALID_TOOL_MAPPING'
    else:
        raise AssertionError('Approval without a tool mapping succeeded')
    moderation.DichVuDuyetDeXuat(cn).duyet(admin, identity, approval | {'toolMapping': {label: tool}})
    approved = t('DeXuatMon')
    assert cn.scalar(sa.select(approved.c.trangThaiDuyet).where(approved.c.maDeXuat == identity)) == 'DA_DUYET'

def main():
    engine = development_engine()
    receipt = ROOT / 'docs/04-testing/proposed-tools-0015/deploy.json'
    assert not receipt.exists()
    with engine.connect() as cn:
        assert cn.exec_driver_sql('SELECT DB_NAME()').scalar_one() == 'Comi_Development'
        assert revision(cn) == OLD
        before = snapshot(cn)
    backup_result = backup(engine)
    with engine.connect() as cn:
        transaction = cn.begin()
        try:
            upgrade(cn)
            assert revision(cn) == NEW and snapshot(cn) == before
            verify_flow(cn)
        finally:
            transaction.rollback()
        assert revision(cn) == OLD and snapshot(cn) == before
        assert cn.exec_driver_sql("SELECT OBJECT_ID('dbo.DeXuatDungCuMoi')").scalar_one() is None
    with engine.begin() as cn:
        assert revision(cn) == OLD and snapshot(cn) == before
        upgrade(cn)
        assert revision(cn) == NEW and snapshot(cn) == before
        inspector = sa.inspect(cn)
        assert inspector.get_pk_constraint('DeXuatDungCuMoi', schema='dbo')['constrained_columns'] == ['maDeXuat', 'tenDungCu']
        assert len(inspector.get_foreign_keys('DeXuatDungCuMoi', schema='dbo')) == 1
        assert cn.exec_driver_sql("SELECT name FROM sys.check_constraints WHERE parent_object_id=OBJECT_ID('dbo.DeXuatDungCuMoi') AND is_disabled=0 AND is_not_trusted=0").scalar_one() == 'CK_DeXuatDungCuMoi_Ten'
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps({'revision': NEW, 'backup': backup_result, 'oldTablesPreserved': len(before), 'rollbackVerified': True, 'studentAndModeratorFlow': 'PASS'}, ensure_ascii=False, indent=2), encoding='utf8')
    engine.dispose()
    print('0015 PASS: backup, SQL rehearsal, rollback, deployment')
if __name__ == '__main__':
    main()
