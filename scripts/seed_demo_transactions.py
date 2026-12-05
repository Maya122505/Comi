"""User-authorized isolated development transactions through existing services."""
import datetime as dt
import json
import secrets
import sys
import uuid
from decimal import Decimal
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def main():
    import sqlalchemy as sa
    from backend.app.development_db import development_engine
    from backend.app.models import metadata
    from backend.app.dung_chung.xac_thuc import dich_vu as auth
    from backend.app.sinh_vien.thuc_don import dich_vu as menus
    from backend.app.quan_tri_vien.duyet_de_xuat import dich_vu as moderation
    from backend.app.sinh_vien.lap_thuc_don import dich_vu as planning
    from backend.app.sinh_vien.ho_so import dich_vu as profile
    from backend.app.sinh_vien.de_xuat_mon import dich_vu as proposals
    from backend.app.sinh_vien.di_cho import dich_vu as shopping
    from backend.app.sinh_vien.ho_so.dich_vu import DichVuHoSo
    engine = development_engine()
    email = 'scenario.student@example.com'
    result = {'scope': 'synthetic development scenarios', 'email': email, 'schema_changed': False}
    password = secrets.token_urlsafe(24)
    with engine.begin() as cn:
        if cn.scalar(sa.select(DichVuHoSo.lay_bang('TaiKhoan').c.maTaiKhoan).where(DichVuHoSo.lay_bang('TaiKhoan').c.emailChuanHoa == email)):
            raise RuntimeError('Scenario already exists; no automatic duplicate seed')
        now = auth.DichVuXacThuc.gio_utc()
        account = cn.execute(DichVuHoSo.lay_bang('TaiKhoan').insert().values(hoTen='Sinh viên thực hành', email=email, emailChuanHoa=email, matKhauHash=auth.DichVuXacThuc.bam_mat_khau(password), vaiTro=auth.STUDENT, trangThai=auth.ACTIVE, soLanDangNhapSai=0, khoaDangNhapDen=None, ngayTao=now, ngayCapNhat=now)).inserted_primary_key[0]
        result['account_id'] = account
        tools = list(cn.execute(sa.select(DichVuHoSo.lay_bang('DungCu').c.maDungCu)).scalars())
        profile.DichVuHoSo(cn).luu(account, 'budget', {'nganSachTuan': Decimal(700000)})
        profile.DichVuHoSo(cn).luu(account, 'tools', {'dungCu': tools})
        start = menus.DichVuThucDon.dau_tuan()
        profile.DichVuHoSo(cn).luu(account, 'diet', {'cheDoAn': 'CHAY_LINH_HOAT', 'ngayAnChay': [start + dt.timedelta(days=2)]})
        avoid = cn.scalar(sa.select(DichVuHoSo.lay_bang('NguyenLieu').c.maNguyenLieu).where(DichVuHoSo.lay_bang('NguyenLieu').c.tenNguyenLieu == 'Đậu phộng'))
        profile.DichVuHoSo(cn).luu(account, 'avoid', {'diUng': [avoid], 'khongMuonAn': []})
        # Reference-price approximation based on selected Da Nang products; no snapshot rewrite.
        prices = {'Sườn non': 123000, 'Thịt ba chỉ': 154000, 'Thịt heo': 134000, 'Thịt heo xay': 134000, 'Thịt giò heo': 80000}
        result['price_updates'] = []
        for name, price in prices.items():
            obj = DichVuHoSo.lay_bang('NguyenLieu')
            old = cn.execute(sa.select(obj).where(obj.c.tenNguyenLieu == name)).mappings().one()
            cn.execute(obj.update().where(obj.c.maNguyenLieu == old['maNguyenLieu']).values(giaThamChieu=price))
            result['price_updates'].append({'name': name, 'before': str(old['giaThamChieu']), 'after': price, 'basis': 'APPROXIMATE_DA_NANG_PRODUCT_REFERENCE'})
        result['plans'] = []
        for offset in range(3):
            week = start + dt.timedelta(days=7 * offset)
            requested = [{'date': week + dt.timedelta(days=d), 'loaiBua': kind, 'count': 2 if kind == 'TRUA' else 1} for d in range(7) for kind in ['SANG', 'TRUA', 'TOI']]
            preview = planning.DichVuLapThucDon(cn).xem_truoc(account, week, requested)
            plan = planning.DichVuLapThucDon(cn).xac_nhan(account, preview['proof'])
            meals = list(cn.execute(sa.select(DichVuHoSo.lay_bang('BuaAn').c.maBuaAn).where(DichVuHoSo.lay_bang('BuaAn').c.maThucDon == plan['maThucDon']).order_by(DichVuHoSo.lay_bang('BuaAn').c.ngayAn, DichVuHoSo.lay_bang('BuaAn').c.maBuaAn)).scalars())
            batches = []
            for group in range(3):
                batch = shopping.DichVuDiCho(cn).tao(account, plan['maThucDon'], f'Đi chợ đợt {group + 1}', week + dt.timedelta(days=group * 2), meals[group * 7:(group + 1) * 7])
                detail = shopping.DichVuDiCho(cn).lay_chi_tiet(account, batch['maDotMua'])
                assert detail['ingredients']
                if offset == 0 and group < 2:
                    for ing in detail['ingredients'][:3]:
                        shopping.DichVuDiCho(cn).cap_nhat_trang_thai_mua(account, batch['maDotMua'], ing['maNguyenLieu'], True)
                    shopping.DichVuDiCho(cn).ghi_thuc_chi(account, batch['maDotMua'], Decimal(detail['tongDuToan']) + Decimal(2000), dt.datetime.now(shopping.VIETNAM_TIMEZONE).date())
                batches.append(batch['maDotMua'])
            assert menus.DichVuThucDon(cn).doc_tuan(account, week)['plan']['maThucDon'] == plan['maThucDon']
            result['plans'].append({'id': plan['maThucDon'], 'batches': batches})
        dish = cn.scalar(sa.select(DichVuHoSo.lay_bang('MonAn').c.maMon).order_by(DichVuHoSo.lay_bang('MonAn').c.maMon))
        menus.favorite(cn, account, dish, True)
        ing = cn.execute(sa.select(DichVuHoSo.lay_bang('NguyenLieu')).where(DichVuHoSo.lay_bang('NguyenLieu').c.tenNguyenLieu == 'Đậu hũ')).mappings().one()
        result['proposals'] = []
        admin = cn.scalar(sa.select(DichVuHoSo.lay_bang('TaiKhoan').c.maTaiKhoan).where(DichVuHoSo.lay_bang('TaiKhoan').c.vaiTro == auth.ADMIN))
        for n in range(3):
            payload = {'tenMon': ['Đậu hũ hấp hành', 'Đậu hũ áp chảo giòn', 'Đậu hũ sốt gừng'][n], 'loaiChayMan': 'CHAY', 'huongDanCheBien': 'Cắt đậu hũ vừa ăn, làm chín cùng gia vị rồi dùng nóng.', 'buaAn': ['TRUA', 'TOI'], 'dungCu': [tools[0]], 'ingredients': [{'maNguyenLieu': ing['maNguyenLieu'], 'maDonVi': ing['maDonViChuan'], 'soLuong': Decimal(150)}]}
            p = proposals.submit_once(cn, account, uuid.uuid4(), payload)
            result['proposals'].append(p['maDeXuat'])
            if n == 2:
                rejection = moderation.DichVuDuyetDeXuat(cn).tu_choi(admin, p['maDeXuat'], 'Cần bổ sung định lượng gia vị và các bước chế biến cụ thể.')
                cn.execute(DichVuHoSo.lay_bang('ThongBao').insert().values(maTaiKhoan=account, maDeXuat=p['maDeXuat'], noiDung=rejection['notification'], ngayTao=auth.DichVuXacThuc.gio_utc(), daDoc=False))
        result['counts'] = {obj.name: cn.scalar(sa.select(sa.func.count()).select_from(obj)) for obj in metadata.tables.values()}
        assert all(result['counts'].values()), 'A business table remains empty'
    (ROOT / '.tmp/scenario-student-credentials.json').write_text(json.dumps({'email': email, 'password': password}), encoding='utf8')
    (ROOT / 'docs/04-testing/scenario-seed.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps(result, ensure_ascii=False))
    engine.dispose()
if __name__ == '__main__':
    main()
