"""Getting the PDF: local file, direct PDF URL, or a heyzine.com flipbook page (resumable)."""
from __future__ import annotations

import re
import shutil
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urldefrag, urlparse

from .errors import FatalError
from .text import safe_name

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15"
PDF_RE = re.compile(r"https?://[^\"'\s\\]+?\.pdf(?![\w-])")


def is_url(source: str) -> bool:
    return source.startswith(("http://", "https://"))


def book_name(source: str) -> str:
    """Default book name: flipbook id / PDF file name, without extension."""
    if is_url(source):
        last = urldefrag(source)[0].rstrip("/").rsplit("/", 1)[-1]
        return safe_name(re.sub(r"\.(html?|pdf)$", "", last, flags=re.I)) or "book"
    return Path(source).stem


def _open(url: str, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    return urllib.request.urlopen(req, timeout=60)


def find_heyzine_pdf_url(page_url: str) -> str:
    """The flipbook page embeds the URL of its source PDF."""
    html = _open(urldefrag(page_url)[0]).read().decode("utf-8", "replace").replace("\\/", "/")
    candidates = [u for u in PDF_RE.findall(html) if "/files/" in u]
    if not candidates:
        raise FatalError("Could not find a PDF URL in the page (is it a heyzine flipbook?).")
    return candidates[0]


def resolve_pdf_url(url: str) -> str:
    url = urldefrag(url)[0]
    if urlparse(url).path.lower().endswith(".pdf"):
        return url
    if "heyzine.com" in urlparse(url).netloc:
        return find_heyzine_pdf_url(url)
    raise FatalError(f"Don't know how to find the PDF behind {url}. Download it and pass the file path instead.")


def download(pdf_url: str, out: Path, referer: str) -> None:
    """Resumable download into `out` (via out.pdf.part).  Network errors propagate to the caller's retry."""
    part = out.with_suffix(out.suffix + ".part")
    while True:
        have = part.stat().st_size if part.exists() else 0
        headers = {"Referer": referer}
        if have:
            headers["Range"] = f"bytes={have}-"
        try:
            resp = _open(pdf_url, headers)
        except urllib.error.HTTPError as e:
            if e.code == 416:  # already complete
                break
            raise
        if have and resp.status != 206:  # server ignored Range; restart
            have = 0
        total = int(resp.headers.get("Content-Length", 0)) + have
        received = 0
        with open(part, "ab" if have else "wb") as f:
            while chunk := resp.read(1 << 20):
                f.write(chunk)
                have += len(chunk)
                received += len(chunk)
                if total:
                    print(f"\r  {have / 1e6:.1f}/{total / 1e6:.1f} MB ({have * 100 // total}%)", end="", flush=True)
        print()
        if not total or have >= total:
            break
        if not received:
            raise OSError("download stalled")
    with open(part, "rb") as f:
        if f.read(5) != b"%PDF-":
            raise FatalError(f"Downloaded file is not a PDF: {part}")
    part.rename(out)


def fetch_source(source: str, out: Path) -> None:
    """Put the PDF for `source` at `out`."""
    if is_url(source):
        pdf_url = resolve_pdf_url(source)
        print(f"PDF: {pdf_url}")
        download(pdf_url, out, urldefrag(source)[0])
        print(f"Saved {out} ({out.stat().st_size / 1e6:.1f} MB)")
        return
    src = Path(source).expanduser().resolve()
    if not src.exists():
        raise FatalError(f"Not found: {src}")
    if src != out.resolve():
        shutil.copy2(src, out)
