"""
幻燈片播放
Slideshow mode — auto-advance through images with configurable interval and fade.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer, QVariantAnimation, QEasingCurve
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QSpinBox,
    QCheckBox, QPushButton,
)

if TYPE_CHECKING:
    from Imervue.gpu_image_view.gpu_image_view import GPUImageView

INTERVAL_KEY = "slideshow_interval_s"
FADE_KEY = "slideshow_fade"
_DEFAULT_INTERVAL_S = 3
_INTERVAL_RANGE = (1, 60)


def saved_slideshow_options() -> tuple[int, bool]:
    """The interval (seconds) and fade the last slideshow used; defaults for bad values."""
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    interval = user_setting_dict.get(INTERVAL_KEY)
    if (not isinstance(interval, int) or isinstance(interval, bool)
            or not _INTERVAL_RANGE[0] <= interval <= _INTERVAL_RANGE[1]):
        interval = _DEFAULT_INTERVAL_S
    fade = user_setting_dict.get(FADE_KEY)
    return interval, fade if isinstance(fade, bool) else True


def remember_slideshow_options(interval_s: int, fade: bool) -> None:
    """Keep the slideshow's interval and fade for the next one."""
    from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict
    user_setting_dict[INTERVAL_KEY] = int(interval_s)
    user_setting_dict[FADE_KEY] = bool(fade)
    schedule_save()


def slideshow_start_index(images: list[str], focused_index: int,
                          selected: set[str] | frozenset[str]) -> int:
    """Where a slideshow from the wall starts: the first selected tile, else the focused one.

    It always started on the first image of the folder, whichever tile the
    user was on.
    """
    if selected:
        for index, path in enumerate(images):
            if path in selected:
                return index
    return focused_index if 0 <= focused_index < len(images) else 0


class SlideshowController:
    """管理幻燈片播放狀態"""

    def __init__(self, main_gui: GPUImageView, interval_ms: int = 3000, fade: bool = True):
        self._gui = main_gui
        self._timer = QTimer()
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._advance)
        self._fade = fade
        self._running = False
        self._paused = False
        self._anim = None
        # Remember whether the slideshow was launched from the thumbnail wall so
        # stopping it returns the user there instead of stranding them in deep
        # zoom on whatever image the slideshow happened to land on.
        self._resume_to_grid = False

    @property
    def running(self) -> bool:
        return self._running

    @property
    def paused(self) -> bool:
        """Whether a running slideshow is holding on the current image."""
        return self._paused

    def toggle_pause(self) -> bool:
        """Hold on the current image, or carry on; returns whether it is now paused."""
        if not self._running:
            return False
        self._paused = not self._paused
        if self._paused:
            self._timer.stop()
        else:
            self._timer.start()
        return self._paused

    def start(self):
        gui = self._gui
        if not gui.model.images:
            return

        # 如果目前在 tile grid，進入第一張 DeepZoom
        self._resume_to_grid = bool(gui.tile_grid_mode)
        if gui.tile_grid_mode:
            start = slideshow_start_index(
                gui.model.images, getattr(gui, "focused_tile_index", -1),
                getattr(gui, "selected_tiles", set()))
            gui.tile_grid_mode = False
            gui.current_index = start
            gui.load_deep_zoom_image(gui.model.images[start])

        self._running = True
        self._paused = False
        self._timer.start()
        _toast(gui, "slideshow_started", "Slideshow — Space pauses, Esc stops")

    def stop(self):
        self._timer.stop()
        self._running = False
        self._paused = False
        if self._anim:
            self._anim.stop()
            self._anim = None
        # 確保恢復不透明
        self._gui._slideshow_opacity = 1.0
        self._restore_grid_if_resumed()
        self._gui.update()

    def _restore_grid_if_resumed(self) -> None:
        """Return to the thumbnail wall if the slideshow was started from it.

        Entering deep zoom never clears the tile cache, so the wall the user
        came from is still warm — just flip the mode back. A slideshow started
        from deep zoom leaves the user in deep zoom, as before.
        """
        if not self._resume_to_grid:
            return
        self._resume_to_grid = False
        gui = self._gui
        if not gui.model.images:
            return
        gui._clear_deep_zoom()
        gui.tile_grid_mode = True
        # Multi-select is a wall-only interaction state. A slideshow launched
        # from the wall dived into deep zoom without touching it, so returning
        # to a wall still flagged as "selecting" makes every tile click toggle a
        # selection instead of opening the image — a dead end escapable only via
        # Esc. Reset both flag and set together (a set kept without the flag is
        # an invisible ghost selection) so the wall is click-to-open again.
        gui.tile_selection_mode = False
        gui.selected_tiles.clear()

    def set_interval(self, ms: int):
        self._timer.setInterval(ms)

    def _advance(self):
        gui = self._gui
        images = gui.model.images
        if not images:
            self.stop()
            return

        next_idx = (gui.current_index + 1) % len(images)

        if self._fade:
            self._fade_transition(next_idx)
        else:
            gui.current_index = next_idx
            gui.load_deep_zoom_image(images[next_idx])

    def _fade_transition(self, next_idx: int):
        gui = self._gui
        images = gui.model.images

        # 淡出
        fade_out = QVariantAnimation()
        fade_out.setDuration(300)
        fade_out.setStartValue(1.0)
        fade_out.setEndValue(0.0)
        fade_out.setEasingCurve(QEasingCurve.Type.InQuad)
        fade_out.valueChanged.connect(self._on_opacity_changed)

        def on_fade_out_done():
            gui.current_index = next_idx
            gui.load_deep_zoom_image(images[next_idx])

            # 淡入
            fade_in = QVariantAnimation()
            fade_in.setDuration(300)
            fade_in.setStartValue(0.0)
            fade_in.setEndValue(1.0)
            fade_in.setEasingCurve(QEasingCurve.Type.OutQuad)
            fade_in.valueChanged.connect(self._on_opacity_changed)
            fade_in.finished.connect(lambda: setattr(gui, '_slideshow_opacity', 1.0))
            self._anim = fade_in
            fade_in.start()

        fade_out.finished.connect(on_fade_out_done)
        self._anim = fade_out
        fade_out.start()

    def _on_opacity_changed(self, value):
        self._gui._slideshow_opacity = value
        self._gui.update()


