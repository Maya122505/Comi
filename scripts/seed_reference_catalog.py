"""Authorized development catalog replacement; exact seed scope, backup, atomic DML."""

import argparse
import contextlib
import datetime as dt
import hashlib
import json
import sys
import uuid
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import sqlalchemy as sa

    from backend.app.development_db import development_engine
    from backend.app.models import metadata
    from backend.app.services import auth, dish_catalog, ingredient_catalog
    from backend.app.services.db_integrity import ingredient_key, replace_recipe_version

    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--rehearse", action="store_true")
    args = parser.parse_args()
    data = json.loads((ROOT / "docs/05-data/reference-catalog.json").read_text(encoding="utf8"))
    receipt = ROOT / "docs/04-testing/reference-catalog-seed.json"
    if args.apply and receipt.exists():
        raise RuntimeError("Already applied; inspect receipt, no automatic rerun")

    def t(name):
        return metadata.tables["dbo." + name]

    engine = development_engine()
    expected = [
        "Cà chua áp chảo",
        "Đậu hũ sốt cà chua",
        "Tôm xào cà chua",
        "Thịt heo áp chảo",
        "Cà chua và đậu phộng",
    ]

    def preflight(cn):
        if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "MamPlan_Development":
            raise RuntimeError("Wrong target")
        if (
            cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
            != "20261102_0005"
        ):
            raise RuntimeError("Wrong revision")
        versions = (
            cn.execute(
                sa.select(t("PhienBanMon")).where(
                    t("PhienBanMon").c.tenMon.in_(["[Mẫu] " + n for n in expected])
                )
            )
            .mappings()
            .all()
        )
        if len(versions) != 5:
            raise RuntimeError("Expected exactly five known old demo versions")
        vids = [v["maPhienBan"] for v in versions]
        dishes = [v["maMon"] for v in versions]
        for table in metadata.tables.values():
            for fk in table.foreign_keys:
                if fk.column.table.name not in ("PhienBanMon", "MonAn"):
                    continue
                if table.name in ("CongThucNguyenLieu", "MonDungCu", "BuaPhuHop", "PhienBanMon"):
                    continue
                ids = vids if fk.column.table.name == "PhienBanMon" else dishes
                if cn.scalar(
                    sa.select(sa.func.count()).select_from(table).where(fk.parent.in_(ids))
                ):
                    raise RuntimeError(
                        "Old catalog has user/history reference: " + table.name + "; no deletion"
                    )
        if (
            cn.scalar(
                sa.select(sa.func.count())
                .select_from(t("PhienBanMon"))
                .where(t("PhienBanMon").c.maMon.in_(dishes))
            )
            != 5
        ):
            raise RuntimeError("Old dishes contain additional historical versions")
        existing = set(cn.execute(sa.select(t("PhienBanMon").c.tenMon)).scalars())
        if existing & {r["name"] for r in data["recipes"]}:
            raise RuntimeError("New catalog name collision")
        return vids, dishes

    protected = [
        n
        for n in metadata.tables
        if n.split(".")[-1]
        not in {
            "MonAn",
            "PhienBanMon",
            "CongThucNguyenLieu",
            "BuaPhuHop",
            "MonDungCu",
            "NguyenLieu",
            "NguyenLieuDonVi",
            "NhomNguyenLieu",
            "DungCu",
            "DonVi",
        }
    ]

    def hashes(cn):
        return {
            name: hashlib.sha256(
                repr(
                    [
                        tuple(r)
                        for r in cn.execute(
                            sa.select(metadata.tables[name]).order_by(
                                *metadata.tables[name].primary_key
                            )
                        )
                    ]
                ).encode()
            ).hexdigest()
            for name in protected
        }

    with engine.connect() as cn:
        vids, dishes = preflight(cn)
        before = hashes(cn)
        counts_before = {
            obj.name: cn.scalar(sa.select(sa.func.count()).select_from(obj))
            for obj in metadata.tables.values()
        }
        backupdir = cn.exec_driver_sql(
            "SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))"
        ).scalar_one()
    report = {
        "scope": "development",
        "recipes": len(data["recipes"]),
        "ingredients": len(data["ingredients"]),
        "old_dish_ids": dishes,
        "old_version_ids": vids,
        "protected_tables": len(protected),
        "counts_before": counts_before,
        "schema_change": False,
    }
    if args.apply and args.rehearse:
        raise RuntimeError("Choose apply or rehearsal")
    if not args.apply and not args.rehearse:
        print(json.dumps(report, ensure_ascii=False))
        return
    if not backupdir:
        raise RuntimeError("No configured SQL backup directory")
    backup = (
        backupdir.rstrip("\\/")
        + "\\MamPlan_Catalog_"
        + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
        + "_"
        + uuid.uuid4().hex[:8]
        + ".bak"
    )
    be = development_engine(autocommit=True)
    with be.connect() as cn:
        cursor = cn.connection.driver_connection.cursor()
        try:
            cursor.execute(
                "BACKUP DATABASE [MamPlan_Development] TO DISK = ? WITH COPY_ONLY, CHECKSUM", backup
            )
            while cursor.nextset():
                pass
            cursor.execute("RESTORE VERIFYONLY FROM DISK = ? WITH CHECKSUM", backup)
            while cursor.nextset():
                pass
        finally:
            cursor.close()
    be.dispose()
    report["backup"] = backup
    report["backup_verifyonly"] = "PASS"

    @contextlib.contextmanager
    def transaction():
        with engine.connect() as connection:
            tx = connection.begin()
            try:
                yield connection
                if args.rehearse:
                    tx.rollback()
                else:
                    tx.commit()
            except BaseException:
                if tx.is_active:
                    tx.rollback()
                raise

    with transaction() as cn:
        # Serialize catalog operations and recheck incoming references before deleting exact old IDs.
        for n in ["MonAn", "PhienBanMon", "NguyenLieu", "DungCu", "DonVi"]:
            cn.execute(
                sa.select(t(n)).with_hint(t(n), "WITH (TABLOCKX,HOLDLOCK)", dialect_name="mssql")
            ).all()
        vids, dishes = preflight(cn)
        for n in ["CongThucNguyenLieu", "MonDungCu", "BuaPhuHop"]:
            cn.execute(t(n).delete().where(t(n).c.maPhienBan.in_(vids)))
        cn.execute(t("PhienBanMon").delete().where(t("PhienBanMon").c.maPhienBan.in_(vids)))
        cn.execute(t("MonAn").delete().where(t("MonAn").c.maMon.in_(dishes)))
        # Retain IDs referenced by user profiles; only remove the obsolete catalog marker.
        for n, col in [("DungCu", "tenDungCu"), ("DonVi", "tenDonVi")]:
            for row in cn.execute(sa.select(t(n))).mappings().all():
                if row[col].startswith("[Mẫu] "):
                    vals = {col: row[col][6:]}
                    if n == "DungCu":
                        vals["moTa"] = "Dụng cụ nấu ăn trong danh mục development."
                    cn.execute(
                        t(n)
                        .update()
                        .where(
                            next(iter(t(n).primary_key)) == row[next(iter(t(n).primary_key)).name]
                        )
                        .values(**vals)
                    )

        def get_or_create(n, column, label, values):
            obj = t(n)
            pk = next(iter(obj.primary_key))
            found = cn.scalar(sa.select(pk).where(obj.c[column] == label))
            return (
                found
                if found is not None
                else cn.execute(
                    obj.insert().values(**{column: label}, **values)
                ).inserted_primary_key[0]
            )

        gram = get_or_create(
            "DonVi", "kyHieu", "g", {"tenDonVi": "Gam", "nhomDoLuong": "KHOI_LUONG"}
        )
        kg = get_or_create(
            "DonVi", "kyHieu", "kg", {"tenDonVi": "Kilôgam", "nhomDoLuong": "KHOI_LUONG"}
        )
        groups = {
            g: get_or_create(
                "NhomNguyenLieu",
                "tenNhom",
                g,
                {"moTa": "Nhóm nguyên liệu phục vụ kho món tham khảo."},
            )
            for g in sorted({i["group"] for i in data["ingredients"]})
        }
        tools = {
            name: get_or_create(
                "DungCu",
                "tenDungCu",
                name,
                {"moTa": "Dụng cụ nấu ăn.", "trangThai": "DANG_SU_DUNG"},
            )
            for name in sorted({x for r in data["recipes"] for x in r["tools"]})
        }
        old_ingredients = {
            r["tenNguyenLieu"][6:]: r["maNguyenLieu"]
            for r in cn.execute(sa.select(t("NguyenLieu"))).mappings()
            if r["tenNguyenLieu"].startswith("[Mẫu] ")
        }
        # Preserve the ingredient identity for profile avoidance links as well.
        alias = {"Tôm": "Tôm bóc vỏ", "Thịt heo": "Thịt heo"}
        old_ingredients = {alias.get(k, k): v for k, v in old_ingredients.items()}
        ing_ids = {}
        for ing in data["ingredients"]:
            key = ingredient_key(ing["name"])
            exists = cn.scalar(
                sa.select(t("NguyenLieu").c.maNguyenLieu).where(
                    t("NguyenLieu").c.tenNguyenLieuChuanHoa == key
                )
            )
            identity = old_ingredients.get(ing["name"], exists)
            payload = {
                "tenNguyenLieu": ing["name"],
                "maNhom": groups[ing["group"]],
                "maDonViChuan": gram,
                "maDonViTinhGia": kg,
                "giaThamChieu": Decimal(ing["price_per_kg"]),
                "factors": [
                    {"maDonVi": gram, "heSoQuyDoi": Decimal(1)},
                    {"maDonVi": kg, "heSoQuyDoi": Decimal(1000)},
                ],
            }
            if identity:
                payload["expectedToken"] = ingredient_catalog.detail(cn, identity)["token"]
            saved = ingredient_catalog.save(cn, payload, identity)
            ing_ids[ing["name"]] = saved["maNguyenLieu"]
        for row in cn.execute(sa.select(t("NhomNguyenLieu"))).mappings().all():
            if row["tenNhom"].startswith("[Mẫu] "):
                if cn.scalar(
                    sa.select(sa.func.count())
                    .select_from(t("NguyenLieu"))
                    .where(t("NguyenLieu").c.maNhom == row["maNhom"])
                ):
                    raise RuntimeError("Old group still in use")
                cn.execute(
                    t("NhomNguyenLieu")
                    .delete()
                    .where(t("NhomNguyenLieu").c.maNhom == row["maNhom"])
                )
        created = []
        for recipe in data["recipes"]:
            payload = {
                "tenMon": recipe["name"],
                "loaiChayMan": recipe["diet"],
                "huongDanCheBien": recipe["instructions"],
                "ingredients": [
                    {
                        "maNguyenLieu": ing_ids[i["name"]],
                        "maDonVi": gram,
                        "soLuong": Decimal(i["quantity_g"]),
                    }
                    for i in recipe["ingredients"]
                ],
                "dungCu": [tools[n] for n in recipe["tools"]],
                "buaAn": recipe["meals"],
            }
            _, _, quote = dish_catalog.validate(cn, payload, True)
            now = auth.utcnow()
            dish = cn.execute(
                t("MonAn").insert().values(trangThai="CONG_KHAI", ngayTao=now, ngayCapNhat=now)
            ).inserted_primary_key[0]
            version = replace_recipe_version(
                cn,
                dish,
                {
                    "tenMon": recipe["name"],
                    "loaiChayMan": recipe["diet"],
                    "huongDanCheBien": recipe["instructions"],
                    "moTa": recipe["description"],
                    "ngayTao": now,
                },
                payload["ingredients"],
                payload["dungCu"],
                payload["buaAn"],
            )
            created.append(
                {
                    "name": recipe["name"],
                    "maMon": dish,
                    "maPhienBan": version,
                    "source": recipe["source"]["url"],
                    "quote": quote,
                }
            )
        if hashes(cn) != before:
            raise RuntimeError("User/transaction tables changed; rollback")
        for obj in metadata.tables.values():
            if obj.fullname in protected:
                continue
            for column in obj.columns:
                if isinstance(column.type, sa.String):
                    if cn.scalar(
                        sa.select(sa.func.count())
                        .select_from(obj)
                        .where(sa.func.charindex("[Mẫu]", column) > 0)
                    ):
                        raise RuntimeError("Old marker remains in " + obj.name + "." + column.name)
        report["created"] = created
        report["counts_after"] = {
            obj.name: cn.scalar(sa.select(sa.func.count()).select_from(obj))
            for obj in metadata.tables.values()
        }
        report["protected_hashes_unchanged"] = True
    report["status"] = "ROLLED_BACK" if args.rehearse else "COMMITTED"
    if args.rehearse:
        with engine.connect() as cn:
            assert hashes(cn) == before
            assert counts_before == {
                obj.name: cn.scalar(sa.select(sa.func.count()).select_from(obj))
                for obj in metadata.tables.values()
            }
        receipt = ROOT / "docs/04-testing/reference-catalog-rehearsal.json"
    report["at_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    receipt.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf8"
    )
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k not in ["created", "counts_before", "counts_after"]
            },
            ensure_ascii=False,
        )
    )
    engine.dispose()


if __name__ == "__main__":
    main()
