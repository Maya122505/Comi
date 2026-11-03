"""Real RC1 integration checks; fixture-scoped cleanup, never resets databases."""

import concurrent.futures
import datetime as dt
import json
import sys
import threading
import uuid
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError

from backend.app.development_db import DATABASE_NAME, development_engine
from backend.app.models import metadata
from backend.app.services.db_integrity import (
    HistoricalContentError,
    aggregate_frozen,
    assert_content_editable,
    description_patch,
    frozen_line_cost,
    ingredient_key,
    replace_recipe_version,
)

ROOT = Path(__file__).resolve().parents[1]
TAG = "rc1_" + uuid.uuid4().hex[:12]
NOW = dt.datetime(2026, 11, 2, 8)
DAY = NOW.date()
engine = development_engine()
checks = []
fixtures = {}
rows = {}
created = []


def check(name, ok, **extra):
    checks.append(dict(id=name, passed=bool(ok), **extra))
    if not ok:
        raise AssertionError(name)


def tbl(name):
    return metadata.tables["dbo." + name]


def insert(cn, name, values, track=False):
    table = tbl(name)
    result = cn.execute(table.insert().values(**values))
    key = tuple(result.inserted_primary_key)
    if track:
        created.append((name, key))
    return key[0] if len(key) == 1 else key


def read(cn, name):
    table = tbl(name)
    return cn.execute(sa.select(table).where(condition(name, fixtures[name]))).mappings().one()


def condition(name, key):
    values = key if isinstance(key, tuple) else (key,)
    return sa.and_(*(column == value for column, value in zip(tbl(name).primary_key, values)))


def values_for(name):
    table = tbl(name)
    data = {}
    for col in table.columns:
        if col.identity is not None or col.default is not None:
            continue
        if col.foreign_keys:
            fk = next(iter(col.foreign_keys))
            parent = fk.column.table.name
            data[col.name] = rows[parent][fk.column.name]
        elif col.server_default is not None:
            continue
        elif col.nullable:
            data[col.name] = None
        elif isinstance(col.type, sa.DateTime):
            data[col.name] = NOW
        elif isinstance(col.type, sa.Date):
            data[col.name] = DAY
        elif isinstance(col.type, sa.Numeric):
            data[col.name] = Decimal(1)
        elif isinstance(col.type, sa.Integer):
            data[col.name] = 1
        elif isinstance(col.type, sa.Boolean):
            data[col.name] = False
        else:
            data[col.name] = TAG
    enums = {
        "trangThaiPhienBan": "HIEU_LUC",
        "loaiCanTranh": "DI_UNG",
        "loaiBua": "SANG",
        "loaiChayMan": "MAN",
        "cheDoAn": "AN_MAN",
    }
    for key, val in enums.items():
        if key in table.c:
            data[key] = val
    if name == "TaiKhoan":
        data.update(
            email=TAG + "@example.invalid",
            emailChuanHoa=TAG + "@example.invalid",
            soLanDangNhapSai=0,
        )
    if name == "PhienDangNhap":
        data.update(thoiDiemHetHan=NOW + dt.timedelta(hours=24), thoiDiemThuHoi=None)
    if name == "NguyenLieu":
        data.update(tenNguyenLieu=TAG, tenNguyenLieuChuanHoa=ingredient_key(TAG))
    if name == "ThucDon":
        data.update(trangThai="DA_XAC_NHAN", ngayXacNhan=NOW, nganSachChot=500000)
    if name == "HoSoAnUong":
        data.update(nganSachTuan=None, cheDoAn=None)
    if name == "NguyenLieuDot":
        data.update(kyHieuDonViChot="g", soLuongCanMua=Decimal(1))
    if name == "DotMua":
        data.update(ngayMuaThucTe=None, tongThucChi=None, ngayGhiNhan=None)
    if name == "DeXuatThanhPhan":
        data.update(tenNguyenLieuMoi=None, tenDonViDeXuat=None, kyHieuDonViDaChon="g")
    return data


def reject(name, action, codes=(547, 2601, 2627, 515)):
    with engine.connect() as cn:
        tx = cn.begin()
        try:
            action(cn)
        except IntegrityError as ex:
            msg = str(ex.orig)
            check(
                name,
                any(str(code) in msg for code in codes),
                error_codes=[code for code in codes if str(code) in msg],
            )
        else:
            check(name, False)
        finally:
            tx.rollback()


def rollback_case(name, action):
    with engine.connect() as cn:
        tx = cn.begin()
        try:
            action(cn)
        finally:
            tx.rollback()
    check(name, True)


def update(name, values):
    return lambda cn: cn.execute(
        tbl(name).update().where(condition(name, fixtures[name])).values(**values)
    )


