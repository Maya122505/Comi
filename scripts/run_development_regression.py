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
    ("lint", ["-m", "ruff", "check", "backend", "scripts", "--no-cache"]),
    ("unit", ["-B", "-m", "pytest", "-q", "-p", "no:cacheprovider"]),
    ("lean_database", ["scripts/test_lean_database.py"]),
    ("lean_api", ["scripts/test_lean_system.py"]),
    ("backend_actors", ["scripts/test_backend_actors.py"]),
    ("lean_browser", ["scripts/test_lean_browser.py"]),
]


def main():
    from backend.app.development_db import development_engine
    from scripts.deploy_lean_schema import rehearsal_engine

    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="+", choices=[n for n, _ in SUITES])
    parser.add_argument("--target", choices=["rehearsal", "main"], default="rehearsal")
    args = parser.parse_args()
    expected_revision = "20261114_0015"
    engine = development_engine() if args.target == "main" else rehearsal_engine()
    try:
        with engine.connect() as cn:
            if (
                cn.exec_driver_sql("SELECT DB_NAME()").scalar_one()
                != ("Comi_Development" if args.target == "main" else "MamPlan_Lean_Rehearsal_02")
                or cn.exec_driver_sql("SELECT version_num FROM dbo.alembic_version").scalar_one()
                != expected_revision
            ):
                raise RuntimeError(
                    f"Regression requires {expected_revision}; no automatic migration"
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
        if name.startswith("lean_") or name == "backend_actors":
            command = [*command, "--target", args.target]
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
                    target=args.target,
                    revision=expected_revision,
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
