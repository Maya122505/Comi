"""Export an editable Draw.io class diagram from current ORM metadata/services."""

import ast
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.models.schema import metadata  # noqa: E402

OUTPUT = ROOT / "docs" / "ĐATN-ClassDiagram.drawio"
SCHEMA_DOC = ROOT / "docs" / "database-design.md"
ENTITY_PAGES = [
    (
        "01 Tài khoản và hồ sơ",
        [
            "TaiKhoan",
            "PhienDangNhap",
            "HoSoAnUong",
            "NgayAnChay",
            "HoSoDungCu",
            "NguyenLieuCanTranh",
        ],
        ["DungCu", "NguyenLieu"],
    ),
    (
        "02 Món ăn và danh mục",
        [
            "MonAn",
            "PhienBanMon",
            "BuaPhuHop",
            "MonDungCu",
            "CongThucNguyenLieu",
            "NguyenLieu",
            "NhomNguyenLieu",
            "DonVi",
            "NguyenLieuDonVi",
            "DungCu",
            "YeuThich",
        ],
        ["TaiKhoan"],
    ),
    (
        "03 Đề xuất và duyệt món",
        ["DeXuatMon", "DeXuatBua", "DeXuatDungCu", "DeXuatThanhPhan", "ThongBao"],
        ["TaiKhoan", "MonAn", "PhienBanMon", "NguyenLieu", "NguyenLieuDonVi", "DungCu", "DonVi"],
    ),
    (
        "04 Lập thực đơn",
        ["ThucDon", "BuaAn", "MonTrongBua", "NguyenLieuKeHoach"],
        ["TaiKhoan", "PhienBanMon", "NguyenLieu", "DonVi"],
    ),
    (
        "05 Đi chợ",
        ["DotMua", "BuaTrongDot", "NguyenLieuDot"],
        ["ThucDon", "BuaAn", "NguyenLieu", "DonVi"],
    ),
]
SERVICE_PAGES = [
    (
        "06 Dịch vụ: tài khoản, kế hoạch",
        ["auth", "profile", "planning", "menus", "shopping", "statistics"],
    ),
    (
        "07 Dịch vụ: danh mục, đề xuất, báo cáo",
        [
            "db_integrity",
            "dish_catalog",
            "ingredient_catalog",
            "moderation",
            "proposals",
            "student_catalog",
            "system_reports",
            "report_xlsx",
        ],
    ),
]
SOURCE_MAP = json.loads(
    Path(__file__).with_name("ban_do_ma_nguon.json").read_text(encoding="utf-8")
)


def cell(parent, identity, value="", style="", vertex=False, edge=False):
    attrs = {"id": identity, "value": value, "style": style}
    if vertex:
        attrs.update({"vertex": "1", "parent": "1"})
    if edge:
        attrs.update({"edge": "1", "parent": "1"})
    return ET.SubElement(parent, "mxCell", attrs)


def point(parent, x, y):
    ET.SubElement(parent, "mxPoint", {"x": str(x), "y": str(y)})


def geometry(parent, x, y, width, height, relative=False):
    return ET.SubElement(
        parent,
        "mxGeometry",
        {
            "x": str(x),
            "y": str(y),
            "width": str(width),
            "height": str(height),
            "as": "geometry",
            **({"relative": "1"} if relative else {}),
        },
    )


def add_box(root, identity, title, body, x, y, width, height, fill="#ffffff", header="#dbeafe"):
    value = (
        f'<div style="font-family:Arial,sans-serif;border:1px solid #7890aa;'
        f'border-radius:8px;overflow:hidden;background:{fill}">'
        f'<div style="font-weight:bold;font-size:15px;background:{header};'
        f'padding:9px 10px;border-bottom:1px solid #7890aa">{title}</div>'
        f'<div style="padding:8px 10px;font-size:12px;line-height:1.55">{body}</div></div>'
    )
    box = cell(
        root,
        identity,
        value,
        "rounded=0;whiteSpace=wrap;html=1;strokeColor=none;fillColor=none;spacing=0;",
        vertex=True,
    )
    geometry(box, x, y, width, height)
    return box


