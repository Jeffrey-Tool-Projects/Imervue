"""Start in the system's language the first time Imervue runs.

Every new user started in English and had to find the Language menu in a
language they might not read. On the very first run (no settings file yet)
the UI language now follows the operating system's preferred language when
Imervue ships it; otherwise it stays English. A saved choice is never touched.
"""
from __future__ import annotations

from Imervue.user_settings.user_setting_dict import user_setting_dict

_TRADITIONAL_REGIONS = ("zh_tw", "zh_hk", "zh_mo", "zh_hant")


def language_for_locale(name: str) -> str:
    """The built-in UI language for a locale name such as ``zh_TW`` or ``zh-Hant-HK``."""
    lowered = name.replace("-", "_").lower()
    if lowered.startswith(_TRADITIONAL_REGIONS):
        return "Traditional_Chinese"
    if lowered.startswith("zh"):
        return "Chinese"
    if lowered.startswith("ja"):
        return "Japanese"
    if lowered.startswith("ko"):
        return "Korean"
    return "English"


def adopt_system_language(*, first_run: bool, locale_names: list[str]) -> str | None:
    """On the first run, make the system's language the UI language; return the one chosen.

    *locale_names* are the system's preferred UI languages, most preferred
    first (``QLocale.system().uiLanguages()``).
    """
    if not first_run or not locale_names:
        return None
    language = language_for_locale(locale_names[0])
    user_setting_dict["language"] = language
    return language
