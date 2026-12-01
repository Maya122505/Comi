"""Deploy photos migration (20261123_0016) and backfill dish & ingredient photos."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from backend.app.development_db import development_engine, require_development

REVISION = "20261123_0016"

LOCAL_DISH_PHOTOS = {
    'bắp cải luộc chấm nước tương': '/assets/dishes/bap-cai-luoc.jpg',
    'lạc rang muối': '/assets/dishes/lac-rang-muoi.jpg',
    'đậu rán chấm nước tương tỏi ớt': '/assets/dishes/dau-ran.jpg',
    'bắp cải xào tỏi': '/assets/dishes/bap-cai-xao.jpg',
    'thịt vai kho tiêu': '/assets/dishes/thit-kho-tieu.jpg',
    'canh bí đỏ thịt bằm': '/assets/dishes/canh-bi-do.jpg',
    'canh cà chua trứng': '/assets/dishes/canh-ca-chua-trung.jpg',
    'đậu phụ sốt cà chua': '/assets/dishes/dau-sot-ca.jpg',
    'đậu phụ sốt cà chua (mặn)': '/assets/dishes/dau-sot-ca.jpg',
    'cải ngồng xào tỏi': '/assets/dishes/cai-ngong-xao.jpg',
    'khoai tây xào tỏi': '/assets/dishes/khoai-tay-xao.jpg',
    'rau lang luộc chấm nước tương': '/assets/dishes/rau-lang-luoc.jpg',
    'canh nấm rơm đậu hũ': '/assets/dishes/canh-nam-rom.jpg',
    'mướp xào nấm': '/assets/dishes/muop-xao-nam.jpg',
    'canh cải ngọt thịt bằm': '/assets/dishes/canh-cai-ngot.jpg',
    'canh rau ngót thịt bằm': '/assets/dishes/canh-rau-ngot.jpg',
    'su su luộc chấm nước tương tỏi ớt': '/assets/dishes/su-su-luoc.jpg',
    'cải thảo xào tỏi': '/assets/dishes/cai-thao-xao.jpg',
    'khổ qua xào trứng': '/assets/dishes/kho-qua-xao-trung.jpg',
    'nấm rơm kho tiêu': '/assets/dishes/nam-rom-kho.jpg',
    'đậu hũ kho tiêu': '/assets/dishes/dau-hu-kho.jpg',
    'cà tím kho nước tương': '/assets/dishes/ca-tim-kho.jpg',
    'bún đậu hũ trộn dưa leo chay': '/assets/dishes/bun-chay.jpg',
    'cháo đậu xanh cà vỏ': '/assets/dishes/chao-dau-xanh.jpg',
    'cơm trắng': '/assets/dishes/com-trang.jpg',
}

CATEGORY_FALLBACKS = {
    'CHAY': '/assets/dishes/bap-cai-luoc.jpg',
    'CANH': '/assets/dishes/canh-rau-ngot.jpg',
    'KHO': '/assets/dishes/thit-kho-tieu.jpg',
    'XAO': '/assets/dishes/bap-cai-xao.jpg',
    'CHIEN_RAN': '/assets/dishes/dau-ran.jpg',
    'LUOC_HAP': '/assets/dishes/bap-cai-luoc.jpg',
    'DEFAULT_MAN': '/assets/dishes/default-dish.jpg'
}

def match_dish_photo(name, loai_chay_man='MAN', loai_mon=''):
    key = (name or '').strip().lower()
    if key in LOCAL_DISH_PHOTOS:
        return LOCAL_DISH_PHOTOS[key]
    for k, v in LOCAL_DISH_PHOTOS.items():
        if k in key:
            return v
    if 'cơm' in key:
        return '/assets/dishes/com-trang.jpg'
    if 'bún' in key or 'miến' in key or 'phở' in key or 'nui' in key or 'bánh mì' in key:
        return '/assets/dishes/bun-chay.jpg'
    if 'cháo' in key:
        return '/assets/dishes/chao-dau-xanh.jpg'
    if 'trứng' in key:
        return '/assets/dishes/kho-qua-xao-trung.jpg'
    if 'nấm' in key:
        return '/assets/dishes/nam-rom-kho.jpg'
    if 'đậu' in key or 'tofu' in key:
        return '/assets/dishes/dau-ran.jpg'
    if 'cà tím' in key:
        return '/assets/dishes/ca-tim-kho.jpg'
    if 'bí đỏ' in key:
        return '/assets/dishes/canh-bi-do.jpg'
    if 'cà chua' in key:
        return '/assets/dishes/canh-ca-chua-trung.jpg'
    if 'gà' in key:
        return '/assets/dishes/thit-kho-tieu.jpg'
    if 'thịt' in key or 'kho' in key:
        return '/assets/dishes/thit-kho-tieu.jpg'
    if 'xào' in key or 'cải' in key or 'su su' in key or 'khoai tây' in key or 'mướp' in key or 'bắp cải' in key:
        return '/assets/dishes/cai-ngong-xao.jpg'
    if 'canh' in key:
        return '/assets/dishes/canh-rau-ngot.jpg'
    if loai_mon in CATEGORY_FALLBACKS:
        return CATEGORY_FALLBACKS[loai_mon]
    if loai_chay_man == 'CHAY':
        return CATEGORY_FALLBACKS['CHAY']
    return CATEGORY_FALLBACKS['DEFAULT_MAN']

def match_ingredient_photo(name):
    k = (name or '').strip().lower()
    if 'cà chua' in k: return '/assets/ingredients/ca-chua.jpg'
    if 'thịt bò' in k or 'bò' in k: return '/assets/ingredients/thit-bo.jpg'
    if 'đậu rồng' in k or 'đậu cô ve' in k or 'đậu cove' in k or 'đậu đũa' in k: return '/assets/ingredients/dau-rong.jpg'
    if 'cà rốt' in k: return '/assets/ingredients/ca-rot.jpg'
    if 'khoai tây' in k or 'khoai lang' in k or 'khoai' in k: return '/assets/ingredients/khoai-tay.jpg'
    if any(x in k for x in ['thịt heo', 'thịt lợn', 'thịt nạc', 'thịt bằm', 'thịt xay', 'thịt vai', 'sườn', 'ba chỉ']): return '/assets/ingredients/thit-heo.jpg'
    if 'thịt gà' in k or 'gà' in k: return '/assets/ingredients/thit-ga.jpg'
    if 'đậu hũ' in k or 'đậu phụ' in k or 'tofu' in k: return '/assets/ingredients/dau-hu.jpg'
    if any(x in k for x in ['cá', 'tôm', 'mực', 'hải sản', 'cua']): return '/assets/ingredients/hai-san.jpg'
    if 'nấm' in k or 'mộc nhĩ' in k: return '/assets/ingredients/nam.jpg'
    if 'trứng' in k: return '/assets/ingredients/trung.jpg'
    if 'dưa leo' in k or 'dưa chuột' in k: return '/assets/ingredients/dua-leo.jpg'
    if 'bắp' in k or 'ngô' in k: return '/assets/ingredients/bap.jpg'
    if 'hành lá' in k: return '/assets/ingredients/hanh-la.jpg'
    if any(x in k for x in ['hành', 'tỏi', 'ớt', 'gừng', 'sả']): return '/assets/ingredients/hanh-toi-ot.jpg'
    if any(x in k for x in ['tiêu', 'muối', 'đường', 'nước mắm', 'dầu hào', 'nước tương', 'xì dầu', 'dầu ăn', 'giấm', 'sa tế', 'bột canh', 'hạt nêm', 'bột ngọt']): return '/assets/ingredients/gia-vi.jpg'
    if any(x in k for x in ['gạo', 'cơm', 'bột', 'bún', 'mì', 'phở', 'miến', 'đậu xanh', 'đậu đen', 'lạc', 'đậu phộng', 'ngũ cốc', 'yến mạch']): return '/assets/ingredients/gao-ngu-coc.jpg'
    if any(x in k for x in ['rau', 'cải', 'muống', 'ngót', 'mồng tơi', 'bắp cải', 'su su', 'mướp', 'bí', 'bầu', 'xà lách']): return '/assets/ingredients/rau-xanh.jpg'
    return '/assets/ingredients/default-ingredient.jpg'

def main():
    require_development()
    engine = development_engine()
    with engine.begin() as cn:
        db_name = cn.exec_driver_sql("SELECT DB_NAME()").scalar_one()
        if db_name != "Comi_Development":
            raise RuntimeError(f"Expected Comi_Development, got {db_name}")

        current_rev = cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
        print(f"Current Alembic version: {current_rev}")

        if current_rev != REVISION:
            print(f"Running Alembic upgrade to {REVISION}...")
            config = Config(str(ROOT / "backend/alembic.ini"))
            config.attributes.update(connection=cn, photos_migration_verified=True)
            command.upgrade(config, REVISION)
            print("Alembic upgrade completed.")

        # Backfill PhienBanMon
        print("Backfilling PhienBanMon photos...")
        dishes = cn.execute(
            sa.text("SELECT maPhienBan, tenMon, loaiChayMan, loaiMon, duongDanAnh FROM dbo.PhienBanMon")
        ).fetchall()
        updated_dishes = 0
        for d in dishes:
            pb_id, name, chay_man, loai_mon, current_photo = d
            photo = match_dish_photo(name, chay_man, loai_mon)
            if current_photo != photo:
                cn.execute(
                    sa.text("UPDATE dbo.PhienBanMon SET duongDanAnh = :p WHERE maPhienBan = :id"),
                    {"p": photo, "id": pb_id}
                )
                updated_dishes += 1
        print(f"Updated {updated_dishes}/{len(dishes)} dishes.")

        # Backfill NguyenLieu
        print("Backfilling NguyenLieu photos...")
        ings = cn.execute(
            sa.text("SELECT maNguyenLieu, tenNguyenLieu, duongDanAnh FROM dbo.NguyenLieu")
        ).fetchall()
        updated_ings = 0
        for i in ings:
            nl_id, name, current_photo = i
            photo = match_ingredient_photo(name)
            if current_photo != photo:
                cn.execute(
                    sa.text("UPDATE dbo.NguyenLieu SET duongDanAnh = :p WHERE maNguyenLieu = :id"),
                    {"p": photo, "id": nl_id}
                )
                updated_ings += 1
        print(f"Updated {updated_ings}/{len(ings)} ingredients.")

        # Verification
        v_dishes = cn.execute(sa.text("SELECT COUNT(*) FROM dbo.PhienBanMon WHERE duongDanAnh IS NOT NULL")).scalar_one()
        v_ings = cn.execute(sa.text("SELECT COUNT(*) FROM dbo.NguyenLieu WHERE duongDanAnh IS NOT NULL")).scalar_one()
        print(f"Verification: {v_dishes} PhienBanMon rows and {v_ings} NguyenLieu rows have photos.")
        print("MIGRATION & BACKFILL SUCCESSFUL!")

if __name__ == '__main__':
    main()
