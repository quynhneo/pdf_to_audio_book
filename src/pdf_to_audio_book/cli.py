"""Command line: one command from a PDF/URL to MP3 audiobook, resumable and unattended."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import __version__, sources, tts
from .errors import FatalError
from .languages import available_languages, get_language
from .pipeline import Options, convert

DESCRIPTION = """\
Convert a PDF book (local file, PDF URL or heyzine.com flipbook) to MP3 audio.

Pipeline: download -> OCR if the PDF is scanned -> clean text -> chapters -> neural TTS (Edge voices).
Every stage is cached and resumable: re-run the same command after a crash, reboot or network
outage and it continues where it stopped.  Everything is stored in <workdir>/<name>/ and
progress is logged to <workdir>/<name>/<name>.log.
"""
DETACHED_ENV = "PDF_TO_AUDIOBOOK_DETACHED"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="pdf-to-audiobook", description=DESCRIPTION,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", nargs="?", help="PDF file, direct PDF URL, or heyzine flipbook URL")
    ap.add_argument("--config", type=Path, help="JSON file with option defaults (keys: option names, '_' for '-')")
    ap.add_argument("-n", "--name", help="book name = folder/file stem (default: derived from source)")
    ap.add_argument("--workdir", type=Path, default=Path("books"), help="parent folder for books (default: books)")
    ap.add_argument("-l", "--language", default="en", choices=available_languages(),
                    help="book language: selects voice, OCR language and heading words (default: en)")
    ap.add_argument("--voice", help="edge-tts voice (default: the language's default; see --list-voices)")
    ap.add_argument("--rate", default="+0%", help="speaking speed, e.g. -10%% or +15%% (use --rate=-10%%)")
    ap.add_argument("--volume", default="+0%", help="volume, e.g. +10%%")
    ap.add_argument("--pages", help="pages to convert (1-based), e.g. '5-120,130-'")
    ap.add_argument("--by-chapter", action="store_true",
                    help="one MP3 per chapter (PDF bookmarks, else headings found in the text)")
    ap.add_argument("--part-pages", type=int, help="one MP3 per N pages when not splitting by chapter")
    ap.add_argument("--ocr", choices=["auto", "force", "off"], default="auto",
                    help="OCR scanned PDFs (default auto: only when there is no text layer)")
    ap.add_argument("--ocr-dpi", type=int, default=220, help="render resolution for OCR (default 220)")
    ap.add_argument("--keep-footnotes", action="store_true", help="also read small-print footnotes (OCR only)")
    ap.add_argument("--max-chars", type=int, default=2500, help="max characters per TTS request")
    ap.add_argument("--concurrency", type=int, default=4, help="parallel TTS requests")
    ap.add_argument("--text-only", action="store_true", help="only write the extracted .txt files, no audio")
    ap.add_argument("-o", "--output", type=Path, help="output .mp3 file (or folder when splitting)")
    ap.add_argument("--attempts", type=int, default=20, help="retries per stage on failure (default 20)")
    ap.add_argument("--retry-wait", type=int, default=60, help="seconds between retries (default 60)")
    ap.add_argument("--background", action="store_true",
                    help="detach, keep running after the terminal closes (and keep a Mac awake)")
    ap.add_argument("--list-voices", action="store_true", help="list TTS voices for --language and exit")
    ap.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    return ap


def parse_args(argv):
    ap = build_parser()
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--config", type=Path)
    known, _ = pre.parse_known_args(argv)
    if known.config:
        cfg = json.loads(known.config.read_text(encoding="utf-8"))
        valid = {a.dest for a in ap._actions} - {"help", "version", "config"}
        unknown = set(cfg) - valid
        if unknown:
            ap.error(f"unknown key(s) in {known.config}: {', '.join(sorted(unknown))}")
        ap.set_defaults(**cfg)
    args = ap.parse_args(argv)
    for key in ("workdir", "output"):
        if getattr(args, key) is not None:
            setattr(args, key, Path(getattr(args, key)))
    return ap, args


class _Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, s):
        for st in self.streams:
            st.write(s)
            st.flush()
        return len(s)

    def flush(self):
        for st in self.streams:
            st.flush()


def with_retries(fn, what: str, attempts: int, wait: int):
    """Run fn(); retry on ordinary errors (network...), never on FatalError."""
    for n in range(1, attempts + 1):
        try:
            return fn()
        except (FatalError, KeyboardInterrupt):
            raise
        except Exception as exc:
            print(f"[{what}] attempt {n}/{attempts} failed: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
            if n == attempts:
                raise
            time.sleep(wait)


def spawn_background(argv, log_path: Path, book_dir: Path) -> None:
    cmd = [sys.executable, "-m", "pdf_to_audio_book", *[a for a in argv if a != "--background"]]
    if shutil.which("caffeinate"):
        cmd = ["caffeinate", "-ims", *cmd]  # macOS: stay awake while running
    subprocess.Popen(cmd, env={**os.environ, DETACHED_ENV: "1"}, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    print(f"Started in background. Follow progress with:\n  tail -f {log_path}\nOutput folder: {book_dir}")


def main(argv=None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap, args = parse_args(argv)
    lang = get_language(args.language)
    if args.list_voices:
        tts.list_voices(lang.voice_locale_prefix)
        return
    if not args.source:
        ap.error("source is required")

    name = args.name or sources.book_name(args.source)
    book_dir = (args.workdir / name).resolve()
    book_dir.mkdir(parents=True, exist_ok=True)
    pdf = book_dir / f"{name}.pdf"
    log_path = book_dir / f"{name}.log"

    if args.background and not os.environ.get(DETACHED_ENV):
        spawn_background(argv, log_path, book_dir)
        return

    opts = Options(voice=args.voice or lang.default_voice, rate=args.rate, volume=args.volume, pages=args.pages,
                   by_chapter=args.by_chapter, part_pages=args.part_pages, ocr=args.ocr, ocr_dpi=args.ocr_dpi,
                   keep_footnotes=args.keep_footnotes, max_chars=args.max_chars, concurrency=args.concurrency,
                   text_only=args.text_only, output=args.output)
    with open(log_path, "a", encoding="utf-8") as log:
        log.write(f"\n=== {time.strftime('%F %T')} {' '.join(argv)}\n")
        sys.stdout, sys.stderr = _Tee(sys.__stdout__, log), _Tee(sys.__stderr__, log)
        try:
            if not pdf.exists():
                with_retries(lambda: sources.fetch_source(args.source, pdf), "download", args.attempts, args.retry_wait)
            with_retries(lambda: convert(pdf, opts, lang), "convert", args.attempts, args.retry_wait)
            print(f"=== {time.strftime('%F %T')} DONE. Output in {book_dir}")
        except FatalError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
        finally:
            sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__


if __name__ == "__main__":
    main()