def fixture_setup():
    with engine.begin() as cn:
        for table in metadata.sorted_tables:
            name = table.name
            values = values_for(name)
            key = insert(cn, name, values, track=True)
            fixtures[name] = key
            rows[name] = dict(read(cn, name))
            check("fixture_CRUD_" + name, bool(rows[name]))


def structural_checks():
    inspector = sa.inspect(engine)
    check(
        "exact_business_tables",
        (set(inspector.get_table_names(schema="dbo")) - {"sysdiagrams"})
        == {t.name for t in metadata.tables.values()} | {"alembic_version"},
    )
    for table in metadata.tables.values():
        cols = inspector.get_columns(table.name, schema="dbo")
        check(
            "columns_" + table.name,
            [(c["name"], c["nullable"]) for c in cols]
            == [(c.name, c.nullable) for c in table.columns],
        )
        for actual, expected in zip(cols, table.columns):
            check(
                "type_" + table.name + "_" + expected.name,
                str(actual["type"])
                .split(" COLLATE")[0]
                .replace(" ", "")
                .replace("NUMERIC", "DECIMAL")
                == str(expected.type)
                .split(" COLLATE")[0]
                .replace(" ", "")
                .replace("NUMERIC", "DECIMAL"),
            )
        with engine.connect() as catalog:
            column_scales = dict(
                catalog.execute(
                    sa.text("SELECT name,scale FROM sys.columns WHERE object_id=OBJECT_ID(:table)"),
                    {"table": "dbo." + table.name},
                ).all()
            )
            actual_unique = {}
            for row in catalog.execute(
                sa.text(
                    "SELECT kc.name,c.name AS column_name FROM sys.key_constraints kc JOIN sys.tables t ON t.object_id=kc.parent_object_id JOIN sys.index_columns ic ON ic.object_id=kc.parent_object_id AND ic.index_id=kc.unique_index_id JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id WHERE kc.type='UQ' AND t.name=:table ORDER BY kc.name,ic.key_ordinal"
                ),
                {"table": table.name},
            ).mappings():
                actual_unique.setdefault(row["name"], []).append(row["column_name"])
            actual_checks = set(
                catalog.execute(
                    sa.text(
                        "SELECT name FROM sys.check_constraints WHERE parent_object_id=OBJECT_ID(:table)"
                    ),
                    {"table": "dbo." + table.name},
                ).scalars()
            )
        expected_unique = {
            a.name: list(a.columns.keys())
            for a in table.constraints
            if isinstance(a, sa.UniqueConstraint)
        }
        check("unique_definitions_" + table.name, actual_unique == expected_unique)
        reflected_indexes = {a["name"]: a for a in inspector.get_indexes(table.name, schema="dbo")}
        for idx in table.indexes:
            got = reflected_indexes[idx.name]
            check(
                "index_columns_" + idx.name,
                got["column_names"] == list(idx.columns.keys())
                and bool(got["unique"]) == bool(idx.unique),
            )
        check(
            "CHECK_names_" + table.name,
            actual_checks
            == {a.name for a in table.constraints if isinstance(a, sa.CheckConstraint)},
        )
        for actual, expected in zip(cols, table.columns):
            if expected.identity is not None:
                check(
                    "identity_" + table.name + "_" + expected.name,
                    actual.get("identity", {}).get("start") == 1
                    and actual.get("identity", {}).get("increment") == 1,
                )
            if (
                isinstance(expected.type, sa.DateTime)
                and getattr(expected.type, "precision", None) is not None
            ):
                check(
                    "datetime_scale_" + table.name + "_" + expected.name,
                    column_scales[expected.name] == expected.type.precision,
                )
            if isinstance(expected.type, sa.Numeric) and expected.type.precision is not None:
                check(
                    "precision_" + table.name + "_" + expected.name,
                    actual["type"].precision == expected.type.precision,
                )
            if getattr(expected.type, "scale", None) is not None:
                check(
                    "scale_" + table.name + "_" + expected.name,
                    actual["type"].scale == expected.type.scale,
                )
            if getattr(expected.type, "collation", None):
                check(
                    "collation_" + table.name + "_" + expected.name,
                    actual["type"].collation == expected.type.collation,
                )
        check(
            "PK_" + table.name,
            inspector.get_pk_constraint(table.name, schema="dbo")["constrained_columns"]
            == [c.name for c in table.primary_key],
        )
        check(
            "FK_count_" + table.name,
            len(inspector.get_foreign_keys(table.name, schema="dbo"))
            == len(table.foreign_key_constraints),
        )
    if "sysdiagrams" in inspector.get_table_names(schema="dbo"):
        check(
            "existing_sysdiagrams_technical_shape",
            [c["name"] for c in inspector.get_columns("sysdiagrams", schema="dbo")]
            == ["name", "principal_id", "diagram_id", "version", "definition"],
        )
    with engine.connect() as cn:
        check(
            "revision",
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            == "20261102_0005",
        )
        check(
            "all_FK_CHECK_enabled_trusted",
            cn.exec_driver_sql(
                "SELECT (SELECT COUNT(*) FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1)+(SELECT COUNT(*) FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1)"
            ).scalar_one()
            == 0,
        )
        check(
            "default_count",
            cn.exec_driver_sql("SELECT COUNT(*) FROM sys.default_constraints").scalar_one() == 7,
        )
        check(
            "CHECK_count",
            cn.exec_driver_sql("SELECT COUNT(*) FROM sys.check_constraints").scalar_one() == 23,
        )
        check(
            "FK_count54",
            cn.exec_driver_sql("SELECT COUNT(*) FROM sys.foreign_keys").scalar_one() == 54,
        )
        check(
            "unique_count16",
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id WHERE i.is_unique=1 AND i.is_primary_key=0 AND t.name NOT IN ('alembic_version','sysdiagrams')"
            ).scalar_one()
            == 16,
        )
        check(
            "filtered_count4",
            cn.exec_driver_sql("SELECT COUNT(*) FROM sys.indexes WHERE has_filter=1").scalar_one()
            == 4,
        )
        check(
            "ordinary_index_count6",
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id WHERE i.index_id>0 AND i.is_unique=0 AND t.name NOT IN ('alembic_version','sysdiagrams')"
            ).scalar_one()
            == 6,
        )
        check(
            "NO_ACTION_all",
            cn.exec_driver_sql(
                "SELECT COUNT(*) FROM sys.foreign_keys WHERE delete_referential_action<>0 OR update_referential_action<>0"
            ).scalar_one()
            == 0,
        )


