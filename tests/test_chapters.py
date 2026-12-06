import pytest

from pdf_to_audio_book.chapters import (build_vocab, detect_headings, fix_drop_cap, is_garbage, marked_sections,
                                        repair_openers)
from pdf_to_audio_book.languages import get_language

VI = get_language("vi")
EN = get_language("en")


def test_unknown_language_lists_choices():
    with pytest.raises(ValueError, match="vi"):
        get_language("xx")


def test_vietnamese_heading_matching_ignores_case_and_ocr_accent_noise():
    assert VI.match_chapter("CHƯƠNG 12") == 12
    assert VI.match_chapter("CHUONG 3.") == 3
    assert VI.match_chapter("Chương 9:") is None  # trailing colon = table-of-contents entry
    assert VI.match_chapter("Chương trình học") is None
    assert VI.match_part("PHẦN 4") == 4
    assert VI.is_special_heading("LỜI KẾT")


def pages(**by_page):
    return {int(k[1:]): v for k, v in by_page.items()}


def test_detects_chapters_parts_and_skips_table_of_contents_entries():
    raw = pages(
        p0=["Nội dung", "Chương 1: Mở đầu Một câu chuyện", "Chương 2: Tiếp theo"],  # TOC page
        p1=["PHẦN 1", "Không có gì quý hơn", "Độc lập tự do"],                       # part divider
        p2=["CHƯƠNG 1", "Chữ Quốc ngữ", "Thanh sinh ra ở một vùng quê."],
        p3=["Nội dung tiếp tục ở trang này."],
        p4=["CHƯƠNG 2", "Thoát Trung!", "- Thanh thấy sao?"],                         # dialogue is not a title
        p5=["LỜI KẾT", "Làm ăn", "Các em yêu quý, chúng ta đã đi một chặng đường dài."],
    )
    marks = detect_headings(raw, sorted(raw), VI)
    assert sorted(marks) == [1, 2, 4, 5]
    assert marks[2][2] == "Chương 1. Chữ Quốc ngữ"
    assert marks[4][2] == "Chương 2. Thoát Trung!"
    assert raw[4] == ["- Thanh thấy sao?"]
    assert marks[5][0] == "special" and marks[5][2] == "Lời kết. Làm ăn"

    sections = list(marked_sections(marks, sorted(raw), VI))
    assert [s[0] for s in sections] == ["Mở_đầu", "Chương_1_Chữ_Quốc_ngữ", "Chương_2_Thoát_Trung", "Lời_kết"]
    assert sections[1][1].startswith("Phần 1. Không có gì quý hơn độc lập tự do. Chương 1.")
    assert sections[1][2] == [2, 3]  # the divider page itself isn't read


def test_chapter_numbers_must_increase():
    raw = pages(p0=["CHƯƠNG 7", "Quá sớm"], p1=["CHƯƠNG 1", "Đúng"], p2=["CHƯƠNG 1", "Lặp lại"])
    assert sorted(detect_headings(raw, [0, 1, 2], VI)) == [1]


def test_english_profile():
    raw = pages(p0=["CHAPTER 1", "The Beginning", "It was a dark night."], p1=["Epilogue", "The end."])
    marks = detect_headings(raw, [0, 1], EN)
    assert marks[0][2] == "Chapter 1. The Beginning"
    assert marks[1][0] == "special"


def vocab_from(text):
    return build_vocab({0: [text]})


def test_fix_drop_cap_uses_word_pair_frequency():
    book = "Thanh sinh ra ở quê. Thanh sinh ra và lớn lên. Hôm nay Thanh đi học. Hôm nay trời đẹp. " * 3
    vocab = vocab_from(book)
    assert fix_drop_cap("hanh sinh ra ở Nghệ Tĩnh", vocab, VI) == "Thanh sinh ra ở Nghệ Tĩnh"
    assert fix_drop_cap("ôm nay trời mưa", vocab, VI) == "Hôm nay trời mưa"


def test_fix_drop_cap_leaves_normal_text_and_unknown_fragments_alone():
    vocab = vocab_from("Thanh sinh ra. " * 5)
    assert fix_drop_cap("Trời đẹp quá", vocab, VI) == "Trời đẹp quá"
    assert fix_drop_cap("- Thanh ơi", vocab, VI) == "- Thanh ơi"
    assert fix_drop_cap("zq xyz abc", vocab, VI) == "zq xyz abc"


def test_repair_openers_drops_garbage_first_block():
    common = {0: ["Thanh đi học rất sớm mỗi ngày. " * 10]}
    raw = {**common, 1: ["C irn inh st m ăm cn ền min ng ết co n hắng", "Trong khuôn viên trường có vườn hoa."]}
    marks = {1: ("chapter", "c", "Chương 1")}
    assert is_garbage(raw[1][0], build_vocab(raw)[0])
    repair_openers(raw, marks, VI)
    assert raw[1] == ["Trong khuôn viên trường có vườn hoa."]
