"""XLSX export/import for bulk review of pending dish proposals."""

import io
import posixpath
import re
from xml.etree import ElementTree as E
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
DOC_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
MAX_UPLOAD_BYTES = 12 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 48 * 1024 * 1024
MAX_ZIP_ENTRIES = 80
MAX_ROWS_PER_SHEET = 20_000

HEADERS = {
    "Đề xuất": (
        "Mã đề xuất",
        "Quyết định (DUYET/BO_QUA/TU_CHOI)",
        "Lý do từ chối",
        "Tên món",
        "Chay/mặn (CHAY/MAN)",
        "Loại món (mã)",
        "Bữa ăn (SANG,TRUA,TOI)",
        "Cách chế biến",
        "Ảnh URL",
        "Người gửi",
        "Mô tả",
        "Chuẩn bị (phút)",
        "Nấu (phút)",
        "Độ khó",
        "Mẹo nấu",
    ),
    "Nguyên liệu nguồn": (
        "Mã đề xuất",
        "Dòng nguồn",
        "Nguyên liệu đề xuất",
        "Lượng gốc",
        "Đơn vị gốc",
        "Mã nguyên liệu chuẩn",
    ),
    "Công thức chuẩn": (
        "Mã đề xuất",
        "Mã nguyên liệu",
        "Tên nguyên liệu",
        "Lượng cuối",
        "Mã đơn vị",
        "Ký hiệu đơn vị",
    ),
    "Dụng cụ": (
        "Mã đề xuất",
        "Loại nguồn (DANH_MUC/MOI)",
        "Dữ liệu nguồn",
        "Tên dụng cụ nguồn",
        "Mã dụng cụ trong kho",
    ),
    "Danh mục": ("Loại", "Mã", "Tên", "Mã đơn vị", "Đơn vị"),
    "Hướng dẫn": ("Bước", "Cách làm"),
}
IMPORT_SHEETS = ("Đề xuất", "Nguyên liệu nguồn", "Công thức chuẩn", "Dụng cụ")


class WorkbookError(ValueError):
    pass


def _column_name(index):
    result = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def _column_index(reference):
    match = re.match(r"([A-Z]+)", reference or "")
    if not match:
        raise WorkbookError("Tệp Excel có ô không hợp lệ.")
    value = 0
    for char in match.group(1):
        value = value * 26 + ord(char) - 64
    if value > 64:
        raise WorkbookError("Tệp Excel có quá nhiều cột.")
    return value - 1


def _safe_text(value):
    text = "" if value is None else str(value)
    if len(text.encode("utf-16-le")) // 2 > 32767:
        raise WorkbookError("Một ô trong file vượt giới hạn ký tự của Excel.")
    return "".join(
        char
        if (
            char in "\t\n\r"
            or 32 <= ord(char) <= 0xD7FF
            or 0xE000 <= ord(char) <= 0xFFFD
            or 0x10000 <= ord(char) <= 0x10FFFF
        )
        else "\ufffd"
        for char in text
    )


def _relationship_file(target):
    if not target:
        raise WorkbookError("Tệp Excel thiếu liên kết trang tính.")
    normalized = posixpath.normpath(
        target.lstrip("/") if target.startswith("/") else posixpath.join("xl", target)
    )
    if not normalized.startswith("xl/") or normalized.startswith("xl/../"):
        raise WorkbookError("Tệp Excel có đường dẫn trang tính không hợp lệ.")
    return normalized


def _xml_bytes(root):
    return E.tostring(root, encoding="utf-8", xml_declaration=True)