def constraint_checks():
    # Every explicit FK-column reference rejects a nonexistent parent (some redundant composite constraints also apply).
    for table in metadata.tables.values():
        for col in table.columns:
            if not col.foreign_keys:
                continue
            changes = {col.name: 9223372036854770000}
            if table.name == "DeXuatMon" and col.name in ("maMonSauDuyet", "maPhienBanSauDuyet"):
                changes.update(
                    maMonSauDuyet=9223372036854770000, maPhienBanSauDuyet=9223372036854770000
                )
            reject("FK_orphan_" + table.name + "_" + col.name, update(table.name, changes), (547,))
    bad_checks = [
        ("TaiKhoan", {"soLanDangNhapSai": -1}),
        ("PhienDangNhap", {"thoiDiemHetHan": NOW}),
        ("HoSoAnUong", {"nganSachTuan": 0}),
        ("NguyenLieuCanTranh", {"loaiCanTranh": "INVALID"}),
        ("PhienBanMon", {"trangThaiPhienBan": "INVALID"}),
        ("PhienBanMon", {"soPhienBan": 0}),
        ("CongThucNguyenLieu", {"soLuong": 0}),
        ("NguyenLieu", {"giaThamChieu": -1}),
        ("NguyenLieuDonVi", {"heSoQuyDoi": 0}),
        ("ThucDon", {"nganSachChot": 0}),
        ("ThucDon", {"ngayXacNhan": None}),
        ("MonTrongBua", {"soLuongPhan": 0}),
        ("NguyenLieuKeHoach", {"donGiaChot": 0}),
        ("NguyenLieuKeHoach", {"thanhTienChot": Decimal("0.5")}),
        ("DotMua", {"tongThucChi": 10}),
        ("NguyenLieuDot", {"soLuongCanMua": 0}),
        ("NguyenLieuDot", {"thanhTienDuKien": Decimal("0.5")}),
        ("DeXuatMon", {"maPhienBanSauDuyet": None}),
        ("DeXuatThanhPhan", {"soLuong": 0}),
        ("DeXuatThanhPhan", {"maDonViDaChon": None}),
    ]
    for i, (name, values) in enumerate(bad_checks):
        reject("CHECK_" + str(i + 1) + "_" + name, update(name, values), (547,))
    for name in ("PhienBanMon", "NhomNguyenLieu", "DungCu"):
        reject("NOT_NULL_moTa_" + name, update(name, {"moTa": None}), (515,))
    reject("NOT_NULL_snapshot_tool", update("MonDungCu", {"tenDungCuChot": None}), (515,))
    reject("NOT_NULL_planned_purchase_date", update("DotMua", {"ngayDuKienMua": None}), (515,))
    # All nonfiltered uniqueness candidates, with positive filtered case tests below.
    for name in (
        "TaiKhoan",
        "PhienDangNhap",
        "NgayAnChay",
        "HoSoAnUong",
        "NguyenLieu",
        "BuaAn",
        "NguyenLieuKeHoach",
    ):
        data = dict(rows[name])
        table = tbl(name)
        for col in table.columns:
            if col.identity is not None or col.default is not None:
                data.pop(col.name, None)
        reject(
            "UNIQUE_duplicate_" + name, lambda cn, n=name, d=data: insert(cn, n, d), (2601, 2627)
        )
    data = dict(rows["PhienBanMon"])
    data.pop("maPhienBan")
    data["soPhienBan"] = 2
    reject("filtered_one_current", lambda cn: insert(cn, "PhienBanMon", data), (2601, 2627))
    data = dict(rows["ThucDon"])
    data.pop("maThucDon")
    reject("filtered_one_confirmed_week", lambda cn: insert(cn, "ThucDon", data), (2601, 2627))
    data = dict(rows["DeXuatThanhPhan"])
    data.pop("maThanhPhanDX")
    reject(
        "filtered_duplicate_existing_proposal_ingredient",
        lambda cn: insert(cn, "DeXuatThanhPhan", data),
        (2601, 2627),
    )
    reject("pair_null_reverse", update("DeXuatMon", {"maMonSauDuyet": None}), (547,))
    for name in ("PhienBanMon", "MonAn", "DungCu", "DonVi", "NguyenLieu", "ThucDon"):
        reject(
            "historical_parent_delete_" + name,
            lambda cn, n=name: cn.execute(tbl(n).delete().where(condition(n, fixtures[n]))),
            (547,),
        )


