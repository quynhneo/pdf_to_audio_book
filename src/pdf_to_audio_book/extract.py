"""Text-layer extraction and page furniture removal."""
from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List


def parse_pages(spec, total: int) -> List[int]:
    """'1-5,8,10-' -> sorted list of 0-based page indexes."""
    if not spec:
        return list(range(total))
    pages = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            start = int(a) if a else 1
            end = int(b) if b else total
        else:
            start = end = int(part)
        pages.update(range(max(start, 1) - 1, min(end, total)))
    return sorted(pages)


def _norm_key(text: str) -> str:
    return re.sub(r"\d+", "#", text.strip().lower())


def pdf_text_blocks(doc, page_indexes) -> Dict[int, List[str]]:
    """{page_index: [paragraph-like blocks in reading order]} from the PDF's text layer."""
    raw = {}
    for i in page_indexes:
        blocks = doc[i].get_text("blocks", sort=True)
        raw[i] = [
            re.sub(r"\s+", " ", b[4].replace("-\n", "")).strip()
            for b in blocks
            if b[6] == 0 and b[4].strip()  # text blocks only
        ]
    return raw


def is_scanned(doc, sample: int = 40) -> bool:
    """True if (a sample of) the pages have essentially no text layer."""
    idxs = range(0, len(doc), max(1, len(doc) // sample))
    with_text = sum(1 for i in idxs if len(doc[i].get_text().strip()) > 30)
    return with_text < 0.2 * len(idxs)


def strip_page_furniture(raw: Dict[int, List[str]]) -> Dict[int, List[str]]:
    """Remove running headers/footers (edge blocks repeated across pages) and bare page numbers."""
    edge_counts = Counter()
    for blocks in raw.values():
        for b in blocks[:1] + blocks[-1:]:
            edge_counts[_norm_key(b)] += 1
    threshold = max(3, int(0.3 * len(raw)))
    repeated = {k for k, n in edge_counts.items() if n >= threshold}

    pages = {}
    for i, blocks in raw.items():
        keep = []
        for pos, b in enumerate(blocks):
            on_edge = pos == 0 or pos == len(blocks) - 1
            if on_edge and _norm_key(b) in repeated:
                continue
            if re.fullmatch(r"[-–—\s]*(\d{1,4}|[ivxlcdm]+)[-–—\s]*", b, re.I):
                continue  # bare page number
            keep.append(b)
        pages[i] = keep
    return pages