def workbook(sheets):
    """Create an XLSX with literal text cells and no formulas or macros."""
    sheet_root = E.Element("workbook", xmlns=MAIN_NS)
    sheet_list = E.SubElement(sheet_root, f"{{{MAIN_NS}}}sheets")
    rel_root = E.Element("Relationships", xmlns=PKG_REL_NS)
    types_root = E.Element("Types", xmlns=CONTENT_NS)
    E.SubElement(
        types_root,
        f"{{{CONTENT_NS}}}Default",
        Extension="rels",
        ContentType="application/vnd.openxmlformats-package.relationships+xml",
    )
    E.SubElement(
        types_root,
        f"{{{CONTENT_NS}}}Default",
        Extension="xml",
        ContentType="application/xml",
    )
    E.SubElement(
        types_root,
        f"{{{CONTENT_NS}}}Override",
        PartName="/xl/workbook.xml",
        ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
    )
    parts = {}
    for index, (name, rows) in enumerate(sheets.items(), 1):
        relation_id = f"rId{index}"
        sheet = E.SubElement(
            sheet_list,
            f"{{{MAIN_NS}}}sheet",
            name=name,
            sheetId=str(index),
        )
        sheet.set(f"{{{DOC_REL_NS}}}id", relation_id)
        E.SubElement(
            rel_root,
            f"{{{PKG_REL_NS}}}Relationship",
            Id=relation_id,
            Type=f"{DOC_REL_NS}/worksheet",
            Target=f"worksheets/sheet{index}.xml",
        )
        sheet_xml = E.Element("worksheet", xmlns=MAIN_NS)
        data = E.SubElement(sheet_xml, f"{{{MAIN_NS}}}sheetData")
        for row_number, values in enumerate(rows, 1):
            row = E.SubElement(data, f"{{{MAIN_NS}}}row", r=str(row_number))
            for column, value in enumerate(values, 1):
                cell = E.SubElement(
                    row,
                    f"{{{MAIN_NS}}}c",
                    r=f"{_column_name(column)}{row_number}",
                    t="inlineStr",
                )
                text = E.SubElement(
                    E.SubElement(cell, f"{{{MAIN_NS}}}is"),
                    f"{{{MAIN_NS}}}t",
                    {"{http://www.w3.org/XML/1998/namespace}space": "preserve"},
                )
                text.text = _safe_text(value)
        sheet_path = f"xl/worksheets/sheet{index}.xml"
        parts[sheet_path] = _xml_bytes(sheet_xml)
        E.SubElement(
            types_root,
            f"{{{CONTENT_NS}}}Override",
            PartName=f"/{sheet_path}",
            ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml",
        )
    parts["[Content_Types].xml"] = _xml_bytes(types_root)
    parts["_rels/.rels"] = _xml_bytes(
        E.Element("Relationships", xmlns=PKG_REL_NS)
    )
    root_rels = E.fromstring(parts["_rels/.rels"])
    E.SubElement(
        root_rels,
        f"{{{PKG_REL_NS}}}Relationship",
        Id="rId1",
        Type=f"{DOC_REL_NS}/officeDocument",
        Target="xl/workbook.xml",
    )
    parts["_rels/.rels"] = _xml_bytes(root_rels)
    parts["xl/workbook.xml"] = _xml_bytes(sheet_root)
    parts["xl/_rels/workbook.xml.rels"] = _xml_bytes(rel_root)
    output = io.BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for path, content in parts.items():
            archive.writestr(path, content)
    return output.getvalue()


def _initial_unit(source, ingredient):
    available = ingredient.get("units") or []
    suggested_id = source.get("maDonViGoiY")
    if source.get("maNguyenLieuGoiY") and suggested_id is not None:
        match = next(
            (unit for unit in available if str(unit["maDonVi"]) == str(suggested_id)),
            None,
        )
        if match:
            return match
    return next(
        (unit for unit in available if unit["kyHieu"] == source.get("donViDeXuat")),
        None,
    )


