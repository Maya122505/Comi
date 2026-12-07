import io
from xml.etree import ElementTree as E
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from backend.app.quan_tri_vien.duyet_de_xuat import tap_tin_excel as moderation_xlsx
from backend.app.quan_tri_vien.duyet_de_xuat.dinh_tuyen import (
    Approval,
    _approval_payload,
    _validate_tools,
)


def _sample_workbook(legacy=False):
    sheets = {name: [headers] for name, headers in moderation_xlsx.HEADERS.items()}
    if legacy:
        sheets["Đề xuất"][0] = moderation_xlsx.HEADERS["Đề xuất"][:-5]
    sheets["Đề xuất"].append(
        ["42", "DUYET", "", "Canh rau", "CHAY", "CANH", "TRUA", "Nấu chín", "", "Admin"]
    )
    return moderation_xlsx.TapTinDuyetDeXuat.tao_so_excel(sheets)


def _replace_sheet(data, path, transform):
    source = ZipFile(io.BytesIO(data))
    output = io.BytesIO()
    with source, ZipFile(output, "w", ZIP_DEFLATED) as target:
        for item in source.infolist():
            contents = source.read(item.filename)
            if item.filename == path:
                root = E.fromstring(contents)
                transform(root)
                contents = E.tostring(root, encoding="utf-8", xml_declaration=True)
            target.writestr(item.filename, contents)
    return output.getvalue()


def test_exported_workbook_round_trips_import_sheets():
    parsed = moderation_xlsx.TapTinDuyetDeXuat.doc_tep_tai_len(_sample_workbook())
    assert parsed["Đề xuất"] == [
        {
            "Mã đề xuất": "42",
            "Quyết định (DUYET/BO_QUA/TU_CHOI)": "DUYET",
            "Lý do từ chối": "",
            "Tên món": "Canh rau",
            "Chay/mặn (CHAY/MAN)": "CHAY",
            "Loại món (mã)": "CANH",
            "Bữa ăn (SANG,TRUA,TOI)": "TRUA",
            "Cách chế biến": "Nấu chín",
            "Ảnh URL": "",
            "Người gửi": "Admin",
            "Mô tả": "",
            "Chuẩn bị (phút)": "",
            "Nấu (phút)": "",
            "Độ khó": "",
            "Mẹo nấu": "",
        }
    ]
    assert parsed["Nguyên liệu nguồn"] == []


def test_legacy_workbook_headers_still_import():
    parsed = moderation_xlsx.TapTinDuyetDeXuat.doc_tep_tai_len(_sample_workbook(legacy=True))
    assert parsed["Đề xuất"][0]["Cách chế biến"] == "Nấu chín"
    assert "Mô tả" not in parsed["Đề xuất"][0]


def test_export_pending_includes_source_and_normalized_catalog_mappings():
    rows = [{"maDeXuat": 42, "nguoiGui": "Lan"}]
    details = {
        42: {
            "tenMon": "Canh rau",
            "loaiChayMan": "CHAY",
            "loaiMon": "CANH",
            "buaAn": ["TRUA"],
            "huongDanCheBien": "Nấu chín",
            "moTaNgan": "Canh [rau]",
            "thoiGianChuanBi": 0,
            "thoiGianNau": 10,
            "ingredients": [
                {
                    "soDong": 1,
                    "tenNguyenLieuDeXuat": "Rau",
                    "soLuong": "2",
                    "donViDeXuat": "kg",
                    "maNguyenLieuGoiY": "NL15",
                    "maDonViGoiY": 3,
                }
            ],
            "dungCu": [7],
            "dungCuMoi": ["Chảo"],
        }
    }
    options = {
        "ingredients": [
            {
                "maNguyenLieu": "NL15",
                "tenNguyenLieu": "Rau",
                "units": [{"maDonVi": 3, "kyHieu": "kg"}],
            }
        ],
        "tools": [{"maDungCu": 7, "tenDungCu": "Nồi"}, {"maDungCu": 9, "tenDungCu": "Chảo"}],
    }
    parsed = moderation_xlsx.TapTinDuyetDeXuat.doc_tep_tai_len(
        moderation_xlsx.TapTinDuyetDeXuat.xuat_cho_duyet(rows, details, options)
    )
    assert parsed["Nguyên liệu nguồn"][0]["Mã nguyên liệu chuẩn"] == "Rau [NL15]"
    assert parsed["Công thức chuẩn"][0]["Mã đơn vị"] == "kg [3]"
    assert parsed["Dụng cụ"][0]["Mã dụng cụ trong kho"] == "7"
    assert parsed["Dụng cụ"][1]["Mã dụng cụ trong kho"] == "9"
    assert parsed["Đề xuất"][0]["Quyết định (DUYET/BO_QUA/TU_CHOI)"] == "BO_QUA"
    assert parsed["Đề xuất"][0]["Lý do từ chối"] == ""
    assert parsed["Đề xuất"][0]["Mô tả"] == "Canh [rau]"
    assert parsed["Đề xuất"][0]["Chuẩn bị (phút)"] == "0"
    assert parsed["Đề xuất"][0]["Nấu (phút)"] == "10"
    payload = _approval_payload(
        parsed["Đề xuất"][0],
        parsed["Nguyên liệu nguồn"],
        parsed["Công thức chuẩn"],
        parsed["Dụng cụ"],
    )
    assert payload["ingredients"][0]["maNguyenLieu"] == "NL15"
    assert payload["ingredients"][0]["maDonVi"] == 3


