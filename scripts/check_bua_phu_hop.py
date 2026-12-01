import sys
sys.path.insert(0, '.')
from backend.app.development_db import development_engine
from backend.app.models import metadata
import sqlalchemy as sa

engine = development_engine()
with engine.begin() as cn:
    ma  = metadata.tables['dbo.MonAn']
    pbm = metadata.tables['dbo.PhienBanMon']
    bpf = metadata.tables['dbo.BuaPhuHop']

    existing = sa.select(bpf.c.maPhienBan).distinct()
    rows = cn.execute(
        sa.select(ma.c.maMon, pbm.c.maPhienBan, pbm.c.tenMon)
        .select_from(ma.join(pbm, sa.and_(
            pbm.c.maMon == ma.c.maMon,
            pbm.c.trangThaiPhienBan == 'HIEU_LUC',
        )))
        .where(
            ma.c.trangThai.in_(['CONG_KHAI', 'NGUNG_PHUC_VU']),
            pbm.c.maPhienBan.not_in(existing),
        )
        .order_by(ma.c.maMon)
    ).mappings().all()

    print(f'Missing BuaPhuHop: {len(rows)}')
    for r in rows:
        print(f"  {r['maMon']}: {r['tenMon']}")

    # Also show current buaAn per dish
    print()
    print('Current BuaPhuHop per dish:')
    all_bua = cn.execute(
        sa.select(ma.c.maMon, pbm.c.tenMon, bpf.c.loaiBua)
        .select_from(ma.join(pbm, sa.and_(
            pbm.c.maMon == ma.c.maMon,
            pbm.c.trangThaiPhienBan == 'HIEU_LUC',
        )).join(bpf, bpf.c.maPhienBan == pbm.c.maPhienBan))
        .where(ma.c.trangThai.in_(['CONG_KHAI', 'NGUNG_PHUC_VU']))
        .order_by(ma.c.maMon, bpf.c.loaiBua)
    ).mappings().all()

    from collections import defaultdict
    by_dish = defaultdict(list)
    names = {}
    for r in all_bua:
        by_dish[r['maMon']].append(r['loaiBua'])
        names[r['maMon']] = r['tenMon']
    for ma_id, buas in sorted(by_dish.items()):
        print(f"  {ma_id}: {names[ma_id]:<45} → {buas}")
