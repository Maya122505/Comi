"""
Fill buaAn (BuaPhuHop) for dishes missing meal suitability data.
Logic based on dish name — no web fetch needed, names are descriptive enough.
Rehearsal mode by default; pass --apply to commit.
"""
import sys
sys.path.insert(0, '.')
import sqlalchemy as sa
from backend.app.development_db import development_engine, require_development
from backend.app.models import metadata

require_development()

def infer_bua_an(ten_mon: str) -> list[str]:
    """Infer suitable meals from dish name."""
    name = ten_mon.lower()

    # Sáng only: bánh mì, cháo, xôi, bún trộn (nhẹ)
    if any(x in name for x in ['bánh mì', 'xôi']):
        return ['SANG', 'TRUA', 'TOI']

    # Sáng + Trưa + Tối: cháo, bún nước, miến, nui, cơm chiên, bún xào
    if any(x in name for x in ['cháo', 'bún nước', 'bún trộn', 'miến', 'nui',
                                 'cơm chiên', 'bún xào']):
        return ['SANG', 'TRUA', 'TOI']

    # Trưa + Tối: canh, kho, xào, chiên, hấp, luộc, rim — món chính bữa cơm
    if any(x in name for x in ['canh', 'kho', 'xào', 'chiên', 'hấp', 'luộc',
                                 'rim', 'rán', 'áp chảo', 'sốt', 'rang']):
        return ['TRUA', 'TOI']

    # Cơm trắng — phù hợp Trưa + Tối
    if 'cơm trắng' in name:
        return ['TRUA', 'TOI']

    # Default: Trưa + Tối
    return ['TRUA', 'TOI']


def main(apply=False):
    engine = development_engine()
    ma   = metadata.tables['dbo.MonAn']
    pbm  = metadata.tables['dbo.PhienBanMon']
    bpf  = metadata.tables['dbo.BuaPhuHop']

    with engine.begin() as cn:
        # Tìm các phiên bản hiệu lực chưa có buaAn
        existing_bua = sa.select(bpf.c.maPhienBan).distinct()
        rows = cn.execute(
            sa.select(ma.c.maMon, pbm.c.maPhienBan, pbm.c.tenMon)
            .select_from(ma.join(pbm, sa.and_(
                pbm.c.maMon == ma.c.maMon,
                pbm.c.trangThaiPhienBan == 'HIEU_LUC',
            )))
            .where(
                ma.c.trangThai.in_(['CONG_KHAI', 'NGUNG_PHUC_VU']),
                pbm.c.maPhienBan.not_in(existing_bua),
            )
            .order_by(ma.c.maMon)
        ).mappings().all()

        print(f'Dishes missing buaAn: {len(rows)}')
        print()

        to_insert = []
        for r in rows:
            buas = infer_bua_an(r['tenMon'])
            print(f"  {r['maMon']:>4} | {r['tenMon']:<45} → {buas}")
            for bua in buas:
                to_insert.append({'maPhienBan': r['maPhienBan'], 'loaiBua': bua})

        print()
        print(f'Total rows to insert: {len(to_insert)}')

        if not apply:
            print('\n[DRY RUN] Pass --apply to commit changes.')
            return

        # Insert
        for row in to_insert:
            cn.execute(bpf.insert().values(**row))

        print(f'\n[APPLIED] Inserted {len(to_insert)} BuaPhuHop rows for {len(rows)} dishes.')

        # Verify
        still_missing = cn.execute(
            sa.select(sa.func.count()).select_from(
                sa.select(ma.c.maMon)
                .select_from(ma.join(pbm, sa.and_(
                    pbm.c.maMon == ma.c.maMon,
                    pbm.c.trangThaiPhienBan == 'HIEU_LUC',
                )))
                .where(
                    ma.c.trangThai.in_(['CONG_KHAI', 'NGUNG_PHUC_VU']),
                    pbm.c.maPhienBan.not_in(sa.select(bpf.c.maPhienBan).distinct()),
                )
                .subquery()
            )
        ).scalar()
        print(f'Dishes still missing buaAn after apply: {still_missing}')


if __name__ == '__main__':
    main(apply='--apply' in sys.argv)