def test_export_unmatched_defaults_to_bo_qua_and_fuzzy_matches():
    rows = [
        {"maDeXuat": 10, "nguoiGui": "An"},
        {"maDeXuat": 11, "nguoiGui": "Bình"},
    ]
    details = {
        10: {
            "tenMon": "Thịt kho",
            "loaiChayMan": "MAN",
            "loaiMon": "KHO",
            "buaAn": ["TRUA"],
            "huongDanCheBien": "Kho",
            "ingredients": [
                {
                    "soDong": 1,
                    "tenNguyenLieuDeXuat": "thit ba chi",
                    "soLuong": "200",
                    "donViDeXuat": "g",
                    "maNguyenLieuGoiY": None,
                    "maDonViGoiY": None,
                }
            ],
            "dungCu": [],
            "dungCuMoi": [],
        },
        11: {
            "tenMon": "Món lạ",
            "loaiChayMan": "CHAY",
            "loaiMon": "XAO",
            "buaAn": ["TOI"],
            "huongDanCheBien": "Xào",
            "ingredients": [
                {
                    "soDong": 1,
                    "tenNguyenLieuDeXuat": "Gia vị bí mật xyz",
                    "soLuong": "10",
                    "donViDeXuat": "g",
                    "maNguyenLieuGoiY": None,
                    "maDonViGoiY": None,
                }
            ],
            "dungCu": [],
            "dungCuMoi": [],
        },
    }
    options = {
        "ingredients": [
            {
                "maNguyenLieu": "NL12",
                "tenNguyenLieu": "Thịt ba chỉ",
                "units": [{"maDonVi": 1, "kyHieu": "g"}],
            }
        ],
        "tools": [],
    }
    parsed = moderation_xlsx.TapTinDuyetDeXuat.doc_tep_tai_len(
        moderation_xlsx.TapTinDuyetDeXuat.xuat_cho_duyet(rows, details, options)
    )
    assert parsed["Đề xuất"][0]["Quyết định (DUYET/BO_QUA/TU_CHOI)"] == "BO_QUA"
    assert parsed["Nguyên liệu nguồn"][0]["Mã nguyên liệu chuẩn"] == "Thịt ba chỉ [NL12]"
    assert parsed["Đề xuất"][1]["Quyết định (DUYET/BO_QUA/TU_CHOI)"] == "BO_QUA"
    assert parsed["Nguyên liệu nguồn"][1]["Mã nguyên liệu chuẩn"] == ""


def test_import_rejects_formula_cells():

    def add_formula(root):
        cell = root.find(".//{*}c[@r='B2']")
        cell.attrib.pop("t")
        E.SubElement(
            cell, "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}f"
        ).text = "1+1"
        E.SubElement(
            cell, "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v"
        ).text = "2"

    data = _replace_sheet(_sample_workbook(), "xl/worksheets/sheet1.xml", add_formula)
    with pytest.raises(moderation_xlsx.WorkbookError, match="Không dùng công thức"):
        moderation_xlsx.TapTinDuyetDeXuat.doc_tep_tai_len(data)


def test_import_rejects_invalid_archive_and_missing_header():
    with pytest.raises(moderation_xlsx.WorkbookError, match="Không đọc được"):
        moderation_xlsx.TapTinDuyetDeXuat.doc_tep_tai_len(b"not an xlsx")

    def remove_header(root):
        cell = root.find(".//{*}c[@r='A1']")
        cell.find(".//{*}t").text = "Khác"

    data = _replace_sheet(_sample_workbook(), "xl/worksheets/sheet1.xml", remove_header)
    with pytest.raises(moderation_xlsx.WorkbookError, match="thiếu tiêu đề"):
        moderation_xlsx.TapTinDuyetDeXuat.doc_tep_tai_len(data)


def test_approval_payload_preserves_source_tools_and_maps_proposed_tools():
    proposal = {
        "Tên món": "Canh rau",
        "Chay/mặn (CHAY/MAN)": "CHAY",
        "Loại món (mã)": "CANH",
        "Bữa ăn (SANG,TRUA,TOI)": "TRUA",
        "Cách chế biến": "Nấu chín",
        "Ảnh URL": "",
    }
    source = [{"Dòng nguồn": "1", "Mã nguyên liệu chuẩn": "NL15"}]
    recipe = [{"Mã nguyên liệu": "NL15", "Lượng cuối": "2", "Mã đơn vị": "3"}]
    tools = [
        {
            "Loại nguồn (DANH_MUC/MOI)": "DANH_MUC",
            "Dữ liệu nguồn": "7",
            "Mã dụng cụ trong kho": "7",
            "Tên dụng cụ nguồn": "Nồi",
        },
        {
            "Loại nguồn (DANH_MUC/MOI)": "MOI",
            "Dữ liệu nguồn": "Chảo",
            "Mã dụng cụ trong kho": "9",
            "Tên dụng cụ nguồn": "Chảo",
        },
    ]
    detail = {"dungCu": [7], "dungCuMoi": ["Chảo"]}
    _validate_tools(detail, tools)
    validated = Approval.model_validate(_approval_payload(proposal, source, recipe, tools))
    assert validated.mapping[0].soDong == 1
    assert validated.mapping[0].maNguyenLieu == "NL15"
    assert validated.dungCu == [7, 9]
    assert validated.toolMapping == {"Chảo": 9}
