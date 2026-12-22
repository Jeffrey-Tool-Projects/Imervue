"""Map the text the UI shows in one language to the same text in another.

Imervue builds its widgets with ``language_word_dict.get(key)`` and keeps only
the resulting string, not the key. Switching language without a restart
therefore works backwards: every string of the old language is mapped to the
string of the new language that has the same key, and each visible text found
in the map is replaced (see :mod:`Imervue.gui.live_language`).

Qt-free, so the mapping rules are tested without widgets.
"""
from __future__ import annotations

import re
from collections.abc import Mapping

# Punctuation a label may carry after its translated text ("Size:", "Open…").
_SUFFIXES = (":", "：", "…", "...")
# Separators between a translated name and a value ("Brightness: +10").
_SEPARATORS = (": ", "：")


def text_lookup(old_words: Mapping[str, str], new_words: Mapping[str, str],
                fallback: Mapping[str, str]) -> dict[str, str]:
    """Return ``{old text: new text}`` for every key whose text changes.

    *fallback* (the English dictionary) stands in for a key either language
    lacks, which is what ``.get(key, english)`` showed. When two keys share an
    old text but differ in the new language, the first key wins.
    """
    old_view = {**fallback, **old_words}
    new_view = {**fallback, **new_words}
    lookup: dict[str, str] = {}
    for key, old_text in old_view.items():
        new_text = new_view.get(key)
        if (isinstance(old_text, str) and isinstance(new_text, str)
                and old_text.strip() and new_text.strip() and old_text != new_text):
            lookup.setdefault(old_text, new_text)
    return lookup


def merge_lookups(*lookups: Mapping[str, str]) -> dict[str, str]:
    """Combine lookups; an old text keeps the translation of the first lookup naming it."""
    merged: dict[str, str] = {}
    for lookup in lookups:
        for old_text, new_text in lookup.items():
            merged.setdefault(old_text, new_text)
    return merged


def mnemonic_safe(text: str) -> str:
    """*text* for a menu, action or button label, its ``&`` shown as written.

    Qt reads a single ``&`` as the mnemonic marker and hides it, so
    "Tags & Albums" rendered as "Tags  Albums". Doubling it shows one ``&``.
    """
    return text.replace("&", "&&")


_MNEMONIC_SUFFIX = re.compile(r"\(&[A-Za-z0-9]\)$")


def without_mnemonic(text: str) -> str:
    """*text* without a ``(&X)`` suffix or a single ``&`` marker (``&&`` is kept)."""
    suffix = _MNEMONIC_SUFFIX.search(text)
    if suffix is not None:
        text = text[:suffix.start()].rstrip()
    return re.sub(r"&(?!&)", "", text.replace("&&", "\0")).replace("\0", "&&")


def translate_text(text: str | None, lookup: Mapping[str, str]) -> str | None:
    """Return *text* in the new language, or ``None`` when it is not a known UI string.

    Besides an exact match, surrounding whitespace and one trailing colon or
    ellipsis are kept around a translated core ("Size:" becomes "大小:"), and
    a known name before a value keeps the value ("Brightness: +10" becomes
    "亮度: +10").
    """
    if not text:
        return None
    exact = lookup.get(text)
    if exact is not None:
        return exact
    stripped = without_mnemonic(text)
    if stripped != text:
        # A menu title with its Alt-key mnemonic: translated bare, the mnemonic
        # is put back by the menu bar afterwards (Imervue.menu.menu_mnemonics).
        return translate_text(stripped, lookup)
    if "&&" in text:
        # A label shown through mnemonic_safe: translate it as written, escape again.
        unescaped = translate_text(text.replace("&&", "&"), lookup)
        return None if unescaped is None else mnemonic_safe(unescaped)
    core = text.strip()
    if not core:
        return None
    lead = text[:len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    translated = lookup.get(core)
    if translated is None:
        translated = _translate_with_suffix(core, lookup)
    if translated is None:
        translated = _translate_name_before_value(core, lookup)
    if translated is None:
        return None
    return f"{lead}{translated}{trail}"


def _translate_with_suffix(core: str, lookup: Mapping[str, str]) -> str | None:
    for suffix in _SUFFIXES:
        if core.endswith(suffix) and len(core) > len(suffix):
            base = lookup.get(core[:-len(suffix)].rstrip())
            if base is not None:
                return f"{base}{suffix}"
    return None


def _translate_name_before_value(core: str, lookup: Mapping[str, str]) -> str | None:
    for separator in _SEPARATORS:
        name, found, value = core.partition(separator)
        if found and name and value:
            base = lookup.get(name)
            if base is not None:
                return f"{base}{separator}{value}"
    return None