def positive_cases(cn):
    cn.execute(
        tbl("HoSoAnUong")
        .update()
        .where(condition("HoSoAnUong", fixtures["HoSoAnUong"]))
        .values(nganSachTuan=500000)
    )
    check("F02_budget_independent", read(cn, "HoSoAnUong")["cheDoAn"] is None)
    cn.execute(
        tbl("HoSoAnUong")
        .update()
        .where(condition("HoSoAnUong", fixtures["HoSoAnUong"]))
        .values(cheDoAn="AN_MAN")
    )
    check("F02_diet_keeps_budget", read(cn, "HoSoAnUong")["nganSachTuan"] == 500000)
    cn.execute(
        tbl("DeXuatMon")
        .update()
        .where(condition("DeXuatMon", fixtures["DeXuatMon"]))
        .values(maMonSauDuyet=None, maPhienBanSauDuyet=None)
    )
    check("R13_both_null", read(cn, "DeXuatMon")["maMonSauDuyet"] is None)
    data = dict(rows["ThucDon"])
    data.pop("maThucDon")
    data.update(trangThai="UNCONFIRMED_TEST_ONLY", ngayXacNhan=None)
    first = insert(cn, "ThucDon", data)
    second = insert(cn, "ThucDon", data)
    check("filtered_does_not_block_unconfirmed", first != second)
    data = dict(rows["PhienBanMon"])
    data.pop("maPhienBan")
    data.update(soPhienBan=2, trangThaiPhienBan="HET_HIEU_LUC")
    insert(cn, "PhienBanMon", data)
    data["soPhienBan"] = 3
    insert(cn, "PhienBanMon", data)
    check("multiple_expired_allowed", True)
    data = dict(rows["DeXuatThanhPhan"])
    data.pop("maThanhPhanDX")
    data.update(
        maNguyenLieuDaChon=None,
        maDonViDaChon=None,
        kyHieuDonViDaChon=None,
        tenNguyenLieuMoi="new",
        tenDonViDeXuat="g",
        giaUocTinh=1,
    )
    insert(cn, "DeXuatThanhPhan", data)
    insert(cn, "DeXuatThanhPhan", data)
    check("filtered_multiple_null_proposal_inputs", True)
    cn.execute(
        tbl("NguyenLieuDot")
        .update()
        .where(condition("NguyenLieuDot", fixtures["NguyenLieuDot"]))
        .values(donGiaDuKien=None, thanhTienDuKien=3147)
    )
    check("F01_mixed_NULL_persists_total", read(cn, "NguyenLieuDot")["thanhTienDuKien"] == 3147)
    for n in ("PhienBanMon", "NhomNguyenLieu", "DungCu"):
        check("DEFAULT_empty_" + n, rows[n]["moTa"] == "")
    for n, col in [("BuaAn", "daNau"), ("NguyenLieuDot", "daMua"), ("ThongBao", "daDoc")]:
        check("DEFAULT_flag_" + n, rows[n][col] is False)
    check("DEFAULT_note", rows["NguyenLieuCanTranh"]["ghiChu"] == "")


