"""Tests for the old-text → new-text mapping behind the live language switch."""
from Imervue.multi_language.chinese import chinese_word_dict
from Imervue.multi_language.english import english_word_dict
from Imervue.multi_language.retranslation import merge_lookups, text_lookup, translate_text
from Imervue.multi_language.traditional_chinese import traditional_chinese_word_dict

ENGLISH = {"open": "Open", "save": "Save", "size": "Size", "ok": "OK"}


def test_lookup_maps_each_key_to_the_new_language():
    new = {"open": "開啟", "save": "儲存", "size": "大小", "ok": "OK"}
    lookup = text_lookup(ENGLISH, new, ENGLISH)
    assert lookup == {"Open": "開啟", "Save": "儲存", "Size": "大小"}


def test_lookup_skips_unchanged_empty_and_non_string_values():
    old = {"a": "Same", "b": "", "c": "Text", "d": None}
    new = {"a": "Same", "b": "x", "c": "  ", "d": "y"}
    assert text_lookup(old, new, {}) == {}


def test_missing_keys_fall_back_to_english_on_both_sides():
    # The old language lacks "save", so the UI showed the English default.
    old = {"open": "開啟"}
    new = {"open": "打开", "save": "保存"}
    lookup = text_lookup(old, new, ENGLISH)
    assert lookup["開啟"] == "打开"
    assert lookup["Save"] == "保存"
    # A key the new language lacks goes back to English.
    assert text_lookup({"save": "儲存"}, {}, ENGLISH) == {"儲存": "Save"}


def test_shared_old_text_keeps_the_first_key():
    old = {"a": "Open", "b": "Open"}
    new = {"a": "開啟", "b": "打開"}
    assert text_lookup(old, new, {}) == {"Open": "開啟"}


def test_empty_dictionaries_give_an_empty_lookup():
    assert text_lookup({}, {}, {}) == {}


def test_merge_lookups_prefers_the_first():
    assert merge_lookups({"a": "1"}, {"a": "2", "b": "3"}) == {"a": "1", "b": "3"}
    assert merge_lookups() == {}


def test_translate_exact_and_unknown_text():
    lookup = {"Open": "開啟"}
    assert translate_text("Open", lookup) == "開啟"
    assert translate_text("photo.jpg", lookup) is None
    assert translate_text("", lookup) is None
    assert translate_text(None, lookup) is None
    assert translate_text("   ", lookup) is None


def test_translate_keeps_whitespace_and_trailing_punctuation():
    lookup = {"Size": "大小", "Open": "開啟"}
    assert translate_text("  Size ", lookup) == "  大小 "
    assert translate_text("Size:", lookup) == "大小:"
    assert translate_text("Size：", lookup) == "大小："
    assert translate_text("Open…", lookup) == "開啟…"
    assert translate_text("Open...", lookup) == "開啟..."
    assert translate_text("Size: ", lookup) == "大小: "
    # A bare suffix or an unknown core is left alone.
    assert translate_text(":", lookup) is None
    assert translate_text("Width:", lookup) is None


def test_translate_keeps_the_value_after_a_known_name():
    lookup = {"Brightness": "亮度", "Rating": "評等"}
    assert translate_text("Brightness: +10", lookup) == "亮度: +10"
    assert translate_text("Rating：3 ×", lookup) == "評等：3 ×"
    # Only the first separator splits; the value is kept verbatim.
    assert translate_text("Rating: a: b", lookup) == "評等: a: b"
    # Unknown names, a missing value or a missing name are left alone.
    assert translate_text("Folder: Brightness", lookup) is None
    assert translate_text("Brightness: ", lookup) == "亮度: "
    assert translate_text(": 10", lookup) is None


def test_exact_match_wins_over_suffix_rule():
    lookup = {"Open…": "開啟檔案…", "Open": "開啟"}
    assert translate_text("Open…", lookup) == "開啟檔案…"


def test_real_dictionaries_round_trip_most_menu_strings():
    forward = text_lookup(english_word_dict, traditional_chinese_word_dict, english_word_dict)
    back = text_lookup(traditional_chinese_word_dict, english_word_dict, english_word_dict)
    key = "menu_bar_language"
    shown = traditional_chinese_word_dict[key]
    if shown != english_word_dict[key]:
        assert forward[english_word_dict[key]] == shown
        assert back[shown] == english_word_dict[key]
    to_simplified = text_lookup(traditional_chinese_word_dict, chinese_word_dict,
                                english_word_dict)
    assert all(isinstance(v, str) and v for v in to_simplified.values())


def test_mnemonic_safe_doubles_every_ampersand():
    from Imervue.multi_language.retranslation import mnemonic_safe
    assert mnemonic_safe("Tags & Albums") == "Tags && Albums"
    assert mnemonic_safe("No ampersand") == "No ampersand"


def test_an_escaped_label_is_translated_and_escaped_again():
    from Imervue.multi_language.retranslation import translate_text
    lookup = {"Tags & Albums": "標籤 & 相簿", "Library & Metadata: ": "x"}
    assert translate_text("Tags && Albums", lookup) == "標籤 && 相簿"
    assert translate_text("Unknown && Thing", lookup) is None
