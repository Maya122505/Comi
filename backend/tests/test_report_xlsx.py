import io
from xml.etree import ElementTree as E
from zipfile import ZipFile

import pytest

from backend.app.quan_tri_vien.bao_cao.tap_tin_excel import TapTinBaoCao


@pytest.mark.parametrize(
    "untrusted",
    ['=HYPERLINK("https://example.invalid")', "+1+2", "-1", "@SUM(A1)", "Đậu & <rau> 🥬"],
)
def test_excel_is_well_formed_and_untrusted_names_are_literal_text(untrusted):
    E.register_namespace("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")
    report = dict(
        first="2026-11-01",
        last="2026-11-01",
        generatedAt=untrusted,
        students=2,
        plans=3,
        proposalTotal=4,
        proposals={"CHO_DUYET": 4},
    )
    with ZipFile(io.BytesIO(TapTinBaoCao.tao_so_excel(report))) as z:
        assert z.testzip() is None
        for name in z.namelist():
            E.fromstring(z.read(name))
        sheet = E.fromstring(z.read("xl/worksheets/sheet1.xml"))
        assert not sheet.findall(".//{*}f")
        text_cells = {
            c.find(".//{*}t").text for c in sheet.findall(".//{*}c") if c.get("t") == "inlineStr"
        }
        assert untrusted in text_cells
        workbook_xml = E.fromstring(z.read("xl/workbook.xml"))
        assert (
            workbook_xml.find(".//{*}sheet").get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )
            == "rId1"
        )