def snapshot_cases(cn):
    old = read(cn, "PhienBanMon")
    oldtool = read(cn, "MonDungCu")["tenDungCuChot"]
    cn.execute(
        tbl("DungCu")
        .update()
        .where(condition("DungCu", fixtures["DungCu"]))
        .values(tenDungCu="renamed tool")
    )
    check("F04_rename_preserves_snapshot", read(cn, "MonDungCu")["tenDungCuChot"] == oldtool)
    original = dict(read(cn, "NguyenLieuKeHoach"))
    cn.execute(
        tbl("NguyenLieu")
        .update()
        .where(condition("NguyenLieu", fixtures["NguyenLieu"]))
        .values(
            tenNguyenLieu="renamed ingredient",
            tenNguyenLieuChuanHoa=ingredient_key("renamed ingredient"),
            giaThamChieu=999,
        )
    )
    cn.execute(
        tbl("DonVi").update().where(condition("DonVi", fixtures["DonVi"])).values(kyHieu="NEW")
    )
    cn.execute(
        tbl("NguyenLieuDonVi")
        .update()
        .where(condition("NguyenLieuDonVi", fixtures["NguyenLieuDonVi"]))
        .values(heSoQuyDoi=99)
    )
    check("F01_catalog_changes_preserve_snapshot", dict(read(cn, "NguyenLieuKeHoach")) == original)
    new = replace_recipe_version(
        cn,
        fixtures["MonAn"],
        dict(tenMon="replacement", huongDanCheBien="instructions", loaiChayMan="MAN", ngayTao=NOW),
        [dict(maNguyenLieu=fixtures["NguyenLieu"], maDonVi=fixtures["DonVi"], soLuong=1)],
        [fixtures["DungCu"]],
        ["SANG"],
    )
    check("R04_new_version", new != fixtures["PhienBanMon"])
    after = read(cn, "PhienBanMon")
    check(
        "R04_old_content_preserved",
        all(after[k] == v for k, v in old.items() if k != "trangThaiPhienBan")
        and after["trangThaiPhienBan"] == "HET_HIEU_LUC",
    )
    check(
        "R04_plan_keeps_exact_old_version",
        read(cn, "MonTrongBua")["maPhienBan"] == fixtures["PhienBanMon"],
    )
    label = cn.execute(
        sa.select(tbl("MonDungCu").c.tenDungCuChot).where(tbl("MonDungCu").c.maPhienBan == new)
    ).scalar_one()
    check("F04_new_version_new_label", label == "renamed tool")
    for n in ("PhienBanMon", "ThucDon"):
        try:
            assert_content_editable(cn, n, fixtures[n])
        except HistoricalContentError:
            check("service_reject_history_edit_" + n, True)
        else:
            check("service_reject_history_edit_" + n, False)
    check("F05_PATCH_absent", description_patch({}, "old") == "old")
    check("F05_PATCH_clear", description_patch({"moTa": None}, "old") == "")


def description_version_cases(cn):
    data = dict(rows["MonAn"])
    data.pop("maMon")
    dish = insert(cn, "MonAn", data)
    content = dict(
        tenMon="version-description-test",
        huongDanCheBien="required",
        loaiChayMan="MAN",
        ngayTao=NOW,
        moTa="original description",
    )
    ingredient = [dict(maNguyenLieu=fixtures["NguyenLieu"], maDonVi=fixtures["DonVi"], soLuong=1)]
    v1 = replace_recipe_version(cn, dish, content, ingredient, [fixtures["DungCu"]], ["SANG"])
    content.pop("moTa")
    v2 = replace_recipe_version(cn, dish, content, ingredient, [fixtures["DungCu"]], ["SANG"])
    version = tbl("PhienBanMon")
    check(
        "F05_new_version_absent_description_inherits",
        cn.execute(sa.select(version.c.moTa).where(version.c.maPhienBan == v2)).scalar_one()
        == "original description",
    )
    content["moTa"] = None
    v3 = replace_recipe_version(cn, dish, content, ingredient, [fixtures["DungCu"]], ["SANG"])
    check(
        "F05_new_version_explicit_null_clears",
        cn.execute(sa.select(version.c.moTa).where(version.c.maPhienBan == v3)).scalar_one() == "",
    )
    check(
        "F05_published_old_description_not_overwritten",
        cn.execute(sa.select(version.c.moTa).where(version.c.maPhienBan == v1)).scalar_one()
        == "original description",
    )


