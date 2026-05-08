#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import sys

from src.diagramtodrawio.drawio import graph_to_mxgraphmodel_xml, validate_mxgraphmodel_xml
from src.diagramtodrawio.pipeline import convert_image_to_graph, write_report


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Convert hand-drawn diagram image to draw.io XML")
    p.add_argument("input", help="Input image path (.png, .jpg, .jpeg)")
    p.add_argument("--output", help="Output .drawio path")
    p.add_argument("--diagram-type", choices=["auto", "electrical", "system"], default="auto")
    p.add_argument("--binarize", choices=["adaptive", "otsu"], default="adaptive")
    p.add_argument("--debug-dir", help="Directory to write intermediate images")
    p.add_argument("--strict", action="store_true", help="Exit non-zero on critical validation issues")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    ext = os.path.splitext(args.input)[1].lower()
    if ext not in {".png", ".jpg", ".jpeg"}:
        print(f"Unsupported input extension: {ext}", file=sys.stderr)
        return 2
    if not os.path.exists(args.input):
        print(f"Input file not found: {args.input}", file=sys.stderr)
        return 2

    output = args.output
    if not output:
        base = os.path.splitext(os.path.basename(args.input))[0]
        output = f"{base}.drawio"

    report_path = f"{os.path.splitext(output)[0]}.report.json"

    try:
        graph, warnings, metrics = convert_image_to_graph(
            args.input,
            diagram_type=args.diagram_type,
            binarize=args.binarize,
            debug_dir=args.debug_dir,
        )
    except Exception as e:
        print(f"Conversion failed: {e}", file=sys.stderr)
        return 1

    xml_text = graph_to_mxgraphmodel_xml(graph)
    issues = validate_mxgraphmodel_xml(xml_text)

    with open(output, "w", encoding="utf-8") as f:
        f.write(xml_text)

    critical = 0
    for issue in issues:
        if issue.severity == "error":
            critical += 1
        warnings.append(f"{issue.severity}:{issue.code}:{issue.message}")

    write_report(report_path, warnings, metrics)

    print(f"Wrote draw.io file: {output}")
    print(f"Wrote report: {report_path}")
    print(f"Detected nodes={metrics['nodes']} edges={metrics['edges']} labels={metrics['labels']}")
    if critical:
        print(f"Validation errors: {critical}", file=sys.stderr)
    if args.strict and critical > 0:
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
