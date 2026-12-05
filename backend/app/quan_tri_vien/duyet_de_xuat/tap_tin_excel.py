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
MAX_ROWS_PER_SHEET = 20000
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


class TapTinDuyetDeXuat:
    """Nhóm xử lý duyet de xuat.

    Các method không giữ trạng thái giữa request. Kết nối SQL được truyền rõ
    ràng từ transaction của router; hàm tính toán thuần không tự ghi Database."""

    @staticmethod
    def _ten_cot(vi_tri):
        ket_qua = ""
        while vi_tri:
            vi_tri, remainder = divmod(vi_tri - 1, 26)
            ket_qua = chr(65 + remainder) + ket_qua
        return ket_qua

    @staticmethod
    def _vi_tri_cot(reference):
        match = re.match("([A-Z]+)", reference or "")
        if not match:
            raise WorkbookError("Tệp Excel có ô không hợp lệ.")
        gia_tri = 0
        for char in match.group(1):
            gia_tri = gia_tri * 26 + ord(char) - 64
        if gia_tri > 64:
            raise WorkbookError("Tệp Excel có quá nhiều cột.")
        return gia_tri - 1

    @staticmethod
    def _van_ban_an_toan(gia_tri):
        van_ban = "" if gia_tri is None else str(gia_tri)
        if len(van_ban.encode("utf-16-le")) // 2 > 32767:
            raise WorkbookError("Một ô trong file vượt giới hạn ký tự của Excel.")
        return "".join(
            (
                char
                if char in "\t\n\r"
                or 32 <= ord(char) <= 55295
                or 57344 <= ord(char) <= 65533
                or (65536 <= ord(char) <= 1114111)
                else "�"
                for char in van_ban
            )
        )

    @staticmethod
    def _tep_lien_ket(target):
        if not target:
            raise WorkbookError("Tệp Excel thiếu liên kết trang tính.")
        da_chuan_hoa = posixpath.normpath(
            target.lstrip("/") if target.startswith("/") else posixpath.join("xl", target)
        )
        if not da_chuan_hoa.startswith("xl/") or da_chuan_hoa.startswith("xl/../"):
            raise WorkbookError("Tệp Excel có đường dẫn trang tính không hợp lệ.")
        return da_chuan_hoa

    @staticmethod
    def _ma_hoa_xml(root):
        return E.tostring(root, encoding="utf-8", xml_declaration=True)

    @staticmethod
    def tao_so_excel(cac_trang_tinh):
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
            types_root, f"{{{CONTENT_NS}}}Default", Extension="xml", ContentType="application/xml"
        )
        E.SubElement(
            types_root,
            f"{{{CONTENT_NS}}}Override",
            PartName="/xl/workbook.xml",
            ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
        )
        cac_phan = {}
        for vi_tri, (ten, cac_dong) in enumerate(cac_trang_tinh.items(), 1):
            relation_id = f"rId{vi_tri}"
            trang_tinh = E.SubElement(
                sheet_list, f"{{{MAIN_NS}}}sheet", name=ten, sheetId=str(vi_tri)
            )
            trang_tinh.set(f"{{{DOC_REL_NS}}}id", relation_id)
            E.SubElement(
                rel_root,
                f"{{{PKG_REL_NS}}}Relationship",
                Id=relation_id,
                Type=f"{DOC_REL_NS}/worksheet",
                Target=f"worksheets/sheet{vi_tri}.xml",
            )
            sheet_xml = E.Element("worksheet", xmlns=MAIN_NS)
            du_lieu = E.SubElement(sheet_xml, f"{{{MAIN_NS}}}sheetData")
            for row_number, cac_gia_tri in enumerate(cac_dong, 1):
                dong = E.SubElement(du_lieu, f"{{{MAIN_NS}}}row", r=str(row_number))
                for cot, gia_tri in enumerate(cac_gia_tri, 1):
                    o_tinh = E.SubElement(
                        dong,
                        f"{{{MAIN_NS}}}c",
                        r=f"{TapTinDuyetDeXuat._ten_cot(cot)}{row_number}",
                        t="inlineStr",
                    )
                    van_ban = E.SubElement(
                        E.SubElement(o_tinh, f"{{{MAIN_NS}}}is"),
                        f"{{{MAIN_NS}}}t",
                        {"{http://www.w3.org/XML/1998/namespace}space": "preserve"},
                    )
                    van_ban.text = TapTinDuyetDeXuat._van_ban_an_toan(gia_tri)
            sheet_path = f"xl/worksheets/sheet{vi_tri}.xml"
            cac_phan[sheet_path] = TapTinDuyetDeXuat._ma_hoa_xml(sheet_xml)
            E.SubElement(
                types_root,
                f"{{{CONTENT_NS}}}Override",
                PartName=f"/{sheet_path}",
                ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml",
            )
        cac_phan["[Content_Types].xml"] = TapTinDuyetDeXuat._ma_hoa_xml(types_root)
        cac_phan["_rels/.rels"] = TapTinDuyetDeXuat._ma_hoa_xml(
            E.Element("Relationships", xmlns=PKG_REL_NS)
        )
        root_rels = E.fromstring(cac_phan["_rels/.rels"])
        E.SubElement(
            root_rels,
            f"{{{PKG_REL_NS}}}Relationship",
            Id="rId1",
            Type=f"{DOC_REL_NS}/officeDocument",
            Target="xl/workbook.xml",
        )
        cac_phan["_rels/.rels"] = TapTinDuyetDeXuat._ma_hoa_xml(root_rels)
        cac_phan["xl/workbook.xml"] = TapTinDuyetDeXuat._ma_hoa_xml(sheet_root)
        cac_phan["xl/_rels/workbook.xml.rels"] = TapTinDuyetDeXuat._ma_hoa_xml(rel_root)
        output = io.BytesIO()
        with ZipFile(output, "w", ZIP_DEFLATED) as archive:
            for path, noi_dung in cac_phan.items():
                archive.writestr(path, noi_dung)
        return output.getvalue()

    @staticmethod
    def _don_vi_ban_dau(nguon, nguyen_lieu):
        san_co = nguyen_lieu.get("units") or []
        suggested_id = nguon.get("maDonViGoiY")
        if nguon.get("maNguyenLieuGoiY") and suggested_id is not None:
            match = next(
                (don_vi for don_vi in san_co if str(don_vi["maDonVi"]) == str(suggested_id)), None
            )
            if match:
                return match
        return next(
            (don_vi for don_vi in san_co if don_vi["kyHieu"] == nguon.get("donViDeXuat")), None
        )

    @staticmethod
    def xuat_cho_duyet(cac_dong, details, options):
        ingredients_by_id = {
            str(muc["maNguyenLieu"]): muc for muc in options.get("ingredients", [])
        }
        tools_by_id = {str(muc["maDungCu"]): muc for muc in options.get("tools", [])}
        tools_by_name = {
            muc["tenDungCu"].strip().casefold(): str(muc["maDungCu"])
            for muc in options.get("tools", [])
        }
        proposal_rows = [HEADERS["Đề xuất"]]
        source_rows = [HEADERS["Nguyên liệu nguồn"]]
        recipe_rows = [HEADERS["Công thức chuẩn"]]
        tool_rows = [HEADERS["Dụng cụ"]]
        lookup_rows = [HEADERS["Danh mục"]]
        for dong in cac_dong:
            identity = dong["maDeXuat"]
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
                    dong["nguoiGui"],
                    detail.get("moTaNgan") or "",
                    detail.get("thoiGianChuanBi")
                    if detail.get("thoiGianChuanBi") is not None
                    else "",
                    detail.get("thoiGianNau") if detail.get("thoiGianNau") is not None else "",
                    detail.get("doKho") or "",
                    detail.get("meoNau") or "",
                ]
            )
            grouped = {}
            for nguon in detail["ingredients"]:
                target_id = nguon.get("maNguyenLieuGoiY")
                source_rows.append(
                    [
                        identity,
                        nguon["soDong"],
                        nguon["tenNguyenLieuDeXuat"],
                        nguon["soLuong"],
                        nguon["donViDeXuat"],
                        target_id or "",
                    ]
                )
                if target_id:
                    grouped.setdefault(str(target_id), []).append(nguon)
            for target_id, cac_nguon in grouped.items():
                nguyen_lieu = ingredients_by_id.get(target_id)
                don_vi = (
                    TapTinDuyetDeXuat._don_vi_ban_dau(cac_nguon[0], nguyen_lieu or {})
                    if len(cac_nguon) == 1
                    else None
                )
                recipe_rows.append(
                    [
                        identity,
                        target_id,
                        nguyen_lieu["tenNguyenLieu"] if nguyen_lieu else "",
                        cac_nguon[0]["soLuong"] if len(cac_nguon) == 1 else "",
                        don_vi["maDonVi"] if don_vi else "",
                        don_vi["kyHieu"] if don_vi else "",
                    ]
                )
            for tool_id in detail["dungCu"]:
                source_tool = str(tool_id)
                dung_cu = tools_by_id.get(source_tool)
                tool_rows.append(
                    [
                        identity,
                        "DANH_MUC",
                        source_tool,
                        dung_cu["tenDungCu"] if dung_cu else "",
                        source_tool,
                    ]
                )
            for proposed_name in detail.get("dungCuMoi", []):
                match_id = tools_by_name.get(proposed_name.strip().casefold(), "")
                tool_rows.append([identity, "MOI", proposed_name, proposed_name, match_id])
        for nguyen_lieu in options.get("ingredients", []):
            cac_don_vi = nguyen_lieu.get("units") or []
            if not cac_don_vi:
                lookup_rows.append(
                    [
                        "NGUYEN_LIEU",
                        nguyen_lieu["maNguyenLieu"],
                        nguyen_lieu["tenNguyenLieu"],
                        "",
                        "",
                    ]
                )
            for don_vi in cac_don_vi:
                lookup_rows.append(
                    [
                        "NGUYEN_LIEU",
                        nguyen_lieu["maNguyenLieu"],
                        nguyen_lieu["tenNguyenLieu"],
                        don_vi["maDonVi"],
                        don_vi["kyHieu"],
                    ]
                )
        for dung_cu in options.get("tools", []):
            lookup_rows.append(["DUNG_CU", dung_cu["maDungCu"], dung_cu["tenDungCu"], "", ""])
        guide_rows = [
            HEADERS["Hướng dẫn"],
            [
                "1",
                "Mỗi dòng trong sheet Đề xuất là một món. Quyết định mặc định là DUYET; dùng BO_QUA để giữ món ở trạng thái chờ.",
            ],
            [
                "2",
                "Dùng TU_CHOI để từ chối món và bắt buộc ghi Lý do từ chối ngay trong sheet Đề xuất.",
            ],
            [
                "3",
                "Chỉ sửa các ô dữ liệu; không đổi tiêu đề cột, mã đề xuất, dòng nguồn hoặc loại nguồn.",
            ],
            [
                "4",
                "Trong sheet Nguyên liệu nguồn, điền Mã nguyên liệu chuẩn bằng mã ở sheet Danh mục.",
            ],
            [
                "5",
                "Trong sheet Công thức chuẩn, mỗi nguyên liệu chuẩn cần một dòng với lượng cuối và mã đơn vị hợp lệ.",
            ],
            [
                "6",
                "Trong sheet Dụng cụ, điền Mã dụng cụ trong kho cho từng dụng cụ; mã có sẵn ở sheet Danh mục.",
            ],
            [
                "7",
                "Bữa ăn dùng mã SANG,TRUA,TOI; chay/mặn dùng CHAY hoặc MAN; loại món dùng mã như CANH, KHO, XAO.",
            ],
            [
                "8",
                "Tải file đã sửa lên trang Quản trị viên. Mỗi món được xử lý độc lập; món lỗi sẽ kèm thông báo.",
            ],
            [
                "9",
                "Không sửa ảnh thì để nguyên URL. Không sửa một món thì đặt Quyết định thành BO_QUA.",
            ],
        ]
        return TapTinDuyetDeXuat.tao_so_excel(
            {
                "Hướng dẫn": guide_rows,
                "Đề xuất": proposal_rows,
                "Nguyên liệu nguồn": source_rows,
                "Công thức chuẩn": recipe_rows,
                "Dụng cụ": tool_rows,
                "Danh mục": lookup_rows,
            }
        )

    @staticmethod
    def _chuoi_dung_chung(archive):
        try:
            du_lieu = archive.read("xl/sharedStrings.xml")
        except KeyError:
            return []
        root = E.fromstring(du_lieu)
        return [
            "".join((node.text or "" for node in muc.iter(f"{{{MAIN_NS}}}t")))
            for muc in root.findall(f"{{{MAIN_NS}}}si")
        ]

    @staticmethod
    def _gia_tri_o(o_tinh, shared):
        if o_tinh.find(f"{{{MAIN_NS}}}f") is not None:
            raise WorkbookError("Không dùng công thức Excel trong file nhập.")
        loai = o_tinh.get("t")
        if loai == "inlineStr":
            return "".join((node.text or "" for node in o_tinh.iter(f"{{{MAIN_NS}}}t")))
        gia_tri = o_tinh.find(f"{{{MAIN_NS}}}v")
        if gia_tri is None or gia_tri.text is None:
            return ""
        if loai == "s":
            try:
                return shared[int(gia_tri.text)]
            except (ValueError, IndexError):
                raise WorkbookError("Tệp Excel có ô tham chiếu văn bản không hợp lệ.") from None
        if loai == "b":
            return "TRUE" if gia_tri.text == "1" else "FALSE"
        return gia_tri.text

    @staticmethod
    def _doc_trang_tinh(du_lieu, shared):
        root = E.fromstring(du_lieu)
        sheet_data = root.find(f"{{{MAIN_NS}}}sheetData")
        if sheet_data is None:
            raise WorkbookError("Sheet Excel không có dữ liệu.")
        cac_dong = []
        for dong in sheet_data.findall(f"{{{MAIN_NS}}}row"):
            if len(cac_dong) >= MAX_ROWS_PER_SHEET:
                raise WorkbookError("Sheet Excel vượt quá số dòng cho phép.")
            cac_gia_tri = {}
            for o_tinh in dong.findall(f"{{{MAIN_NS}}}c"):
                cac_gia_tri[TapTinDuyetDeXuat._vi_tri_cot(o_tinh.get("r"))] = (
                    TapTinDuyetDeXuat._gia_tri_o(o_tinh, shared)
                )
            if cac_gia_tri:
                cac_dong.append(
                    [cac_gia_tri.get(vi_tri, "") for vi_tri in range(max(cac_gia_tri) + 1)]
                )
        if not cac_dong:
            return ([], ())
        headers = tuple((str(gia_tri).strip() for gia_tri in cac_dong[0]))
        if len(set(headers)) != len(headers):
            raise WorkbookError("Sheet Excel có tiêu đề cột bị trùng.")
        return (
            [
                {
                    header: dong[vi_tri] if vi_tri < len(dong) else ""
                    for vi_tri, header in enumerate(headers)
                }
                for dong in cac_dong[1:]
                if any((str(gia_tri).strip() for gia_tri in dong))
            ],
            headers,
        )

    @staticmethod
    def doc_tep_tai_len(du_lieu):
        if not isinstance(du_lieu, bytes) or not du_lieu:
            raise WorkbookError("Vui lòng chọn file Excel .xlsx.")
        if len(du_lieu) > MAX_UPLOAD_BYTES:
            raise WorkbookError("File Excel quá lớn (tối đa 12 MB).")
        try:
            with ZipFile(io.BytesIO(du_lieu)) as archive:
                infos = archive.infolist()
                if (
                    len(infos) > MAX_ZIP_ENTRIES
                    or sum((muc.file_size for muc in infos)) > MAX_UNCOMPRESSED_BYTES
                ):
                    raise WorkbookError("File Excel vượt giới hạn dung lượng.")
                if any((muc.filename.lower().endswith("vbaproject.bin") for muc in infos)):
                    raise WorkbookError("File Excel có macro không được hỗ trợ.")
                names = {muc.filename for muc in infos}
                if len(names) != len(infos):
                    raise WorkbookError("File Excel có thành phần bị lặp.")
                book = E.fromstring(archive.read("xl/workbook.xml"))
                rel_root = E.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
                relations = {
                    rel.get("Id"): rel.get("Target")
                    for rel in rel_root.findall(f"{{{PKG_REL_NS}}}Relationship")
                }
                sheet_files = {}
                for trang_tinh in book.findall(f".//{{{MAIN_NS}}}sheet"):
                    ten = trang_tinh.get("name")
                    relation_id = trang_tinh.get(f"{{{DOC_REL_NS}}}id")
                    path = TapTinDuyetDeXuat._tep_lien_ket(relations.get(relation_id))
                    if path not in names:
                        raise WorkbookError("File Excel thiếu dữ liệu của một sheet.")
                    sheet_files[ten] = path
                missing_sheets = [ten for ten in IMPORT_SHEETS if ten not in sheet_files]
                if missing_sheets:
                    raise WorkbookError("File thiếu các sheet: " + ", ".join(missing_sheets) + ".")
                shared = TapTinDuyetDeXuat._chuoi_dung_chung(archive)
                parsed = {}
                for ten in IMPORT_SHEETS:
                    cac_dong, headers = TapTinDuyetDeXuat._doc_trang_tinh(
                        archive.read(sheet_files[ten]), shared
                    )
                    du_kien = HEADERS[ten]
                    if headers != du_kien and (not (ten == "Đề xuất" and headers == du_kien[:-5])):
                        raise WorkbookError(f"Sheet “{ten}” bị đổi hoặc thiếu tiêu đề cột.")
                    parsed[ten] = cac_dong
                return parsed
        except WorkbookError:
            raise
        except (BadZipFile, KeyError, E.ParseError, OSError, RuntimeError, ValueError) as loi:
            raise WorkbookError(
                "Không đọc được file Excel. Hãy dùng file .xlsx vừa tải từ Comi."
            ) from loi
