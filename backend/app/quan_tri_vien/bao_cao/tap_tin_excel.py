"""Styled XLSX report builder with native OOXML charts; no formulas, macros or external links."""

import io
from xml.etree import ElementTree as E
from zipfile import ZIP_DEFLATED, ZipFile

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
XDR_NS = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
C_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"


def _clean_text(value):
    return "".join(
        c
        if c in "\t\n\r"
        or 32 <= ord(c) <= 55295
        or 57344 <= ord(c) <= 65533
        or 65536 <= ord(c) <= 1114111
        else ""
        for c in str(value)
    )


def _xml_escape(text):
    return (
        _clean_text(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _styles_xml():
    # Style indices (cellXfs):
    # 0: Default
    # 1: Banner title (Comi red #CC010A, white bold 15pt, center)
    # 2: Meta label (warm cream #FAF0E4, dark brown bold 10pt)
    # 3: Meta value (warm cream #FAF0E4, dark brown 10pt)
    # 4: Section table header (deep Comi red #991B1B, white bold 11pt, center)
    # 5: Data text row even (white, dark ink, thin warm border)
    # 6: Data text row odd (soft cream #FFF9F2, dark ink, thin warm border)
    # 7: Data integer/currency row even (white, right-aligned, #,##0)
    # 8: Data integer/currency row odd (soft cream #FFF9F2, right-aligned, #,##0)
    # 9: KPI highlight money (white, Comi red bold 11pt, right-aligned, #,##0)
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<styleSheet xmlns="{NS}">'
        '<fonts count="5">'
        '<font><sz val="11"/><color rgb="FF2D241E"/><name val="Calibri"/></font>'
        '<font><b/><sz val="15"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        '<font><b/><sz val="10"/><color rgb="FF5C4B3E"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><color rgb="FFCC010A"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="6">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFCC010A"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF991B1B"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFAF0E4"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFFF9F2"/></patternFill></fill>'
        "</fills>"
        '<borders count="2">'
        "<border><left/><right/><top/><bottom/><diagonal/></border>"
        '<border>'
        '<left style="thin"><color rgb="FFE2D6C5"/></left>'
        '<right style="thin"><color rgb="FFE2D6C5"/></right>'
        '<top style="thin"><color rgb="FFE2D6C5"/></top>'
        '<bottom style="thin"><color rgb="FFE2D6C5"/></bottom>'
        "<diagonal/>"
        "</border>"
        "</borders>"
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="10">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="3" fillId="4" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="2" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="5" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="3" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        '<xf numFmtId="3" fontId="0" fillId="5" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        '<xf numFmtId="3" fontId="4" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        "</cellXfs>"
        "</styleSheet>"
    ).encode("utf-8")


def _bar_chart_xml(title, sheet_name, start_row, end_row, *, bar_dir="col", color_hex="CC010A"):
    safe_title = _xml_escape(title)
    cat_ref = f"'{sheet_name}'!$A${start_row}:$A${end_row}"
    val_ref = f"'{sheet_name}'!$B${start_row}:$B${end_row}"
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<c:chartSpace xmlns:c="{C_NS}" xmlns:a="{A_NS}" xmlns:r="{REL}">'
        '<c:roundedCorners val="1"/>'
        "<c:chart>"
        "<c:title>"
        "<c:tx><c:rich>"
        "<a:bodyPr/><a:lstStyle/>"
        "<a:p><a:pPr><a:defRPr sz=\"1200\" b=\"1\"><a:solidFill><a:srgbClr val=\"2D241E\"/></a:solidFill></a:defRPr></a:pPr>"
        f"<a:r><a:rPr lang=\"vi-VN\" sz=\"1200\" b=\"1\"><a:solidFill><a:srgbClr val=\"2D241E\"/></a:solidFill></a:rPr><a:t>{safe_title}</a:t></a:r>"
        "</a:p>"
        "</c:rich></c:tx>"
        '<c:overlay val="0"/>'
        "</c:title>"
        "<c:plotArea>"
        "<c:layout/>"
        "<c:barChart>"
        f'<c:barDir val="{bar_dir}"/>'
        '<c:grouping val="clustered"/>'
        '<c:varyColors val="0"/>'
        "<c:ser>"
        '<c:idx val="0"/><c:order val="0"/>'
        f'<c:spPr><a:solidFill><a:srgbClr val="{color_hex}"/></a:solidFill><a:ln><a:noFill/></a:ln></c:spPr>'
        f"<c:cat><c:strRef><c:f>{cat_ref}</c:f></c:strRef></c:cat>"
        f"<c:val><c:numRef><c:f>{val_ref}</c:f></c:numRef></c:val>"
        "</c:ser>"
        '<c:gapWidth val="80"/>'
        '<c:axId val="1001"/><c:axId val="1002"/>'
        "</c:barChart>"
        "<c:catAx>"
        '<c:axId val="1001"/><c:scaling><c:orientation val="minMax"/></c:scaling>'
        '<c:delete val="0"/><c:axPos val="b"/>'
        '<c:tickLblPos val="nextTo"/><c:crossAx val="1002"/><c:crosses val="autoZero"/>'
        '<c:auto val="1"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/>'
        "</c:catAx>"
        "<c:valAx>"
        '<c:axId val="1002"/><c:scaling><c:orientation val="minMax"/></c:scaling>'
        '<c:delete val="0"/><c:axPos val="l"/>'
        "<c:majorGridlines><c:spPr><a:ln w=\"6350\"><a:solidFill><a:srgbClr val=\"E2D6C5\"/></a:solidFill></a:ln></c:spPr></c:majorGridlines>"
        '<c:numFmt formatCode="#,##0" sourceLinked="0"/>'
        '<c:tickLblPos val="nextTo"/><c:crossAx val="1001"/><c:crosses val="autoZero"/>'
        '<c:crossBetween val="between"/>'
        "</c:valAx>"
        "</c:plotArea>"
        '<c:plotVisOnly val="1"/>'
        "</c:chart>"
        '<c:spPr><a:solidFill><a:srgbClr val="FFFDF9"/></a:solidFill><a:ln w="9525"><a:solidFill><a:srgbClr val="E2D6C5"/></a:solidFill></a:ln></c:spPr>'
        "</c:chartSpace>"
    ).encode("utf-8")


