# Handdrawn to draw.io Converter

Local, one-shot conversion from a hand-drawn notebook image (`.png`, `.jpg`, `.jpeg`) to a `.drawio` file.

## Features
- Fully local processing (no API keys, no cloud calls)
- Accuracy-first preprocessing and extraction pipeline
- One-shot conversion with sidecar diagnostics report
- Strict draw.io XML structure validation

## Requirements
- Python 3.10+
- Tesseract OCR installed locally (optional but recommended)

Install Python dependencies:

```bash
pip install -r requirements.txt
```

## Usage

```bash
python handdrawn_to_drawio.py path/to/input.jpg
```

Optional flags:

```bash
python handdrawn_to_drawio.py input.png \
  --output output.drawio \
  --diagram-type electrical \
  --binarize adaptive \
  --strict \
  --debug-dir ./debug
```

Outputs:
- `output.drawio` (draw.io XML)
- `output.report.json` (diagnostics/warnings/confidence)

## Notes
- If Tesseract is unavailable, conversion still runs but OCR labels are skipped.
- In strict mode, the command exits non-zero on critical validation issues.
