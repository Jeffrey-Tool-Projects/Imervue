"""Files from a launch open in tabs of their own in the running window."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QTabBar

from Imervue.gui.main_window_tabs import MainWindowTabsMixin


class _Host(MainWindowTabsMixin):
    def __init__(self):
        self._tab_bar = QTabBar()
        self._image_tabs: list[dict] = []
        self._tab_switching = False
        self.calls: list = []
        self._main_tabs = SimpleNamespace(currentIndex=lambda: 2,
                                          setCurrentIndex=lambda i: self.calls.append(("main", i)))
        self.minimized = True

    def isMinimized(self):
        return self.minimized

    def showNormal(self):
        self.calls.append("normal")

    def raise_(self):
        self.calls.append("raise")

    def activateWindow(self):
        self.calls.append("activate")

    def navigate_to_path(self, path):
        self.calls.append(("navigate", path))

    def _on_tab_changed(self, idx):
        self.calls.append(("open_tab", self._image_tabs[idx]["path"]))


@pytest.fixture
def host(qapp):
    made = _Host()
    yield made
    made._tab_bar.deleteLater()


def test_each_file_opens_in_a_tab_of_its_own(host, tmp_path):
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    a.write_bytes(b"")
    b.write_bytes(b"")
    host._new_tab()                                   # an empty tab is reused
    host.open_launch_paths([str(a), str(tmp_path / "gone.png"), str(b)])
    assert [tab["path"] for tab in host._image_tabs] == [str(a), str(b)]
    assert host._tab_bar.currentIndex() == 1
    assert host.calls[:3] == ["normal", "raise", "activate"]
    assert ("main", 0) in host.calls and host.calls[-1] == ("open_tab", str(b))


def test_a_tab_holding_a_file_is_kept(host, tmp_path):
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    a.write_bytes(b"")
    b.write_bytes(b"")
    host.open_launch_paths([str(a)])
    host.open_launch_paths([str(b)])
    assert [tab["path"] for tab in host._image_tabs] == [str(a), str(b)]


def test_a_folder_is_browsed_and_nothing_existing_only_raises(host, tmp_path):
    host.minimized = False
    host.open_launch_paths([str(tmp_path / "gone.png")])
    assert host.calls == ["raise", "activate"]
    host.open_launch_paths([str(tmp_path)])
    assert host.calls[-1] == ("navigate", str(tmp_path)) and host._image_tabs == []
