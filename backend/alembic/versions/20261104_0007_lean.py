"""User-authorized lean schema, loss-aware transactional conversion; dev only."""

import json
from pathlib import Path

from alembic import op

from backend.app.development_db import require_development
from backend.app.models.lean_conversion import convert_records
from backend.app.models.schema import build_metadata

revision = "20261104_0007"
down_revision = "20261102_0006"
branch_labels = None
depends_on = None


def upgrade():
    require_development()
    cn = op.get_bind()
    if cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() not in {
        "Comi_Development",
        "MamPlan_Lean_Rehearsal_02",
    }:
        raise RuntimeError("Lean conversion is development-only")
    if not op.get_context().config.attributes.get("lean_backup_verified"):
        raise RuntimeError("Use guarded lean deployment after verified backup")
    manifest = json.loads(
        (Path(__file__).resolve().parents[2] / "app/models/lean.json").read_text(encoding="utf-8")
    )
    names = (
        cn.exec_driver_sql(
            "SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name NOT IN ('alembic_version','sysdiagrams')"
        )
        .scalars()
        .all()
    )
    if len(names) != 29:
        raise RuntimeError("Expected exactly 29 baseline tables")
    old = {
        name: [dict(r) for r in cn.exec_driver_sql(f"SELECT * FROM dbo.[{name}]").mappings()]
        for name in names
    }
    converted = convert_records(old, manifest)
    # In-place migration: retained tables are never dropped/recreated. Identity
    # high-water marks and the NL sequence remain untouched.
    import sqlalchemy as sa
    from sqlalchemy.schema import AddConstraint

    new = build_metadata(
        manifest,
        ordinary_indexes={
            "BuaAn": [("maDotMua",)],
            "MonTrongBua": [("maPhienBan",)],
            "CongThucNguyenLieu": [("maNguyenLieu",)],
            "ThongBao": [("maTaiKhoan", "daDoc")],
            "DeXuatMon": [("maNguoiGui",), ("trangThaiDuyet",)],
        },
    )

    def ident(value):
        return "[" + value.replace("]", "]]") + "]"

    def sql_table(name):
        return "dbo." + ident(name)

    constraints = cn.exec_driver_sql(
        "SELECT OBJECT_NAME(parent_object_id) table_name,name FROM sys.objects WHERE type IN ('F','PK','UQ','C','D') AND SCHEMA_NAME(schema_id)='dbo' AND parent_object_id IN (SELECT object_id FROM sys.tables WHERE name NOT IN ('alembic_version','sysdiagrams')) ORDER BY CASE WHEN type='F' THEN 0 ELSE 1 END"
    ).all()
    for table, name in constraints:
        if table not in old:
            raise RuntimeError("Unexpected external constraint")
        cn.exec_driver_sql(f"ALTER TABLE {sql_table(table)} DROP CONSTRAINT {ident(name)}")
    for table, name in cn.exec_driver_sql(
        "SELECT OBJECT_NAME(object_id),name FROM sys.indexes WHERE index_id>0 AND is_hypothetical=0 AND object_id IN (SELECT object_id FROM sys.tables WHERE schema_id=SCHEMA_ID('dbo') AND name NOT IN ('alembic_version','sysdiagrams'))"
    ).all():
        cn.exec_driver_sql(f"DROP INDEX {ident(name)} ON {sql_table(table)}")
    # Convert every retained ingredient reference while the old mapping exists.
    for name in (
        "NguyenLieuDonVi",
        "CongThucNguyenLieu",
        "NguyenLieuCanTranh",
        "NguyenLieuKeHoach",
        "NguyenLieuDot",
    ):
        cn.exec_driver_sql(
            f"ALTER TABLE {sql_table(name)} ADD __lean_ingredient VARCHAR(21) COLLATE Latin1_General_100_BIN2 NULL"
        )
        cn.exec_driver_sql(
            f"UPDATE d SET __lean_ingredient=n.maNghiepVu FROM {sql_table(name)} d JOIN dbo.NguyenLieu n ON n.maNguyenLieu=d.maNguyenLieu"
        )
        cn.exec_driver_sql(f"ALTER TABLE {sql_table(name)} DROP COLUMN maNguyenLieu")
        cn.exec_driver_sql(
            "EXEC sys.sp_rename ?, ?, 'COLUMN'", (f"dbo.{name}.__lean_ingredient", "maNguyenLieu")
        )
    cn.exec_driver_sql("ALTER TABLE dbo.BuaAn ADD maDotMua BIGINT NULL")
    cn.exec_driver_sql(
        "UPDATE b SET maDotMua=a.maDotMua FROM dbo.BuaAn b JOIN dbo.BuaTrongDot a ON a.maBuaAn=b.maBuaAn"
    )
    cn.exec_driver_sql(
        "ALTER TABLE dbo.NguyenLieuKeHoach ADD maBuaAn BIGINT NULL, maPhienBan BIGINT NULL"
    )
    cn.exec_driver_sql(
        "UPDATE l SET maBuaAn=i.maBuaAn,maPhienBan=i.maPhienBan FROM dbo.NguyenLieuKeHoach l JOIN dbo.MonTrongBua i ON i.maMonTrongBua=l.maMonTrongBua"
    )
    cn.exec_driver_sql(
        "ALTER TABLE dbo.DeXuatThanhPhan ADD soDong INT NULL, tenNguyenLieuDeXuat NVARCHAR(200) NULL, donViDeXuat NVARCHAR(200) NULL"
    )
    by_proposal = {}
    for source in sorted(old["DeXuatThanhPhan"], key=lambda r: (r["maDeXuat"], r["maThanhPhanDX"])):
        key = source["maDeXuat"]
        number = by_proposal.get(key, 0) + 1
        by_proposal[key] = number
        target = next(
            r
            for r in converted["DeXuatThanhPhan"]
            if r["maDeXuat"] == key and r["soDong"] == number
        )
        cn.exec_driver_sql(
            "UPDATE dbo.DeXuatThanhPhan SET soDong=?,tenNguyenLieuDeXuat=?,donViDeXuat=? WHERE maThanhPhanDX=?",
            (number, target["tenNguyenLieuDeXuat"], target["donViDeXuat"], source["maThanhPhanDX"]),
        )
    for row in converted["TaiKhoan"]:
        cn.exec_driver_sql(
            "UPDATE dbo.TaiKhoan SET email=? WHERE maTaiKhoan=?", (row["email"], row["maTaiKhoan"])
        )
    old_ing = {r["maNghiepVu"]: r["maNguyenLieu"] for r in old["NguyenLieu"]}
    for row in converted["NguyenLieu"]:
        cn.exec_driver_sql(
            "UPDATE dbo.NguyenLieu SET tenNguyenLieu=? WHERE maNguyenLieu=?",
            (row["tenNguyenLieu"], old_ing[row["maNguyenLieu"]]),
        )
    cn.exec_driver_sql("ALTER TABLE dbo.NguyenLieu DROP COLUMN maNguyenLieu")
    cn.exec_driver_sql("EXEC sys.sp_rename 'dbo.NguyenLieu.maNghiepVu', 'maNguyenLieu', 'COLUMN'")
    for table in new.tables.values():
        wanted = set(table.c.keys())
        existing = (
            cn.exec_driver_sql(
                "SELECT name FROM sys.columns WHERE object_id=OBJECT_ID(?)", ("dbo." + table.name,)
            )
            .scalars()
            .all()
        )
        for key in existing:
            if key not in wanted:
                cn.exec_driver_sql(f"ALTER TABLE {sql_table(table.name)} DROP COLUMN {ident(key)}")
        for c in table.columns:
            if c.identity is not None:
                continue
            typ = c.type.compile(dialect=cn.dialect)
            nullable = "NULL" if c.nullable else "NOT NULL"
            cn.exec_driver_sql(
                f"ALTER TABLE {sql_table(table.name)} ALTER COLUMN {ident(c.name)} {typ} {nullable}"
            )
    for name in ("PhienDangNhap", "YeuThich", "BuaTrongDot"):
        cn.exec_driver_sql(f"DROP TABLE {sql_table(name)}")
    # Candidate keys precede FKs; keep the composite parent keys used by links.
    for table in new.tables.values():
        for constraint in table.constraints:
            if not isinstance(constraint, sa.ForeignKeyConstraint):
                cn.execute(AddConstraint(constraint))
        for index in table.indexes:
            index.create(cn)
        for c in table.columns:
            if c.server_default is not None and hasattr(c.server_default, "arg"):
                cn.exec_driver_sql(
                    f"ALTER TABLE {sql_table(table.name)} ADD CONSTRAINT {ident('DF_' + table.name + '_' + c.name)} DEFAULT {c.server_default.arg} FOR {ident(c.name)}"
                )
    for table in new.tables.values():
        for fk in table.foreign_key_constraints:
            cn.execute(AddConstraint(fk))
    for table in new.tables.values():
        actual = [dict(r) for r in cn.execute(sa.select(table)).mappings()]
        if sorted(repr(sorted(r.items())) for r in actual) != sorted(
            repr(sorted(r.items())) for r in converted[table.name]
        ):
            raise RuntimeError("Data preservation check failed: " + table.name)


def downgrade():
    raise RuntimeError("Removed fields need verified-backup recovery, not an invented downgrade")
