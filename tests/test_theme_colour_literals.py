"""A fixed text colour in a style sheet must come with its own background.

``color: #ccc`` was readable on the dark themes and nearly invisible on
Modern Light; text that sits on the theme's window takes a palette role
(``palette(window-text)``, ``hint_style()``) instead. A fixed colour is fine
over a fixed background (an image well, the black video preview), so the
rule only flags a style sheet that sets one without the other.

A fixed background is flagged as well: pictures sit on ``on_photo_canvas`` and
panels on palette roles. Two stay black or near it on purpose: the window on a
second monitor, and the histogram, whose channel colours need a dark ground.

Plugins are left out: they must run on releases that predate ``hint_style``.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_TEXT_COLOUR = re.compile(r"(?<![-\w])color\s*:\s*#[0-9a-fA-F]{3,8}")
_FIXED_BACKGROUND = re.compile(r"background(-color)?\s*:\s*#[0-9a-fA-F]{3,8}")
_DARK_ON_PURPOSE = {"Imervue/gui/multi_monitor_window.py", "Imervue/paint/histogram_dock.py"}


def _style_strings(tree: ast.AST):
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "setStyleSheet" and node.args):
            arg = node.args[0]
            parts = [arg] if isinstance(arg, ast.Constant) else list(ast.walk(arg))
            text = "".join(p.value for p in parts
                           if isinstance(p, ast.Constant) and isinstance(p.value, str))
            yield node.lineno, text


@pytest.fixture(scope="module")
def style_calls():
    """``(file, line, text)`` of every ``setStyleSheet`` call in the program."""
    return [(path.relative_to(_ROOT).as_posix(), line, text)
            for path in (_ROOT / "Imervue").rglob("*.py") if "__pycache__" not in path.parts
            for line, text in _style_strings(ast.parse(path.read_text(encoding="utf-8")))]


def test_no_fixed_text_colour_without_a_background(style_calls):
    assert [f"{file}:{line}" for file, line, text in style_calls
            if _TEXT_COLOUR.search(text) and "background" not in text] == []


def test_no_fixed_background(style_calls):
    fixed = {file for file, _line, text in style_calls if _FIXED_BACKGROUND.search(text)}
    assert fixed == _DARK_ON_PURPOSE


def test_the_rule_sees_a_bare_colour_and_lets_a_backed_one_pass():
    tree = ast.parse('w.setStyleSheet("color: #ccc;")\n'
                     'w.setStyleSheet("color: #ccc; background: #000;")\n'
                     'w.setStyleSheet("background-color: #222;")\n')
    flagged = [line for line, text in _style_strings(tree)
               if _TEXT_COLOUR.search(text) and "background" not in text]
    assert flagged == [1]
