"""Plugins can be turned off without deleting them."""
from __future__ import annotations

from pathlib import Path

from Imervue.plugin import plugin_discovery
from Imervue.plugin.plugin_switches import (
    DISABLED_KEY,
    disabled_plugins,
    is_plugin_enabled,
    set_plugin_enabled,
)
from Imervue.plugin.status import status_registry
from Imervue.user_settings.user_setting_dict import user_setting_dict


def test_switching_a_plugin_off_and_on():
    assert is_plugin_enabled("alpha")
    set_plugin_enabled("alpha", False)
    assert not is_plugin_enabled("alpha")
    assert user_setting_dict[DISABLED_KEY] == ["alpha"]
    set_plugin_enabled("alpha", True)
    assert is_plugin_enabled("alpha") and disabled_plugins() == set()


def test_a_malformed_setting_turns_nothing_off():
    user_setting_dict[DISABLED_KEY] = "alpha"
    assert disabled_plugins() == set()
    user_setting_dict[DISABLED_KEY] = ["alpha", 3]
    assert disabled_plugins() == {"alpha"}


def _write_plugin(root: Path, name: str) -> None:
    folder = root / name
    folder.mkdir()
    (folder / "__init__.py").write_text(
        "from Imervue.plugin.plugin_base import ImervuePlugin\n"
        f"class P(ImervuePlugin):\n    plugin_name = {name!r}\n"
        "plugin_class = P\n", encoding="utf-8")


def test_a_turned_off_plugin_is_not_loaded_and_reported(tmp_path):
    _write_plugin(tmp_path, "zzz_switch_on")
    _write_plugin(tmp_path, "zzz_switch_off")
    set_plugin_enabled("zzz_switch_off", False)
    scope = "window:switch-test"
    try:
        loaded = [cls.plugin_name for cls in plugin_discovery._plugin_classes([tmp_path], scope=scope)]
        assert loaded == ["zzz_switch_on"]
        rows = {row.name: row.status for row in status_registry.snapshot(scope)
                if row.scope == scope}
        assert rows == {"zzz_switch_off": "unloaded"}
        assert plugin_discovery.plugin_names([tmp_path]) == ["zzz_switch_off", "zzz_switch_on"]
    finally:
        status_registry.clear(scope)


def test_manage_plugins_lists_every_plugin_with_a_switch(qapp, tmp_path):
    from types import SimpleNamespace

    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMainWindow

    from Imervue.menu import plugin_menu
    _write_plugin(tmp_path, "zzz_listed")
    host = QMainWindow()
    host.plugin_manager = SimpleNamespace(plugins=[], _plugin_dirs=[tmp_path],
                                          status_scope="window:none")
    dialog = plugin_menu._PluginManageDialog(host)
    try:
        item = dialog._switches.item(0)
        assert item.text() == "zzz_listed" and item.checkState() == Qt.CheckState.Checked
        item.setCheckState(Qt.CheckState.Unchecked)
        assert not is_plugin_enabled("zzz_listed")
    finally:
        dialog.deleteLater()
        host.deleteLater()
