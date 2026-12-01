"""Create a current-development review copy from a supplied Draw.io class diagram."""

import argparse
import re
import struct
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from html import escape, unescape
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.models.schema import metadata  # noqa: E402

DEFAULT_OUTPUT = ROOT / "docs" / "srs-review" / "SRS-review-ClassDiagram.drawio"
DEVELOPMENT_REVISION = "20261102_0006"


def read_drawio_xml(path):
    content = path.read_bytes()
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        offset = 8
        while offset < len(content):
            length = struct.unpack(">I", content[offset : offset + 4])[0]
            chunk_type = content[offset + 4 : offset + 8]
            chunk = content[offset + 8 : offset + 8 + length]
            offset += 12 + length
            if chunk_type == b"tEXt" and chunk.startswith(b"mxfile\x00"):
                return ET.fromstring(unquote(chunk.split(b"\x00", 1)[1].decode("latin-1")))
        raise ValueError(f"No embedded Draw.io mxfile found in PNG: {path}")
    return ET.fromstring(content.decode("utf-8-sig"))


def direct_children(root, parent_id):
    return [cell for cell in root.findall("mxCell") if cell.get("parent") == parent_id]


def class_groups(root):
    groups = {}
    child_groups = {}
    for cell in root.findall("mxCell"):
        if not cell.get("style", "").startswith("group;"):
            continue
        children = direct_children(root, cell.get("id"))
        if len(children) < 2:
            raise ValueError(f"Expected title and attributes in class {cell.get('id')}")
        title = re.sub(r"<[^>]*>", "", unescape(children[0].get("value", ""))).strip()
        groups[title] = cell
        child_groups.update({child.get("id"): cell.get("id") for child in children})
    return groups, child_groups


def entity_for_cell(cell_id, groups, child_groups):
    group_id = cell_id if cell_id in {cell.get("id") for cell in groups.values()} else child_groups.get(cell_id)
    return next((name for name, cell in groups.items() if cell.get("id") == group_id), None)


def fk_pairs():
    pairs = defaultdict(list)
    for table in metadata.tables.values():
        for constraint in table.foreign_key_constraints:
            target = constraint.elements[0].column.table.name
            pairs[tuple(sorted((table.name, target)))].append(
                (table.name, target, constraint, sorted(column.name for column in constraint.columns))
            )
    for constraints in pairs.values():
        constraints.sort(key=lambda item: item[2].name or "")
    return pairs


def set_style_value(style, key, value):
    parts = [part for part in style.split(";") if part]
    for index, part in enumerate(parts):
        if part.split("=", 1)[0] == key:
            parts[index] = f"{key}={value}"
            break
    else:
        parts.append(f"{key}={value}")
    return ";".join(parts) + ";"


def update_class_fields(root, groups):
    total_fields = 0
    for name, group in groups.items():
        table = metadata.tables["dbo." + name]
        children = direct_children(root, group.get("id"))
        _, attributes_cell = children[:2]
        operations_cell = children[2] if len(children) > 2 else None
        attribute_geometry = attributes_cell.find("mxGeometry")
        group_geometry = group.find("mxGeometry")
        operations_geometry = operations_cell.find("mxGeometry") if operations_cell is not None else None
        if attribute_geometry is None or group_geometry is None or (
            operations_cell is not None and operations_geometry is None
        ):
            raise ValueError(f"Missing layout geometry in class {name}")

        original_count = max(1, attributes_cell.get("value", "").count("<div") + 1)
        old_attribute_height = float(attribute_geometry.get("height", "0"))
        line_height = old_attribute_height / original_count
        new_attribute_height = max(old_attribute_height, line_height * len(table.columns))
        attribute_geometry.set("height", str(new_attribute_height))

        foreign_key_columns = {
            column_name
            for constraint in table.foreign_key_constraints
            for column_name in constraint.columns
        }
        lines = []
        for column in table.columns:
            markers = []
            if column.primary_key:
                markers.append("PK")
            if column.name in foreign_key_columns:
                markers.append("FK")
            field_name = column.name + ("?" if column.nullable else "")
            if markers:
                field_name += " {" + ", ".join(markers) + "}"
            lines.append("- " + escape(field_name))
        attributes_cell.set(
            "value",
            "&nbsp;<div>".join(line + "&nbsp;" for line in lines),
        )

        height_delta = new_attribute_height - old_attribute_height
        group_geometry.set(
            "height",
            str(float(group_geometry.get("height", "0")) + height_delta),
        )
        if operations_cell is not None:
            operations_cell.set("value", "service layer")
            operations_geometry.set(
                "y",
                str(float(operations_geometry.get("y", "0")) + height_delta),
            )
        total_fields += len(table.columns)
    return total_fields


