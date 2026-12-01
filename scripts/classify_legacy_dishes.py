"""Classify the exact 29 legacy development dishes using immutable versions."""
import argparse
import copy
import json
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.seed_student_recipe_batch import (  # noqa: E402
    ROOT,
    backup,
    capture,
    development_engine,
    digest,
    dish_catalog,
    independent_cost,
    preserved,
    schema_hash,
)

KINDS = {
    708: "XAO", 715: "MON_TINH_BOT", 727: "XAO", 733: "MON_TINH_BOT",
    746: "KHO", 748: "XAO", 760: "MON_TINH_BOT", 763: "KHO", 769: "XAO",
    779: "XAO", 785: "XAO", 712: "XAO", 722: "CANH", 734: "KHO",
    736: "CANH", 742: "XAO", 745: "MON_NUOC", 749: "LUOC_HAP",
    753: "CANH", 758: "MON_TINH_BOT", 768: "CANH", 778: "KHAC",
    783: "LUOC_HAP", 791: "CHIEN_RAN", 793: "KHO", 800: "MON_TINH_BOT",
    806: "CANH", 807: "XAO", 808: "MON_TINH_BOT",
}
OUT = ROOT / "docs/04-testing/legacy-classification-20261107"
FIELDS = ("tenMon", "loaiChayMan", "huongDanCheBien", "ingredients", "dungCu", "buaAn")


def perform(cn):
    before = capture(cn)
    schema = schema_hash(cn)
    pending = {r["maMon"] for r in before["PhienBanMon"]
               if r["trangThaiPhienBan"] == "HIEU_LUC" and r["loaiMon"] is None}
    assert pending == set(KINDS), "Catalog changed or already classified; do not rerun"
    results = []
    expected = copy.deepcopy(before)
    for identity, kind in KINDS.items():
        old = dish_catalog.detail(cn, identity)
        payload = {k: old[k] for k in FIELDS}
        result = dish_catalog.save(cn, payload | {"loaiMon": kind, "expectedToken": old["token"]}, identity)
        new = dish_catalog.detail(cn, identity)
        assert all(new[k] == old[k] for k in FIELDS), identity
        assert new["maPhienBan"] != old["maPhienBan"] and new["loaiMon"] == kind
        assert independent_cost(cn, payload["ingredients"], 1) == Decimal(result["quote"]["tongDuKien"])
        for row in expected["PhienBanMon"]:
            if row["maPhienBan"] == old["maPhienBan"]:
                row["trangThaiPhienBan"] = "HET_HIEU_LUC"
        results.append(dict(maMon=identity, name=old["tenMon"], oldVersion=old["maPhienBan"],
                            newVersion=new["maPhienBan"], loaiMon=kind,
                            basis="stored_steamed_variant_source_disagrees" if identity == 749 else "publisher_method_review",
                            cost=str(result["quote"]["tongDuKien"])))
    after = capture(cn)
    checks = preserved(expected, after)
    assert schema_hash(cn) == schema
    allowed = {"PhienBanMon", "CongThucNguyenLieu", "MonDungCu", "BuaPhuHop"}
    assert all(digest(before[n]) == digest(after[n]) for n in before if n not in allowed)
    current = [r for r in after["PhienBanMon"] if r["trangThaiPhienBan"] == "HIEU_LUC"]
    assert len(current) == 50 and all(r["loaiMon"] for r in current)
    assert len(after["PhienBanMon"]) == len(before["PhienBanMon"]) + 29
    return dict(results=results, checks=checks, currentClassified=len(current), schemaUnchanged=True,
                beforeHashes={n:digest(v) for n,v in before.items()},
                afterHashes={n:digest(v) for n,v in after.items()})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["rehearse", "apply"])
    mode = parser.parse_args().mode
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / (mode + ".json")
    assert not target.exists(), "Receipt exists; do not rerun"
    engine = development_engine()
    try:
        receipt = None
        if mode == "apply":
            receipt = json.loads((OUT / "rehearse.json").read_text(encoding="utf-8"))
            with engine.connect() as cn:
                assert {n:digest(v) for n,v in capture(cn).items()} == receipt["beforeHashes"]
            backup_result = backup(engine)
        with engine.connect() as cn:
            tx = cn.begin()
            try:
                result = perform(cn)
                if mode == "rehearse":
                    tx.rollback()
                    assert {n:digest(v) for n,v in capture(cn).items()} == result["beforeHashes"]
                    result["rollbackAll26Tables"] = True
                else:
                    tx.commit()
                    result["backup"] = backup_result
                    assert {n:digest(v) for n,v in capture(cn).items()} == result["afterHashes"]
            finally:
                if tx.is_active:
                    tx.rollback()
        target.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(json.dumps({"mode":mode,"classified":29,"current":50,"receipt":str(target)}))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