def _drawing_xml(chart_specs):
    anchors = []
    for idx, spec in enumerate(chart_specs, 1):
        r_from, r_to = spec["row_from"], spec["row_to"]
        anchors.append(
            "<xdr:twoCellAnchor>"
            f"<xdr:from><xdr:col>3</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r_from}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from>"
            f"<xdr:to><xdr:col>12</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r_to}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to>"
            "<xdr:graphicFrame macro=\"\">"
            "<xdr:nvGraphicFramePr>"
            f'<xdr:cNvPr id="{idx + 1}" name="Chart {idx}"/>'
            "<xdr:cNvGraphicFramePr/>"
            "</xdr:nvGraphicFramePr>"
            "<xdr:xfrm><a:off x=\"0\" y=\"0\"/><a:ext cx=\"0\" cy=\"0\"/></xdr:xfrm>"
            "<a:graphic>"
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart">'
            f'<c:chart xmlns:c="{C_NS}" xmlns:r="{REL}" r:id="rId{idx}"/>'
            "</a:graphicData>"
            "</a:graphic>"
            "</xdr:graphicFrame>"
            "<xdr:clientData/>"
            "</xdr:twoCellAnchor>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<xdr:wsDr xmlns:xdr="{XDR_NS}" xmlns:a="{A_NS}">'
        + "".join(anchors)
        + "</xdr:wsDr>"
    ).encode("utf-8")