def export_pending(rows, details, options):
    ingredients_by_id = {
        str(item["maNguyenLieu"]): item for item in options.get("ingredients", [])
    }
    tools_by_id = {str(item["maDungCu"]): item for item in options.get("tools", [])}
    tools_by_name = {
        item["tenDungCu"].strip().casefold(): str(item["maDungCu"])
        for item in options.get("tools", [])
    }
    proposal_rows = [HEADERS["Đề xuất"]]
    source_rows = [HEADERS["Nguyên liệu nguồn"]]
    recipe_rows = [HEADERS["Công thức chuẩn"]]
    tool_rows = [HEADERS["Dụng cụ"]]
    lookup_rows = [HEADERS["Danh mục"]]

    for row in rows:
        identity = row["maDeXuat"]
        detail = details[identity]
        proposal_rows.append(
            [
                identity,
                "DUYET",
                "",
                detail["tenMon"],
                detail["loaiChayMan"],
                detail.get("loaiMon") or "",
                ",".join(detail["buaAn"]),
                detail["huongDanCheBien"],
                detail.get("duongDanAnh") or "",
                row["nguoiGui"],
                detail.get("moTaNgan") or "",
                detail.get("thoiGianChuanBi") if detail.get("thoiGianChuanBi") is not None else "",
                detail.get("thoiGianNau") if detail.get("thoiGianNau") is not None else "",
                detail.get("doKho") or "",
                detail.get("meoNau") or "",
            ]
        )
        grouped = {}
        for source in detail["ingredients"]:
            target_id = source.get("maNguyenLieuGoiY")
            source_rows.append(
                [
                    identity,
                    source["soDong"],
                    source["tenNguyenLieuDeXuat"],
                    source["soLuong"],
                    source["donViDeXuat"],
                    target_id or "",
                ]
            )
            if target_id:
                grouped.setdefault(str(target_id), []).append(source)
        for target_id, sources in grouped.items():
            ingredient = ingredients_by_id.get(target_id)
            unit = _initial_unit(sources[0], ingredient or {}) if len(sources) == 1 else None
            recipe_rows.append(
                [
                    identity,
                    target_id,
                    ingredient["tenNguyenLieu"] if ingredient else "",
                    sources[0]["soLuong"] if len(sources) == 1 else "",
                    unit["maDonVi"] if unit else "",
                    unit["kyHieu"] if unit else "",
                ]
            )

        for tool_id in detail["dungCu"]:
            source_tool = str(tool_id)
            tool = tools_by_id.get(source_tool)
            tool_rows.append(
                [
                    identity,
                    "DANH_MUC",
                    source_tool,
                    tool["tenDungCu"] if tool else "",
                    source_tool,
                ]
            )
        for proposed_name in detail.get("dungCuMoi", []):
            match_id = tools_by_name.get(proposed_name.strip().casefold(), "")
            tool_rows.append(
                [identity, "MOI", proposed_name, proposed_name, match_id]
            )

    for ingredient in options.get("ingredients", []):
        units = ingredient.get("units") or []
        if not units:
            lookup_rows.append(
                ["NGUYEN_LIEU", ingredient["maNguyenLieu"], ingredient["tenNguyenLieu"], "", ""]
            )
        for unit in units:
            lookup_rows.append(
                [
                    "NGUYEN_LIEU",
                    ingredient["maNguyenLieu"],
                    ingredient["tenNguyenLieu"],
                    unit["maDonVi"],
                    unit["kyHieu"],
                ]
            )
    for tool in options.get("tools", []):
        lookup_rows.append(["DUNG_CU", tool["maDungCu"], tool["tenDungCu"], "", ""])

    guide_rows = [
        HEADERS["Hướng dẫn"],
        ["1", "Mỗi dòng trong sheet Đề xuất là một món. Quyết định mặc định là DUYET; dùng BO_QUA để giữ món ở trạng thái chờ."],
        ["2", "Dùng TU_CHOI để từ chối món và bắt buộc ghi Lý do từ chối ngay trong sheet Đề xuất."],
        ["3", "Chỉ sửa các ô dữ liệu; không đổi tiêu đề cột, mã đề xuất, dòng nguồn hoặc loại nguồn."],
        ["4", "Trong sheet Nguyên liệu nguồn, điền Mã nguyên liệu chuẩn bằng mã ở sheet Danh mục."],
        ["5", "Trong sheet Công thức chuẩn, mỗi nguyên liệu chuẩn cần một dòng với lượng cuối và mã đơn vị hợp lệ."],
        ["6", "Trong sheet Dụng cụ, điền Mã dụng cụ trong kho cho từng dụng cụ; mã có sẵn ở sheet Danh mục."],
        ["7", "Bữa ăn dùng mã SANG,TRUA,TOI; chay/mặn dùng CHAY hoặc MAN; loại món dùng mã như CANH, KHO, XAO."],
        ["8", "Tải file đã sửa lên trang Quản trị viên. Mỗi món được xử lý độc lập; món lỗi sẽ kèm thông báo."],
        ["9", "Không sửa ảnh thì để nguyên URL. Không sửa một món thì đặt Quyết định thành BO_QUA."],
    ]
    return workbook(
        {
            "Hướng dẫn": guide_rows,
            "Đề xuất": proposal_rows,
            "Nguyên liệu nguồn": source_rows,
            "Công thức chuẩn": recipe_rows,
            "Dụng cụ": tool_rows,
            "Danh mục": lookup_rows,
        }
    )


def _shared_strings(archive):
    try:
        data = archive.read("xl/sharedStrings.xml")
    except KeyError:
        return []
    root = E.fromstring(data)
    return [
        "".join(node.text or "" for node in item.iter(f"{{{MAIN_NS}}}t"))
        for item in root.findall(f"{{{MAIN_NS}}}si")
    ]


