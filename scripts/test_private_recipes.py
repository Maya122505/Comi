"""SQL transaction tests for private recipes; rollback all fixture rows."""

import copy
import datetime as dt
import json
import sys
import time
import uuid
from decimal import Decimal
from pathlib import Path

import sqlalchemy as sa

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.services import (
    auth,
    menus,
    moderation,
    planning,
    profile,
    proposals,
    student_catalog,
)
from scripts.seed_student_recipe_batch import ROOT, capture, development_engine, digest, t


def main():
    out = ROOT / "docs/04-testing/private-recipes-0014"
    e = development_engine()
    checks = []

    def check(n, v=True):
        assert v, n
        checks.append(n)

    with e.connect() as c:
        before = {n: digest(v) for n, v in capture(c).items()}
        c.rollback()
        tx = c.begin()
        try:
            tag = "private_" + uuid.uuid4().hex[:8]
            base = dict(c.execute(sa.select(t("TaiKhoan")).limit(1)).mappings().one())
            base.pop("maTaiKhoan")
            accounts = []
            for i in range(3):
                accounts.append(
                    c.execute(
                        t("TaiKhoan")
                        .insert()
                        .values(
                            **(
                                base
                                | {
                                    "email": f"{tag}{i}@example.invalid",
                                    "hoTen": tag,
                                    "vaiTro": "QUAN_TRI_VIEN" if i == 2 else "SINH_VIEN",
                                }
                            )
                        )
                    ).inserted_primary_key[0]
                )
            a, b, admin = accounts
            tool = c.scalar(
                sa.select(t("DungCu").c.maDungCu).where(t("DungCu").c.trangThai == "DANG_SU_DUNG")
            )
            ing = (
                c.execute(
                    sa.select(t("NguyenLieu")).where(t("NguyenLieu").c.tenNguyenLieu == "cà chua")
                )
                .mappings()
                .one()
            )
            for account in [a, b]:
                profile.save(
                    c, account, "budget", {"nganSachTuan": Decimal("700000"), "soNguoiAn": 1}
                )
                profile.save(c, account, "diet", {"cheDoAn": "AN_MAN", "ngayAnChay": []})
                profile.save(c, account, "tools", {"dungCu": [tool]})
            payload = {
                "tenMon": tag,
                "loaiMon": "XAO",
                "loaiChayMan": "CHAY",
                "huongDanCheBien": "Rửa cà chua, cắt nhỏ, nấu chín.",
                "ingredients": [
                    {
                        "maNguyenLieu": ing["maNguyenLieu"],
                        "maDonVi": ing["maDonViChuan"],
                        "soLuong": Decimal("100"),
                    }
                ],
                "dungCu": [tool],
                "buaAn": ["TRUA"],
            }
            payload["ingredients"][0].update(
                tenNguyenLieuMoi=None, tenDonViDeXuat=None, giaUocTinh=None
            )
            two_people = payload | {
                "soNguoiCongThuc": 2,
                "ingredients": [
                    row | {"soLuong": row["soLuong"] * 2} for row in payload["ingredients"]
                ],
            }
            r = proposals.submit(c, a, two_people)
            dish = r["maMonRieng"]
            pid = r["maDeXuat"]
            check("ready_and_real_dish", r["privateReady"] and dish)
            source = moderation.detail(c, pid)["ingredients"][0]
            check(
                "moderation_recovers_catalog_identity_from_private_recipe",
                source["maNguyenLieuGoiY"] == ing["maNguyenLieu"]
                and source["maDonViGoiY"] == ing["maDonViChuan"],
            )
            stored_quantity = c.scalar(
                sa.select(t("CongThucNguyenLieu").c.soLuong)
                .join(
                    t("PhienBanMon"),
                    t("PhienBanMon").c.maPhienBan == t("CongThucNguyenLieu").c.maPhienBan,
                )
                .where(t("PhienBanMon").c.maMon == dish)
            )
            check("two_people_stored_as_one_person", stored_quantity == Decimal("100"))
            v = c.scalar(
                sa.select(t("PhienBanMon").c.maPhienBan).where(t("PhienBanMon").c.maMon == dish)
            )
            check("owner_catalog", len(student_catalog.listing(c, a, tag)["items"]) == 1)
            check("other_catalog_hidden", not student_catalog.listing(c, b, tag)["items"])
            try:
                student_catalog.detail(c, b, dish)
                raise AssertionError("privacy")
            except auth.AuthError as ex:
                check("other_detail_404", ex.status == 404)
            ctx = planning.context(c, a, time.monotonic() + 8)
            otherctx = planning.context(c, b, time.monotonic() + 8)
            check("generator_owner_only", v in ctx["templates"] and v not in otherctx["templates"])
            start = dt.date.today() - dt.timedelta(days=dt.date.today().weekday())
            date = start + dt.timedelta(days=1)
            m = {
                "date": str(date),
                "loaiBua": "TRUA",
                "count": 1,
                "types": ["XAO"],
                "versions": [v],
            }
            preview = planning.public_preview(ctx, a, start, [m])
            plan = planning.confirm(c, a, preview["proof"])
            check("confirm_private_snapshot", bool(plan))
            snap_before = digest(
                [dict(r) for r in c.execute(sa.select(t("NguyenLieuKeHoach"))).mappings()]
            )
            moderation.reject(c, admin, pid, "Không công khai trong test")
            check(
                "reject_keeps_private",
                c.scalar(sa.select(t("MonAn").c.trangThai).where(t("MonAn").c.maMon == dish))
                == "RIENG_TU",
            )
            check(
                "reject_still_eligible",
                v in planning.context(c, a, time.monotonic() + 8)["templates"],
            )
            check(
                "historical_recipe",
                menus.recipe(
                    c,
                    a,
                    c.scalar(
                        sa.select(t("BuaAn").c.maBuaAn).where(
                            t("BuaAn").c.maThucDon == plan["maThucDon"]
                        )
                    ),
                    v,
                )["tenMon"]
                == tag,
            )
            second = proposals.submit(c, a, payload | {"tenMon": tag + " approval"})
            oldversion = c.scalar(
                sa.select(t("PhienBanMon").c.maPhienBan).where(
                    t("PhienBanMon").c.maMon == second["maMonRieng"]
                )
            )
            approved = moderation.approve(
                c,
                admin,
                second["maDeXuat"],
                payload
                | {
                    "tenMon": tag + " normalized",
                    "mapping": [{"soDong": 1, "maNguyenLieu": ing["maNguyenLieu"]}],
                },
            )
            check("approve_reuses_dish", approved["maMon"] == second["maMonRieng"])
            check(
                "public_visible_other",
                student_catalog.detail(c, b, approved["maMon"])["tenMon"] == tag + " normalized",
            )
            check(
                "old_version_not_overwritten",
                c.scalar(
                    sa.select(t("PhienBanMon").c.tenMon).where(
                        t("PhienBanMon").c.maPhienBan == oldversion
                    )
                )
                == tag + " approval",
            )
            check(
                "snapshots_unchanged",
                snap_before
                == digest(
                    [dict(r) for r in c.execute(sa.select(t("NguyenLieuKeHoach"))).mappings()]
                ),
            )
            incomplete = copy.deepcopy(payload)
            incomplete["ingredients"] = [
                {
                    "tenNguyenLieuMoi": "Unmapped",
                    "tenDonViDeXuat": "quả",
                    "giaUocTinh": Decimal("1000"),
                    "soLuong": Decimal("1"),
                    "maNguyenLieu": None,
                }
            ]
            check(
                "new_ingredient_pending_only",
                not proposals.submit(c, a, incomplete)["privateReady"],
            )
            check(
                "untyped_pending_only",
                not proposals.submit(c, a, payload | {"loaiMon": None})["privateReady"],
            )
            unchanged_payload = payload | {"tenMon": tag + " unchanged"}
            third = proposals.submit(c, a, unchanged_payload)
            third_version = c.scalar(
                sa.select(t("PhienBanMon").c.maPhienBan).where(
                    t("PhienBanMon").c.maMon == third["maMonRieng"]
                )
            )
            third_approved = moderation.approve(
                c,
                admin,
                third["maDeXuat"],
                unchanged_payload
                | {"mapping": [{"soDong": 1, "maNguyenLieu": ing["maNguyenLieu"]}]},
            )
            check(
                "unchanged_approval_reuses_version", third_approved["maPhienBan"] == third_version
            )
            try:
                moderation.reject(c, admin, third["maDeXuat"], "too late")
                raise AssertionError("reprocessed")
            except auth.AuthError as ex:
                check("processed_result_cannot_overwrite", ex.code == "PROPOSAL_ALREADY_PROCESSED")
            save = c.begin_nested()
            try:
                c.execute(t("MonAn").insert().values(trangThai="RIENG_TU", maDeXuatNguon=pid))
                raise AssertionError("duplicate allowed")
            except sa.exc.IntegrityError:
                check("physical_unique_source")
            finally:
                save.rollback()
            save = c.begin_nested()
            try:
                c.execute(t("MonAn").insert().values(trangThai="RIENG_TU"))
                raise AssertionError("ownerless allowed")
            except sa.exc.IntegrityError:
                check("private_requires_source")
            finally:
                save.rollback()
            try:
                planning.validated(c, b, preview["proof"])
                raise AssertionError("proof owner")
            except auth.AuthError:
                check("proof_other_owner_rejected")
        finally:
            tx.rollback()
        check("rollback26hashes", before == {n: digest(v) for n, v in capture(c).items()})
    e.dispose()
    (out / "recipe-people-service-tests.json").write_text(
        json.dumps({"checks": checks, "count": len(checks), "rollbackVerified": True}, indent=2),
        encoding="utf8",
    )
    print(len(checks), "PASS")


if __name__ == "__main__":
    main()
