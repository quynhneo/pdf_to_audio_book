"""English profile (lightly tested; the Vietnamese profile is the reference implementation)."""
from . import Language, register

ENGLISH = register(Language(
    code="en",
    name="English",
    default_voice="en-US-AriaNeural",
    voice_locale_prefix="en",
    ocr_languages=("en-US",),
    chapter_word="Chapter",
    part_word="Part",
    front_matter_title="Front matter",
    special_headings=("Preface", "Foreword", "Introduction", "Prologue", "Epilogue", "Afterword",
                      "Acknowledgments", "Acknowledgements", "Appendix", "Bibliography", "Glossary"),
    drop_cap_onsets=("", *"abcdefghijklmnopqrstuvwxyz", "ch", "sh", "th", "wh", "st", "tr", "pr", "pl",
                     "gr", "br", "cr", "fr"),
))
