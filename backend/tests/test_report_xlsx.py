import io
from xml.etree import ElementTree as E
from zipfile import ZipFile

from backend.app.services.report_xlsx import workbook


def test_excel_is_well_formed_and_untrusted_names_are_literal_text():
    E.register_namespace("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")
    names = ['=HYPERLINK("https://example.invalid")', "+1+2", "-1", "@SUM(A1)", "Đậu & <rau> 🥬"]
    report = dict(
        first="2026-11-01",
        last="2026-11-01",
        generatedAt="2026-11-01T00:00:00+07:00",
        students=2,
        plans=3,
        proposalTotal=4,
        proposals={"CHO_DUYET": 4},
        favorites=[dict(name=n, count=1) for n in names],
    )
    with ZipFile(io.BytesIO(workbook(report))) as z:
        assert z.testzip() is None
        for name in z.namelist():
            E.fromstring(z.read(name))
        sheet = E.fromstring(z.read("xl/worksheets/sheet1.xml"))
        assert not sheet.findall(".//{*}f")
        text_cells = {
            c.find(".//{*}t").text for c in sheet.findall(".//{*}c") if c.get("t") == "inlineStr"
        }
        assert set(names) <= text_cells
        workbook_xml = E.fromstring(z.read("xl/workbook.xml"))
        assert (
            workbook_xml.find(".//{*}sheet").get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )
            == "rId1"
        )
