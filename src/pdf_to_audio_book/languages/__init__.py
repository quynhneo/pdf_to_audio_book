"""Language profiles: everything that differs between languages.

A profile bundles the default TTS voice, the OCR language, the words that mark chapter/part
headings, and the letters used by the drop-cap recovery heuristic.  To support another language,
add a module here that builds a `Language` and calls `register()` (see `vi.py` and `en.py`).
"""
from __future__ import annotations

import importlib
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

_SEPARATORS = r"[\s.\-–—]*"  # trailing punctuation allowed after "Chapter 7" (but not ":" = TOC entry)


def fold(text: str, extra: Optional[Dict[str, str]] = None) -> str:
    """Lowercase and strip diacritics so headings still match when OCR garbles accents."""
    t = text.lower()
    for src, dst in (extra or {}).items():
        t = t.replace(src, dst)
    t = unicodedata.normalize("NFD", t)
    return "".join(c for c in t if not unicodedata.combining(c)).strip()


@dataclass
class Language:
    code: str                         # short code used on the command line, e.g. "vi"
    name: str
    default_voice: str                # an edge-tts voice short name
    voice_locale_prefix: str          # prefix of edge-tts locales for --list-voices, e.g. "vi"
    ocr_languages: Tuple[str, ...]    # recognition languages for the OCR backend (Apple Vision codes)
    chapter_word: str                 # "Chapter" / "Chương"
    part_word: str                    # "Part" / "Phần"
    front_matter_title: str           # spoken title for pages before the first chapter
    special_headings: Tuple[str, ...]  # single-heading pages that start their own section
    drop_cap_onsets: Tuple[str, ...]  # candidate letters/digraphs for a lost decorative initial
    fold_map: Dict[str, str] = field(default_factory=dict)  # extra folding, e.g. {"đ": "d"}

    def fold(self, text: str) -> str:
        return fold(text, self.fold_map)

    def match_chapter(self, text: str) -> Optional[int]:
        m = re.fullmatch(self.fold(self.chapter_word) + r"\s+(\d{1,3})" + _SEPARATORS, self.fold(text))
        return int(m.group(1)) if m else None

    def match_part(self, text: str) -> Optional[int]:
        m = re.fullmatch(self.fold(self.part_word) + r"\s+(\d{1,2})" + _SEPARATORS, self.fold(text))
        return int(m.group(1)) if m else None

    def is_special_heading(self, text: str) -> bool:
        return self.fold(text) in {self.fold(h) for h in self.special_headings}


_REGISTRY: Dict[str, Language] = {}


def register(language: Language) -> Language:
    _REGISTRY[language.code] = language
    return language


def get_language(code: str) -> Language:
    try:
        return _REGISTRY[code]
    except KeyError:
        raise ValueError(f"Unknown language {code!r}; available: {', '.join(sorted(_REGISTRY))}") from None


def available_languages() -> Tuple[str, ...]:
    return tuple(sorted(_REGISTRY))


for _module in ("en", "vi"):  # importing registers each profile
    importlib.import_module(f".{_module}", __name__)
