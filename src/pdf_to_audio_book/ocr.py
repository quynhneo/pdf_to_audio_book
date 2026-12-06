"""OCR for scanned PDFs.

The built-in backend is the macOS Vision framework (offline, no extra install beyond
`pyobjc-framework-Vision`).  On other systems, run `ocrmypdf` first: its output has a text
layer, which the pipeline then reads directly without OCR.

Observations are `[text, x, y, w, h]` with coordinates normalised to the page and the origin at
the bottom-left, cached one JSON file per page so interrupted runs resume.
"""
from __future__ import annotations

import importlib
import json
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Sequence

from .errors import FatalError


def require_backend() -> None:
    if sys.platform != "darwin":
        raise FatalError("Built-in OCR uses the macOS Vision framework. On other systems run "
                         "`ocrmypdf -l <lang> in.pdf out.pdf` first and convert the result.")
    try:
        importlib.import_module("Vision")
    except ImportError:
        raise FatalError("OCR needs pyobjc: pip install pyobjc-framework-Vision") from None


def recognize_page(page, dpi: int, languages: Sequence[str]) -> List[list]:
    """OCR one PyMuPDF page with Apple Vision."""
    import objc
    import Vision
    from Foundation import NSData

    png = page.get_pixmap(dpi=dpi).tobytes("png")
    with objc.autorelease_pool():
        req = Vision.VNRecognizeTextRequest.alloc().init()
        req.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
        req.setRecognitionLanguages_(list(languages))
        req.setUsesLanguageCorrection_(True)
        handler = Vision.VNImageRequestHandler.alloc().initWithData_options_(
            NSData.dataWithBytes_length_(png, len(png)), None)
        ok, err = handler.performRequests_error_([req], None)
        if not ok:
            raise RuntimeError(f"Vision OCR failed: {err}")
        out = []
        for obs in req.results() or []:
            cands = obs.topCandidates_(1)
            if not cands:
                continue
            bb = obs.boundingBox()
            out.append([str(cands[0].string()), bb.origin.x, bb.origin.y, bb.size.width, bb.size.height])
        return out


def ocr_all(doc, page_indexes, cache_dir: Path, dpi: int, languages: Sequence[str]) -> Dict[int, List[list]]:
    """OCR pages, cached per page as JSON.  Returns {page_index: observations}."""
    require_backend()
    cache_dir.mkdir(parents=True, exist_ok=True)
    result, todo = {}, 0
    for i in page_indexes:
        f = cache_dir / f"p{i + 1:04d}.json"
        if f.exists():
            result[i] = json.loads(f.read_text(encoding="utf-8"))
        else:
            todo += 1
    print(f"OCR: {len(result)} pages cached, {todo} to do", flush=True)
    done, start = 0, time.time()
    for i in page_indexes:
        if i in result:
            continue
        obs = recognize_page(doc[i], dpi, languages)
        tmp = cache_dir / f"p{i + 1:04d}.json.part"
        tmp.write_text(json.dumps(obs, ensure_ascii=False), encoding="utf-8")
        tmp.rename(cache_dir / f"p{i + 1:04d}.json")
        result[i] = obs
        done += 1
        if done % 10 == 0 or done == todo:
            eta = (time.time() - start) / done * (todo - done) / 60
            print(f"  OCR {done}/{todo} pages (~{eta:.0f} min left)", flush=True)
    return result


def ocr_to_blocks(obs, keep_footnotes: bool) -> List[str]:
    """Group OCR observations into lines, then paragraphs (top to bottom)."""
    if not obs:
        return []
    heights = sorted(o[4] for o in obs)
    med_h = heights[len(heights) // 2]
    if not keep_footnotes:  # small print near the page bottom = footnotes
        obs = [o for o in obs if not (o[2] < 0.35 and o[4] < 0.8 * med_h)]

    lines = []  # each: [yc, h, [observations]]
    for o in sorted(obs, key=lambda o: -(o[2] + o[4] / 2)):
        yc = o[2] + o[4] / 2
        if lines and abs(lines[-1][0] - yc) < 0.5 * max(lines[-1][1], o[4]):
            lines[-1][2].append(o)
        else:
            lines.append([yc, o[4], [o]])
    rows = []
    for yc, h, parts in lines:
        parts.sort(key=lambda o: o[1])
        rows.append({"text": " ".join(p[0] for p in parts), "x": parts[0][1], "top": yc + h / 2,
                     "bottom": yc - h / 2, "h": max(p[4] for p in parts),
                     "right": max(p[1] + p[3] for p in parts)})
    page_right = max(r["right"] for r in rows)
    # Justified text: a line that stops short of the right margin ends its paragraph/heading.
    justified = sum(r["right"] > page_right - 0.04 for r in rows) > 0.6 * len(rows)

    blocks, cur, prev = [], [], None
    for r in rows:
        if prev:
            gap = prev["bottom"] - r["top"]
            indent = r["x"] - prev["x"]
            short = justified and prev["right"] < page_right - 0.06
            if short or gap > 0.7 * r["h"] or indent > 0.9 * r["h"] or abs(r["h"] - prev["h"]) > 0.3 * prev["h"]:
                blocks.append(" ".join(cur))
                cur = []
        cur.append(r["text"])
        prev = r
    if cur:
        blocks.append(" ".join(cur))
    return [re.sub(r"\s+", " ", b).strip() for b in blocks if b.strip()]
