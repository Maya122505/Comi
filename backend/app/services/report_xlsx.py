"""Small XLSX package with literal text cells; no formulas, macros or external links."""

import io
from xml.etree import ElementTree as E
from zipfile import ZIP_DEFLATED, ZipFile

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def workbook(report):
    rows = [
        ["BÁO CÁO HỆ THỐNG MĂMPLAN"],
        ["Từ ngày", report["first"]],
        ["Đến ngày", report["last"]],
        ["Thời điểm tổng hợp", report["generatedAt"]],
        [],
        ["Chỉ số", "Số lượng"],
        ["Tài khoản sinh viên đăng ký mới", report["students"]],
        ["Thực đơn tuần đã xác nhận", report["plans"]],
        ["Đề xuất đã gửi", report["proposalTotal"]],
        [],
        ["Đề xuất theo trạng thái hiện tại", "Số lượng"],
    ]
    labels = {
        "CHO_DUYET": "Chờ duyệt",
        "CONG_KHAI": "Công khai",
        "TU_CHOI": "Từ chối",
        "NGUNG_PHUC_VU": "Ngừng phục vụ",
    }
    rows += [[labels[k], v] for k, v in report["proposals"].items()]
    rows += [[], ["Món ăn yêu thích", "Số sinh viên hiện còn lưu trong kỳ"]] + [
        [r["name"], r["count"]] for r in report["favorites"]
    ]
    sheet = E.Element("worksheet", xmlns=NS)
    cols = E.SubElement(sheet, "cols")
    E.SubElement(cols, "col", min="1", max="1", width="55", customWidth="1")
    E.SubElement(cols, "col", min="2", max="2", width="40", customWidth="1")
    data = E.SubElement(sheet, "sheetData")
    for i, values in enumerate(rows, 1):
        row = E.SubElement(data, "row", r=str(i))
        for j, value in enumerate(values):
            cell = E.SubElement(row, "c", r=f"{chr(65 + j)}{i}")
            if isinstance(value, int):
                E.SubElement(cell, "v").text = str(value)
            else:
                cell.set("t", "inlineStr")
                text = E.SubElement(
                    E.SubElement(cell, "is"),
                    "t",
                    {"{http://www.w3.org/XML/1998/namespace}space": "preserve"},
                )
                text.text = "".join(
                    c
                    if (
                        c in "\t\n\r"
                        or 32 <= ord(c) <= 0xD7FF
                        or 0xE000 <= ord(c) <= 0xFFFD
                        or 0x10000 <= ord(c) <= 0x10FFFF
                    )
                    else "\ufffd"
                    for c in str(value)
                )
    book = E.Element("workbook", xmlns=NS)
    E.SubElement(
        E.SubElement(book, "sheets"),
        "sheet",
        name="Báo cáo",
        sheetId="1",
        attrib={"{" + REL + "}id": "rId1"},
    )

    def relationships(target, kind):
        root = E.Element(
            "Relationships", xmlns="http://schemas.openxmlformats.org/package/2006/relationships"
        )
        E.SubElement(root, "Relationship", Id="rId1", Type=REL + "/" + kind, Target=target)
        return root

    types = E.Element("Types", xmlns="http://schemas.openxmlformats.org/package/2006/content-types")
    for ext, mime in [
        ("rels", "application/vnd.openxmlformats-package.relationships+xml"),
        ("xml", "application/xml"),
    ]:
        E.SubElement(types, "Default", Extension=ext, ContentType=mime)
    for path, mime in [
        (
            "/xl/workbook.xml",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
        ),
        (
            "/xl/worksheets/sheet1.xml",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml",
        ),
    ]:
        E.SubElement(types, "Override", PartName=path, ContentType=mime)
    parts = {
        "[Content_Types].xml": types,
        "_rels/.rels": relationships("xl/workbook.xml", "officeDocument"),
        "xl/workbook.xml": book,
        "xl/_rels/workbook.xml.rels": relationships("worksheets/sheet1.xml", "worksheet"),
        "xl/worksheets/sheet1.xml": sheet,
    }
    output = io.BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for path, root in parts.items():
            archive.writestr(path, E.tostring(root, encoding="utf-8", xml_declaration=True))
    return output.getvalue()