def relational_cases(cn):
    meal = dict(rows["BuaAn"])
    meal.pop("maBuaAn")
    meal["ngayAn"] = DAY + dt.timedelta(days=1)
    meal_id = insert(cn, "BuaAn", meal)
    item = dict(rows["MonTrongBua"])
    item.pop("maMonTrongBua")
    item["maBuaAn"] = meal_id
    item_id = insert(cn, "MonTrongBua", item)
    leaf = dict(rows["NguyenLieuKeHoach"])
    leaf.pop("maNLKeHoach")
    first = dict(leaf, soLuongChot=50, donGiaChot=13330, heSoQuyDoiChot=1000, thanhTienChot=667)
    cn.execute(
        tbl("NguyenLieuKeHoach")
        .update()
        .where(condition("NguyenLieuKeHoach", fixtures["NguyenLieuKeHoach"]))
        .values(**{k: v for k, v in first.items() if k != "maMonTrongBua"})
    )
    second = dict(
        leaf,
        maMonTrongBua=item_id,
        soLuongChot=100,
        donGiaChot=1800,
        heSoQuyDoiChot=100,
        thanhTienChot=1800,
    )
    insert(cn, "NguyenLieuKeHoach", second)
    insert(
        cn,
        "BuaTrongDot",
        dict(maBuaAn=meal_id, maDotMua=fixtures["DotMua"], maThucDon=fixtures["ThucDon"]),
    )
    sources = (
        cn.execute(
            sa.select(tbl("NguyenLieuKeHoach"))
            .join(
                tbl("MonTrongBua"),
                tbl("MonTrongBua").c.maMonTrongBua == tbl("NguyenLieuKeHoach").c.maMonTrongBua,
            )
            .join(tbl("BuaTrongDot"), tbl("BuaTrongDot").c.maBuaAn == tbl("MonTrongBua").c.maBuaAn)
            .where(tbl("BuaTrongDot").c.maDotMua == fixtures["DotMua"])
        )
        .mappings()
        .all()
    )
    price, total = aggregate_frozen(sources)
    check("F01_physical_sources_sum", len(sources) == 2 and price is None and total == 2467)
    cn.execute(
        tbl("NguyenLieuDot")
        .update()
        .where(condition("NguyenLieuDot", fixtures["NguyenLieuDot"]))
        .values(soLuongCanMua=150, donGiaDuKien=price, thanhTienDuKien=total)
    )
    check(
        "F01_persisted_mixed_total",
        read(cn, "NguyenLieuDot")["thanhTienDuKien"] == 2467
        and read(cn, "NguyenLieuDot")["donGiaDuKien"] is None,
    )
    cn.execute(
        tbl("NguyenLieu")
        .update()
        .where(condition("NguyenLieu", fixtures["NguyenLieu"]))
        .values(giaThamChieu=99999)
    )
    check("F01_batch_not_repriced", read(cn, "NguyenLieuDot")["thanhTienDuKien"] == 2467)
    cn.execute(
        tbl("DotMua")
        .update()
        .where(condition("DotMua", fixtures["DotMua"]))
        .values(tongThucChi=3500, ngayMuaThucTe=DAY, ngayGhiNhan=NOW)
    )
    check(
        "actual_spend_does_not_overwrite_estimate",
        read(cn, "NguyenLieuDot")["thanhTienDuKien"] == 2467
        and read(cn, "DotMua")["tongThucChi"] == 3500,
    )


def extra_negative_cases():
    def different_plan(cn):
        plan = dict(rows["ThucDon"])
        plan.pop("maThucDon")
        plan["ngayBatDauTuan"] = DAY + dt.timedelta(days=7)
        key = insert(cn, "ThucDon", plan)
        cn.execute(
            tbl("BuaTrongDot")
            .update()
            .where(condition("BuaTrongDot", fixtures["BuaTrongDot"]))
            .values(maThucDon=key)
        )

    reject("R12_existing_but_wrong_plan_compositeFK", different_plan, (547,))

    def wrong_version(cn):
        dish = dict(rows["MonAn"])
        dish.pop("maMon")
        key = insert(cn, "MonAn", dish)
        cn.execute(
            tbl("DeXuatMon")
            .update()
            .where(condition("DeXuatMon", fixtures["DeXuatMon"]))
            .values(maMonSauDuyet=key)
        )

    reject("R13_existing_but_wrong_dish_version", wrong_version, (547,))

    def wrong_unit(cn):
        unit = dict(rows["DonVi"])
        unit.pop("maDonVi")
        key = insert(cn, "DonVi", unit)
        cn.execute(
            tbl("CongThucNguyenLieu")
            .update()
            .where(condition("CongThucNguyenLieu", fixtures["CongThucNguyenLieu"]))
            .values(maDonVi=key)
        )

    reject("ingredient_unit_unmapped_compositeFK", wrong_unit, (547,))
    duplicate = dict(rows["BuaTrongDot"])
    reject("PK_meal_allocation_once", lambda cn: insert(cn, "BuaTrongDot", duplicate), (2601, 2627))

    def inactive_duplicate(cn):
        cn.execute(
            tbl("NguyenLieu")
            .update()
            .where(condition("NguyenLieu", fixtures["NguyenLieu"]))
            .values(trangThai="NGUNG_SU_DUNG")
        )
        row = dict(rows["NguyenLieu"])
        row.pop("maNguyenLieu")
        row.pop("maNghiepVu", None)
        insert(cn, "NguyenLieu", row)

    reject("F03_inactive_duplicate_still_unique", inactive_duplicate, (2601, 2627))


