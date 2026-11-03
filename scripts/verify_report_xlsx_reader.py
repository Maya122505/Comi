"""Independent XLSX reader installed only in ignored .tmp/xlsx-reader-test."""

import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".tmp/xlsx-reader-test"))
from openpyxl import load_workbook

from backend.app.services.report_xlsx import workbook

report = dict(
    first="2026-11-01",
    last="2026-11-01",
    generatedAt="2026-11-01T12:00:00+07:00",
    students=2,
    plans=3,
    proposalTotal=4,
    proposals={"CHO_DUYET": 4, "CONG_KHAI": 0, "TU_CHOI": 0, "NGUNG_PHUC_VU": 0},
    favorites=[{"name": "=SUM(A1:A2)", "count": 1}, {"name": "Đậu & <rau> 🥬", "count": 2}],
)
w = load_workbook(io.BytesIO(workbook(report)), read_only=True, data_only=False)
rows = list(w.active.values)
assert rows[0][0] == "BÁO CÁO HỆ THỐNG MĂMPLAN"
assert any(r and r[0] == "=SUM(A1:A2)" for r in rows)
assert all(c.data_type != "f" for row in w.active for c in row)
assert rows[-1] == ("Đậu & <rau> 🥬", 2)
w.close()
download = load_workbook(".tmp/report-browser-download.xlsx", read_only=True, data_only=False)
download_rows = list(download.active.values)
assert download_rows[0][0] == "BÁO CÁO HỆ THỐNG MĂMPLAN"
assert download_rows[1][1] == "1901-01-01" and download_rows[2][1] == "1901-01-02"
download.close()
Path("docs/04-testing/report-xlsx-reader-results.json").write_text(
    json.dumps(
        {
            "reader": "openpyxl3.1.5 in ignored .tmp test-only",
            "status": "PASS",
            "checks": [
                "load workbook",
                "title",
                "literal formula-like name",
                "no formula cells",
                "Unicode and counts",
                "actual browser download opens",
                "download uses applied period",
            ],
        },
        indent=2,
    ),
    encoding="utf-8",
)
print("Independent XLSX reader: 7 checks PASS")