def new_page(mxfile, identity, name, width=1600, height=1100):
    diagram = ET.SubElement(mxfile, "diagram", {"id": identity, "name": name})
    model = ET.SubElement(
        diagram,
        "mxGraphModel",
        {
            "dx": "1600",
            "dy": "1000",
            "grid": "1",
            "gridSize": "10",
            "guides": "1",
            "tooltips": "1",
            "connect": "1",
            "arrows": "1",
            "fold": "1",
            "page": "1",
            "pageScale": "1",
            "pageWidth": str(width),
            "pageHeight": str(height),
            "math": "0",
            "shadow": "0",
        },
    )
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", {"id": "0"})
    ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})
    return root


def add_title(root, title, subtitle, width):
    add_box(
        root,
        "page-title",
        title,
        subtitle,
        40,
        24,
        width - 80,
        78,
        fill="#eff6ff",
        header="#bfdbfe",
    )


def clean_type(column):
    return str(column.type).replace("NUMERIC", "DECIMAL")


def entity_html(table, primary=False):
    rows = []
    columns = (
        table.columns if primary else [column for column in table.columns if column.primary_key]
    )
    for column in columns:
        markers = []
        if column.primary_key:
            markers.append("PK")
        if column.foreign_keys:
            markers.append("FK")
        if column.nullable:
            markers.append("NULL")
        suffix = f" <span style='color:#64748b'>[{', '.join(markers)}]</span>" if markers else ""
        rows.append(f"- {column.name}: {clean_type(column)}{suffix}")
    if not primary:
        rows.insert(0, "<i>Tham chiếu; xem trang nghiệp vụ sở hữu lớp</i>")
    return "<br>".join(rows)


def node_height(text, line_height=19, base=58, minimum=100):
    lines = text.count("<br>") + 1
    return max(minimum, base + lines * line_height)


def add_fk_edges(root, tables, nodes, prefix):
    index = 0
    for table in tables:
        for constraint in sorted(table.foreign_key_constraints, key=lambda fk: fk.name or ""):
            target_names = {element.column.table.name for element in constraint.elements}
            if len(target_names) != 1:
                continue
            target_name = next(iter(target_names))
            if table.name not in nodes or target_name not in nodes:
                continue
            refs = ", ".join(
                f"{element.parent.name} → {element.column.name}" for element in constraint.elements
            )
            edge = cell(
                root,
                f"{prefix}-fk-{index}",
                f"FK: {refs}",
                "edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;"
                "html=1;strokeColor=#64748b;strokeWidth=1.2;endArrow=open;endFill=0;"
                "fontSize=10;fontColor=#475569;labelBackgroundColor=#ffffff;",
                edge=True,
            )
            edge.set("source", nodes[table.name])
            edge.set("target", nodes[target_name])
            geometry(edge, 0, 0, 0, 0, relative=True)
            index += 1


def add_entity_page(mxfile, page_index, page_spec):
    name, primary_names, reference_names = page_spec
    tables = {table.name: table for table in metadata.tables.values()}
    visible_names = list(dict.fromkeys(primary_names + reference_names))
    missing = set(visible_names) - tables.keys()
    if missing:
        raise ValueError(f"{name}: unknown ORM classes: {sorted(missing)}")
    root = new_page(mxfile, f"page-{page_index}", name)
    title = name.split(" ", 1)[1]
    add_title(
        root,
        title,
        "Lớp thực thể theo SQLAlchemy metadata hiện hành. Đường nối có nhãn FK; "
        "lớp màu xám là tham chiếu rút gọn từ trang nghiệp vụ khác.",
        1600,
    )
    nodes = {}
    col_count = 2 if len(visible_names) <= 8 else 3
    col_width = 440
    gap = 48
    left = 44
    columns = [[] for _ in range(col_count)]
    for position, table_name in enumerate(visible_names):
        columns[position % col_count].append(table_name)
    for col_index, names in enumerate(columns):
        y = 128
        x = left + col_index * (col_width + gap)
        for table_name in names:
            table = tables[table_name]
            is_primary = table_name in primary_names
            body = entity_html(table, is_primary)
            height = node_height(body, line_height=18, base=58, minimum=104)
            identity = f"page-{page_index}-entity-{table_name}"
            add_box(
                root,
                identity,
                f"<i>«entity»</i> {table_name}"
                if is_primary
                else f"<i>«tham chiếu»</i> {table_name}",
                body,
                x,
                y,
                col_width,
                height,
                fill="#ffffff" if is_primary else "#f8fafc",
                header="#bfdbfe" if is_primary else "#e2e8f0",
            )
            nodes[table_name] = identity
            y += height + 24
    add_fk_edges(root, [tables[name] for name in primary_names], nodes, f"page-{page_index}")
    page_height = (
        max(
            sum(
                node_height(entity_html(tables[name], name in primary_names), 18, 58, 104) + 24
                for name in col
            )
            for col in columns
        )
        + 170
    )
    mxfile.find(f"./diagram[@id='page-{page_index}']/mxGraphModel").set(
        "pageHeight", str(max(1100, page_height))
    )