class SlideshowDialog(QDialog):
    """幻燈片設定對話框"""

    def __init__(self, main_gui: GPUImageView):
        super().__init__(main_gui.main_window)
        self._main_gui = main_gui

        from Imervue.multi_language.language_wrapper import language_wrapper
        lang = language_wrapper.language_word_dict

        self.setWindowTitle(lang.get("slideshow_title", "Slideshow"))
        self.setFixedSize(320, 180)

        layout = QVBoxLayout(self)

        # 間隔
        interval_row = QHBoxLayout()
        interval_row.addWidget(QLabel(lang.get("slideshow_interval", "Interval (sec):")))
        interval_s, fade = saved_slideshow_options()
        self._interval_spin = QSpinBox()
        self._interval_spin.setRange(*_INTERVAL_RANGE)
        self._interval_spin.setValue(interval_s)
        interval_row.addWidget(self._interval_spin)
        layout.addLayout(interval_row)

        # 淡入淡出
        self._fade_check = QCheckBox(lang.get("slideshow_fade", "Fade transition"))
        self._fade_check.setChecked(fade)
        layout.addWidget(self._fade_check)

        # 按鈕
        btn_row = QHBoxLayout()
        start_btn = QPushButton(lang.get("slideshow_start", "Start"))
        start_btn.clicked.connect(self._start)
        btn_row.addWidget(start_btn)

        cancel_btn = QPushButton(lang.get("slideshow_cancel", "Cancel"))
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def _start(self):
        gui = self._main_gui
        interval_ms = self._interval_spin.value() * 1000
        fade = self._fade_check.isChecked()
        remember_slideshow_options(self._interval_spin.value(), fade)

        # 建立或更新 controller
        if not hasattr(gui, '_slideshow') or gui._slideshow is None:
            gui._slideshow = SlideshowController(gui, interval_ms, fade)
        else:
            gui._slideshow.set_interval(interval_ms)
            gui._slideshow._fade = fade

        gui._slideshow.start()
        self.accept()


def open_slideshow_dialog(main_gui: GPUImageView):
    # 如果已在播放，先停止
    if hasattr(main_gui, '_slideshow') and main_gui._slideshow and main_gui._slideshow.running:
        main_gui._slideshow.stop()
        return

    dlg = SlideshowDialog(main_gui)
    dlg.exec()


def _toast(gui, key: str, fallback: str) -> None:
    """Show a short notice on the window, if it has one."""
    toast = getattr(getattr(gui, "main_window", None), "toast", None)
    if toast is None:
        return
    from Imervue.multi_language.language_wrapper import language_wrapper
    toast.info(language_wrapper.language_word_dict.get(key, fallback))


def toggle_slideshow_pause(main_gui: GPUImageView) -> bool:
    """Space during a slideshow: pause or resume it. Returns False when none is running."""
    show = getattr(main_gui, "_slideshow", None)
    if show is None or not show.running:
        return False
    if show.toggle_pause():
        _toast(main_gui, "slideshow_paused", "Slideshow paused — Space to resume")
    else:
        _toast(main_gui, "slideshow_resumed", "Slideshow resumed")
    return True


def stop_slideshow(main_gui: GPUImageView):
    if hasattr(main_gui, '_slideshow') and main_gui._slideshow:
        main_gui._slideshow.stop()
