"""XLSX export/import for bulk review of pending dish proposals."""

import io
import posixpath
import re
import unicodedata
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
    "Danh mục": (
        "Loại",
        "Mã",
        "Tên",
        "Mã đơn vị",
        "Đơn vị",
        "Chọn nguyên liệu",
        "Chọn đơn vị",
        "Chọn nhóm (tạo mới)",
        "Chọn đơn vị (tạo mới)",
    ),
    "Hướng dẫn": ("Bước", "Cách làm"),
}
SINGLE_SHEET = "Duyệt đề xuất"
SINGLE_HEADERS = (
    "Mã đề xuất",
    "Quyết định",
    "Lý do từ chối",
    "Tên món",
    "Chế độ",
    "Phân loại",
    "Bữa ăn phù hợp",
    "STT",
    "Nguyên liệu đề xuất",
    "Số lượng gốc",
    "Đơn vị gốc",
    "Nguyên liệu chuẩn",
    "Số lượng chuẩn",
    "Đơn vị chuẩn",
    "Nhóm nguyên liệu (nếu tạo mới)",
    "Đơn vị chuẩn (nếu tạo mới)",
    "Giá tham chiếu (nếu tạo mới)",
    "Dụng cụ sử dụng",
    "Cách chế biến",
    "Hình ảnh",
    "Người đề xuất",
    "Mô tả ngắn",
    "Thời gian chuẩn bị (phút)",
    "Thời gian nấu (phút)",
    "Độ khó",
    "Mẹo nấu",
)
_SINGLE_HEADER_ALIASES = {
    "Quyết định": "Quyết định (DUYET/BO_QUA/TU_CHOI)",
    "Chế độ": "Chay/mặn (CHAY/MAN)",
    "Phân loại": "Loại món (mã)",
    "Bữa ăn phù hợp": "Bữa ăn (SANG,TRUA,TOI)",
    "STT": "Dòng nguồn",
    "Số lượng gốc": "Lượng gốc",
    "Nguyên liệu chuẩn": "Nguyên liệu chuẩn (chọn dropdown)",
    "Số lượng chuẩn": "Lượng cuối",
    "Đơn vị chuẩn": "Đơn vị chuẩn (chọn dropdown)",
    "Nhóm nguyên liệu (nếu tạo mới)": "Nhóm nếu tạo mới (dropdown)",
    "Đơn vị chuẩn (nếu tạo mới)": "Đơn vị chuẩn nếu tạo mới (dropdown)",
    "Giá tham chiếu (nếu tạo mới)": "Giá tham chiếu nếu tạo mới",
    "Dụng cụ sử dụng": "Dụng cụ (mã hoặc tên)",
    "Hình ảnh": "Ảnh URL",
    "Người đề xuất": "Người gửi",
    "Mô tả ngắn": "Mô tả",
    "Thời gian chuẩn bị (phút)": "Chuẩn bị (phút)",
    "Thời gian nấu (phút)": "Nấu (phút)",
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
    def _tach_toa_do(reference):
        match = re.match(r"^([A-Z]+)(\d+)$", (reference or "").strip().upper())
        if not match:
            raise WorkbookError("Tệp Excel có ô không hợp lệ.")
        return TapTinDuyetDeXuat._vi_tri_cot(match.group(1)), int(match.group(2))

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
    def _norm_text(gia_tri):
        s = (gia_tri or "").strip().lower().replace("đ", "d")
        s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]+", " ", s)).strip()

    @staticmethod
    def _fuzzy_match_ingredient(ten_de_xuat, ingredients):
        q = TapTinDuyetDeXuat._norm_text(ten_de_xuat)
        if not q:
            return None
        q_tokens = set(q.split())
        best = None
        best_score = 0.0
        for ing in ingredients:
            name_norm = TapTinDuyetDeXuat._norm_text(ing.get("tenNguyenLieu"))
            if not name_norm:
                continue
            if name_norm == q:
                return ing
            i_tokens = set(name_norm.split())
            if not i_tokens:
                continue
            overlap = len(q_tokens & i_tokens)
            ratio = overlap / max(len(q_tokens), len(i_tokens))
            if q in name_norm or name_norm in q:
                ratio = max(ratio, 0.8)
            if ratio >= 0.65 and ratio > best_score:
                best_score = ratio
                best = ing
        return best

    @staticmethod
    def _extract_bracket_id(gia_tri):
        text = str(gia_tri or "").strip()
        m = re.search(r"\[([^\[\]]+)\]\s*$", text)
        return m.group(1).strip() if m else text

    @staticmethod
    def _tao_styles_xml():
        return (
            '<?xml version="1.0" encoding="utf-8"?>'
            f'<styleSheet xmlns="{MAIN_NS}">'
            '<fonts count="5">'
            '<font><sz val="11"/><color rgb="FF1C1917"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><color rgb="FF166534"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><color rgb="FF92400E"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><color rgb="FF991B1B"/><name val="Calibri"/></font>'
            '</fonts>'
            '<fills count="7">'
            '<fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF991B1B"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF1E40AF"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFDCFCE7"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFFEF3C7"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFFEE2E2"/></patternFill></fill>'
            '</fills>'
            '<borders count="2">'
            '<border><left/><right/><top/><bottom/><diagonal/></border>'
            '<border>'
            '<left style="thin"><color rgb="FFD6D3D1"/></left>'
            '<right style="thin"><color rgb="FFD6D3D1"/></right>'
            '<top style="thin"><color rgb="FFD6D3D1"/></top>'
            '<bottom style="thin"><color rgb="FFD6D3D1"/></bottom>'
            '<diagonal/>'
            '</border>'
            '</borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="7">'
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
            '<xf numFmtId="0" fontId="1" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
            '<xf numFmtId="0" fontId="2" fillId="4" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
            '<xf numFmtId="0" fontId="3" fillId="5" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
            '<xf numFmtId="0" fontId="4" fillId="6" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
            '</cellXfs>'
            '</styleSheet>'
        ).encode("utf-8")

    @staticmethod
    def _cell_style(sheet_name, row_number, cot, gia_tri, cac_gia_tri, *, status_col=None):
        if row_number == 1:
            if sheet_name == SINGLE_SHEET and cot in (15, 16, 17):
                return "2"
            return "1"
        val = str(gia_tri or "").strip().upper()
        if status_col is not None and cot == status_col:
            if val in ("CONG_KHAI", "DANG_SU_DUNG", "DUYET"):
                return "4"
            if val in ("BO_QUA", "RIENG_TU"):
                return "5"
            if val in ("NGUNG_PHUC_VU", "NGUNG_SU_DUNG", "TU_CHOI"):
                return "6"
        if sheet_name != SINGLE_SHEET:
            return "3"
        if cot == 2:
            if val == "DUYET":
                return "4"
            if val == "BO_QUA":
                return "5"
            if val == "TU_CHOI":
                return "6"
        if cot in (12, 14) and not str(gia_tri or "").strip() and len(cac_gia_tri) >= 9 and str(cac_gia_tri[8] or "").strip():
            return "5"
        return "3"

    @staticmethod
    def gop_o_theo_nhom(cac_dong, cot_nhom, cac_cot_gop, *, dong_bat_dau=2):
        """Blank duplicate group values on rows 2..k and return Excel vertical merge refs."""
        merge_refs = []
        idx = 0
        while idx < len(cac_dong):
            group_val = cac_dong[idx][cot_nhom]
            end = idx
            while end + 1 < len(cac_dong) and cac_dong[end + 1][cot_nhom] == group_val:
                end += 1
            if end > idx:
                start_excel = idx + dong_bat_dau
                end_excel = end + dong_bat_dau
                for col_1based in cac_cot_gop:
                    col_letter = TapTinDuyetDeXuat._ten_cot(col_1based)
                    merge_refs.append(f"{col_letter}{start_excel}:{col_letter}{end_excel}")
                for dup_idx in range(idx + 1, end + 1):
                    for col_1based in cac_cot_gop:
                        cac_dong[dup_idx][col_1based - 1] = ""
            idx = end + 1
        return merge_refs

    @staticmethod
    def tao_so_excel(
        cac_trang_tinh,
        *,
        hidden_sheets=None,
        validations=None,
        freeze_sheets=None,
        status_cols=None,
        merge_ranges=None,
    ):
        """Create an XLSX with literal text cells and no formulas or macros."""
        hidden_sheets = set(hidden_sheets or ())
        validations = validations or {}
        freeze_sheets = set(freeze_sheets if freeze_sheets is not None else (SINGLE_SHEET,))
        status_cols = status_cols or {}
        merge_ranges = merge_ranges or {}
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
        E.SubElement(
            types_root,
            f"{{{CONTENT_NS}}}Override",
            PartName="/xl/styles.xml",
            ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml",
        )
        cac_phan = {"xl/styles.xml": TapTinDuyetDeXuat._tao_styles_xml()}
        total_sheets = len(cac_trang_tinh)
        E.SubElement(
            rel_root,
            f"{{{PKG_REL_NS}}}Relationship",
            Id=f"rId{total_sheets + 1}",
            Type=f"{DOC_REL_NS}/styles",
            Target="styles.xml",
        )
        for vi_tri, (ten, cac_dong) in enumerate(cac_trang_tinh.items(), 1):
            relation_id = f"rId{vi_tri}"
            trang_tinh = E.SubElement(
                sheet_list, f"{{{MAIN_NS}}}sheet", name=ten, sheetId=str(vi_tri)
            )
            if ten in hidden_sheets:
                trang_tinh.set("state", "hidden")
            trang_tinh.set(f"{{{DOC_REL_NS}}}id", relation_id)
            E.SubElement(
                rel_root,
                f"{{{PKG_REL_NS}}}Relationship",
                Id=relation_id,
                Type=f"{DOC_REL_NS}/worksheet",
                Target=f"worksheets/sheet{vi_tri}.xml",
            )
            sheet_xml = E.Element("worksheet", xmlns=MAIN_NS)
            if ten in freeze_sheets:
                views = E.SubElement(sheet_xml, f"{{{MAIN_NS}}}sheetViews")
                view = E.SubElement(views, f"{{{MAIN_NS}}}sheetView", workbookViewId="0")
                E.SubElement(
                    view,
                    f"{{{MAIN_NS}}}pane",
                    ySplit="1",
                    topLeftCell="A2",
                    activePane="bottomLeft",
                    state="frozen",
                )
            max_cols = max((len(r) for r in cac_dong), default=0)
            if max_cols:
                cols_el = E.SubElement(sheet_xml, f"{{{MAIN_NS}}}cols")
                for col_idx in range(1, max_cols + 1):
                    max_len = max(
                        (
                            len(str(r[col_idx - 1] or ""))
                            for r in cac_dong[:100]
                            if col_idx - 1 < len(r)
                        ),
                        default=12,
                    )
                    width = min(max(max_len + 4, 14), 40)
                    E.SubElement(
                        cols_el,
                        f"{{{MAIN_NS}}}col",
                        min=str(col_idx),
                        max=str(col_idx),
                        width=str(width),
                        customWidth="1",
                    )
            du_lieu = E.SubElement(sheet_xml, f"{{{MAIN_NS}}}sheetData")
            for row_number, cac_gia_tri in enumerate(cac_dong, 1):
                row_attrs = {"r": str(row_number)}
                if row_number == 1:
                    row_attrs["ht"] = "28"
                    row_attrs["customHeight"] = "1"
                dong = E.SubElement(du_lieu, f"{{{MAIN_NS}}}row", row_attrs)
                for cot, gia_tri in enumerate(cac_gia_tri, 1):
                    style_id = TapTinDuyetDeXuat._cell_style(
                        ten,
                        row_number,
                        cot,
                        gia_tri,
                        cac_gia_tri,
                        status_col=status_cols.get(ten),
                    )
                    o_tinh = E.SubElement(
                        dong,
                        f"{{{MAIN_NS}}}c",
                        r=f"{TapTinDuyetDeXuat._ten_cot(cot)}{row_number}",
                        t="inlineStr",
                        s=style_id,
                    )
                    van_ban = E.SubElement(
                        E.SubElement(o_tinh, f"{{{MAIN_NS}}}is"),
                        f"{{{MAIN_NS}}}t",
                        {"{http://www.w3.org/XML/1998/namespace}space": "preserve"},
                    )
                    van_ban.text = TapTinDuyetDeXuat._van_ban_an_toan(gia_tri)
            if ten in freeze_sheets and max_cols:
                last_col = TapTinDuyetDeXuat._ten_cot(max_cols)
                E.SubElement(
                    sheet_xml,
                    f"{{{MAIN_NS}}}autoFilter",
                    ref=f"A1:{last_col}{max(1, len(cac_dong))}",
                )
            if ten in merge_ranges and merge_ranges[ten]:
                mc_list = E.SubElement(
                    sheet_xml,
                    f"{{{MAIN_NS}}}mergeCells",
                    count=str(len(merge_ranges[ten])),
                )
                for merge_ref in merge_ranges[ten]:
                    E.SubElement(mc_list, f"{{{MAIN_NS}}}mergeCell", ref=merge_ref)
            if ten in validations and validations[ten]:
                dv_list = E.SubElement(
                    sheet_xml,
                    f"{{{MAIN_NS}}}dataValidations",
                    count=str(len(validations[ten])),
                )
                for sqref, formula1 in validations[ten]:
                    dv = E.SubElement(
                        dv_list,
                        f"{{{MAIN_NS}}}dataValidation",
                        type="list",
                        allowBlank="1",
                        showDropDown="0",
                        sqref=sqref,
                    )
                    f1 = E.SubElement(dv, f"{{{MAIN_NS}}}formula1")
                    f1.text = formula1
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
        unit_norm = TapTinDuyetDeXuat._norm_text(nguon.get("donViDeXuat"))
        return next(
            (
                don_vi
                for don_vi in san_co
                if don_vi["kyHieu"] == nguon.get("donViDeXuat")
                or TapTinDuyetDeXuat._norm_text(don_vi.get("kyHieu")) == unit_norm
                or TapTinDuyetDeXuat._norm_text(don_vi.get("tenDonVi")) == unit_norm
            ),
            None,
        )

    @staticmethod
    def xuat_cho_duyet(cac_dong, details, options, ingredient_meta=None):
        all_ingredients = options.get("ingredients", [])
        ingredients_by_id = {str(muc["maNguyenLieu"]): muc for muc in all_ingredients}
        tools_by_id = {str(muc["maDungCu"]): muc for muc in options.get("tools", [])}
        tools_by_name = {
            muc["tenDungCu"].strip().casefold(): str(muc["maDungCu"])
            for muc in options.get("tools", [])
        }
        main_rows = [SINGLE_HEADERS]
        lookup_rows = [HEADERS["Danh mục"]]

        ing_labels = []
        seen_units = {}
        for nguyen_lieu in all_ingredients:
            ing_labels.append(f"{nguyen_lieu['tenNguyenLieu']} [{nguyen_lieu['maNguyenLieu']}]")
            for don_vi in nguyen_lieu.get("units") or []:
                uid = str(don_vi["maDonVi"])
                if uid not in seen_units:
                    seen_units[uid] = f"{don_vi['kyHieu']} [{uid}]"
        unit_labels = list(seen_units.values())

        meta_groups = (ingredient_meta or {}).get("groups") or []
        meta_units = (ingredient_meta or {}).get("units") or []
        group_labels = [f"{g['tenNhom']} [{g['maNhom']}]" for g in meta_groups]
        all_unit_labels = (
            [f"{u['kyHieu']} [{u['maDonVi']}]" for u in meta_units] if meta_units else unit_labels
        )
        all_unit_by_norm = {}
        for u in meta_units:
            lbl = f"{u['kyHieu']} [{u['maDonVi']}]"
            all_unit_by_norm[TapTinDuyetDeXuat._norm_text(u.get("kyHieu"))] = lbl
            all_unit_by_norm[TapTinDuyetDeXuat._norm_text(u.get("tenDonVi"))] = lbl

        for dong in cac_dong:
            identity = dong["maDeXuat"]
            detail = details[identity]
            resolved_tools = []
            unmapped_tool = False
            for tool_id in detail["dungCu"]:
                sid = str(tool_id)
                dc = tools_by_id.get(sid)
                resolved_tools.append(f"{dc['tenDungCu']} [{sid}]" if dc else sid)
            for proposed_name in detail.get("dungCuMoi", []):
                tid = tools_by_name.get((proposed_name or "").strip().casefold())
                if tid:
                    dc = tools_by_id.get(tid)
                    resolved_tools.append(f"{dc['tenDungCu']} [{tid}]" if dc else tid)
                else:
                    unmapped_tool = True
                    resolved_tools.append(f"MOI:{proposed_name}")
            tools_str = ", ".join(resolved_tools)

            ing_entries = []
            all_matched = not unmapped_tool
            for nguon in detail["ingredients"]:
                target_id = nguon.get("maNguyenLieuGoiY")
                matched_ing = ingredients_by_id.get(str(target_id)) if target_id else None
                if not matched_ing:
                    matched_ing = TapTinDuyetDeXuat._fuzzy_match_ingredient(
                        nguon.get("tenNguyenLieuDeXuat"), all_ingredients
                    )
                    if matched_ing:
                        target_id = matched_ing["maNguyenLieu"]
                don_vi = (
                    TapTinDuyetDeXuat._don_vi_ban_dau(nguon, matched_ing)
                    if matched_ing
                    else None
                )
                if not (target_id and don_vi):
                    all_matched = False
                ing_entries.append((nguon, target_id, matched_ing, don_vi))

            default_decision = "DUYET" if (all_matched and ing_entries) else "BO_QUA"
            if not ing_entries:
                ing_entries = [(None, None, None, None)]

            for idx, (nguon, target_id, matched_ing, don_vi) in enumerate(ing_entries):
                ing_label = (
                    f"{matched_ing['tenNguyenLieu']} [{target_id}]"
                    if matched_ing and target_id
                    else (target_id or "")
                )
                unit_label = f"{don_vi['kyHieu']} [{don_vi['maDonVi']}]" if don_vi else ""
                new_unit_hint = ""
                if not ing_label and nguon:
                    new_unit_hint = all_unit_by_norm.get(
                        TapTinDuyetDeXuat._norm_text(nguon.get("donViDeXuat")), ""
                    )
                main_rows.append(
                    [
                        identity,
                        default_decision,
                        "",
                        detail["tenMon"],
                        detail["loaiChayMan"],
                        detail.get("loaiMon") or "",
                        ",".join(detail["buaAn"]),
                        nguon["soDong"] if nguon else "",
                        nguon["tenNguyenLieuDeXuat"] if nguon else "",
                        nguon["soLuong"] if nguon else "",
                        nguon["donViDeXuat"] if nguon else "",
                        ing_label,
                        nguon["soLuong"] if nguon else "",
                        unit_label,
                        "",
                        new_unit_hint,
                        "",
                        tools_str if idx == 0 else "",
                        detail["huongDanCheBien"] if idx == 0 else "",
                        (detail.get("duongDanAnh") or "") if idx == 0 else "",
                        dong["nguoiGui"] if idx == 0 else "",
                        (detail.get("moTaNgan") or "") if idx == 0 else "",
                        (
                            detail.get("thoiGianChuanBi")
                            if detail.get("thoiGianChuanBi") is not None
                            else ""
                        )
                        if idx == 0
                        else "",
                        (
                            detail.get("thoiGianNau")
                            if detail.get("thoiGianNau") is not None
                            else ""
                        )
                        if idx == 0
                        else "",
                        (detail.get("doKho") or "") if idx == 0 else "",
                        (detail.get("meoNau") or "") if idx == 0 else "",
                    ]
                )

        cat_rows = []
        for nguyen_lieu in all_ingredients:
            cac_don_vi = nguyen_lieu.get("units") or []
            if not cac_don_vi:
                cat_rows.append(
                    [
                        "NGUYEN_LIEU",
                        nguyen_lieu["maNguyenLieu"],
                        nguyen_lieu["tenNguyenLieu"],
                        "",
                        "",
                    ]
                )
            for don_vi in cac_don_vi:
                cat_rows.append(
                    [
                        "NGUYEN_LIEU",
                        nguyen_lieu["maNguyenLieu"],
                        nguyen_lieu["tenNguyenLieu"],
                        don_vi["maDonVi"],
                        don_vi["kyHieu"],
                    ]
                )
        for dung_cu in options.get("tools", []):
            cat_rows.append(["DUNG_CU", dung_cu["maDungCu"], dung_cu["tenDungCu"], "", ""])

        total_cat = max(
            len(cat_rows), len(ing_labels), len(unit_labels), len(group_labels), len(all_unit_labels)
        )
        for i in range(total_cat):
            base = cat_rows[i] if i < len(cat_rows) else ["", "", "", "", ""]
            f_val = ing_labels[i] if i < len(ing_labels) else ""
            g_val = unit_labels[i] if i < len(unit_labels) else ""
            h_val = group_labels[i] if i < len(group_labels) else ""
            i_val = all_unit_labels[i] if i < len(all_unit_labels) else ""
            lookup_rows.append([*base, f_val, g_val, h_val, i_val])

        last_row = max(2, len(main_rows))
        dv_rules = [
            (f"B2:B{last_row}", '"DUYET,BO_QUA,TU_CHOI"'),
            (f"E2:E{last_row}", '"CHAY,MAN"'),
        ]
        if ing_labels:
            dv_rules.append((f"L2:L{last_row}", f"'Danh mục'!$F$2:$F${len(ing_labels) + 1}"))
        if unit_labels:
            dv_rules.append((f"N2:N{last_row}", f"'Danh mục'!$G$2:$G${len(unit_labels) + 1}"))
        if group_labels:
            dv_rules.append((f"O2:O{last_row}", f"'Danh mục'!$H$2:$H${len(group_labels) + 1}"))
        if all_unit_labels:
            dv_rules.append((f"P2:P{last_row}", f"'Danh mục'!$I$2:$I${len(all_unit_labels) + 1}"))

        proposal_data_rows = main_rows[1:]
        merge_refs = TapTinDuyetDeXuat.gop_o_theo_nhom(
            proposal_data_rows,
            0,
            (*range(1, 8), *range(18, 27)),
        )
        return TapTinDuyetDeXuat.tao_so_excel(
            {
                SINGLE_SHEET: [main_rows[0], *proposal_data_rows],
                "Danh mục": lookup_rows,
            },
            hidden_sheets={"Danh mục"},
            merge_ranges={SINGLE_SHEET: merge_refs},
            validations={SINGLE_SHEET: dv_rules},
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
            raw = "".join((node.text or "" for node in o_tinh.iter(f"{{{MAIN_NS}}}t")))
            return raw.replace("_x000D_", "").replace("\r\n", "\n").replace("\r", "\n")
        gia_tri = o_tinh.find(f"{{{MAIN_NS}}}v")
        if gia_tri is None or gia_tri.text is None:
            return ""
        if loai == "s":
            try:
                return (
                    shared[int(gia_tri.text)]
                    .replace("_x000D_", "")
                    .replace("\r\n", "\n")
                    .replace("\r", "\n")
                )
            except (ValueError, IndexError):
                raise WorkbookError("Tệp Excel có ô tham chiếu văn bản không hợp lệ.") from None
        if loai == "b":
            return "TRUE" if gia_tri.text == "1" else "FALSE"
        return gia_tri.text

    @staticmethod
    def _chuyen_sheet_don(cac_dong):
        proposals = {}
        sources = []
        recipes = []
        tools = []
        seen_recipe_keys = set()
        for row in cac_dong:
            ma = str(row.get("Mã đề xuất") or "").strip()
            if not ma:
                raise WorkbookError("Có dòng thiếu Mã đề xuất.")
            if ma not in proposals:
                proposals[ma] = {
                    "Mã đề xuất": ma,
                    "Quyết định (DUYET/BO_QUA/TU_CHOI)": row.get(
                        "Quyết định (DUYET/BO_QUA/TU_CHOI)", ""
                    ),
                    "Lý do từ chối": row.get("Lý do từ chối", ""),
                    "Tên món": row.get("Tên món", ""),
                    "Chay/mặn (CHAY/MAN)": row.get("Chay/mặn (CHAY/MAN)", ""),
                    "Loại món (mã)": row.get("Loại món (mã)", ""),
                    "Bữa ăn (SANG,TRUA,TOI)": row.get("Bữa ăn (SANG,TRUA,TOI)", ""),
                    "Cách chế biến": row.get("Cách chế biến", ""),
                    "Ảnh URL": row.get("Ảnh URL", ""),
                    "Người gửi": row.get("Người gửi", ""),
                    "Mô tả": row.get("Mô tả", ""),
                    "Chuẩn bị (phút)": row.get("Chuẩn bị (phút)", ""),
                    "Nấu (phút)": row.get("Nấu (phút)", ""),
                    "Độ khó": row.get("Độ khó", ""),
                    "Mẹo nấu": row.get("Mẹo nấu", ""),
                }
                tools_raw = str(row.get("Dụng cụ (mã hoặc tên)") or "").strip()
                if tools_raw:
                    for part in tools_raw.split(","):
                        tok = part.strip()
                        if not tok:
                            continue
                        if tok.upper().startswith("MOI:"):
                            name_new = tok[4:].strip()
                            tools.append(
                                {
                                    "Mã đề xuất": ma,
                                    "Loại nguồn (DANH_MUC/MOI)": "MOI",
                                    "Dữ liệu nguồn": name_new,
                                    "Tên dụng cụ nguồn": name_new,
                                    "Mã dụng cụ trong kho": "",
                                }
                            )
                        else:
                            tid = TapTinDuyetDeXuat._extract_bracket_id(tok)
                            tools.append(
                                {
                                    "Mã đề xuất": ma,
                                    "Loại nguồn (DANH_MUC/MOI)": "DANH_MUC",
                                    "Dữ liệu nguồn": tid,
                                    "Tên dụng cụ nguồn": tok,
                                    "Mã dụng cụ trong kho": tid,
                                }
                            )
            dong_nguon = str(row.get("Dòng nguồn") or "").strip()
            if dong_nguon:
                ing_raw = row.get("Nguyên liệu chuẩn (chọn dropdown)", "")
                unit_raw = row.get("Đơn vị chuẩn (chọn dropdown)", "")
                sources.append(
                    {
                        "Mã đề xuất": ma,
                        "Dòng nguồn": dong_nguon,
                        "Nguyên liệu đề xuất": row.get("Nguyên liệu đề xuất", ""),
                        "Lượng gốc": row.get("Lượng gốc", ""),
                        "Đơn vị gốc": row.get("Đơn vị gốc", ""),
                        "Mã nguyên liệu chuẩn": ing_raw,
                        "Nhóm nếu tạo mới (dropdown)": row.get("Nhóm nếu tạo mới (dropdown)", ""),
                        "Đơn vị chuẩn nếu tạo mới (dropdown)": row.get(
                            "Đơn vị chuẩn nếu tạo mới (dropdown)", ""
                        ),
                        "Giá tham chiếu nếu tạo mới": row.get("Giá tham chiếu nếu tạo mới", ""),
                    }
                )
                ing_id = TapTinDuyetDeXuat._extract_bracket_id(ing_raw)
                r_key = (ma, ing_id or dong_nguon)
                if r_key not in seen_recipe_keys:
                    seen_recipe_keys.add(r_key)
                    recipes.append(
                        {
                            "Mã đề xuất": ma,
                            "Mã nguyên liệu": ing_raw,
                            "Tên nguyên liệu": ing_raw,
                            "Lượng cuối": row.get("Lượng cuối", ""),
                            "Mã đơn vị": unit_raw,
                            "Ký hiệu đơn vị": unit_raw,
                            "_source_line": dong_nguon,
                        }
                    )
        return {
            "Đề xuất": list(proposals.values()),
            "Nguyên liệu nguồn": sources,
            "Công thức chuẩn": recipes,
            "Dụng cụ": tools,
        }

    @staticmethod
    def _doc_trang_tinh(du_lieu, shared):
        root = E.fromstring(du_lieu)
        sheet_data = root.find(f"{{{MAIN_NS}}}sheetData")
        if sheet_data is None:
            raise WorkbookError("Sheet Excel không có dữ liệu.")
        rows_by_num = {}
        next_row_num = 1
        for dong in sheet_data.findall(f"{{{MAIN_NS}}}row"):
            if len(rows_by_num) >= MAX_ROWS_PER_SHEET:
                raise WorkbookError("Sheet Excel vượt quá số dòng cho phép.")
            r_attr = dong.get("r")
            row_num = int(r_attr) if (r_attr and r_attr.isdigit()) else next_row_num
            next_row_num = row_num + 1
            cac_gia_tri = {}
            for o_tinh in dong.findall(f"{{{MAIN_NS}}}c"):
                cac_gia_tri[TapTinDuyetDeXuat._vi_tri_cot(o_tinh.get("r"))] = (
                    TapTinDuyetDeXuat._gia_tri_o(o_tinh, shared)
                )
            if cac_gia_tri:
                rows_by_num[row_num] = cac_gia_tri
        merge_cells = root.find(f"{{{MAIN_NS}}}mergeCells")
        if merge_cells is not None:
            for mc in merge_cells.findall(f"{{{MAIN_NS}}}mergeCell"):
                ref = (mc.get("ref") or "").strip()
                if ":" not in ref:
                    continue
                start_ref, end_ref = ref.split(":", 1)
                c1, r1 = TapTinDuyetDeXuat._tach_toa_do(start_ref)
                c2, r2 = TapTinDuyetDeXuat._tach_toa_do(end_ref)
                if r1 > r2 or c1 > c2 or (r2 - r1) > MAX_ROWS_PER_SHEET:
                    continue
                top_val = rows_by_num.get(r1, {}).get(c1, "")
                for rr in range(r1, r2 + 1):
                    if rr not in rows_by_num:
                        continue
                    for cc in range(c1, c2 + 1):
                        rows_by_num[rr][cc] = top_val
        cac_dong = [
            [
                rows_by_num[rn].get(vi_tri, "")
                for vi_tri in range(max(rows_by_num[rn]) + 1)
            ]
            for rn in sorted(rows_by_num)
            if rows_by_num[rn]
        ]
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
                shared = TapTinDuyetDeXuat._chuoi_dung_chung(archive)
                if SINGLE_SHEET in sheet_files:
                    cac_dong, headers = TapTinDuyetDeXuat._doc_trang_tinh(
                        archive.read(sheet_files[SINGLE_SHEET]), shared
                    )
                    normalized_rows = [
                        {
                            _SINGLE_HEADER_ALIASES.get(k, k): v
                            for k, v in row.items()
                        }
                        for row in cac_dong
                    ]
                    expected_legacy = tuple(_SINGLE_HEADER_ALIASES.get(h, h) for h in SINGLE_HEADERS)
                    normalized_headers = tuple(_SINGLE_HEADER_ALIASES.get(h, h) for h in headers)
                    if normalized_headers != expected_legacy:
                        raise WorkbookError(f"Sheet “{SINGLE_SHEET}” bị đổi hoặc thiếu tiêu đề cột.")
                    return TapTinDuyetDeXuat._chuyen_sheet_don(normalized_rows)
                missing_sheets = [ten for ten in IMPORT_SHEETS if ten not in sheet_files]
                if missing_sheets:
                    raise WorkbookError("File thiếu các sheet: " + ", ".join(missing_sheets) + ".")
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

    @staticmethod
    def doc_bang_don(du_lieu):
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
                book = E.fromstring(archive.read("xl/workbook.xml"))
                rel_root = E.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
                relations = {
                    rel.get("Id"): rel.get("Target")
                    for rel in rel_root.findall(f"{{{PKG_REL_NS}}}Relationship")
                }
                first_sheet = book.find(f".//{{{MAIN_NS}}}sheet")
                if first_sheet is None:
                    raise WorkbookError("File Excel không có sheet nào.")
                path = TapTinDuyetDeXuat._tep_lien_ket(
                    relations.get(first_sheet.get(f"{{{DOC_REL_NS}}}id"))
                )
                shared = TapTinDuyetDeXuat._chuoi_dung_chung(archive)
                cac_dong, headers = TapTinDuyetDeXuat._doc_trang_tinh(archive.read(path), shared)
                if not headers:
                    return []
                return [list(headers), *([row.get(h, "") for h in headers] for row in cac_dong)]
        except WorkbookError:
            raise
        except (BadZipFile, KeyError, E.ParseError, OSError, RuntimeError, ValueError) as loi:
            raise WorkbookError("Không đọc được file Excel .xlsx.") from loi