def concurrency_case():
    # Both workers pass an application pre-check before either inserts. UNIQUE must arbitrate.
    barrier = threading.Barrier(2)

    def writer(raw):
        payload = dict(rows["NguyenLieu"])
        payload.pop("maNguyenLieu")
        payload.pop("maNghiepVu", None)
        payload.update(tenNguyenLieu=raw, tenNguyenLieuChuanHoa=ingredient_key(raw))
        with engine.connect() as cn:
            tx = cn.begin()
            try:
                count = cn.execute(
                    sa.select(sa.func.count())
                    .select_from(tbl("NguyenLieu"))
                    .where(
                        tbl("NguyenLieu").c.tenNguyenLieuChuanHoa
                        == payload["tenNguyenLieuChuanHoa"]
                    )
                ).scalar_one()
                barrier.wait(timeout=15)
                key = insert(cn, "NguyenLieu", payload)
                tx.commit()
                return {"result": "COMMITTED", "key": key, "precheck": count}
            except IntegrityError as ex:
                tx.rollback()
                return {
                    "result": "DUPLICATE",
                    "sql_duplicate": any(s in str(ex.orig) for s in ("2601", "2627")),
                    "precheck": count,
                }
            except BaseException:
                tx.rollback()
                raise

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(writer, raw) for raw in (TAG + " CÁ", TAG + " ca\u0301")]
        out = [f.result(timeout=30) for f in futures]
    for item in out:
        if item["result"] == "COMMITTED":
            created.append(("NguyenLieu", (item["key"],)))
    check("F03_concurrent_prechecks_both_empty", all(a["precheck"] == 0 for a in out))
    check(
        "F03_concurrent_one_winner", sorted(a["result"] for a in out) == ["COMMITTED", "DUPLICATE"]
    )
    check(
        "F03_concurrent_duplicate_error",
        next(a for a in out if a["result"] == "DUPLICATE")["sql_duplicate"],
    )
    with engine.begin() as cn:
        for raw in (TAG + " ca", TAG + " cà", TAG + " đậu", TAG + " dau"):
            payload = dict(rows["NguyenLieu"])
            payload.pop("maNguyenLieu")
            payload.pop("maNghiepVu", None)
            payload.update(tenNguyenLieu=raw, tenNguyenLieuChuanHoa=ingredient_key(raw))
            key = insert(cn, "NguyenLieu", payload)
            created.append(("NguyenLieu", (key,)))
        for raw in (TAG + " CÁ", TAG + " cá", TAG + " ca\u0301", TAG + " cá "):
            matches = (
                cn.execute(
                    sa.select(tbl("NguyenLieu").c.maNguyenLieu).where(
                        tbl("NguyenLieu").c.tenNguyenLieuChuanHoa == ingredient_key(raw)
                    )
                )
                .scalars()
                .all()
            )
            check("F03_physical_lookup_" + raw, len(matches) == 1)
        distinct = cn.execute(
            sa.select(sa.func.count())
            .select_from(tbl("NguyenLieu"))
            .where(
                tbl("NguyenLieu").c.tenNguyenLieuChuanHoa.in_(
                    [ingredient_key(TAG + " " + s) for s in ("cá", "ca", "cà", "đậu", "dau")]
                )
            )
        ).scalar_one()
        check("F03_different_accents_distinct", distinct == 5)
    return out


def rollback_failure_case():
    before = rows["PhienBanMon"]
    with engine.connect() as cn:
        tx = cn.begin()
        try:
            replace_recipe_version(
                cn,
                fixtures["MonAn"],
                dict(tenMon="must rollback", huongDanCheBien="x", loaiChayMan="MAN", ngayTao=NOW),
                [dict(maNguyenLieu=9223372036854770000, maDonVi=fixtures["DonVi"], soLuong=1)],
                [fixtures["DungCu"]],
                ["SANG"],
            )
        except IntegrityError:
            tx.rollback()
        else:
            tx.rollback()
            raise AssertionError("Expected FK failure after expiring old version")
    with engine.connect() as cn:
        check(
            "rollback_restores_current_version_and_content", dict(read(cn, "PhienBanMon")) == before
        )
        count = cn.execute(
            sa.select(sa.func.count())
            .select_from(tbl("PhienBanMon"))
            .where(tbl("PhienBanMon").c.maMon == fixtures["MonAn"])
        ).scalar_one()
        check("rollback_no_partial_new_version", count == 1)


