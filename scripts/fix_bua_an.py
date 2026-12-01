"""
Fix BuaPhuHop logic for dishes with wrong meal suitability.
Rehearsal mode by default; pass --apply to commit.
"""
import sys
sys.path.insert(0, '.')
from backend.app.development_db import development_engine, require_development
from backend.app.models import metadata
import sqlalchemy as sa

require_development()

def infer_bua_an(ten_mon: str) -> list[str]:
    name = ten_mon.lower()

    # Chỉ Sáng: bánh mì (ăn sáng kiểu Việt)
    if 'bánh mì' in name:
        return ['SANG']

    # Sáng + Trưa + Tối: các món tinh bột linh hoạt
    if any(x in name for x in [
        'cháo', 'xôi', 'bún', 'miến', 'nui', 'cơm chiên',
        'bún xào', 'bún trộn', 'bún nước', 'miến xào', 'miến trộn',
    ]):
        return ['SANG', 'TRUA', 'TOI']

    # Trưa + Tối: món ăn kèm cơm
    if any(x in name for x in [
        'canh', 'kho', 'xào', 'chiên', 'rán', 'hấp', 'luộc',
        'rim', 'áp chảo', 'sốt', 'rang', 'trứng', 'đậu hũ',
        'thịt', 'gà', 'cá', 'tôm', 'nấm', 'rau', 'bắp cải',
        'cải', 'bí', 'mướp', 'khổ qua', 'su su', 'cà tím',
        'khoai', 'lạc',
    ]):
        return ['TRUA', 'TOI']

    # Cơm trắng: Trưa + Tối (không ăn cơm trắng buổi sáng phổ biến)
    if 'cơm trắng' in name:
        return ['TRUA', 'TOI']

    # Default
    return ['TRUA', 'TOI']


def main(apply=False):
    engine = development_engine()
    ma  = metadata.tables['dbo.MonAn']
    pbm = metadata.tables['dbo.PhienBanMon']
    bpf = metadata.tables['dbo.BuaPhuHop']

    with engine.begin() as cn:
        # Lấy tất cả món + buaAn hiện tại
        all_rows = cn.execute(
            sa.select(ma.c.maMon, pbm.c.maPhienBan, pbm.c.tenMon, bpf.c.loaiBua)
            .select_from(
                ma.join(pbm, sa.and_(
                    pbm.c.maMon == ma.c.maMon,
                    pbm.c.trangThaiPhienBan == 'HIEU_LUC',
                )).join(bpf, bpf.c.maPhienBan == pbm.c.maPhienBan)
            )
            .where(ma.c.trangThai.in_(['CONG_KHAI', 'NGUNG_PHUC_VU']))
            .order_by(ma.c.maMon, bpf.c.loaiBua)
        ).mappings().all()

        # Gom theo phiên bản
        from collections import defaultdict
        current = defaultdict(lambda: {'tenMon': '', 'maMon': 0, 'buas': []})
        for r in all_rows:
            current[r['maPhienBan']]['tenMon'] = r['tenMon']
            current[r['maPhienBan']]['maMon'] = r['maMon']
            current[r['maPhienBan']]['buas'].append(r['loaiBua'])

        # Tìm món cần sửa
        to_fix = []
        for pid, info in sorted(current.items(), key=lambda x: x[1]['maMon']):
            correct = sorted(infer_bua_an(info['tenMon']))
            existing = sorted(info['buas'])
            if correct != existing:
                to_fix.append({
                    'maPhienBan': pid,
                    'maMon': info['maMon'],
                    'tenMon': info['tenMon'],
                    'old': existing,
                    'new': correct,
                })

        print(f'Dishes needing fix: {len(to_fix)}')
        print()
        for d in to_fix:
            print(f"  {d['maMon']:>4} | {d['tenMon']:<45} | {d['old']} → {d['new']}")

        if not to_fix:
            print('Nothing to fix.')
            return

        if not apply:
            print('\n[DRY RUN] Pass --apply to commit changes.')
            return

        # Apply: xóa cũ, insert mới
        fixed = 0
        for d in to_fix:
            pid = d['maPhienBan']
            cn.execute(bpf.delete().where(bpf.c.maPhienBan == pid))
            for bua in d['new']:
                cn.execute(bpf.insert().values(maPhienBan=pid, loaiBua=bua))
            fixed += 1

        print(f'\n[APPLIED] Fixed {fixed} dishes.')


if __name__ == '__main__':
    main(apply='--apply' in sys.argv)