def service_methods(module):
    source = (ROOT / SOURCE_MAP["services"][module]).read_text(encoding="utf-8")
    tree = ast.parse(source)
    return [
        item.name
        for owner in tree.body
        if isinstance(owner, ast.ClassDef)
        for item in owner.body
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not item.name.startswith("_")
    ]


def add_service_page(mxfile, page_index, spec):
    name, modules = spec
    root = new_page(mxfile, f"page-{page_index}", name, width=1600, height=1300)
    add_title(
        root,
        name.split(" ", 1)[1],
        "Các class dịch vụ và method public đọc từ thư mục vai trò/chức năng. "
        "Các thao tác nghiệp vụ nằm ở service, không gắn giả làm method của entity.",
        1600,
    )
    columns = 3
    col_width = 440
    gap = 48
    left = 44
    stacks = [[] for _ in range(columns)]
    for pos, module in enumerate(modules):
        methods = service_methods(module)
        body = "<br>".join(f"+ {method}(…)" for method in methods) or "<i>Không có hàm public</i>"
        height = node_height(body, line_height=18, base=64, minimum=104)
        col = pos % columns
        y = 128 + sum(item[1] + 24 for item in stacks[col])
        identity = f"page-{page_index}-service-{module}"
        add_box(
            root,
            identity,
            f"<i>«service»</i> {SOURCE_MAP['classes'][module]}",
            body,
            left + col * (col_width + gap),
            y,
            col_width,
            height,
            fill="#ffffff",
            header="#dcfce7",
        )
        stacks[col].append((module, height))
    page_height = max(sum(height + 24 for _, height in stack) for stack in stacks) + 150
    mxfile.find(f"./diagram[@id='page-{page_index}']/mxGraphModel").set(
        "pageHeight", str(max(1100, page_height))
    )


