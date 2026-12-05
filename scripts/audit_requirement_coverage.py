"""Audit module-level traceability evidence; never claims semantic or UAT coverage."""

import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = "20261102T060531_712135Z"
SOURCE_MAP = json.loads(
    Path(__file__).with_name("ban_do_ma_nguon.json").read_text(encoding="utf-8")
)
# UC, SRS block, module, frontend, principal tables. Not an exhaustive SQL access list.
MAPPING = [
    ("1", "0185", "auth", "auth", "TaiKhoan, PhienDangNhap, HoSoAnUong"),
    ("2.1", "0127", "profile", "profile", "HoSoAnUong"),
    ("2.2", "0130", "profile", "profile", "HoSoDungCu, DungCu"),
    ("2.3", "0133", "profile", "profile", "HoSoAnUong, NgayAnChay"),
    ("2.4", "0136", "profile", "profile", "NguyenLieuCanTranh, NguyenLieu"),
    ("3.1", "0141", "planning", "planning", "ThucDon, BuaAn, MonTrongBua, NguyenLieuKeHoach"),
    (
        "3.2",
        "0144",
        "proposals",
        "proposals",
        "DeXuatMon, DeXuatThanhPhan, DeXuatDungCu, DeXuatBua",
    ),
    ("3.3", "0147", "menus", "menus", "ThucDon, BuaAn, MonTrongBua, PhienBanMon, YeuThich"),
    (
        "4.1",
        "0153",
        "shopping",
        "shopping",
        "DotMua, BuaTrongDot, NguyenLieuDot, NguyenLieuKeHoach",
    ),
    ("4.2", "0156", "shopping", "shopping", "DotMua, NguyenLieuDot"),
    ("5", "0162", "statistics", "statistics", "ThucDon, DotMua, BuaTrongDot"),
    (
        "6.1",
        "0167",
        "dish_catalog",
        "dish-catalog",
        "MonAn, PhienBanMon, CongThucNguyenLieu, MonDungCu, BuaPhuHop",
    ),
    (
        "6.2",
        "0170",
        "dish_catalog",
        "dish-catalog",
        "MonAn, PhienBanMon, CongThucNguyenLieu, MonDungCu, BuaPhuHop",
    ),
    ("6.3", "0173", "moderation", "moderation", "DeXuatMon, MonAn, PhienBanMon, ThongBao"),
    ("6.4", "0175", "dish_catalog", "dish-catalog", "MonAn, PhienBanMon"),
    (
        "7",
        "0178",
        "ingredient_catalog",
        "ingredients",
        "NguyenLieu, NguyenLieuDonVi, DonVi, NhomNguyenLieu",
    ),
    (
        "8",
        "0182",
        "system_reports",
        "system-reports",
        "TaiKhoan, ThucDon, YeuThich, DeXuatMon, MonAn, PhienBanMon",
    ),
]


def endpoints(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    prefix = ""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "APIRouter":
                for kw in node.keywords:
                    if kw.arg == "prefix":
                        prefix = ast.literal_eval(kw.value)
    result = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
                continue
            if dec.func.attr not in {"get", "post", "put", "patch", "delete"}:
                continue
            result.append(dec.func.attr.upper() + " " + prefix + ast.literal_eval(dec.args[0]))
    return result


def main():
    evidence = ROOT / "docs/04-testing/regression-runs" / RUN / "results.json"
    run = json.loads(evidence.read_text(encoding="utf-8"))
    assert run["complete"] and len(run["results"]) == 42
    suites = {x["suite"]: x for x in run["results"]}
    blocks = dict(
        re.findall(
            r"^B(\d{4}) (.*)$",
            (ROOT / "docs/01-analysis/source-extract/srs-blocks.txt").read_text(encoding="utf-8"),
            re.M,
        )
    )
    rows = []
    for index, (uc, block, module, frontend, tables) in enumerate(MAPPING, 1):
        test_module = "menu" if module == "menus" else module
        paths = [
            SOURCE_MAP["routers"][module],
            SOURCE_MAP["services"][module],
            SOURCE_MAP["frontend"][frontend],
            f"scripts/test_{test_module}_api.py",
            f"scripts/test_{test_module}_browser.py",
        ]
        assert all((ROOT / p).is_file() for p in paths), paths
        assert block in blocks and "Use case" in blocks[block], block
        api, browser = test_module + "_api", test_module + "_browser"
        for suite in [api, browser]:
            assert suites[suite]["status"] == "PASS", suite
            assert (ROOT / suites[suite]["log"]).is_file(), suite
        rows.append(
            dict(
                requirement=f"FR-{index:02d}",
                uc=uc,
                srs_block="B" + block,
                paths=paths,
                endpoints=endpoints(ROOT / paths[0]),
                principal_tables=tables.split(", "),
                suites=[api, browser],
                status="MODULE_EVIDENCE_PRESENT",
                flow_by_flow_coverage="NOT_ESTABLISHED",
            )
        )
    supplement = (ROOT / "docs/01-analysis/srs-supplements-register.md").read_text(encoding="utf-8")
    ids = set(re.findall(r"BR-SUP-(\d{2})\b", supplement))
    assert ids == {f"{i:02d}" for i in range(1, 25)}, ids
    output = dict(
        scope="Static module-level evidence audit; no new runtime test or semantic coverage claim",
        regression_run=RUN,
        mapped_srs_use_cases=len(rows),
        registered_business_supplements=len(ids),
        rows=rows,
        manual_uat="NOT_RUN",
        schema_changed=False,
    )
    dest = ROOT / "docs/04-testing/requirement-coverage-audit.json"
    dest.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("PASS: 17 UC mappings, source anchors, code/test files, PASS logs and 24 BR IDs exist.")
    print("NOT ESTABLISHED: per-flow semantic coverage; this audit is not UAT.")


if __name__ == "__main__":
    main()
