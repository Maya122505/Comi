"""Explicitly user-authorized labelled recipes, for one person; never confirms plans."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlalchemy as sa

from backend.app.development_db import development_engine
from backend.app.models import metadata
from backend.app.services.auth import utcnow
from backend.app.services.db_integrity import ingredient_key, replace_recipe_version

ROOT = Path(__file__).resolve().parents[1]


def t(n):
    return metadata.tables["dbo." + n]


def main():
    engine = development_engine()
    result = []
    recipes = [
        ("Cà chua áp chảo", "CHAY", [("Cà chua", 100)]),
        ("Đậu hũ sốt cà chua", "CHAY", [("Đậu hũ", 150), ("Cà chua", 100)]),
        ("Tôm xào cà chua", "MAN", [("Tôm", 100), ("Cà chua", 100)]),
        ("Thịt heo áp chảo", "MAN", [("Thịt heo", 100)]),
        ("Cà chua và đậu phộng", "CHAY", [("Cà chua", 100), ("Đậu phộng", 30)]),
    ]
    try:
        with engine.begin() as cn:
            tools = [
                cn.execute(
                    sa.select(t("DungCu").c.maDungCu).where(
                        t("DungCu").c.tenDungCu == "[Mẫu] " + label
                    )
                ).scalar_one()
                for label in ("Chảo", "Bếp")
            ]
            for name, kind, ingredients in recipes:
                label = "[Mẫu] " + name
                existing = cn.execute(
                    sa.select(t("PhienBanMon").c.maMon, t("PhienBanMon").c.maPhienBan)
                    .where(t("PhienBanMon").c.tenMon == label)
                    .with_hint(t("PhienBanMon"), "WITH (UPDLOCK, HOLDLOCK)", dialect_name="mssql")
                ).first()
                if existing:
                    result.append(
                        {
                            "name": label,
                            "maMon": existing[0],
                            "maPhienBan": existing[1],
                            "action": "KEPT_EXISTING",
                        }
                    )
                    continue
                dish = cn.execute(
                    t("MonAn")
                    .insert()
                    .values(trangThai="CONG_KHAI", ngayTao=utcnow(), ngayCapNhat=None)
                ).inserted_primary_key[0]
                rows = []
                for ingredient, qty in ingredients:
                    record = (
                        cn.execute(
                            sa.select(t("NguyenLieu")).where(
                                t("NguyenLieu").c.tenNguyenLieuChuanHoa
                                == ingredient_key("[Mẫu] " + ingredient)
                            )
                        )
                        .mappings()
                        .one()
                    )
                    rows.append(
                        {
                            "maNguyenLieu": record["maNguyenLieu"],
                            "maDonVi": record["maDonViChuan"],
                            "soLuong": qty,
                        }
                    )
                version = replace_recipe_version(
                    cn,
                    dish,
                    {
                        "tenMon": label,
                        "loaiChayMan": kind,
                        "huongDanCheBien": "Dữ liệu công thức mẫu để thử ứng dụng, cho một người. Sơ chế nguyên liệu, làm nóng chảo và chế biến đến khi chín. Định lượng chưa được thẩm định để sử dụng thực tế.",
                        "moTa": "Công thức [Mẫu] theo xác nhận người dùng; giá/định lượng giả định, không phải dữ liệu đã kiểm chứng.",
                        "ngayTao": utcnow(),
                    },
                    rows,
                    tools,
                    ["SANG", "TRUA", "TOI"],
                )
                result.append(
                    {"name": label, "maMon": dish, "maPhienBan": version, "action": "CREATED"}
                )
        (ROOT / "docs/04-testing/recipe-demo-seed.json").write_text(
            json.dumps(
                {
                    "recipes": result,
                    "people": 1,
                    "confirmed_plans_created": 0,
                    "schema_changed": False,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf8",
        )
        print(
            "5 labelled demo recipes ready; one person;0confirmed plans; no existing content overwritten"
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