def add_overview(mxfile, entity_count, column_count, fk_count, revision):
    root = new_page(mxfile, "overview", "00 Tổng quan", width=1600, height=1200)
    add_title(
        root,
        "MămPlan — Class Diagram hệ thống hiện hành",
        f"Snapshot Development theo model hiện hành · {entity_count} entity · "
        f"{column_count} thuộc tính · {fk_count} FK · revision {revision}. "
        "Chỉ mô tả hệ thống; không thay đổi Database hoặc nghiệp vụ.",
        1600,
    )
    add_box(
        root,
        "overview-runtime",
        "Kiến trúc runtime",
        "Browser<br>HTML / CSS / JavaScript ES modules"
        "<br><br>↓ HTTP cùng origin<br>FastAPI routers + Pydantic DTO"
        "<br><br>↓ gọi nghiệp vụ<br>Application services"
        "<br><br>↓ SQLAlchemy / pyodbc<br>Microsoft SQL Server Development",
        60,
        140,
        430,
        330,
        fill="#ffffff",
        header="#bfdbfe",
    )
    add_box(
        root,
        "overview-domain",
        "Các miền entity — xem các trang 01 đến 05",
        "01 Tài khoản và hồ sơ: TaiKhoan, PhienDangNhap, HoSoAnUong, ... "
        "<br><br>02 Món ăn và danh mục: MonAn, PhienBanMon, NguyenLieu, DonVi, ... "
        "<br><br>03 Đề xuất và duyệt món: DeXuatMon, DeXuatThanhPhan, ThongBao, ... "
        "<br><br>04 Lập thực đơn: ThucDon, BuaAn, MonTrongBua, NguyenLieuKeHoach "
        "<br><br>05 Đi chợ: DotMua, BuaTrongDot, NguyenLieuDot",
        550,
        140,
        500,
        330,
        fill="#ffffff",
        header="#bfdbfe",
    )
    add_box(
        root,
        "overview-differences",
        "Cập nhật so với sơ đồ gốc",
        "• Thể hiện metadata/model hiện hành, không chép nguyên ảnh cũ."
        "<br>• NguyenLieu có mã nghiệp vụ maNghiepVu (NL…)."
        "<br>• DeXuatMon có clientRequestId và requestPayloadHash cho retry an toàn."
        "<br>• Tóm tắt lượng ở NguyenLieuDot có thể NULL đồng bộ theo thiết kế đã duyệt."
        "<br>• Quan hệ FK phản ánh metadata hiện hành sau cleanup; không khôi phục FK đã bỏ."
        "<br>• Các hành vi đặt trong service modules, không gán method giả cho entity."
        "<br><br>Không bổ sung bảng nghiệp vụ báo cáo; báo cáo là dữ liệu tổng hợp.",
        1110,
        140,
        430,
        330,
        fill="#fffdf5",
        header="#fde68a",
    )
    add_box(
        root,
        "overview-conventions",
        "Quy ước và giới hạn",
        "PK = khóa chính · FK = khóa ngoại · NULL = cho phép NULL."
        "<br>Thực thể tham chiếu màu xám chỉ rút gọn để nối quan hệ giữa các trang."
        "<br>Đường có nhãn FK đi từ lớp chứa FK đến lớp được tham chiếu."
        "<br><br>Source: backend/app/models/schema.py và các delta đang áp dụng; "
        "service signatures đọc từ class trong thư mục vai trò/chức năng."
        "<br><br>Đây là UML domain/application view, không phải ERD vật lý để tạo DB. "
        "Không gồm technical Alembic/sysdiagrams.",
        60,
        520,
        1480,
        250,
        fill="#f8fafc",
        header="#e2e8f0",
    )
    return root


def main():
    if len(metadata.tables) != 29:
        raise ValueError(f"Expected 29 current business entities, found {len(metadata.tables)}")
    entity_names = {table.name for table in metadata.tables.values()}
    page_entities = [name for _, primary, _ in ENTITY_PAGES for name in primary]
    if len(page_entities) != len(set(page_entities)) or set(page_entities) != entity_names:
        raise ValueError("Entity pages must each own exactly one of the current ORM entities")
    fk_count = sum(len(table.foreign_key_constraints) for table in metadata.tables.values())
    column_count = sum(len(table.columns) for table in metadata.tables.values())
    schema_doc = SCHEMA_DOC.read_text(encoding="utf-8")
    match = re.search(r"revision\s+`(\d{8}_\d{4})`", schema_doc)
    revision = match.group(1) if match else "the current documented Development head"

    mxfile = ET.Element(
        "mxfile",
        {
            "host": "app.diagrams.net",
            "modified": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "agent": "MamPlan class diagram exporter",
            "version": "24.7.17",
            "type": "device",
        },
    )
    add_overview(mxfile, len(metadata.tables), column_count, fk_count, revision)
    for page_index, page_spec in enumerate(ENTITY_PAGES, start=1):
        add_entity_page(mxfile, page_index, page_spec)
    for page_index, page_spec in enumerate(SERVICE_PAGES, start=6):
        add_service_page(mxfile, page_index, page_spec)
    ET.indent(mxfile, space="  ")
    OUTPUT.write_bytes(ET.tostring(mxfile, encoding="utf-8", xml_declaration=True))
    print(
        f"Created editable Draw.io diagram ({len(metadata.tables)} entities, "
        f"{column_count} columns, {fk_count} foreign keys, {len(mxfile)} pages)"
    )


if __name__ == "__main__":
    main()