def update_associations(root, groups, child_groups):
    expected = fk_pairs()
    existing = defaultdict(list)
    unmapped = []
    orphan_legacy_operations = set()
    for edge in root.findall("mxCell"):
        if edge.get("edge") != "1":
            continue
        source = entity_for_cell(edge.get("source"), groups, child_groups)
        target = entity_for_cell(edge.get("target"), groups, child_groups)
        if source is None or target is None:
            unmapped.append(edge)
            for endpoint in (edge.get("source"), edge.get("target")):
                endpoint_cell = next(
                    (cell for cell in root.findall("mxCell") if cell.get("id") == endpoint),
                    None,
                )
                if (
                    endpoint_cell is not None
                    and endpoint_cell.get("parent") == edge.get("parent")
                    and endpoint_cell.get("value", "").lstrip().startswith("+ ")
                ):
                    orphan_legacy_operations.add(endpoint_cell)
            continue
        pair = tuple(sorted((source, target)))
        if pair not in expected:
            raise ValueError(f"Diagram contains an association absent from current metadata: {source}, {target}")
        existing[pair].append(edge)

    additions = []
    for pair, constraints in expected.items():
        edges = existing.get(pair, [])
        if len(edges) > len(constraints):
            raise ValueError(f"Diagram has extra associations for {pair}")
        for edge, (_, _, _, columns) in zip(edges, constraints):
            edge.set("value", " + ".join(columns))
            edge.set(
                "style",
                set_style_value(set_style_value(edge.get("style", ""), "fontSize", "10"), "labelBackgroundColor", "#ffffff"),
            )
        for table_name, target_name, constraint, columns in constraints[len(edges) :]:
            label = " + ".join(columns)
            additions.append(
                ET.Element(
                    "mxCell",
                    {
                        "id": f"srs-review-fk-{len(additions) + 1}",
                        "edge": "1",
                        "parent": edges[0].get("parent") if edges else next(iter(groups.values())).get("parent", "1"),
                        "source": groups[table_name].get("id"),
                        "target": groups[target_name].get("id"),
                        "value": label,
                        "style": (
                            "edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;"
                            "strokeColor=#53667D;strokeWidth=1.4;jettySize=24;"
                            "startArrow=none;endArrow=none;orthogonalLoop=1;"
                            "exitPerimeter=1;entryPerimeter=1;fontSize=10;"
                            "labelBackgroundColor=#ffffff;"
                        ),
                    },
                )
            )
            ET.SubElement(additions[-1], "mxGeometry", {"relative": "1", "as": "geometry"})

    layer_id = next(iter(groups.values())).get("parent", "1")
    note = ET.Element(
        "mxCell",
        {
            "id": "srs-review-class-diagram-note",
            "value": (
                f"Development revision {DEVELOPMENT_REVISION} | 29 entities | 159 fields | 51 FK constraints"
                "<div>[PK] primary key; [FK] foreign key; ? nullable. The methods compartment is marked "
                "service layer because business operations are implemented in backend/app/services, not ORM entities.</div>"
            ),
            "style": (
                "rounded=1;whiteSpace=wrap;html=1;fillColor=#F2F7FC;"
                "strokeColor=#9AB3C8;align=left;verticalAlign=middle;"
                "spacing=8;fontSize=12;"
            ),
            "vertex": "1",
            "parent": layer_id,
        },
    )
    bounds = [
        group.find("mxGeometry")
        for group in groups.values()
        if group.find("mxGeometry") is not None
    ]
    note_x = min(float(geometry.get("x", "0")) for geometry in bounds)
    note_y = min(float(geometry.get("y", "0")) for geometry in bounds) - 105
    ET.SubElement(
        note,
        "mxGeometry",
        {"x": str(note_x), "y": str(note_y), "width": "1100", "height": "78", "as": "geometry"},
    )

    first_group_index = next(
        index for index, cell in enumerate(root.findall("mxCell")) if cell.get("id") == next(iter(groups.values())).get("id")
    )
    for offset, edge in enumerate(additions):
        root.insert(first_group_index + offset, edge)
    root.append(note)

    for edge in unmapped:
        root.remove(edge)
    remaining_edges = [
        edge for edge in root.findall("mxCell") if edge.get("edge") == "1"
    ]
    for operation in orphan_legacy_operations:
        if not any(
            operation.get("id") in (edge.get("source"), edge.get("target"))
            for edge in remaining_edges
        ):
            root.remove(operation)

    represented = sum(len(edges) for edges in existing.values()) + len(additions)
    if represented != sum(len(items) for items in expected.values()):
        raise ValueError("Not every current FK constraint is represented exactly once")
    return represented, len(additions), len(unmapped)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="User-provided PNG or editable Draw.io XML")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing the output file")
    args = parser.parse_args()

    if args.output.exists() and not args.overwrite:
        raise FileExistsError(f"Output already exists; pass --overwrite to replace it: {args.output}")

    mxfile = read_drawio_xml(args.source)
    diagrams = mxfile.findall("diagram")
    if len(diagrams) != 1:
        raise ValueError(f"Expected one source diagram, found {len(diagrams)}")
    graph_root = diagrams[0].find("mxGraphModel/root")
    if graph_root is None:
        raise ValueError("Source diagram has no mxGraphModel/root")

    groups, child_groups = class_groups(graph_root)
    expected_names = {table.name for table in metadata.tables.values()}
    if set(groups) != expected_names:
        raise ValueError(
            f"Diagram classes do not match current entities; "
            f"missing={sorted(expected_names - set(groups))}, extra={sorted(set(groups) - expected_names)}"
        )

    field_count = update_class_fields(graph_root, groups)
    if field_count != sum(len(table.columns) for table in metadata.tables.values()):
        raise ValueError("Updated attribute count does not match ORM metadata")
    fk_count, added_edges, unmapped_edges = update_associations(graph_root, groups, child_groups)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(ET.tostring(mxfile, encoding="utf-8", xml_declaration=True))
    output_display = str(args.output).encode("ascii", "backslashreplace").decode("ascii")
    source_display = str(args.source).encode("ascii", "backslashreplace").decode("ascii")
    print(
        f"Created {output_display} from {source_display}: "
        f"{len(groups)} classes, {field_count} fields, {fk_count} FK associations "
        f"({added_edges} added; {unmapped_edges} obsolete legacy connectors removed)."
    )


if __name__ == "__main__":
    main()
