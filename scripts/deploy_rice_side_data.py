"""Add two explicitly identified rice methods; rehearse/backup/apply, no schema change."""

import argparse
import json
import sys
import time
import uuid
from decimal import Decimal
from pathlib import Path

import sqlalchemy as sa

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.services import auth, menus, planning, profile, rice_side, shopping  # noqa: E402
from scripts.seed_student_recipe_batch import (  # noqa: E402
    backup,
    capture,
    development_engine,
    digest,
    dish_catalog,
    preserved,
    schema_hash,
    t,
)

OUT = ROOT / "docs/04-testing/rice-side-20261107"


def exercise(cn, config):
    checks = []

    def check(name, value):
        assert value, name
        checks.append(name)

    before = capture(cn)
    tx = cn.begin_nested()
    try:
        tag = "rice_" + uuid.uuid4().hex
        account = cn.execute(
            t("TaiKhoan")
            .insert()
            .values(
                hoTen=tag,
                email=tag + "@example.invalid",
                matKhauHash=auth.password_hash(tag),
                vaiTro=auth.STUDENT,
                trangThai=auth.ACTIVE,
                soLanDangNhapSai=0,
                ngayTao=auth.utcnow(),
            )
        ).inserted_primary_key[0]
        profile.save(cn, account, "budget", dict(nganSachTuan=Decimal("1000000"), soNguoiAn=3))
        tools = list(
            cn.execute(
                sa.select(t("DungCu").c.maDungCu).where(t("DungCu").c.trangThai == "DANG_SU_DUNG")
            ).scalars()
        )
        profile.save(cn, account, "tools", {"dungCu": tools})
        profile.save(cn, account, "diet", {"cheDoAn": "AN_MAN", "ngayAnChay": []})
        start = menus.week_start()
        req = [
            dict(date=start, loaiBua="TRUA", count=2, riceTins="0.5"),
            dict(date=start, loaiBua="TOI", count=1),
        ]
        preview = planning.preview(cn, account, start, req)
        check(
            "two_main_dishes_plus_rice",
            len(preview["meals"][0]["dishes"]) == 2 and preview["meals"][0]["count"] == 2,
        )
        check(
            "half_tin_group_125g_not_times_three",
            Decimal(preview["meals"][0]["rice"]["grams"]) == 125,
        )
        check("default_off_other_meal", preview["meals"][1]["rice"] is None)
        rice_cost = Decimal(preview["meals"][0]["rice"]["chiPhi"])
        check(
            "total_includes_rice",
            Decimal(preview["tongDuToan"])
            == rice_cost + sum(Decimal(d["chiPhi"]) for m in preview["meals"] for d in m["dishes"]),
        )
        ctx, _, meals, choices = planning.alternatives(cn, account, preview["proof"], 0, 0)
        check(
            "rice_never_a_replacement",
            not {r["maMon"] for r in choices}.intersection(r["maMon"] for r in config["dishes"]),
        )
        check(
            "rice_not_in_generator_pool",
            not {r["maMon"] for r in ctx["templates"].values()}.intersection(
                r["maMon"] for r in config["dishes"]
            ),
        )
        if choices:
            swapped = planning.swap(cn, account, preview["proof"], 0, 0, choices[0]["maPhienBan"])
            check("swap_preserves_rice", swapped["meals"][0]["rice"] == preview["meals"][0]["rice"])
            preview = swapped
        plan = planning.confirm(cn, account, preview["proof"])["maThucDon"]
        saved = menus.read_week(cn, account, start)
        check(
            "confirmed_total_matches_preview",
            Decimal(saved["plan"]["tongDuToan"]) == Decimal(preview["tongDuToan"]),
        )
        rows = (
            cn.execute(
                sa.select(t("NguyenLieuKeHoach"))
                .join(t("BuaAn"), t("BuaAn").c.maBuaAn == t("NguyenLieuKeHoach").c.maBuaAn)
                .where(
                    t("BuaAn").c.maThucDon == plan,
                    t("NguyenLieuKeHoach").c.maNguyenLieu == "NL1386",
                )
            )
            .mappings()
            .all()
        )
        check(
            "rice_snapshot_quantity",
            len(rows) == 1
            and rows[0]["soLuongChot"] == 125
            and rows[0]["thanhTienChot"] == rice_cost,
        )
        check(
            "historical_rice_marked",
            sum(d["isRice"] for day in saved["days"] for m in day["meals"] for d in m["dishes"])
            == 1,
        )
        mids = list(
            cn.execute(
                sa.select(t("BuaAn").c.maBuaAn).where(t("BuaAn").c.maThucDon == plan)
            ).scalars()
        )
        batch = shopping.create(cn, account, plan, None, mids)["maDotMua"]
        detail = shopping.detail(cn, account, batch)
        rice_items = [i for i in detail["ingredients"] if i["maNguyenLieu"] == "NL1386"]
        check("shopping_one_rice_checklist", len(rice_items) == 1)
        check("shopping_total_uses_snapshots", detail["tongDuToan"] == saved["plan"]["tongDuToan"])
        cn.execute(
            t("NguyenLieu")
            .update()
            .where(t("NguyenLieu").c.maNguyenLieu == "NL1386")
            .values(giaThamChieu=Decimal("999999"))
        )
        check(
            "history_does_not_reprice",
            menus.read_week(cn, account, start)["plan"]["tongDuToan"] == saved["plan"]["tongDuToan"]
            and shopping.detail(cn, account, batch)["tongDuToan"] == detail["tongDuToan"],
        )
        try:
            planning.validated(cn, account, preview["proof"])
        except auth.AuthError as e:
            check("price_change_invalidates_proof", e.code == "STALE_PREVIEW")
        else:
            raise AssertionError("Stale rice price accepted")
        profile.save(cn, account, "tools", {"dungCu": [7]})
        electric = planning.context(cn, account, time.monotonic() + 20)
        check(
            "electric_only_supported",
            len(electric["riceTemplates"]) == 1
            and next(iter(electric["riceTemplates"].values()))["maMon"]
            == config["dishes"][0]["maMon"],
        )
        profile.save(cn, account, "tools", {"dungCu": [5, 8]})
        stove = planning.context(cn, account, time.monotonic() + 20)
        check(
            "pot_stove_supported",
            len(stove["riceTemplates"]) == 1
            and next(iter(stove["riceTemplates"].values()))["maMon"]
            == config["dishes"][1]["maMon"],
        )
        profile.save(cn, account, "tools", {"dungCu": [6]})
        missing = planning.context(cn, account, time.monotonic() + 20)
        check("wrong_tools_excluded", not missing["riceTemplates"])
        profile.save(cn, account, "tools", {"dungCu": tools})
        profile.save(cn, account, "avoid", {"diUng": ["NL1386"], "khongMuonAn": []})
        check(
            "rice_allergy_respected",
            not planning.context(cn, account, time.monotonic() + 20)["riceTemplates"],
        )
    finally:
        tx.rollback()
    check(
        "fixture_rollback_all26_hashes",
        all(digest(before[n]) == digest(v) for n, v in capture(cn).items()),
    )
    return checks


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["rehearse", "apply"])
    mode = p.parse_args().mode
    OUT.mkdir(parents=True, exist_ok=True)
    destination = OUT / (mode + ".json")
    assert not destination.exists()
    assert not rice_side.CONFIG.exists(), "Data already configured; do not rerun"
    engine = development_engine()
    try:
        with engine.connect() as cn:
            before = capture(cn)
            sh = schema_hash(cn)
        if mode == "apply":
            prior = json.loads((OUT / "rehearse.json").read_text(encoding="utf8"))
            assert prior["before_hashes"] == {n: digest(v) for n, v in before.items()}
        bk = backup(engine) if mode == "apply" else None
        with engine.connect() as cn:
            tx = cn.begin()
            committed = False
            try:
                unit = cn.execute(
                    sa.select(t("DonVi").c.maDonVi).where(t("DonVi").c.kyHieu == "g")
                ).scalar_one()
                config = {"dishes": []}
                for method, tools in [("Nồi cơm điện", [7]), ("Nồi và bếp", [5, 8])]:
                    instruction = (
                        "Vo gạo nhẹ, cho vào nồi và thêm nước theo loại gạo, hướng dẫn trên bao bì và mức cơm bạn muốn ăn. "
                        + (
                            "Bật chế độ nấu cơm; khi chín, để cơm nghỉ rồi xới tơi."
                            if tools == [7]
                            else "Đun sôi, hạ lửa nhỏ, đậy nắp và nấu tới gạo chín, nước cạn; tắt bếp, để nghỉ rồi xới tơi."
                        )
                        + " Lượng gạo trong thực đơn là tổng cho cả nhóm; 1 lon sữa Ông Thọ loại380g đong ngang miệng ≈250g gạo. Nước vo/nấu không định giá riêng; điều chỉnh nước theo loại gạo, không quy định một tỷ lệ chung."
                    )
                    result = dish_catalog.save(
                        cn,
                        dict(
                            tenMon="Cơm trắng (" + method.lower() + ")",
                            loaiChayMan="CHAY",
                            loaiMon="MON_TINH_BOT",
                            huongDanCheBien=instruction,
                            dungCu=tools,
                            buaAn=["SANG", "TRUA", "TOI"],
                            ingredients=[
                                dict(maNguyenLieu="NL1386", maDonVi=unit, soLuong=Decimal("250"))
                            ],
                        ),
                    )
                    config["dishes"].append({"maMon": result["maMon"], "method": method})
                rice_side.CONFIG.parent.mkdir(parents=True, exist_ok=True)
                rice_side.CONFIG.write_text(
                    json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
                )
                checks = exercise(cn, config)
                after = capture(cn)
                preservation = preserved(before, after)
                assert schema_hash(cn) == sh
                if mode == "apply":
                    tx.commit()
                    committed = True
                else:
                    tx.rollback()
            finally:
                if tx.is_active:
                    tx.rollback()
                if not committed:
                    rice_side.CONFIG.unlink(missing_ok=True)
        with engine.connect() as cn:
            final = capture(cn)
        assert all(
            digest(final[n]) == digest((after if mode == "apply" else before)[n]) for n in before
        )
        destination.write_text(
            json.dumps(
                dict(
                    mode=mode,
                    checks=checks,
                    backup=bk,
                    config=config,
                    preservation=preservation,
                    schema_unchanged=True,
                    before_hashes={n: digest(v) for n, v in before.items()},
                    after_hashes={n: digest(v) for n, v in final.items()},
                ),
                ensure_ascii=False,
                indent=2,
                default=str,
            ),
            encoding="utf8",
        )
        print(json.dumps(dict(mode=mode, checks=len(checks), config=config)))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
