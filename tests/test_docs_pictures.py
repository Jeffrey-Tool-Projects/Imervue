"""The film and the pictures the READMEs and the manual show are there, and each one is used."""
from __future__ import annotations

import re
import struct
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_MEDIA = re.compile(r"Description/(?:Images|Video)/[\w./-]+\.\w+")
_FILM = re.compile(r"_static/(intro_[\w-]+\.mp4)")
_READMES = sorted([_ROOT / "README.md", *(_ROOT / "README").glob("README_*.md")])
_MANUALS = sorted((_ROOT / "docs").glob("*/index.rst"))
_PAGES = [*_READMES, *_MANUALS]


def _shown(page: Path) -> set[str]:
    """The files of ``Description/`` a page names."""
    text = page.read_text(encoding="utf-8")
    return {*_MEDIA.findall(text), *(f"Description/Video/{name}" for name in _FILM.findall(text))}


def _pictures() -> list[Path]:
    return sorted((_ROOT / "Description" / "Images").rglob("*.webp"))


def test_ten_readmes_and_ten_manuals_are_checked():
    assert (len(_READMES), len(_MANUALS)) == (10, 10)


@pytest.mark.parametrize("page", _PAGES, ids=lambda page: str(page.relative_to(_ROOT)))
def test_every_film_and_picture_a_page_shows_exists(page):
    shown = _shown(page)
    assert any(name.endswith(".mp4") for name in shown), "the page leads to the film"
    assert [name for name in sorted(shown) if not (_ROOT / name).is_file()] == []


def test_the_readme_takes_them_from_the_branch_that_has_them_first():
    """PyPI needs whole addresses; ``main`` gets a new picture only with the next release."""
    text = (_ROOT / "README.md").read_text(encoding="utf-8")
    assert "Imervue/dev/Description/Images/" in text and "blob/dev/Description/Video/" in text
    assert "/main/Description/" not in text


@pytest.mark.parametrize("page", _PAGES, ids=lambda page: str(page.relative_to(_ROOT)))
def test_no_page_still_names_the_old_pictures(page):
    text = page.read_text(encoding="utf-8")
    assert "docs/images/" not in text and "image:: /images/" not in text


def test_no_picture_is_left_over():
    used = set().union(*(_shown(page) for page in _PAGES))
    names = [picture.relative_to(_ROOT).as_posix() for picture in _pictures()]
    assert names, "Description/Images holds the pictures"
    assert [name for name in names if name not in used] == []


def test_every_language_has_the_same_pictures():
    folders = [folder for folder in (_ROOT / "Description" / "Images").iterdir() if folder.is_dir()]
    names = {folder.name: sorted(p.name for p in folder.glob("*.webp")) for folder in folders}
    assert names["en"] and all(found == names["en"] for found in names.values()), names


def test_the_pictures_are_webp_files():
    for picture in _pictures():
        head = picture.read_bytes()[:12]
        assert head[:4] == b"RIFF" and head[8:] == b"WEBP", picture.name
        assert struct.unpack("<I", head[4:8])[0] + 8 == picture.stat().st_size, "cut short"
