"""SELECT-only review of development data and physical metadata; no DDL/DML."""

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

QUERIES = {
    "disabled_or_untrusted_fk": "SELECT COUNT(*) FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1",
    "disabled_or_untrusted_check": "SELECT COUNT(*) FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1",
    "public_dish_without_current": "SELECT COUNT(*) FROM dbo.MonAn m WHERE m.trangThai=N'CONG_KHAI' AND NOT EXISTS (SELECT 1 FROM dbo.PhienBanMon v WHERE v.maMon=m.maMon AND v.trangThaiPhienBan=N'HIEU_LUC')",
    "duplicate_dish_in_meal": "SELECT COUNT(*) FROM (SELECT i.maBuaAn,v.maMon FROM dbo.MonTrongBua i JOIN dbo.PhienBanMon v ON v.maPhienBan=i.maPhienBan GROUP BY i.maBuaAn,v.maMon HAVING COUNT(*)>1) q",
    "meal_without_dish": "SELECT COUNT(*) FROM dbo.BuaAn b WHERE NOT EXISTS(SELECT 1 FROM dbo.MonTrongBua i WHERE i.maBuaAn=b.maBuaAn)",
    "item_without_snapshot": "SELECT COUNT(*) FROM dbo.MonTrongBua i WHERE NOT EXISTS(SELECT 1 FROM dbo.NguyenLieuKeHoach n WHERE n.maMonTrongBua=i.maMonTrongBua)",
    "meal_outside_plan_week": "SELECT COUNT(*) FROM dbo.BuaAn b JOIN dbo.ThucDon t ON t.maThucDon=b.maThucDon WHERE DATEDIFF(day,t.ngayBatDauTuan,b.ngayAn) NOT BETWEEN 0 AND 6",
    "non_single_portion": "SELECT COUNT(*) FROM dbo.MonTrongBua WHERE soLuongPhan<>1",
    "missing_standard_conversion": "SELECT COUNT(*) FROM dbo.NguyenLieu n WHERE NOT EXISTS(SELECT 1 FROM dbo.NguyenLieuDonVi d WHERE d.maNguyenLieu=n.maNguyenLieu AND d.maDonVi=n.maDonViChuan AND d.heSoQuyDoi=1)",
    "missing_price_conversion": "SELECT COUNT(*) FROM dbo.NguyenLieu n WHERE NOT EXISTS(SELECT 1 FROM dbo.NguyenLieuDonVi d WHERE d.maNguyenLieu=n.maNguyenLieu AND d.maDonVi=n.maDonViTinhGia)",
    "batch_amount_mismatch": "SELECT COUNT(*) FROM dbo.NguyenLieuDot d OUTER APPLY (SELECT SUM(n.thanhTienChot) total FROM dbo.BuaTrongDot b JOIN dbo.MonTrongBua i ON i.maBuaAn=b.maBuaAn JOIN dbo.NguyenLieuKeHoach n ON n.maMonTrongBua=i.maMonTrongBua WHERE b.maDotMua=d.maDotMua AND n.maNguyenLieu=d.maNguyenLieu) s WHERE s.total IS NULL OR s.total<>d.thanhTienDuKien",
    "source_without_checklist": "SELECT COUNT(*) FROM dbo.BuaTrongDot b JOIN dbo.MonTrongBua i ON i.maBuaAn=b.maBuaAn JOIN dbo.NguyenLieuKeHoach n ON n.maMonTrongBua=i.maMonTrongBua WHERE NOT EXISTS(SELECT 1 FROM dbo.NguyenLieuDot d WHERE d.maDotMua=b.maDotMua AND d.maNguyenLieu=n.maNguyenLieu)",
}


def main():
    from backend.app.development_db import development_engine
    from backend.app.models import metadata
    from backend.app.services.db_integrity import ingredient_key

    output = {
        "at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "SELECT_ONLY",
        "checks": {},
        "tables": [],
    }
    engine = development_engine()
    with engine.connect() as cn:
        output["database"] = cn.exec_driver_sql("SELECT DB_NAME()").scalar_one()
        output["revision"] = cn.exec_driver_sql(
            "SELECT version_num FROM dbo.alembic_version"
        ).scalar_one()
        for name, query in QUERIES.items():
            output["checks"][name] = cn.exec_driver_sql(query).scalar_one()
        output["checks"]["ingredient_key_mismatch"] = sum(
            ingredient_key(row[0]) != row[1]
            for row in cn.exec_driver_sql(
                "SELECT tenNguyenLieu,tenNguyenLieuChuanHoa FROM dbo.NguyenLieu"
            )
        )
        for table in metadata.sorted_tables:
            name = table.name
            indexes = [
                dict(r)
                for r in cn.exec_driver_sql(
                    """SELECT i.name,i.is_unique,i.filter_definition,c.name column_name,ic.key_ordinal
                FROM sys.indexes i JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
                JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
                WHERE i.object_id=OBJECT_ID(?) AND ic.key_ordinal>0 ORDER BY i.name,ic.key_ordinal""",
                    ("dbo." + name,),
                ).mappings()
            ]
            output["tables"].append(
                {
                    "table": name,
                    "rows": cn.exec_driver_sql(
                        f"SELECT COUNT_BIG(*) FROM dbo.[{name}]"
                    ).scalar_one(),
                    "columns": cn.exec_driver_sql(
                        "SELECT COUNT(*) FROM sys.columns WHERE object_id=OBJECT_ID(?)",
                        ("dbo." + name,),
                    ).scalar_one(),
                    "indexes": indexes,
                }
            )
    engine.dispose()
    output["business_tables"] = len(output["tables"])
    output["business_columns"] = sum(t["columns"] for t in output["tables"])
    path = ROOT / "docs/04-testing/schema-health-readonly-20261102.json"
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in output.items() if k != "tables"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
