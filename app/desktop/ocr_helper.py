"""OCR in a short-lived helper process (`python -m app.desktop.ocr_helper image.png`).

Running it as a child process keeps the OCR models out of the daemon's memory: they are loaded, used, and freed.
Prints one JSON line: {"ok": true, "lines": [{"text": ..., "y": ..., "x": ...}, ...]} (reading order).
"""
from __future__ import annotations
import json
import sys

def run(path: str) -> dict:
    try:
        from rapidocr import RapidOCR
    except Exception as e:
        return {"ok": False, "error": f"OCR engine unavailable: {e}"}
    try:
        engine = RapidOCR()
        result = engine(path)
        boxes = getattr(result, "boxes", None)
        texts = getattr(result, "txts", None)
        if texts is None or boxes is None:
            return {"ok": True, "lines": []}
        lines = []
        for box, text in zip(boxes, texts):
            xs = [p[0] for p in box]
            ys = [p[1] for p in box]
            lines.append({"text": str(text), "x": int(min(xs)), "y": int(min(ys)), "h": int(max(ys) - min(ys))})
        lines.sort(key=lambda l: (l["y"] // 12, l["x"]))  # top-to-bottom, left-to-right
        return {"ok": True, "lines": lines}
    except Exception as e:
        return {"ok": False, "error": f"OCR failed: {type(e).__name__}: {e}"}

if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1])))