class TapTinBaoCao:
    """Nhóm xử lý bao cao.

    Các method không giữ trạng thái giữa request. Kết nối SQL được truyền rõ
    ràng từ transaction của router; hàm tính toán thuần không tự ghi Database."""

    @staticmethod
    def tao_so_excel(report):
        # Each item: (row_values, row_kind)
        # row_kind in {"banner", "meta", "blank", "header", "data", "kpi"}
        cac_dong = [
            (["BÁO CÁO HỆ THỐNG COMI", ""], "banner"),
            (["Phạm vi", report.get("scopeLabel") or "Toàn bộ dữ liệu hiện có"], "meta"),
            (["Thời điểm tổng hợp", report["generatedAt"]], "meta"),
            ([], "blank"),
            (["Tổng quan hệ thống", "Số lượng"], "header"),
            (["Tài khoản sinh viên", report["students"]], "data"),
            (["Thực đơn tuần đã xác nhận", report["plans"]], "data"),
            (["Đề xuất đã gửi", report["proposalTotal"]], "data"),
            ([], "blank"),
            (["Đề xuất theo trạng thái hiện tại", "Số lượng"], "header"),
        ]
        cac_nhan = {
            "CHO_DUYET": "Chờ duyệt",
            "CONG_KHAI": "Công khai",
            "TU_CHOI": "Từ chối",
            "NGUNG_PHUC_VU": "Ngừng phục vụ",
        }
        for k, v in report["proposals"].items():
            cac_dong.append(([cac_nhan[k], v], "data"))

        chart_specs = []
        comm = report.get("commercial") or {}
        if comm:
            cac_dong += [
                ([], "blank"),
                (["Chỉ số vận hành & Ngân sách", "Giá trị"], "header"),
                (["Tổng ngân sách thực đơn (VNĐ)", int(round(comm.get("totalBudgetGMV") or 0))], "kpi"),
                (["Ngân sách tuần trung bình (VNĐ)", int(round(comm.get("avgWeeklyBudget") or 0))], "data"),
                (["Tổng số bữa ăn đã lên", int(comm.get("totalMeals") or 0)], "data"),
                (["Bữa nấu gộp", int(comm.get("batchMeals") or 0)], "data"),
                (["Bữa ăn ngoài", int(comm.get("eatOutMeals") or 0)], "data"),
                (["Chi tiêu ăn ngoài (VNĐ)", int(round(comm.get("eatOutGMV") or 0))], "kpi"),
                (["Món công khai đang phục vụ", int(comm.get("activeDishes") or 0)], "data"),
            ]

            chart_series = comm.get("chart") or []
            if chart_series:
                cac_dong.append(([], "blank"))
                cac_dong.append((["Ngân sách thực đơn theo thời gian", "Ngân sách (VNĐ)"], "header"))
                start_r = len(cac_dong) + 1
                for item in chart_series:
                    cac_dong.append(([str(item.get("label") or ""), int(round(item.get("gmv") or 0))], "data"))
                end_r = len(cac_dong)
                chart_specs.append(
                    {
                        "title": "Ngân sách thực đơn theo thời gian (VNĐ)",
                        "start_row": start_r,
                        "end_row": end_r,
                        "bar_dir": "col",
                        "color": "CC010A",
                        "row_from": 1,
                        "row_to": 17,
                    }
                )

            cac_nhom = comm.get("groupSpending") or []
            if cac_nhom:
                cac_dong.append(([], "blank"))
                cac_dong.append((["Dự toán theo nhóm nguyên liệu", "Dự toán (VNĐ)"], "header"))
                start_r = len(cac_dong) + 1
                for g in cac_nhom:
                    cac_dong.append(([g.get("name", ""), int(g.get("amount") or 0)], "data"))
                end_r = len(cac_dong)
                chart_specs.append(
                    {
                        "title": "Dự toán theo nhóm nguyên liệu (VNĐ)",
                        "start_row": start_r,
                        "end_row": end_r,
                        "bar_dir": "bar",
                        "color": "D9480F",
                        "row_from": 19 if chart_specs else 1,
                        "row_to": 35 if chart_specs else 17,
                    }
                )

            top_ings = comm.get("topIngredients") or []
            if top_ings:
                cac_dong.append(([], "blank"))
                cac_dong.append((["Nguyên liệu có dự toán cao nhất", "Dự toán (VNĐ)"], "header"))
                for ing in top_ings:
                    cac_dong.append(
                        (
                            [
                                f"{ing.get('name', '')} ({ing.get('quantity', 0)} {ing.get('unit', '')})",
                                int(ing.get("amount") or 0),
                            ],
                            "data",
                        )
                    )

        trang_tinh = E.Element("worksheet", xmlns=NS)
        views = E.SubElement(trang_tinh, "sheetViews")
        view = E.SubElement(views, "sheetView", workbookViewId="0")
        E.SubElement(
            view, "pane", ySplit="1", topLeftCell="A2", activePane="bottomLeft", state="frozen"
        )
        cols = E.SubElement(trang_tinh, "cols")
        E.SubElement(cols, "col", min="1", max="1", width="46", customWidth="1")
        E.SubElement(cols, "col", min="2", max="2", width="26", customWidth="1")
        E.SubElement(cols, "col", min="3", max="3", width="4", customWidth="1")
        du_lieu = E.SubElement(trang_tinh, "sheetData")
        data_zebra = 0
        for i, (cac_gia_tri, kind) in enumerate(cac_dong, 1):
            row_attrs = {"r": str(i)}
            if kind == "banner":
                row_attrs["ht"] = "34"
                row_attrs["customHeight"] = "1"
            elif kind == "header":
                row_attrs["ht"] = "24"
                row_attrs["customHeight"] = "1"
                data_zebra = 0
            elif kind in ("meta", "data", "kpi"):
                row_attrs["ht"] = "21"
                row_attrs["customHeight"] = "1"
            dong = E.SubElement(du_lieu, "row", **row_attrs)
            is_odd = (data_zebra % 2) == 1
            if kind in ("data", "kpi"):
                data_zebra += 1
            for j, gia_tri in enumerate(cac_gia_tri):
                style_id = "0"
                if kind == "banner":
                    style_id = "1"
                elif kind == "meta":
                    style_id = "2" if j == 0 else "3"
                elif kind == "header":
                    style_id = "4"
                elif kind == "kpi":
                    style_id = "5" if j == 0 else "9"
                elif kind == "data":
                    if isinstance(gia_tri, int):
                        style_id = "8" if is_odd else "7"
                    else:
                        style_id = "6" if is_odd else "5"
                o_tinh = E.SubElement(dong, "c", r=f"{chr(65 + j)}{i}", s=style_id)
                if isinstance(gia_tri, int):
                    E.SubElement(o_tinh, "v").text = str(gia_tri)
                else:
                    o_tinh.set("t", "inlineStr")
                    van_ban = E.SubElement(
                        E.SubElement(o_tinh, "is"),
                        "t",
                        {"{http://www.w3.org/XML/1998/namespace}space": "preserve"},
                    )
                    van_ban.text = _clean_text(gia_tri)

        merges = E.SubElement(trang_tinh, "mergeCells", count="1")
        E.SubElement(merges, "mergeCell", ref="A1:B1")
        if chart_specs:
            E.SubElement(trang_tinh, "drawing", attrib={f"{{{REL}}}id": "rId1"})

        book = E.Element("workbook", xmlns=NS)
        E.SubElement(
            E.SubElement(book, "sheets"),
            "sheet",
            name="Báo cáo",
            sheetId="1",
            attrib={f"{{{REL}}}id": "rId1"},
        )

        types = E.Element("Types", xmlns=CONTENT_NS)
        E.SubElement(
            types,
            "Default",
            Extension="rels",
            ContentType="application/vnd.openxmlformats-package.relationships+xml",
        )
        E.SubElement(types, "Default", Extension="xml", ContentType="application/xml")
        E.SubElement(
            types,
            "Override",
            PartName="/xl/workbook.xml",
            ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
        )
        E.SubElement(
            types,
            "Override",
            PartName="/xl/styles.xml",
            ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml",
        )
        E.SubElement(
            types,
            "Override",
            PartName="/xl/worksheets/sheet1.xml",
            ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml",
        )

        wb_rels = E.Element("Relationships", xmlns=PKG_REL)
        E.SubElement(
            wb_rels,
            "Relationship",
            Id="rId1",
            Type=f"{REL}/worksheet",
            Target="worksheets/sheet1.xml",
        )
        E.SubElement(
            wb_rels,
            "Relationship",
            Id="rId2",
            Type=f"{REL}/styles",
            Target="styles.xml",
        )

        root_rels = E.Element("Relationships", xmlns=PKG_REL)
        E.SubElement(
            root_rels,
            "Relationship",
            Id="rId1",
            Type=f"{REL}/officeDocument",
            Target="xl/workbook.xml",
        )

        extra_files = {}
        if chart_specs:
            E.SubElement(
                types,
                "Override",
                PartName="/xl/drawings/drawing1.xml",
                ContentType="application/vnd.openxmlformats-officedocument.drawing+xml",
            )
            sheet_rels = E.Element("Relationships", xmlns=PKG_REL)
            E.SubElement(
                sheet_rels,
                "Relationship",
                Id="rId1",
                Type=f"{REL}/drawing",
                Target="../drawings/drawing1.xml",
            )
            extra_files["xl/worksheets/_rels/sheet1.xml.rels"] = E.tostring(
                sheet_rels, encoding="utf-8", xml_declaration=True
            )
            drawing_rels = E.Element("Relationships", xmlns=PKG_REL)
            for idx, spec in enumerate(chart_specs, 1):
                chart_path = f"xl/charts/chart{idx}.xml"
                E.SubElement(
                    types,
                    "Override",
                    PartName=f"/{chart_path}",
                    ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml",
                )
                E.SubElement(
                    drawing_rels,
                    "Relationship",
                    Id=f"rId{idx}",
                    Type=f"{REL}/chart",
                    Target=f"../charts/chart{idx}.xml",
                )
                extra_files[chart_path] = _bar_chart_xml(
                    spec["title"],
                    "Báo cáo",
                    spec["start_row"],
                    spec["end_row"],
                    bar_dir=spec["bar_dir"],
                    color_hex=spec["color"],
                )
            extra_files["xl/drawings/drawing1.xml"] = _drawing_xml(chart_specs)
            extra_files["xl/drawings/_rels/drawing1.xml.rels"] = E.tostring(
                drawing_rels, encoding="utf-8", xml_declaration=True
            )

        bo_dem = io.BytesIO()
        with ZipFile(bo_dem, "w", ZIP_DEFLATED) as z:
            z.writestr(
                "[Content_Types].xml",
                E.tostring(types, encoding="utf-8", xml_declaration=True),
            )
            z.writestr(
                "_rels/.rels",
                E.tostring(root_rels, encoding="utf-8", xml_declaration=True),
            )
            z.writestr(
                "xl/workbook.xml",
                E.tostring(book, encoding="utf-8", xml_declaration=True),
            )
            z.writestr(
                "xl/_rels/workbook.xml.rels",
                E.tostring(wb_rels, encoding="utf-8", xml_declaration=True),
            )
            z.writestr("xl/styles.xml", _styles_xml())
            z.writestr(
                "xl/worksheets/sheet1.xml",
                E.tostring(trang_tinh, encoding="utf-8", xml_declaration=True),
            )
            for path, content in extra_files.items():
                z.writestr(path, content)
        return bo_dem.getvalue()
