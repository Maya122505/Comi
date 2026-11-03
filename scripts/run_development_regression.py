"""Repeatable sequential development regression; no migrations, reset or production."""

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SUITES = [
    ("lint", ["-m", "ruff", "check", "backend", "scripts"]),
    ("unit", ["-m", "pytest", "-q"]),
    ("database", ["scripts/test_development_db.py"]),
]
SUITES += [
    (n + "_api", ["scripts/test_" + n + "_api.py"])
    for n in [
        "auth",
        "profile",
        "menu",
        "planning",
        "shopping",
        "statistics",
        "proposals",
        "moderation",
        "ingredient_catalog",
        "dish_catalog",
        "system_reports",
        "student_catalog",
        "login_destination",
    ]
]
SUITES += [
    ("idempotency_runtime", ["scripts/test_idempotency_runtime.py"]),
    ("cross_role", ["scripts/test_cross_role_journey.py"]),
]
SUITES += [
    (n + "_browser", ["scripts/test_" + n + "_browser.py"])
    for n in [
        "auth",
        "profile",
        "menu",
        "planning",
        "shopping",
        "statistics",
        "proposals",
        "moderation",
        "ingredient_catalog",
        "dish_catalog",
        "system_reports",
        "student_catalog",
        "login_home",
        "idempotency",
        "role_shell",
    ]
]
SUITES += [
    ("profile_failure_api", ["scripts/test_profile_failure_api.py"]),
    ("profile_edge_browser", ["scripts/test_profile_edge_browser.py"]),
    ("planning_edge_browser", ["scripts/test_planning_edge_browser.py"]),
    ("menu_edge_browser", ["scripts/test_menu_edge_browser.py"]),
    ("shopping_edge_browser", ["scripts/test_shopping_edge_browser.py"]),
    ("auth_failure_api", ["scripts/test_auth_failure_api.py"]),
    ("auth_failure_browser", ["scripts/test_auth_failure_browser.py"]),
    ("xlsx_reader", ["scripts/verify_report_xlsx_reader.py"]),
    ("delivery_audit", ["scripts/verify_idempotency_delivery.py"]),
]


def main():
    from backend.app.development_db import development_engine

    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="+", choices=[n for n, _ in SUITES])
    args = parser.parse_args()
    engine = development_engine()
    try:
        with engine.connect() as cn:
            if (
                cn.exec_driver_sql("SELECT DB_NAME()").scalar_one() != "MamPlan_Development"
                or cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
                != "20261102_0005"
            ):
                raise RuntimeError(
                    "Regression requires authorized development at0005; no automatic migration"
                )
    finally:
        engine.dispose()
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    out = ROOT / "docs/04-testing/regression-runs" / run_id
    out.mkdir(parents=True)
    results = []
    for name, command in SUITES:
        if args.only and name not in args.only:
            continue
        print("RUN " + name, flush=True)
        start = dt.datetime.now(dt.timezone.utc)
        try:
            result = subprocess.run(
                [sys.executable, "-X", "utf8", *command],
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=180,
            )
            (out / (name + ".log")).write_text(
                result.stdout + "\n" + result.stderr, encoding="utf-8"
            )
            row = dict(
                suite=name,
                status="PASS" if result.returncode == 0 else "FAIL",
                exit_code=result.returncode,
                seconds=(dt.datetime.now(dt.timezone.utc) - start).total_seconds(),
                log=str((out / (name + ".log")).relative_to(ROOT)),
            )
        except subprocess.TimeoutExpired as error:
            (out / (name + ".log")).write_text(str(error), encoding="utf-8")
            row = dict(
                suite=name, status="TIMEOUT", log=str((out / (name + ".log")).relative_to(ROOT))
            )
        results.append(row)
        print(name + " " + row["status"], flush=True)
        (out / "results.json").write_text(
            json.dumps(
                dict(
                    run_id=run_id,
                    target="localhost/MamPlan_Development",
                    revision="20261102_0005",
                    complete=len(results) == len(args.only or SUITES),
                    results=results,
                ),
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        if row["status"] != "PASS":
            print(
                "Stopped at failure; inspect before continuing. Evidence: " + str(out), flush=True
            )
            return 1
    print("All requested suites PASS. Evidence: " + str(out), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
