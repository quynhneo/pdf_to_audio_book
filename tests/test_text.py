from pdf_to_audio_book.extract import parse_pages, strip_page_furniture
from pdf_to_audio_book.text import make_chunks, merge_paragraphs, safe_name


def test_parse_pages_ranges_and_open_ends():
    assert parse_pages("2-3,6", 10) == [1, 2, 5]
    assert parse_pages("8-", 10) == [7, 8, 9]
    assert parse_pages(None, 3) == [0, 1, 2]


def test_strip_page_furniture_removes_running_header_and_page_numbers():
    raw = {i: ["My Book - 12", f"Body text of page {i}.", str(i + 10)] for i in range(6)}
    pages = strip_page_furniture(raw)
    assert all(blocks == [f"Body text of page {i}."] for i, blocks in pages.items())


def test_merge_paragraphs_joins_split_sentences():
    assert merge_paragraphs(["The cat sat on", "the mat.", "New paragraph."]) == [
        "The cat sat on the mat.", "New paragraph."]


def test_make_chunks_respects_limit_and_sentence_boundaries():
    para = " ".join(f"Sentence number {n} is here." for n in range(40))
    chunks = make_chunks([para], 120)
    assert all(len(c) <= 120 for c in chunks)
    assert all(c.endswith(".") for c in chunks)


def test_make_chunks_splits_a_single_overlong_sentence():
    chunks = make_chunks(["word " * 100], 50)
    assert len(chunks) > 1 and all(len(c) <= 50 for c in chunks)


def test_safe_name_keeps_unicode_letters():
    assert safe_name("Chương 1: Chữ Quốc ngữ!") == "Chương_1_Chữ_Quốc_ngữ"
