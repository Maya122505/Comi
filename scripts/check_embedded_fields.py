"""
Check which dishes are missing embedded fields in huongDanCheBien:
- [MÔ TẢ: ...]
- [CHUẨN BỊ: X phút | NẤU: X phút | ĐỘ KHÓ: ...]
- [MẸO: ...]
"""
import sys, re
sys.path.insert(0, '.')
from backend.app.development_db import development_engine
from backend.app.models import metadata
import sqlalchemy as sa

engine = development_engine()
with engine.begin() as cn:
    ma  = metadata.tables['dbo.MonAn']
    pbm = metadata.tables['dbo.PhienBanMon']

    dishes = cn.execute(
        sa.select(ma.c.maMon, pbm.c.tenMon, pbm.c.huongDanCheBien)
        .select_from(ma.join(pbm, sa.and_(
            pbm.c.maMon == ma.c.maMon,
            pbm.c.trangThaiPhienBan == 'HIEU_LUC',
        )))
        .where(ma.c.trangThai.in_(['CONG_KHAI', 'NGUNG_PHUC_VU']))
        .order_by(ma.c.maMon)
    ).mappings().all()

no_mota    = []
no_meta    = []  # thiếu thời gian/độ khó
no_meo     = []

for d in dishes:
    text = d['huongDanCheBien'] or ''
    has_mota = bool(re.search(r'\[MÔ TẢ:', text, re.I))
    has_meta = bool(re.search(r'\[(?:CHUẨN BỊ|NẤU|THỜI GIAN|ĐỘ KHÓ)', text, re.I))
    has_meo  = bool(re.search(r'\[MẸO:', text, re.I))

    if not has_mota: no_mota.append(d)
    if not has_meta: no_meta.append(d)
    if not has_meo:  no_meo.append(d)

print(f"Total dishes: {len(dishes)}")
print(f"Missing [MÔ TẢ]:           {len(no_mota)}")
print(f"Missing [CHUẨN BỊ/NẤU...]: {len(no_meta)}")
print(f"Missing [MẸO]:             {len(no_meo)}")

print("\n--- Missing MÔ TẢ ---")
for d in no_mota:
    print(f"  {d['maMon']}: {d['tenMon']}")

print("\n--- Missing thời gian/độ khó ---")
for d in no_meta:
    print(f"  {d['maMon']}: {d['tenMon']}")

print("\n--- Missing MẸO ---")
for d in no_meo:
    print(f"  {d['maMon']}: {d['tenMon']}")
