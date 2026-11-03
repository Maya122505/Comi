"""Validate intake artifacts and source integrity without external dependencies."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    manifest = json.loads(
        (ROOT / "docs/00-intake/source-manifest.json").read_text(encoding="utf-8")
    )
    checks = []
    for entry in manifest:
        path = ROOT / entry["path"]
        checks.append(
            (
                f"source:{entry['path']}",
                path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"],
            )
        )
    guide = (ROOT / "MamPlan_Bo_Huong_Dan.md").read_text(encoding="utf-8")
    rules = guide[guide.index("## A.") : guide.index("## H.")]
    checks.append(
        ("AGENTS contains exact A-G", rules in (ROOT / "AGENTS.md").read_text(encoding="utf-8"))
    )
    checks.append(
        (
            "UI copy identical",
            (ROOT / "docs/maudidong.png").read_bytes()
            == (ROOT / "docs/03-ui-ux/maudidong.png").read_bytes(),
        )
    )
    for file in [
        "README.md",
        "docs/setup-status.md",
        "docs/requirements-inventory.md",
        "docs/traceability-matrix.md",
        "docs/open-questions.md",
        "docs/architecture.md",
        "docs/decisions.md",
        "docs/database-design.md",
        "docs/api-documentation.md",
        "docs/04-testing/test-report.md",
    ]:
        checks.append((file, (ROOT / file).is_file() and (ROOT / file).stat().st_size > 0))
    matrix = (ROOT / "docs/traceability-matrix.md").read_text(encoding="utf-8")
    for number in range(1, 18):
        checks.append((f"trace FR-{number:02}", f"FR-{number:02}" in matrix))
    result = {
        "checks": [{"name": name, "status": "PASS" if ok else "FAIL"} for name, ok in checks],
        "passed": sum(ok for _, ok in checks),
        "total": len(checks),
    }
    output = ROOT / "docs/04-testing/intake-checks.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=True))
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
