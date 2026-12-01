"""Physical UNIQUE under two simultaneous SQL writers; exact fixture cleanup."""

import concurrent.futures
import json
import sys
import threading
import uuid
from pathlib import Path

import sqlalchemy as sa

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.seed_student_recipe_batch import ROOT, capture, development_engine, digest, t


def main():
    e = development_engine()
    account = None
    source = None
    tag = uuid.uuid4().hex
    with e.connect() as c:
        before = {n: digest(v) for n, v in capture(c).items()}
    try:
        with e.begin() as c:
            row = dict(c.execute(sa.select(t("TaiKhoan")).limit(1)).mappings().one())
            row.pop("maTaiKhoan")
            row["email"] = tag + "@example.invalid"
            row["hoTen"] = tag
            account = c.execute(t("TaiKhoan").insert().values(**row)).inserted_primary_key[0]
            source = c.execute(
                t("DeXuatMon")
                .insert()
                .values(
                    maNguoiGui=account,
                    tenMon=tag,
                    loaiChayMan="CHAY",
                    huongDanCheBien="fixture",
                    trangThaiDuyet="CHO_DUYET",
                )
            ).inserted_primary_key[0]
        gate = threading.Barrier(2)

        def write():
            try:
                with e.begin() as c:
                    gate.wait(timeout=10)
                    c.execute(
                        t("MonAn").insert().values(trangThai="RIENG_TU", maDeXuatNguon=source)
                    )
                return "created"
            except sa.exc.IntegrityError:
                return "duplicate_rejected"

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: write(), range(2)))
        assert sorted(results) == ["created", "duplicate_rejected"]
    finally:
        with e.begin() as c:
            if source:
                c.execute(t("MonAn").delete().where(t("MonAn").c.maDeXuatNguon == source))
                c.execute(t("DeXuatMon").delete().where(t("DeXuatMon").c.maDeXuat == source))
            if account:
                c.execute(t("TaiKhoan").delete().where(t("TaiKhoan").c.maTaiKhoan == account))
    with e.connect() as c:
        assert before == {n: digest(v) for n, v in capture(c).items()}
    e.dispose()
    (ROOT / "docs/04-testing/private-recipes-0014/concurrency.json").write_text(
        json.dumps({"writers": 2, "results": results, "26hashesPreserved": True}, indent=2),
        encoding="utf8",
    )
    print("physical UNIQUE concurrency PASS;26hash cleanup MATCH")


if __name__ == "__main__":
    main()