def _cell_value(cell, shared):
    if cell.find(f"{{{MAIN_NS}}}f") is not None:
        raise WorkbookError("Không dùng công thức Excel trong file nhập.")
    kind = cell.get("t")
    if kind == "inlineStr":
        return "".join(node.text or "" for node in cell.iter(f"{{{MAIN_NS}}}t"))
    value = cell.find(f"{{{MAIN_NS}}}v")
    if value is None or value.text is None:
        return ""
    if kind == "s":
        try:
            return shared[int(value.text)]
        except (ValueError, IndexError):
            raise WorkbookError("Tệp Excel có ô tham chiếu văn bản không hợp lệ.") from None
    if kind == "b":
        return "TRUE" if value.text == "1" else "FALSE"
    return value.text


def _read_sheet(data, shared):
    root = E.fromstring(data)
    sheet_data = root.find(f"{{{MAIN_NS}}}sheetData")
    if sheet_data is None:
        raise WorkbookError("Sheet Excel không có dữ liệu.")
    rows = []
    for row in sheet_data.findall(f"{{{MAIN_NS}}}row"):
        if len(rows) >= MAX_ROWS_PER_SHEET:
            raise WorkbookError("Sheet Excel vượt quá số dòng cho phép.")
        values = {}
        for cell in row.findall(f"{{{MAIN_NS}}}c"):
            values[_column_index(cell.get("r"))] = _cell_value(cell, shared)
        if values:
            rows.append([values.get(index, "") for index in range(max(values) + 1)])
    if not rows:
        return [], ()
    headers = tuple(str(value).strip() for value in rows[0])
    if len(set(headers)) != len(headers):
        raise WorkbookError("Sheet Excel có tiêu đề cột bị trùng.")
    return [
        {
            header: row[index] if index < len(row) else ""
            for index, header in enumerate(headers)
        }
        for row in rows[1:]
        if any(str(value).strip() for value in row)
    ], headers


def parse_upload(data):
    if not isinstance(data, bytes) or not data:
        raise WorkbookError("Vui lòng chọn file Excel .xlsx.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise WorkbookError("File Excel quá lớn (tối đa 12 MB).")
    try:
        with ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ZIP_ENTRIES or sum(item.file_size for item in infos) > MAX_UNCOMPRESSED_BYTES:
                raise WorkbookError("File Excel vượt giới hạn dung lượng.")
            if any(item.filename.lower().endswith("vbaproject.bin") for item in infos):
                raise WorkbookError("File Excel có macro không được hỗ trợ.")
            names = {item.filename for item in infos}
            if len(names) != len(infos):
                raise WorkbookError("File Excel có thành phần bị lặp.")
            book = E.fromstring(archive.read("xl/workbook.xml"))
            rel_root = E.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
            relations = {
                rel.get("Id"): rel.get("Target")
                for rel in rel_root.findall(f"{{{PKG_REL_NS}}}Relationship")
            }
            sheet_files = {}
            for sheet in book.findall(f".//{{{MAIN_NS}}}sheet"):
                name = sheet.get("name")
                relation_id = sheet.get(f"{{{DOC_REL_NS}}}id")
                path = _relationship_file(relations.get(relation_id))
                if path not in names:
                    raise WorkbookError("File Excel thiếu dữ liệu của một sheet.")
                sheet_files[name] = path
            missing_sheets = [name for name in IMPORT_SHEETS if name not in sheet_files]
            if missing_sheets:
                raise WorkbookError("File thiếu các sheet: " + ", ".join(missing_sheets) + ".")
            shared = _shared_strings(archive)
            parsed = {}
            for name in IMPORT_SHEETS:
                rows, headers = _read_sheet(archive.read(sheet_files[name]), shared)
                expected = HEADERS[name]
                if headers != expected and not (name == "Đề xuất" and headers == expected[:-5]):
                    raise WorkbookError(f"Sheet “{name}” bị đổi hoặc thiếu tiêu đề cột.")
                parsed[name] = rows
            return parsed
    except WorkbookError:
        raise
    except (BadZipFile, KeyError, E.ParseError, OSError, RuntimeError, ValueError) as error:
        raise WorkbookError("Không đọc được file Excel. Hãy dùng file .xlsx vừa tải từ Comi.") from error
