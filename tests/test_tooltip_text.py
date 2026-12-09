"""Tests for the help-text helpers in ``Imervue.gui.tooltip_text``."""
from Imervue.gui.tooltip_text import plain_help, plain_label


def test_plain_help_keeps_ampersands_literal(qapp):
    assert plain_help("Owner & help.") == "Owner & help"
    assert plain_help("Save && close") == "Save && close"
    # A label drops the mnemonic marker instead.
    assert plain_label("Owner & help.") == "Owner  help"


def test_plain_help_reads_rich_text_and_trims_display_punctuation(qapp):
    assert plain_help("<qt>Owner &amp; help.</qt>") == "Owner & help"
    assert plain_help("  Pick a value：") == "Pick a value"
    assert plain_help("Loading…") == "Loading"


def test_plain_help_of_empty_or_punctuation_only_text(qapp):
    assert plain_help("") == ""
    assert plain_help(" ... ") == ""
