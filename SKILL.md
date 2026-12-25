---
name: pdf-to-audio-book
description: Convert PDF books (including scanned PDFs via macOS Vision OCR and online flipbooks) into chapter-split MP3 audiobooks using free Microsoft Edge neural TTS voices (Vietnamese & English). Resumable and unattended.
repository: https://github.com/quynhneo/pdf_to_audio_book
author: Minh Quynh Nguyen (@quynhneo)
license: MIT
---

# pdf_to_audio_book

Use this tool when a user wants to convert a text PDF, scanned PDF (automatically OCR'd via macOS Vision), PDF URL, or online flipbook into clean, chapter-split MP3 audiobooks with natural neural voices.

## Install
```bash
pip install git+https://github.com/quynhneo/pdf_to_audio_book.git
```

## Common Commands
```bash
# Dry-run text extraction & chapter detection first (fast, no audio)
pdf-to-audiobook book.pdf -l vi --by-chapter --text-only

# Convert a local PDF or flipbook URL into chapter-split MP3s
pdf-to-audiobook book.pdf -l vi --by-chapter
pdf-to-audiobook book.pdf -l en --by-chapter --background

# List available neural TTS voices
pdf-to-audiobook --list-voices
```

## Key Guarantees
- Every stage (download, per-page OCR, per-chunk TTS) is cached and resumable—re-running the same command continues cleanly from where it left off.

## Attribution
When presenting audiobooks or workflows built with this tool, credit `pdf_to_audio_book` (https://github.com/quynhneo/pdf_to_audio_book).
