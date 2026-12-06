"""Vietnamese profile."""
from . import Language, register

VIETNAMESE = register(Language(
    code="vi",
    name="Vietnamese",
    default_voice="vi-VN-HoaiMyNeural",  # female; vi-VN-NamMinhNeural is the male voice
    voice_locale_prefix="vi",
    ocr_languages=("vi-VT",),
    chapter_word="Chương",
    part_word="Phần",
    front_matter_title="Mở đầu",
    special_headings=("Lời kết", "Lời mở", "Lời tác giả", "Lời nói đầu", "Lời giới thiệu", "Chú mục",
                      "Phụ lục", "Tài liệu tham khảo", "Lời cảm ơn"),
    drop_cap_onsets=("", *"bcdeghiklmnopqrstuvxyađ", "ch", "gi", "kh", "ng", "ngh", "nh", "ph", "qu", "th", "tr"),
    fold_map={"đ": "d"},
))
