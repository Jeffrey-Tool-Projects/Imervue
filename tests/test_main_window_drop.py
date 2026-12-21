"""Tests for the main window's drag-and-drop coverage — Phase 34c.

Focuses on the predicate (``_is_supported_drop``) and the dispatch
(``_open_dropped_path``) rather than the QDropEvent plumbing, which
needs a live X server / Wayland session to actually fire.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from Imervue.Imervue_main_window import ImervueMainWindow
from tests._toast_spy import ToastSpy as _ToastSpy


# ---------------------------------------------------------------------------
# _is_supported_drop — pure predicate
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("ext", [
    ".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp",
    ".gif", ".cr2", ".nef", ".arw", ".dng",
    # These used to be refused although the viewer opens them.
    ".heic", ".avif", ".jxl", ".mp4",
])
def test_supported_drop_accepts_image_extensions(tmp_path: Path, ext: str):
    fake = tmp_path / f"x{ext}"
    fake.write_bytes(b"")
    assert ImervueMainWindow._is_supported_drop(str(fake))


@pytest.mark.parametrize("ext", [".txt", ".mp3", ".pdf", ".exe", ""])
def test_supported_drop_rejects_other_extensions(tmp_path: Path, ext: str):
    fake = tmp_path / f"x{ext}"
    fake.write_bytes(b"")
    assert not ImervueMainWindow._is_supported_drop(str(fake))


def test_supported_drop_accepts_directory(tmp_path: Path):
    folder = tmp_path / "snaps"
    folder.mkdir()
    assert ImervueMainWindow._is_supported_drop(str(folder))


def test_supported_drop_extension_is_case_insensitive(tmp_path: Path):
    fake = tmp_path / "PHOTO.JPG"
    fake.write_bytes(b"")
    assert ImervueMainWindow._is_supported_drop(str(fake))


# ---------------------------------------------------------------------------
# _open_dropped_path — dispatch logic via stubbed surfaces
# ---------------------------------------------------------------------------


class _FakeViewer:
    """Stand-in for ``GPUImageView`` so we don't need GL."""


class _StubMainWindow:
    """Bare attribute surface needed by ``_open_dropped_path`` — bound
    to the production method so we exercise the real dispatch."""

    def __init__(self, tab_kind: str = "browse", tab_index: int = 0):
        self.viewer = _FakeViewer()
        self.toast = _ToastSpy()
        self._open_startup_folder_calls: list[str] = []
        self.calls: list = []
        self._tab_kind = tab_kind
        self._tab_index = tab_index
        self._main_tabs = SimpleNamespace(
            currentIndex=lambda: self._tab_index,
            setCurrentIndex=lambda index: self.calls.append(("tab", index)))
        self.modify_panel = SimpleNamespace(
            bind_to_path=lambda path: self.calls.append(("bind", path)))

    def _drop_tab_kind(self):
        return self._tab_kind

    def edit_video(self, path):
        self.calls.append(("edit_video", path))

    def navigate_to_path(self, path):
        self.calls.append(("navigate", path))

    def _open_startup_folder(self, folder: str):
        self._open_startup_folder_calls.append(folder)

    _open_dropped_path = ImervueMainWindow._open_dropped_path


def test_open_dropped_folder_routes_to_open_startup_folder(qapp, tmp_path):
    main = _StubMainWindow()
    main._open_dropped_path(str(tmp_path))   # noqa: SLF001
    assert main._open_startup_folder_calls == [str(tmp_path)]   # noqa: SLF001
    assert main.toast.calls == []


def test_open_dropped_image_calls_open_path(qapp, tmp_path, monkeypatch):
    src = tmp_path / "shot.png"
    src.write_bytes(b"")
    main = _StubMainWindow()
    captured = {}

    def fake_open_path(*, main_gui, path):
        captured["main_gui"] = main_gui
        captured["path"] = path

    monkeypatch.setattr(
        "Imervue.gui.main_window_navigation.open_path", fake_open_path,
    )
    main._open_dropped_path(str(src))   # noqa: SLF001
    assert captured["path"] == str(src)
    assert captured["main_gui"] is main.viewer
    assert main.toast.calls == []


def test_open_dropped_image_failure_surfaces_toast(qapp, tmp_path, monkeypatch):
    src = tmp_path / "broken.png"
    src.write_bytes(b"")
    main = _StubMainWindow()

    def fake_open_path(*, main_gui, path):
        raise RuntimeError("decoder boom")

    monkeypatch.setattr(
        "Imervue.gui.main_window_navigation.open_path", fake_open_path,
    )
    main._open_dropped_path(str(src))   # noqa: SLF001
    assert main.toast.calls and main.toast.calls[0][0] == "error"
    assert "broken.png" in main.toast.calls[0][1]


def test_open_dropped_path_silent_for_missing_file(qapp, tmp_path, monkeypatch):
    """A path that doesn't exist on disk is not a folder OR a file —
    the dispatch should bail out without raising."""
    main = _StubMainWindow()
    monkeypatch.setattr(
        "Imervue.gui.main_window_navigation.open_path",
        lambda **_: pytest.fail("open_path should not run for missing files"),
    )
    main._open_dropped_path(str(tmp_path / "ghost.png"))   # noqa: SLF001
    assert main._open_startup_folder_calls == []   # noqa: SLF001



# --- a drop opens on the tab it landed on ----------------------------------------

from Imervue.gui.main_window_navigation import drop_destination  # noqa: E402


@pytest.mark.parametrize(("tab", "is_dir", "is_video", "expected"), [
    ("video", False, True, "video"),
    ("video", False, False, "browse"),     # a photo dropped on Video Edit
    ("video", True, False, "browse"),
    ("modify", False, False, "modify"),
    ("modify", False, True, "browse"),     # a video cannot be developed
    ("modify", True, False, "browse"),
    ("browse", False, True, "browse"),
])
def test_drop_destination(tab, is_dir, is_video, expected):
    assert drop_destination(tab, is_dir=is_dir, is_video=is_video) == expected


def test_a_video_dropped_on_video_edit_opens_there(qapp, tmp_path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"")
    main = _StubMainWindow(tab_kind="video", tab_index=4)
    main._open_dropped_path(str(clip))   # noqa: SLF001
    assert main.calls == [("edit_video", str(clip))]


def test_a_photo_dropped_on_modify_is_developed_there(qapp, tmp_path):
    photo = tmp_path / "shot.png"
    photo.write_bytes(b"")
    main = _StubMainWindow(tab_kind="modify", tab_index=1)
    main._open_dropped_path(str(photo))   # noqa: SLF001
    assert main.calls == [("navigate", str(photo)), ("bind", str(photo))]


def test_a_drop_the_tab_cannot_take_switches_to_the_viewer(qapp, tmp_path):
    main = _StubMainWindow(tab_kind="video", tab_index=4)
    main._open_dropped_path(str(tmp_path))   # noqa: SLF001
    assert main.calls == [("tab", 0)]
    assert main._open_startup_folder_calls == [str(tmp_path)]   # noqa: SLF001
