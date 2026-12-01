"""
Full audit of all dish-related fields across all tables.
"""
import sys
sys.path.insert(0, '.')
from backend.app.development_db import development_engine
from backend.app.models import metadata
import sqlalchemy as sa
from collections import defaultdict

engine = development_engine()
with engine.begin() as cn:
    ma   = metadata.tables['dbo.MonAn']
    pbm  = metadata.tables['dbo.PhienBanMon']
    bpf  = metadata.tables['dbo.BuaPhuHop']
    ctnl = metadata.tables['dbo.CongThucNguyenLieu']
    mdc  = metadata.tables['dbo.MonDungCu']
    nl   = metadata.tables['dbo.NguyenLieu']
    dv   = metadata.tables['dbo.DonVi']

    # All active dishes
    dishes = cn.execute(
        sa.select(
            ma.c.maMon,
            pbm.c.maPhienBan,
            pbm.c.tenMon,
            pbm.c.loaiMon,
            pbm.c.loaiChayMan,
            pbm.c.huongDanCheBien,
            pbm.c.duongDanAnh,
            ma.c.trangThai,
        )
        .select_from(ma.join(pbm, sa.and_(
            pbm.c.maMon == ma.c.maMon,
            pbm.c.trangThaiPhienBan == 'HIEU_LUC',
        )))
        .where(ma.c.trangThai.in_(['CONG_KHAI', 'NGUNG_PHUC_VU']))
        .order_by(ma.c.maMon)
    ).mappings().all()

    # BuaPhuHop count
    bua_counts = dict(cn.execute(
        sa.select(bpf.c.maPhienBan, sa.func.count().label('c'))
        .group_by(bpf.c.maPhienBan)
    ).all())

    # Ingredients count + check missing price/unit
    ing_rows = cn.execute(
        sa.select(ctnl.c.maPhienBan, ctnl.c.maNguyenLieu, ctnl.c.soLuong, ctnl.c.maDonVi)
    ).mappings().all()
    ing_counts = defaultdict(int)
    ing_zero_qty = defaultdict(int)
    for r in ing_rows:
        ing_counts[r['maPhienBan']] += 1
        if not r['soLuong'] or float(r['soLuong']) <= 0:
            ing_zero_qty[r['maPhienBan']] += 1

    # Check ingredients with missing price
    nl_no_price = set(r[0] for r in cn.execute(
        sa.select(nl.c.maNguyenLieu)
        .where(sa.or_(nl.c.giaThamChieu == None, nl.c.giaThamChieu <= 0))
    ).all())

    # Ingredients in recipes that have no price
    ing_no_price = defaultdict(list)
    for r in ing_rows:
        if r['maNguyenLieu'] in nl_no_price:
            ing_no_price[r['maPhienBan']].append(r['maNguyenLieu'])

    # Tools count
    tool_counts = dict(cn.execute(
        sa.select(mdc.c.maPhienBan, sa.func.count().label('c'))
        .group_by(mdc.c.maPhienBan)
    ).all())

    # Summary
    print(f"{'':=<100}")
    print(f"FULL DISH AUDIT — {len(dishes)} dishes")
    print(f"{'':=<100}")
    print(f"\n{'maMon':>5} | {'tenMon':<42} | {'bua':>3} | {'ing':>3} | {'tool':>4} | {'loaiMon':>10} | {'huongDan':>8} | {'anh':>6} | issues")
    print('-'*120)

    issues_summary = defaultdict(list)
    for d in dishes:
        pid = d['maPhienBan']
        bua  = bua_counts.get(pid, 0)
        ing  = ing_counts.get(pid, 0)
        tool = tool_counts.get(pid, 0)
        zero = ing_zero_qty.get(pid, 0)
        no_p = len(ing_no_price.get(pid, []))
        hd   = bool(d['huongDanCheBien'])
        anh  = bool(d['duongDanAnh'])
        loai = bool(d['loaiMon'])

        issues = []
        if bua == 0:  issues.append('NO_BUA')
        if ing == 0:  issues.append('NO_ING')
        if tool == 0: issues.append('NO_TOOL')
        if zero > 0:  issues.append(f'ZERO_QTY({zero})')
        if no_p > 0:  issues.append(f'NO_PRICE({no_p})')
        if not hd:    issues.append('NO_HUONGDAN')
        if not anh:   issues.append('NO_ANH')
        if not loai:  issues.append('NO_LOAIMON')

        flag = '⚠' if issues else '✓'
        print(f"  {d['maMon']:>4} | {d['tenMon']:<42} | {bua:>3} | {ing:>3} | {tool:>4} | {str(d['loaiMon'] or ''):>10} | {'OK' if hd else 'MISS':>8} | {'OK' if anh else 'MISS':>6} | {flag} {', '.join(issues)}")

        for iss in issues:
            issues_summary[iss.split('(')[0]].append(d['tenMon'])

    print(f"\n{'':=<100}")
    print("SUMMARY:")
    for iss, names in sorted(issues_summary.items()):
        print(f"  {iss:<20}: {len(names)} món")
        for n in names[:5]:
            print(f"      - {n}")
        if len(names) > 5:
            print(f"      ... và {len(names)-5} món khác")
