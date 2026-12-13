"""Completion feedback must not hide a subsequent scan or overwrite newer messages."""
import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QProgressBar, QWidget

from Imervue.gui.main_window_status import MainWindowStatusMixin


class StatusHost(QWidget, MainWindowStatusMixin):
    def __init__(self):
        super().__init__()
        self._status_label = QLabel(self)
        self._progress_bar = QProgressBar(self)
        self._progress_hide_timer = QTimer(self)
        self._progress_hide_timer.setSingleShot(True)
        self._progress_hide_timer.setInterval(40)
        self._progress_hide_timer.timeout.connect(self._hide_progress)


@pytest.fixture
def host(qapp):
    widget = StatusHost()
    yield widget
    widget.deleteLater()


def test_new_scan_cancels_previous_completion_hide(host):
    host.show_progress(5, 5)
    host.show_progress(1, 10)
    QTest.qWait(80)
    assert not host._progress_bar.isHidden()
    assert host._progress_bar.value() == 1
    assert "1/10" in host._status_label.text()
    host.show_progress(10, 10)
    QTest.qWait(80)
    assert host._progress_bar.isHidden()


def test_new_message_survives_previous_completion_timer(host):
    host.show_progress(1, 1)
    host.set_status("Cannot read image")
    QTest.qWait(80)
    assert host._status_label.text() == "Cannot read image"
    assert host._progress_bar.isHidden()


def test_unknown_total_stays_busy_until_real_completion(host):
    host.show_progress(0, 0)
    QTest.qWait(80)
    assert not host._progress_bar.isHidden()
    assert not host._progress_hide_timer.isActive()


@pytest.fixture
def status_window(qapp):
    from PySide6.QtWidgets import QMainWindow, QTabWidget
    from Imervue.gui.main_window_layout import MainWindowLayoutMixin
    from Imervue.system.modern_theme import MODERN_DARK, build_stylesheet

    class Window(QMainWindow, MainWindowLayoutMixin, MainWindowStatusMixin):
        pass

    viewport = QWidget()
    viewport.resize(800, 480)
    window = Window(viewport)
    window.setWindowFlags(Qt.WindowType.Widget)
    window.setStyleSheet(build_stylesheet(MODERN_DARK))
    window._main_tabs = QTabWidget()
    for title in ("Viewer", "Modify", "Paint"):
        window._main_tabs.addTab(QWidget(), title)
    window.setCentralWidget(window._main_tabs)
    window._build_status_bar()
    window.resize(800, 480)
    viewport.show()
    qapp.processEvents()
    yield window
    viewport.close()
    viewport.deleteLater()


def test_image_fields_do_not_force_a_wider_window(status_window, qapp):
    window = status_window
    window.update_status_info(index="1023 / 65535", resolution="16384 × 16384",
                              size="512.68 MB", zoom="125.0%", cursor="x 16000 y 10000",
                              label="yellow")
    window.show_progress(123, 10234)
    original = "C:/some/very/long/folder/" * 6 + "image.png"
    window.set_status(original)
    for _ in range(3):
        qapp.processEvents()
    assert window.width() == 800
    assert window._status_label.toolTip() == original
    assert window._status_label.text() != original
    assert window._status_label.text().endswith(original[-1])
    assert window._status_label.fontMetrics().horizontalAdvance(
        window._status_label.text()) <= window._status_label.width()
    fields = window._status_fields
    assert "x 16000 y 10000" in fields.toolTip()
    assert "color: black" in window._status_info_label.styleSheet()
    for field in fields.findChildren(QLabel):
        if field.isVisible():
            assert field.width() >= field.sizeHint().width()
    window.resize(5000, 480)
    qapp.processEvents()
    assert window.width() == 5000
    assert all(f.isVisible() for f in fields.findChildren(QLabel))
    assert window._status_label.text() == original


def test_other_workspaces_do_not_show_stale_viewer_information(status_window, qapp):
    window = status_window
    window.update_status_info(zoom="125%")
    qapp.processEvents()
    assert window._status_info_zoom.isVisible()
    for index in (1, 2):
        window._main_tabs.setCurrentIndex(index)
        assert not window._status_info_zoom.isVisible()
    window._main_tabs.setCurrentIndex(0)
    assert window._status_info_zoom.isVisible()
    assert window._status_info_zoom.text() == "125%"
    window.clear_status_info()
    assert window._status_info_zoom.isHidden()
    assert not window._status_fields.toolTip()
