"""Chapter detection from page text (OCR or text layer) and section planning.

Works without PDF bookmarks: a chapter page starts with a short heading block such as
"CHAPTER 7" followed by title block(s).  Language-specific words and the drop-cap letters come
from a `Language` profile.
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from typing import Dict, Iterator, List, Optional, Tuple

from .languages import Language
from .text import safe_name

_WORD = re.compile(r"\w+")
Mark = Tuple[str, Optional[str], str]  # (kind, file-name stem, spoken title); kind: chapter/part/special


def _take_titles(blocks: List[str], k: int) -> Tuple[str, int]:
    """Collect up to 2 short, sentence-less blocks after a heading; returns (title, next_index)."""
    titles = []
    while k < len(blocks) and len(titles) < 2 and len(blocks[k]) <= 80 \
            and not blocks[k].lstrip().startswith(("-", "–", "—", "•")) \
            and not blocks[k].rstrip().endswith((".", ",", ";", ":", "?")):
        titles.append(blocks[k])
        k += 1
    return " ".join(titles), k


def detect_headings(raw: Dict[int, List[str]], page_indexes, lang: Language) -> Dict[int, Mark]:
    """Find section openers in page blocks.

    A chapter page starts with a block like "CHAPTER 7" (no trailing colon, which would be a
    table-of-contents entry), and chapter numbers must increase through the book.  Part dividers
    ("PART 2") are decorative and are spoken as an intro to the next chapter.  Single-word
    headings from the profile (preface, epilogue...) start their own section.

    Mutates `raw` to drop the heading/title blocks (they are spoken from the mark instead).
    Returns {page_index: (kind, name, spoken)}."""
    marks: Dict[int, Mark] = {}
    last = 0
    for i in page_indexes:
        blocks = raw.get(i) or []
        for pos in range(min(2, len(blocks))):
            num = lang.match_chapter(blocks[pos])
            part = lang.match_part(blocks[pos])
            if num is not None and last < num <= last + 3:
                title, k = _take_titles(blocks, pos + 1)
                marks[i] = ("chapter", safe_name(f"{lang.chapter_word} {num} {title}"),
                            f"{lang.chapter_word} {num}. {title}".strip())
                raw[i] = blocks[k:]
                last = num
                break
            if part is not None:
                words = [w for w in " ".join(blocks[pos + 1:pos + 4]).split()
                         if len(w) > 1 and all(c.isalpha() or c == "-" for c in w)]  # drop OCR junk
                title = " ".join(words).lower().capitalize()
                marks[i] = ("part", None, f"{lang.part_word} {part}. {title}".strip())
                raw[i] = []
                break
            if lang.is_special_heading(blocks[pos]):
                heading = blocks[pos].strip().capitalize()
                sub, k = _take_titles(blocks, pos + 1)
                marks[i] = ("special", safe_name(heading), f"{heading}. {sub}" if sub else heading)
                raw[i] = blocks[k:]
                break
    return marks


# ------------------------------------------------------------ drop-cap repair
def build_vocab(raw: Dict[int, List[str]]):
    """Word and word-pair counts over all page blocks."""
    uni, bi = Counter(), Counter()
    for blocks in raw.values():
        for b in blocks:
            w = _WORD.findall(b.lower())
            uni.update(w)
            bi.update(zip(w, w[1:]))
    return uni, bi


def is_garbage(block: str, uni: Counter) -> bool:
    words = _WORD.findall(block.lower())
    return len(words) >= 6 and sum(uni[w] >= 5 for w in words) / len(words) < 0.65


def fix_drop_cap(block: str, vocab, lang: Language) -> str:
    """Restore the decorative first letter(s) the OCR dropped from a chapter's first paragraph.

    ("hanh sinh ra" -> "Thanh sinh ra").  Picks the candidate prefix whose word, and word pair
    with the next word, is most frequent elsewhere in the book.  Leaves text alone when unsure."""
    if not block or block[0].isupper() or block[0] in "-–—“\"(":
        return block
    m = re.match(r"^[^\w]*(?:\d\s+)?(\w+)(.*)$", block, re.S)
    if not m:
        return block
    junk = re.match(r"^(?:[^\w\s]{1,2}|\d)\s+\S", block)  # stray token where a word/letter was
    frag, rest = m.group(1).lower(), m.group(2)
    nxt = _WORD.match(rest.lower().lstrip(" ,.;:!?\"'“”-–—"))
    uni, bi = vocab
    best = max((((bi[(o + frag, nxt.group())] if nxt else 0), uni[o + frag], o) for o in lang.drop_cap_onsets))
    if junk and best[2] == "" and best[1] >= 3:
        # the fragment is already a whole word, so the junk token stood in for a missing word
        gap = max(((c, w) for (w, f), c in bi.items() if f == frag and w.isalpha()), default=(0, ""))
        if gap[0] >= 2:
            return f"{gap[1].capitalize()} {m.group(1)}{rest}"
    if best[1] < 3:
        return m.group(1) + rest if block[0].isalpha() else (m.group(1).capitalize() + rest)
    return (best[2] + frag).capitalize() + rest


def repair_openers(raw: Dict[int, List[str]], marks: Dict[int, Mark], lang: Language) -> None:
    """Clean the first paragraph of every chapter/special opener page (in place)."""
    openers = [i for i, (kind, _, _) in marks.items() if kind != "part" and raw[i]]
    known = build_vocab(raw)[0]
    for i in openers:  # the drop cap can make the OCR emit a garbage line before the real text
        while len(raw[i]) > 1 and is_garbage(raw[i][0], known):
            raw[i].pop(0)
    # Word statistics exclude the openers themselves, so they don't vote for their own typos.
    firsts = {i: raw[i].pop(0) for i in openers}
    vocab = build_vocab(raw)
    for i in openers:
        raw[i].insert(0, fix_drop_cap(firsts[i], vocab, lang))


# ------------------------------------------------------------ section planning
Section = Tuple[Optional[str], Optional[str], List[int]]  # (file-name stem, spoken title, pages)


def marked_sections(marks: Dict[int, Mark], page_indexes, lang: Language) -> Iterator[Section]:
    starts = sorted(marks)
    if starts and starts[0] > page_indexes[0]:
        yield safe_name(lang.front_matter_title), lang.front_matter_title, [p for p in page_indexes if p < starts[0]]
    intro = ""
    for n, s in enumerate(starts):
        end = starts[n + 1] if n + 1 < len(starts) else page_indexes[-1] + 1
        kind, name, spoken = marks[s]
        if kind == "part":  # divider pages (incl. decorative ones after it) are not read themselves
            intro = spoken + ". "
            continue
        yield name, intro + spoken, [p for p in page_indexes if s <= p < end]
        intro = ""


def plan_sections(doc, page_indexes, by_chapter: bool, part_pages: Optional[int],
                  marks: Optional[Dict[int, Mark]], lang: Language) -> Iterator[Section]:
    """Yield (name, spoken_title, pages); name is None for a single whole-book output.

    Chapters come from the PDF outline (level 1) if present, else from detected headings;
    otherwise optional fixed-size parts."""
    wanted = set(page_indexes)
    if by_chapter:
        toc = [t for t in doc.get_toc() if t[0] == 1]
        if toc:
            starts = [(title, max(page - 1, 0)) for _, title, page in toc]
            if starts[0][1] > 0:
                starts.insert(0, (lang.front_matter_title, 0))
            for n, (title, start) in enumerate(starts):
                end = starts[n + 1][1] if n + 1 < len(starts) else len(doc)
                pages = [p for p in range(start, end) if p in wanted]
                if pages:
                    yield safe_name(title), title, pages
            return
        if marks:
            yield from marked_sections(marks, page_indexes, lang)
            return
        print("No PDF outline or chapter headings found; falling back to --part-pages / single file.",
              file=sys.stderr)
    if part_pages:
        for k in range(0, len(page_indexes), part_pages):
            yield f"part{k // part_pages + 1:02d}", None, page_indexes[k:k + part_pages]
        return
    yield None, None, page_indexes
