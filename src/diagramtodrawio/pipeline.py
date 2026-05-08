from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from .models import DiagramGraph, Edge, Label, Node

try:
    import pytesseract
except Exception:  # runtime fallback for missing dependency env
    pytesseract = None


def _ensure_dir(path: Optional[str]) -> None:
    if path:
        os.makedirs(path, exist_ok=True)


def preprocess_image(image: np.ndarray, mode: str = "adaptive") -> Dict[str, np.ndarray]:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    denoise = cv2.bilateralFilter(gray, 7, 75, 75)

    if mode == "otsu":
        _, binary = cv2.threshold(denoise, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    else:
        binary = cv2.adaptiveThreshold(
            denoise,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            31,
            2,
        )

    kernel = np.ones((2, 2), np.uint8)
    morph = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=1)

    return {"gray": gray, "binary": binary, "morph": morph}


def extract_nodes(morph: np.ndarray) -> List[Node]:
    contours, _ = cv2.findContours(morph, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    nodes: List[Node] = []

    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        area = w * h
        if area < 800:
            continue
        aspect = w / max(h, 1)
        kind = "component"
        if 0.6 < aspect < 1.4:
            kind = "block"
        node_id = f"n_{uuid.uuid4().hex[:8]}"
        nodes.append(Node(id=node_id, kind=kind, bbox=(x, y, w, h), confidence=0.75))

    return sorted(nodes, key=lambda n: (n.bbox[1], n.bbox[0]))


def extract_lines(morph: np.ndarray) -> List[Tuple[Tuple[int, int], Tuple[int, int]]]:
    lines = cv2.HoughLinesP(morph, 1, np.pi / 180, threshold=60, minLineLength=20, maxLineGap=8)
    if lines is None:
        return []
    out = []
    for l in lines[:, 0, :]:
        x1, y1, x2, y2 = map(int, l)
        out.append(((x1, y1), (x2, y2)))
    return out


def run_ocr(gray: np.ndarray) -> List[Label]:
    if pytesseract is None:
        return []

    data = pytesseract.image_to_data(gray, output_type=pytesseract.Output.DICT)
    labels: List[Label] = []
    for i in range(len(data["text"])):
        text = (data["text"][i] or "").strip()
        conf_str = data["conf"][i]
        if not text:
            continue
        try:
            conf = float(conf_str) / 100.0
        except Exception:
            conf = 0.5
        if conf < 0.35:
            continue
        x, y, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
        labels.append(Label(text=text, bbox=(x, y, w, h), confidence=conf))
    return labels


def _center(bbox: Tuple[int, int, int, int]) -> Tuple[float, float]:
    x, y, w, h = bbox
    return x + w / 2.0, y + h / 2.0


def _dist(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    return float(np.hypot(a[0] - b[0], a[1] - b[1]))


def attach_labels_to_nodes(nodes: List[Node], labels: List[Label]) -> List[str]:
    warnings: List[str] = []
    for label in labels:
        lc = _center(label.bbox)
        best = None
        best_d = 1e18
        for node in nodes:
            d = _dist(lc, _center(node.bbox))
            if d < best_d:
                best_d = d
                best = node
        if best is not None and best_d < 120:
            if best.label:
                best.label = f"{best.label} {label.text}"
            else:
                best.label = label.text
        else:
            warnings.append(f"Unattached label: '{label.text}'")
    return warnings


def build_edges(nodes: List[Node], line_segments: List[Tuple[Tuple[int, int], Tuple[int, int]]]) -> List[Edge]:
    if len(nodes) < 2:
        return []

    node_centers = {node.id: _center(node.bbox) for node in nodes}
    edges: List[Edge] = []

    for p1, p2 in line_segments:
        nearest = sorted(
            nodes,
            key=lambda n: min(_dist(node_centers[n.id], p1), _dist(node_centers[n.id], p2)),
        )
        if len(nearest) < 2:
            continue
        s, t = nearest[0], nearest[1]
        if s.id == t.id:
            continue
        eid = f"e_{uuid.uuid4().hex[:8]}"
        edges.append(
            Edge(
                id=eid,
                source=s.id,
                target=t.id,
                points=[(float(p1[0]), float(p1[1])), (float(p2[0]), float(p2[1]))],
                confidence=0.6,
            )
        )

    unique = {}
    for e in edges:
        k = tuple(sorted((e.source, e.target)))
        if k not in unique:
            unique[k] = e
    return list(unique.values())


def convert_image_to_graph(
    input_path: str,
    diagram_type: str = "auto",
    binarize: str = "adaptive",
    debug_dir: Optional[str] = None,
) -> Tuple[DiagramGraph, List[str], Dict[str, str]]:
    _ensure_dir(debug_dir)

    image = cv2.imread(input_path)
    if image is None:
        raise ValueError(f"Failed to read image: {input_path}")

    stages = preprocess_image(image, mode=binarize)

    if debug_dir:
        cv2.imwrite(os.path.join(debug_dir, "01_gray.png"), stages["gray"])
        cv2.imwrite(os.path.join(debug_dir, "02_binary.png"), stages["binary"])
        cv2.imwrite(os.path.join(debug_dir, "03_morph.png"), stages["morph"])

    nodes = extract_nodes(stages["morph"])
    lines = extract_lines(stages["morph"])
    labels = run_ocr(stages["gray"])
    warnings = attach_labels_to_nodes(nodes, labels)
    edges = build_edges(nodes, lines)

    h, w = stages["gray"].shape[:2]
    graph = DiagramGraph(
        width=w,
        height=h,
        nodes=nodes,
        edges=edges,
        labels=labels,
        metadata={"diagram_type": diagram_type, "binarize": binarize},
    )
    metrics = {
        "nodes": str(len(nodes)),
        "edges": str(len(edges)),
        "labels": str(len(labels)),
        "lines_detected": str(len(lines)),
    }
    return graph, warnings, metrics


def write_report(path: str, warnings: List[str], metrics: Dict[str, str]) -> None:
    payload = {"warnings": warnings, "metrics": metrics}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
