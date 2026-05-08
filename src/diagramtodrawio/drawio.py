from __future__ import annotations

from typing import Dict, List
from xml.etree import ElementTree as ET

from .models import DiagramGraph, ValidationIssue


STYLE_MAP: Dict[str, str] = {
    "component": "rounded=0;whiteSpace=wrap;html=1;",
    "block": "rounded=1;whiteSpace=wrap;html=1;",
}


def _escape_text(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def graph_to_mxgraphmodel_xml(graph: DiagramGraph) -> str:
    root = ET.Element(
        "mxGraphModel",
        {
            "dx": "1200",
            "dy": "800",
            "grid": "1",
            "gridSize": "10",
            "guides": "1",
            "tooltips": "1",
            "connect": "1",
            "arrows": "1",
            "fold": "1",
            "page": "1",
            "pageScale": "1",
            "pageWidth": str(max(graph.width, 850)),
            "pageHeight": str(max(graph.height, 1100)),
            "math": "0",
            "shadow": "0",
        },
    )
    r = ET.SubElement(root, "root")
    ET.SubElement(r, "mxCell", {"id": "0"})
    ET.SubElement(r, "mxCell", {"id": "1", "parent": "0"})

    for node in graph.nodes:
        x, y, w, h = node.bbox
        val = _escape_text(node.label or node.kind)
        style = STYLE_MAP.get(node.kind, STYLE_MAP["component"])
        cell = ET.SubElement(
            r,
            "mxCell",
            {
                "id": node.id,
                "value": val,
                "style": style,
                "vertex": "1",
                "parent": "1",
            },
        )
        ET.SubElement(
            cell,
            "mxGeometry",
            {"x": str(x), "y": str(y), "width": str(max(w, 40)), "height": str(max(h, 30)), "as": "geometry"},
        )

    for edge in graph.edges:
        cell = ET.SubElement(
            r,
            "mxCell",
            {
                "id": edge.id,
                "value": _escape_text(edge.label or ""),
                "style": "endArrow=classic;html=1;rounded=0;",
                "edge": "1",
                "parent": "1",
                "source": edge.source,
                "target": edge.target,
            },
        )
        g = ET.SubElement(cell, "mxGeometry", {"relative": "1", "as": "geometry"})
        if edge.points:
            arr = ET.SubElement(g, "Array", {"as": "points"})
            for x, y in edge.points:
                ET.SubElement(arr, "mxPoint", {"x": str(x), "y": str(y)})

    return ET.tostring(root, encoding="unicode")


def validate_mxgraphmodel_xml(xml_text: str) -> List[ValidationIssue]:
    issues: List[ValidationIssue] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        return [ValidationIssue(code="xml_parse_error", severity="error", message=str(e))]

    if root.tag != "mxGraphModel":
        issues.append(ValidationIssue(code="wrong_root", severity="error", message="Root element must be mxGraphModel"))
        return issues

    root_elem = root.find("root")
    if root_elem is None:
        issues.append(ValidationIssue(code="missing_root", severity="error", message="Missing <root> element"))
        return issues

    cells = root_elem.findall("mxCell")
    ids = []
    for c in cells:
        cid = c.attrib.get("id")
        if cid is None:
            issues.append(ValidationIssue(code="missing_cell_id", severity="error", message="mxCell without id"))
            continue
        ids.append(cid)

    if "0" not in ids:
        issues.append(ValidationIssue(code="missing_0", severity="error", message="Missing root cell id=0"))
    if "1" not in ids:
        issues.append(ValidationIssue(code="missing_1", severity="error", message="Missing layer cell id=1"))

    if len(ids) != len(set(ids)):
        issues.append(ValidationIssue(code="duplicate_ids", severity="error", message="Duplicate mxCell ids found"))

    id_set = set(ids)
    for c in cells:
        cid = c.attrib.get("id", "")
        is_vertex = c.attrib.get("vertex") == "1"
        is_edge = c.attrib.get("edge") == "1"
        if is_vertex and is_edge:
            issues.append(ValidationIssue(code="vertex_edge_conflict", severity="error", message=f"Cell {cid} marked as both vertex and edge"))
        parent = c.attrib.get("parent")
        if parent and parent not in id_set:
            issues.append(ValidationIssue(code="bad_parent_ref", severity="error", message=f"Cell {cid} parent {parent} not found"))
        if is_edge:
            src = c.attrib.get("source")
            tgt = c.attrib.get("target")
            if not src or not tgt:
                issues.append(ValidationIssue(code="edge_missing_endpoints", severity="warning", message=f"Edge {cid} missing source/target"))

    return issues
