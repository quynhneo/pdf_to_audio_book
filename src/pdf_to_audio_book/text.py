"""Text cleanup and sentence-aware chunking."""
from __future__ import annotations

import re
import unicodedata
from typing import List

SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")


def clean_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text)  # compose decomposed diacritics (Vietnamese etc.)
    text = text.replace("\u00ad", "").replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def merge_paragraphs(paragraphs) -> List[str]:
    """Join blocks that were split mid-sentence (e.g. across columns/pages)."""
    out: List[str] = []
    for p in paragraphs:
        p = clean_text(p)
        if not p:
            continue
        if out and not re.search(r"[.!?…:\"”»)]$", out[-1]) and p[:1].islower():
            out[-1] += " " + p
        else:
            out.append(p)
    return out


def split_long(sentence: str, limit: int) -> List[str]:
    words, cur, parts = sentence.split(" "), "", []
    for w in words:
        if cur and len(cur) + len(w) + 1 > limit:
            parts.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        parts.append(cur)
    return parts


def make_chunks(paragraphs, max_chars: int) -> List[str]:
    """Pack sentences into chunks <= max_chars, never splitting mid-sentence if avoidable."""
    chunks, cur = [], ""
    for para in paragraphs:
        for sent in SENTENCE_END.split(para):
            pieces = split_long(sent, max_chars) if len(sent) > max_chars else [sent]
            for piece in pieces:
                if cur and len(cur) + len(piece) + 1 > max_chars:
                    chunks.append(cur)
                    cur = piece
                else:
                    cur = f"{cur} {piece}".strip()
        # Paragraph end: a newline gives the TTS a natural pause.
        if cur and not cur.endswith("\n"):
            cur += "\n"
    if cur.strip():
        chunks.append(cur)
    return [c.strip() for c in chunks if c.strip()]


def safe_name(s: str) -> str:
    """Filesystem-friendly name that keeps non-ASCII letters."""
    return re.sub(r"[^\w\-]+", "_", unicodedata.normalize("NFC", s), flags=re.U).strip("_")[:60]
