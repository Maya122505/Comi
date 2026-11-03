"""User-authorized labelled sample catalog; development only, never overwrites data."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlalchemy as sa

from backend.app.development_db import development_engine
from backend.app.models import metadata
from backend.app.services.db_integrity import ingredient_key

ROOT = Path(__file__).resolve().parents[1]


def t(n):
    return metadata.tables["dbo." + n]


def find_or_add(cn, name, label_column, label, values):
    obj = t(name)
    pk = next(iter(obj.primary_key))
    row = cn.execute(sa.select(pk).where(obj.c[label_column] == label)).scalar_one_or_none()
    if row is not None:
        return row
    return cn.execute(obj.insert().values(**{label_column: label}, **values)).inserted_primary_key[
        0
    ]


def main():
    engine = development_engine()
    data = {
        "label": "[Mẫu]",
        "source": "Dữ liệu giả định dùng thử theo xác nhận người dùng; không phải giá thị trường",
        "tools": [],
        "ingredients": [],
    }
    try:
        with engine.begin() as cn:
            group = find_or_add(
                cn,
                "NhomNguyenLieu",
                "tenNhom",
                "[Mẫu] Nguyên liệu dùng thử",
                {"moTa": "Dữ liệu mẫu được người dùng cho phép, giá giả định để thử chức năng."},
            )
            gram = find_or_add(
                cn, "DonVi", "tenDonVi", "[Mẫu] Gam", {"kyHieu": "g", "nhomDoLuong": "KHOI_LUONG"}
            )
            kg = find_or_add(
                cn,
                "DonVi",
                "tenDonVi",
                "[Mẫu] Kilôgam",
                {"kyHieu": "kg", "nhomDoLuong": "KHOI_LUONG"},
            )
            for label in ("Nồi", "Chảo", "Nồi cơm điện", "Bếp"):
                name = "[Mẫu] " + label
                key = find_or_add(
                    cn,
                    "DungCu",
                    "tenDungCu",
                    name,
                    {
                        "moTa": "Dụng cụ mẫu dùng thử, chưa phải danh mục thật.",
                        "trangThai": "DANG_SU_DUNG",
                    },
                )
                data["tools"].append({"id": key, "name": name})
            for label, price in [
                ("Cà chua", 30000),
                ("Đậu phộng", 50000),
                ("Tôm", 120000),
                ("Thịt heo", 100000),
                ("Đậu hũ", 25000),
            ]:
                name = "[Mẫu] " + label
                key = find_or_add(
                    cn,
                    "NguyenLieu",
                    "tenNguyenLieuChuanHoa",
                    ingredient_key(name),
                    {
                        "tenNguyenLieu": name,
                        "maNhom": group,
                        "maDonViChuan": gram,
                        "maDonViTinhGia": kg,
                        "giaThamChieu": price,
                        "trangThai": "DANG_SU_DUNG",
                    },
                )
                for unit, factor in ((gram, 1), (kg, 1000)):
                    obj = t("NguyenLieuDonVi")
                    if (
                        cn.execute(
                            sa.select(obj.c.maNguyenLieu).where(
                                obj.c.maNguyenLieu == key, obj.c.maDonVi == unit
                            )
                        ).first()
                        is None
                    ):
                        cn.execute(
                            obj.insert().values(maNguyenLieu=key, maDonVi=unit, heSoQuyDoi=factor)
                        )
                data["ingredients"].append(
                    {"id": key, "name": name, "hypothetical_price_vnd_per_kg": price}
                )
        (ROOT / "docs/04-testing/profile-demo-catalog.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
        print(
            "Development demo catalog ready:4 labelled tools,5 labelled ingredients; no existing rows overwritten"
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
