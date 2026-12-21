"""The first run starts in the system's language; a saved choice is never changed."""
from __future__ import annotations

import pytest

from Imervue.system.first_run_language import adopt_system_language, language_for_locale
from Imervue.user_settings.user_setting_dict import user_setting_dict


@pytest.mark.parametrize(("name", "expected"), [
    ("zh_TW", "Traditional_Chinese"), ("zh-Hant-HK", "Traditional_Chinese"),
    ("zh-HK", "Traditional_Chinese"), ("zh_MO", "Traditional_Chinese"),
    ("zh_CN", "Chinese"), ("zh-Hans-SG", "Chinese"), ("zh", "Chinese"),
    ("ja-JP", "Japanese"), ("ko_KR", "Korean"),
    ("en-US", "English"), ("es-ES", "English"), ("", "English"),
])
def test_language_for_locale(name, expected):
    assert language_for_locale(name) == expected


def test_the_first_run_takes_the_most_preferred_system_language():
    user_setting_dict["language"] = "English"
    assert adopt_system_language(first_run=True, locale_names=["ja-JP", "en-US"]) == "Japanese"
    assert user_setting_dict["language"] == "Japanese"


@pytest.mark.parametrize(("first_run", "names"), [(False, ["ko-KR"]), (True, [])])
def test_a_saved_choice_or_no_system_language_changes_nothing(first_run, names):
    user_setting_dict["language"] = "Traditional_Chinese"
    assert adopt_system_language(first_run=first_run, locale_names=names) is None
    assert user_setting_dict["language"] == "Traditional_Chinese"
