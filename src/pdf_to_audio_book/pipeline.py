"""The conversion pipeline: PDF -> (OCR) -> clean text -> sections -> MP3 files."""
from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import fitz  # PyMuPDF

from . import chapters, extract, ocr, tts
from .errors import FatalError
from .languages import Language
from .text import clean_text, make_chunks, merge_paragraphs


@dataclass
class Options:
    voice: str
    rate: str = "+0%"
    volume: str = "+0%"
    pages: Optional[str] = None
    by_chapter: bool = False
    part_pages: Optional[int] = None
    ocr: str = "auto"              # auto | force | off
    ocr_dpi: int = 220
    keep_footnotes: bool = False
    max_chars: int = 2500
    concurrency: int = 4
    text_only: bool = False
    output: Optional[Path] = None  # .mp3 path (single output) or directory (sections)


def load_page_text(doc, page_indexes, opts: Options, lang: Language, stem: Path):
    """Return ({page: [blocks]}, marks) — headings detected and openers repaired if by_chapter."""
    if opts.ocr == "force" or (opts.ocr == "auto" and extract.is_scanned(doc)):
        obs = ocr.ocr_all(doc, page_indexes, Path(f"{stem}.ocr"), opts.ocr_dpi, lang.ocr_languages)
        raw = {i: ocr.ocr_to_blocks(obs[i], opts.keep_footnotes) for i in page_indexes}
    else:
        raw = extract.pdf_text_blocks(doc, page_indexes)
    marks = None
    if opts.by_chapter and not doc.get_toc():
        marks = chapters.detect_headings(raw, page_indexes, lang)
        if marks:
            chapters.repair_openers(raw, marks, lang)
    return extract.strip_page_furniture(raw), marks


def convert(pdf: Path, opts: Options, lang: Language) -> List[Path]:
    """Convert `pdf`.  Caches (OCR, speech) and outputs live next to it, named after its stem.

    Returns the MP3 paths written (empty for text-only).  Finished MP3s are skipped, so
    re-running resumes an interrupted job."""
    stem = pdf.with_suffix("")
    doc = fitz.open(pdf)
    page_indexes = extract.parse_pages(opts.pages, len(doc))
    pages, marks = load_page_text(doc, page_indexes, opts, lang, stem)
    if not any(pages.values()):
        raise FatalError("No extractable text found (OCR off, or OCR produced nothing).")
    empty = [i + 1 for i, p in pages.items() if not p]
    if empty:
        print(f"Warning: no text on {len(empty)} page(s): {empty[:20]}", file=sys.stderr)

    cache_dir = Path(f"{stem}.tts_cache")
    written = []
    plan = chapters.plan_sections(doc, page_indexes, opts.by_chapter, opts.part_pages, marks, lang)
    for n, (name, spoken, idxs) in enumerate(plan, 1):
        paragraphs = merge_paragraphs([p for i in idxs for p in pages[i]])
        if spoken:
            paragraphs.insert(0, clean_text(spoken) + ".")
        if not paragraphs:
            continue
        label = name or "full book"
        if name:
            base = (opts.output or Path(f"{stem}_audio")) / f"{n:02d}_{name}"
        else:
            base = opts.output.with_suffix("") if opts.output else stem
        base.parent.mkdir(parents=True, exist_ok=True)

        txt = base.with_suffix(".txt")
        txt.write_text("\n\n".join(paragraphs), encoding="utf-8")
        print(f"[{label}] text -> {txt}", flush=True)
        if opts.text_only:
            continue
        mp3 = base.with_suffix(".mp3")
        if mp3.exists():
            print(f"[{label}] already done: {mp3}")
            continue
        chunks = make_chunks(paragraphs, opts.max_chars)
        paths = asyncio.run(tts.synth_all(chunks, opts.voice, opts.rate, opts.volume, cache_dir, opts.concurrency))
        tts.concat_mp3(paths, mp3)
        written.append(mp3)
        print(f"[{label}] audio -> {mp3}", flush=True)
    return written
