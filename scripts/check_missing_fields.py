import sys
sys.path.insert(0, '.')
from backend.app.development_db import development_engine
from backend.app.models import metadata
import sqlalchemy as sa

engine = development_engine()
with engine.begin() as cn:
    ma   = metadata.tables['dbo.MonAn']
    pbm  = metadata.tables['dbo.PhienBanMon']
    ctnl = metadata.tables['dbo.CongThucNguyenLieu']
    mdc  = metadata.tables['dbo.MonDungCu']
    bua  = metadata.tables['dbo.BuaAn']
    mtb  = metadata.tables['dbo.MonTrongBua']

    dishes = cn.execute(
        sa.select(ma.c.maMon, pbm.c.maPhienBan, pbm.c.tenMon, pbm.c.loaiMon,
                  pbm.c.loaiChayMan, pbm.c.huongDanCheBien, pbm.c.duongDanAnh)
        .select_from(ma.join(pbm, sa.and_(
            pbm.c.maMon == ma.c.maMon,
            pbm.c.trangThaiPhienBan == 'HIEU_LUC',
        )))
        .where(ma.c.trangThai.in_(['CONG_KHAI', 'NGUNG_PHUC_VU']))
        .order_by(ma.c.maMon)
    ).mappings().all()

    # Count ingredients per dish
    ing_counts = dict(cn.execute(
        sa.select(ctnl.c.maPhienBan, sa.func.count().label('cnt'))
        .group_by(ctnl.c.maPhienBan)
    ).all())

    # Count tools per dish
    tool_counts = dict(cn.execute(
        sa.select(mdc.c.maPhienBan, sa.func.count().label('cnt'))
        .group_by(mdc.c.maPhienBan)
    ).all())

    # Count meal types per dish (buaAn)
    meal_counts = dict(cn.execute(
        sa.select(mtb.c.maPhienBan, sa.func.count().label('cnt'))
        .group_by(mtb.c.maPhienBan)
    ).all())

    print(f'Total dishes: {len(dishes)}')
    print()
    print(f"{'maMon':>6} | {'tenMon':<40} | {'ing':>3} | {'tool':>4} | {'bua':>3} | {'huongDan':>8} | {'anh':>6}")
    print('-'*90)

    no_ing, no_tool, no_bua, no_hd, no_anh = 0, 0, 0, 0, 0
    for r in dishes:
        pid = r['maPhienBan']
        ing  = ing_counts.get(pid, 0)
        tool = tool_counts.get(pid, 0)
        bua_c = meal_counts.get(pid, 0)
        hd   = 'OK' if r['huongDanCheBien'] else 'MISSING'
        anh  = 'OK' if r['duongDanAnh'] else 'MISSING'
        if ing == 0:  no_ing += 1
        if tool == 0: no_tool += 1
        if bua_c == 0: no_bua += 1
        if not r['huongDanCheBien']: no_hd += 1
        if not r['duongDanAnh']: no_anh += 1
        flags = []
        if ing == 0: flags.append('NO_ING')
        if tool == 0: flags.append('NO_TOOL')
        if bua_c == 0: flags.append('NO_BUA')
        if not r['huongDanCheBien']: flags.append('NO_HD')
        print(f"  {r['maMon']:>4} | {r['tenMon']:<40} | {ing:>3} | {tool:>4} | {bua_c:>3} | {hd:>8} | {anh:>6} {'  '.join(flags)}")

    print()
    print(f'Missing ingredients: {no_ing}')
    print(f'Missing tools:       {no_tool}')
    print(f'Missing buaAn:       {no_bua}')
    print(f'Missing huongDan:    {no_hd}')
    print(f'Missing anh:         {no_anh}')