def inventory():
    with engine.connect() as cn:
        queries = {
            "tables": "SELECT s.name AS schema_name,t.name FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id WHERE t.is_ms_shipped=0 ORDER BY t.name",
            "columns": "SELECT t.name AS table_name,c.name,ty.name AS type_name,c.max_length,c.precision,c.scale,c.is_nullable,c.is_identity,c.collation_name FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id JOIN sys.types ty ON ty.user_type_id=c.user_type_id WHERE t.is_ms_shipped=0 ORDER BY t.name,c.column_id",
            "constraints": "SELECT t.name AS table_name,o.name,o.type_desc FROM sys.objects o JOIN sys.tables t ON t.object_id=o.parent_object_id WHERE o.type IN ('PK','F','UQ','C','D') ORDER BY t.name,o.type,o.name",
            "foreign_keys": "SELECT t.name AS table_name,fk.name,rt.name AS target_table,fk.delete_referential_action_desc,fk.update_referential_action_desc,fk.is_disabled,fk.is_not_trusted FROM sys.foreign_keys fk JOIN sys.tables t ON t.object_id=fk.parent_object_id JOIN sys.tables rt ON rt.object_id=fk.referenced_object_id ORDER BY t.name,fk.name",
            "checks": "SELECT OBJECT_NAME(parent_object_id) AS table_name,name,definition,is_disabled,is_not_trusted FROM sys.check_constraints ORDER BY name",
            "defaults": "SELECT OBJECT_NAME(parent_object_id) AS table_name,COL_NAME(parent_object_id,parent_column_id) AS column_name,name,definition FROM sys.default_constraints ORDER BY name",
            "index_columns": "SELECT t.name AS table_name,i.name,c.name AS column_name,ic.key_ordinal FROM sys.index_columns ic JOIN sys.indexes i ON i.object_id=ic.object_id AND i.index_id=ic.index_id JOIN sys.tables t ON t.object_id=i.object_id JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id ORDER BY t.name,i.name,ic.key_ordinal",
            "indexes": "SELECT t.name AS table_name,i.name,i.is_unique,i.is_primary_key,i.filter_definition,i.ignore_dup_key FROM sys.indexes i JOIN sys.tables t ON t.object_id=i.object_id WHERE i.index_id>0 ORDER BY t.name,i.name",
        }
        data = {k: [dict(r) for r in cn.exec_driver_sql(q).mappings()] for k, q in queries.items()}
    (ROOT / "docs/04-testing/idempotency-db-objects.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


def main():
    result = {
        "database": DATABASE_NAME,
        "server": "localhost",
        "environment": "development",
        "test_data_tag": TAG,
    }
    try:
        structural_checks()
        fixture_setup()
        constraint_checks()
        extra_negative_cases()
        rollback_case("relational_cost_cases_rolled_back", relational_cases)
        rollback_case("positive_cases_rolled_back", positive_cases)
        rollback_case("snapshot_cases_rolled_back", snapshot_cases)
        rollback_case("description_version_cases_rolled_back", description_version_cases)
        rollback_failure_case()
        result["concurrency"] = concurrency_case()
        check(
            "same_basis_no_reprice",
            aggregate_frozen(
                [
                    dict(
                        rows["NguyenLieuKeHoach"],
                        soLuongChot=50,
                        donGiaChot=13330,
                        heSoQuyDoiChot=1000,
                        thanhTienChot=667,
                    )
                ]
                * 2
            )[1]
            == 1334,
        )
        check("HALF_UP_1VND", frozen_line_cost(50, 13330, 1000) == 667)
        inventory()
        result["status"] = "PASS"
    except BaseException as ex:
        result.update(status="FAIL", error_type=type(ex).__name__, error=str(ex)[:500])
        raise
    finally:
        # Delete only primary keys inserted by this run, in reverse dependency order.
        cleanup_error = None
        try:
            with engine.begin() as cn:
                for name, key in reversed(created):
                    cn.execute(tbl(name).delete().where(condition(name, key)))
            with engine.connect() as cn:
                leftovers = sum(
                    cn.execute(
                        sa.select(sa.func.count())
                        .select_from(tbl(name))
                        .where(condition(name, key))
                    ).scalar_one()
                    for name, key in created
                )
            check("fixture_cleanup_only_own_keys", leftovers == 0)
        except BaseException as ex:
            cleanup_error = type(ex).__name__
            result["status"] = "FAIL"
        result.update(
            checks=checks,
            count=len(checks),
            passed=sum(a["passed"] for a in checks),
            cleanup_error=cleanup_error,
        )
        (ROOT / "docs/04-testing/idempotency-full-db-results.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf8"
        )
        engine.dispose()
        print(
            json.dumps(
                {k: v for k, v in result.items() if k not in ("checks", "concurrency")},
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
