# Contributing

Thanks for helping! Bug reports, new language profiles and layout fixes are all welcome.

## Setup

```bash
git clone https://github.com/quynhneo/pdf_to_audio_book.git
cd pdf_to_audio_book
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
```

## Good first contributions

- **A new language**: add `src/pdf_to_audio_book/languages/<code>.py` (see `vi.py`) and register it in
  `languages/__init__.py`. Include a couple of tests like those in `tests/test_chapters.py`.
- **Non-macOS OCR backend** (e.g. Tesseract) behind the same `ocr_all` interface in `ocr.py`.
- **Layout heuristics** for multi-column pages or other chapter-heading styles.

## Guidelines

- Keep tests self-contained: use short synthetic text, never real book content or PDFs.
- Never commit books, audio or caches (`books/` is git-ignored).
- Run `python -m pyflakes src tests` and `python -m pytest` before opening a PR.
- Keep changes focused; describe what you changed and how you tested it.
