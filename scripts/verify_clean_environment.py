"""Reinstall pinned dependencies in a fresh ignored venv; existing SQL SELECT only."""

import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    run = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    target = ROOT / ".tmp" / ("clean-environment-" + run)
    evidence = ROOT / "docs/04-testing" / ("clean-environment-" + run)
    evidence.mkdir(parents=True, exist_ok=False)
    results = []
    state = dict(
        run_id=run,
        venv=str(target.relative_to(ROOT)),
        scope="Fresh Python venv on current Windows host; existing development SQL, no provisioning or migrations",
        results=results,
    )

    def command(label, args, timeout=600):
        print("RUN " + label, flush=True)
        process = subprocess.run(
            args,
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        log = re.sub(
            r"(https?://)[^/@\s]+:[^/@\s]+@",
            r"\1[redacted]@",
            process.stdout + "\n" + process.stderr,
        )
        (evidence / (label + ".log")).write_text(log, encoding="utf-8")
        results.append(
            dict(
                id=label,
                status="PASS" if process.returncode == 0 else "FAIL",
                exit_code=process.returncode,
            )
        )
        (evidence / "results.json").write_text(
            json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(label + " " + results[-1]["status"], flush=True)
        if process.returncode:
            raise RuntimeError(label + " failed; inspect " + str(evidence))

    command("create_venv", [sys.executable, "-X", "utf8", "-m", "venv", str(target)])
    python = str(target / "Scripts/python.exe")
    command(
        "install_lock",
        [
            python,
            "-X",
            "utf8",
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--require-virtualenv",
            "-r",
            "requirements.lock.txt",
        ],
    )
    command("pip_check", [python, "-X", "utf8", "-m", "pip", "check"])
    smoke = """
from fastapi.testclient import TestClient
from backend.app.main import create_app
from backend.app.development_db import development_engine
with TestClient(create_app()) as client:
    assert client.get('/api/health').status_code == 200
    assert client.get('/').status_code == 200
    assert client.get('/api/openapi.json').status_code == 200
engine=development_engine()
try:
    with engine.connect() as cn:
        assert cn.exec_driver_sql('SELECT DB_NAME()').scalar_one() == 'MamPlan_Development'
        assert cn.exec_driver_sql('SELECT version_num FROM dbo.alembic_version').scalar_one() == '20261102_0005'
finally: engine.dispose()
print('Fresh venv imports/API/static/OpenAPI and SELECT-only SQL head check PASS')
"""
    command("api_sql_smoke", [python, "-X", "utf8", "-c", smoke], timeout=90)
    command("unit", [python, "-X", "utf8", "-m", "pytest", "-q"], timeout=180)
    state["status"] = "PASS"
    (evidence / "results.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("Evidence: " + str(evidence), flush=True)


if __name__ == "__main__":
    main()
