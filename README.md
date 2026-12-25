# PDF to Audiobook (`pdf_to_audio_book`)

[![Tests](https://github.com/quynhneo/pdf_to_audio_book/actions/workflows/tests.yml/badge.svg)](https://github.com/quynhneo/pdf_to_audio_book/actions/workflows/tests.yml)
[![PyPI version](https://img.shields.io/pypi/v/pdf-to-audio-book.svg)](https://pypi.org/project/pdf-to-audio-book/)
[![PyPI downloads](https://img.shields.io/pypi/dm/pdf-to-audio-book.svg)](https://pypi.org/project/pdf-to-audio-book/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![macOS Vision OCR](https://img.shields.io/badge/OCR-macOS%20Vision-lightgrey.svg)](#install)

Turn a PDF book into chapter-split **MP3 audiobooks** — including **scanned** PDFs (via OCR) and books
that exist only as an online flipbook. One command, resumable, runs unattended.

```
PDF / URL ─► download ─► OCR (only if scanned) ─► clean text ─► chapters ─► neural TTS ─► MP3s
```

- **Scanned or text PDFs** – OCR runs automatically when the PDF has no text layer.
- **Chapters without bookmarks** – uses PDF bookmarks if present, otherwise finds chapters from the text
  itself ("Chapter 7" / "Chương 7" headings, part dividers, preface/epilogue-style pages).
- **Clean reading text** – page numbers, running headers/footers and footnotes are dropped; split lines and
  paragraphs are rejoined; a chapter's missing decorative first letter is restored from word statistics.
- **Natural voices** – Microsoft Edge neural voices via [`edge-tts`](https://github.com/rany2/edge-tts) (free, no key).
- **Unattended & resumable** – download, OCR (per page) and speech (per chunk) are cached; failed stages retry
  automatically; `--background` detaches the job and keeps a Mac awake. Re-run the same command to continue.
- **Languages** – profiles for Vietnamese (reference) and English; adding a language is one small file.

## Install

```bash
pip install pdf-to-audio-book
# or with pipx:
pipx install pdf-to-audio-book
```

Or install from source:
```bash
git clone https://github.com/quynhneo/pdf_to_audio_book.git
cd pdf_to_audio_book
python3 -m venv .venv && .venv/bin/pip install --upgrade pip
.venv/bin/pip install -e .            # add ".[dev]" for the test tools
```

Python 3.9+. The speech step needs internet. **OCR uses the macOS Vision framework** (offline, installed with
the package on macOS). On Linux/Windows, OCR first with [`ocrmypdf`](https://ocrmypdf.readthedocs.io) and
convert the result — a PDF with a text layer needs no OCR.

## Usage

```bash
# A local PDF, a direct PDF URL, or a heyzine.com flipbook URL:
pdf-to-audiobook book.pdf -l vi --by-chapter
pdf-to-audiobook "https://heyzine.com/flip-book/<id>.html" -l vi --by-chapter --background

# Review what will be read first (fast, no audio):
pdf-to-audiobook book.pdf -l vi --by-chapter --text-only
```

Everything for a book lives in `books/<name>/` (override with `--workdir`/`-n`):

| File | Content |
|---|---|
| `<name>.pdf` | the source PDF (downloaded or copied) |
| `<name>.ocr/` | per-page OCR cache |
| `<name>.tts_cache/` | per-chunk speech cache |
| `<name>_audio/NN_<chapter>.mp3` + `.txt` | audio and the exact text read, one pair per chapter |
| `<name>.mp3` + `.txt` | single-file output (when not splitting) |
| `<name>.log` | progress log (`tail -f` it) |

### Options

| Option | Meaning |
|---|---|
| `-l, --language` | `en` (default), `vi` — voice, OCR language, heading words |
| `--voice` | edge-tts voice, e.g. `vi-VN-NamMinhNeural` (`--list-voices` shows them) |
| `--rate=-10%`, `--volume` | speaking speed / volume (write negative rates with `=`) |
| `--by-chapter` | one MP3 per chapter; `--part-pages N` one per N pages instead |
| `--pages 5-275` | only these pages (1-based; `5-120,130-`) |
| `--keep-footnotes` | also read small-print footnotes (OCR only; skipped by default) |
| `--ocr auto/force/off`, `--ocr-dpi` | OCR control (default: auto) |
| `--text-only` | write the `.txt` files only |
| `--background` | detach and keep running (uses `caffeinate` on macOS) |
| `--attempts`, `--retry-wait` | automatic retries per stage (default 20 × 60 s) |
| `--config FILE` | JSON of defaults (below); command-line options override it |

### Per-book config (book-specific settings)

Keep a book's settings next to its artifacts instead of retyping options — see
[`examples/book.example.json`](examples/book.example.json):

```json
{ "source": "https://example.com/book.pdf", "language": "vi", "voice": "vi-VN-NamMinhNeural",
  "by_chapter": true, "pages": "5-275" }
```
```bash
pdf-to-audiobook --config books/mybook/book.json
```

## How chapters are found

A chapter opener is a page whose first lines are a short heading such as `CHAPTER 7` / `CHƯƠNG 7` followed by
title lines. Table-of-contents entries (`Chương 9: …`) are ignored, and chapter numbers must increase. `PART n`
dividers become a spoken intro to the next chapter; headings like *Preface*, *Epilogue*, *Lời kết* start their own
files. Each file begins with its spoken title ("Chương 3. …"). Always sanity-check with `--text-only`.

## Adding a language

Create `src/pdf_to_audio_book/languages/<code>.py` building a `Language` (default voice, OCR language, chapter/part
words, special headings, drop-cap letters) and import it in `languages/__init__.py`. See `vi.py`.

## Layout

```
src/pdf_to_audio_book/
  cli.py        options, config, retries, background mode
  pipeline.py   PDF -> text -> sections -> MP3
  sources.py    local file / PDF URL / heyzine flipbook download (resumable)
  extract.py    text-layer extraction, header/footer removal
  ocr.py        macOS Vision OCR + layout grouping
  chapters.py   heading detection, drop-cap repair, section planning
  text.py       cleaning and sentence-aware chunking
  tts.py        edge-tts synthesis, cache, MP3 joining
  languages/    language profiles (vi, en)
tests/          unit tests (pytest)
books/          YOUR book artifacts — git-ignored, never committed
```

## Known limitations

- Layout heuristics are tuned on a single-column, justified-text book; multi-column or heavily decorated pages
  may need `--text-only` review.
- Decorative drop caps can garble the first lines of a chapter; the letter guess is statistical and can be wrong.
- The Edge voices come from an unofficial interface to a Microsoft online service: it is free but offers no
  guarantees and could change. Use it only for content you are allowed to convert, for personal use.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md).

```bash
.venv/bin/pip install -e ".[dev]" && .venv/bin/python -m pytest
```

MIT licensed.
