"""User-authorized isolated development transactions through existing services."""

import datetime as dt
import json
import secrets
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
    from backend.app.services import auth, menus, moderation, planning, profile, proposals, shopping
    from backend.app.services.profile import table as t

    engine = development_engine()
    email = "scenario.student@example.com"
    result = {"scope": "synthetic development scenarios", "email": email, "schema_changed": False}
    password = secrets.token_urlsafe(24)
    with engine.begin() as cn:
        if cn.scalar(
            sa.select(t("TaiKhoan").c.maTaiKhoan).where(t("TaiKhoan").c.emailChuanHoa == email)
        ):
            raise RuntimeError("Scenario already exists; no automatic duplicate seed")
        now = auth.utcnow()
        account = cn.execute(
            t("TaiKhoan")
            .insert()
            .values(
                hoTen="Sinh viên thực hành",
                email=email,
                emailChuanHoa=email,
                matKhauHash=auth.password_hash(password),
                vaiTro=auth.STUDENT,
                trangThai=auth.ACTIVE,
                soLanDangNhapSai=0,
                khoaDangNhapDen=None,
                ngayTao=now,
                ngayCapNhat=now,
            )
        ).inserted_primary_key[0]
        result["account_id"] = account
        tools = list(cn.execute(sa.select(t("DungCu").c.maDungCu)).scalars())
        profile.save(cn, account, "budget", {"nganSachTuan": Decimal(700000)})
        profile.save(cn, account, "tools", {"dungCu": tools})
        start = menus.week_start()
        profile.save(
            cn,
            account,
            "diet",
            {"cheDoAn": "CHAY_LINH_HOAT", "ngayAnChay": [start + dt.timedelta(days=2)]},
        )
        avoid = cn.scalar(
            sa.select(t("NguyenLieu").c.maNguyenLieu).where(
                t("NguyenLieu").c.tenNguyenLieu == "Đậu phộng"
            )
        )
        profile.save(cn, account, "avoid", {"diUng": [avoid], "khongMuonAn": []})
        # Reference-price approximation based on selected Da Nang products; no snapshot rewrite.
        prices = {
            "Sườn non": 123000,
            "Thịt ba chỉ": 154000,
            "Thịt heo": 134000,
            "Thịt heo xay": 134000,
            "Thịt giò heo": 80000,
        }
        result["price_updates"] = []
        for name, price in prices.items():
            obj = t("NguyenLieu")
            old = cn.execute(sa.select(obj).where(obj.c.tenNguyenLieu == name)).mappings().one()
            cn.execute(
                obj.update()
                .where(obj.c.maNguyenLieu == old["maNguyenLieu"])
                .values(giaThamChieu=price)
            )
            result["price_updates"].append(
                {
                    "name": name,
                    "before": str(old["giaThamChieu"]),
                    "after": price,
                    "basis": "APPROXIMATE_DA_NANG_PRODUCT_REFERENCE",
                }
            )
        result["plans"] = []
        for offset in range(3):
            week = start + dt.timedelta(days=7 * offset)
            requested = [
                {
                    "date": week + dt.timedelta(days=d),
                    "loaiBua": kind,
                    "count": 2 if kind == "TRUA" else 1,
                }
                for d in range(7)
                for kind in ["SANG", "TRUA", "TOI"]
            ]
            preview = planning.preview(cn, account, week, requested)
            plan = planning.confirm(cn, account, preview["proof"])
            meals = list(
                cn.execute(
                    sa.select(t("BuaAn").c.maBuaAn)
                    .where(t("BuaAn").c.maThucDon == plan["maThucDon"])
                    .order_by(t("BuaAn").c.ngayAn, t("BuaAn").c.maBuaAn)
                ).scalars()
            )
            batches = []
            for group in range(3):
                batch = shopping.create(
                    cn,
                    account,
                    plan["maThucDon"],
                    f"Đi chợ đợt {group + 1}",
                    week + dt.timedelta(days=group * 2),
                    meals[group * 7 : (group + 1) * 7],
                )
                detail = shopping.detail(cn, account, batch["maDotMua"])
                assert detail["ingredients"]
                if offset == 0 and group < 2:
                    for ing in detail["ingredients"][:3]:
                        shopping.purchased(
                            cn, account, batch["maDotMua"], ing["maNguyenLieu"], True
                        )
                    shopping.actual(
                        cn,
                        account,
                        batch["maDotMua"],
                        Decimal(detail["tongDuToan"]) + Decimal(2000),
                        dt.datetime.now(shopping.VIETNAM_TIMEZONE).date(),
                    )
                batches.append(batch["maDotMua"])
            assert menus.read_week(cn, account, week)["plan"]["maThucDon"] == plan["maThucDon"]
            result["plans"].append({"id": plan["maThucDon"], "batches": batches})
        dish = cn.scalar(sa.select(t("MonAn").c.maMon).order_by(t("MonAn").c.maMon))
        menus.favorite(cn, account, dish, True)
        ing = (
            cn.execute(
                sa.select(t("NguyenLieu")).where(t("NguyenLieu").c.tenNguyenLieu == "Đậu hũ")
            )
            .mappings()
            .one()
        )
        result["proposals"] = []
        admin = cn.scalar(
            sa.select(t("TaiKhoan").c.maTaiKhoan).where(t("TaiKhoan").c.vaiTro == auth.ADMIN)
        )
        for n in range(3):
            payload = {
                "tenMon": ["Đậu hũ hấp hành", "Đậu hũ áp chảo giòn", "Đậu hũ sốt gừng"][n],
                "loaiChayMan": "CHAY",
                "huongDanCheBien": "Cắt đậu hũ vừa ăn, làm chín cùng gia vị rồi dùng nóng.",
                "buaAn": ["TRUA", "TOI"],
                "dungCu": [tools[0]],
                "ingredients": [
                    {
                        "maNguyenLieu": ing["maNguyenLieu"],
                        "maDonVi": ing["maDonViChuan"],
                        "soLuong": Decimal(150),
                    }
                ],
            }
            p = proposals.submit_once(cn, account, uuid.uuid4(), payload)
            result["proposals"].append(p["maDeXuat"])
            if n == 2:
                rejection = moderation.reject(
                    cn,
                    admin,
                    p["maDeXuat"],
                    "Cần bổ sung định lượng gia vị và các bước chế biến cụ thể.",
                )
                cn.execute(
                    t("ThongBao")
                    .insert()
                    .values(
                        maTaiKhoan=account,
                        maDeXuat=p["maDeXuat"],
                        noiDung=rejection["notification"],
                        ngayTao=auth.utcnow(),
                        daDoc=False,
                    )
                )
        result["counts"] = {
            obj.name: cn.scalar(sa.select(sa.func.count()).select_from(obj))
            for obj in metadata.tables.values()
        }
        assert all(result["counts"].values()), "A business table remains empty"
    (ROOT / ".tmp/scenario-student-credentials.json").write_text(
        json.dumps({"email": email, "password": password}), encoding="utf8"
    )
    (ROOT / "docs/04-testing/scenario-seed.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(json.dumps(result, ensure_ascii=False))
    engine.dispose()


if __name__ == "__main__":
    main()
