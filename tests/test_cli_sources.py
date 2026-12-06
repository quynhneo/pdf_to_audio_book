import json

import pytest

from pdf_to_audio_book import sources
from pdf_to_audio_book.cli import parse_args, with_retries
from pdf_to_audio_book.errors import FatalError


def test_book_name_from_sources():
    assert sources.book_name("https://heyzine.com/flip-book/abc123.html#page/14") == "abc123"
    assert sources.book_name("https://example.com/files/My%20Book.pdf") == "My_20Book"
    assert sources.book_name("/tmp/some dir/novel.pdf") == "novel"


def test_unsupported_url_is_a_fatal_error():
    with pytest.raises(FatalError):
        sources.resolve_pdf_url("https://example.com/viewer/123")


def test_direct_pdf_url_is_used_as_is():
    assert sources.resolve_pdf_url("https://example.com/a/b.pdf#x") == "https://example.com/a/b.pdf"


def test_config_file_supplies_defaults_and_cli_overrides(tmp_path):
    cfg = tmp_path / "book.json"
    cfg.write_text(json.dumps({"source": "x.pdf", "language": "vi", "by_chapter": True, "rate": "-5%"}))
    _, args = parse_args(["--config", str(cfg), "--rate=-10%"])
    assert (args.source, args.language, args.by_chapter, args.rate) == ("x.pdf", "vi", True, "-10%")


def test_config_rejects_unknown_keys(tmp_path):
    cfg = tmp_path / "book.json"
    cfg.write_text(json.dumps({"colour": "red"}))
    with pytest.raises(SystemExit):
        parse_args(["--config", str(cfg)])


def test_with_retries_retries_ordinary_errors_but_not_fatal_ones():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise OSError("network down")
        return "ok"

    assert with_retries(flaky, "t", attempts=5, wait=0) == "ok" and len(calls) == 3

    fatal_calls = []

    def fatal():
        fatal_calls.append(1)
        raise FatalError("bad input")

    with pytest.raises(FatalError):
        with_retries(fatal, "t", attempts=5, wait=0)
    assert len(fatal_calls) == 1
