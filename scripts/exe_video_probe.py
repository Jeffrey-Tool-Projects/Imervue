"""A plugin that plays a clip in the running program and writes down what came out.

``check_exe_video.py`` puts this file into the plugin folder of a packaged Imervue. It opens
the clip in the Video Edit tab, whose preview is the player of the viewer too, plays it until
four seconds have come out, writes the report and a picture of the last frame, and ends the program.
"""
from __future__ import annotations

import json
import os
import traceback
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtMultimedia import QAudioBufferOutput

from Imervue.plugin.plugin_base import ImervuePlugin

START_MS = 4000
# The clip is watched by its own position: a slow machine takes long to begin, not less to play.
ENOUGH_MS = 4000
LOOK_EVERY_MS = 250
GIVE_UP_MS = 60_000


class ExeVideoProbe(ImervuePlugin):
    """Plays the clip named by ``IMERVUE_PROBE_CLIP`` and reports next to it."""

    plugin_name = "Video playback probe"
    plugin_version = "1.0.0"
    plugin_description = "Plays one clip and reports the frames and the sound that arrive."
    plugin_author = "Imervue"

    def on_plugin_loaded(self) -> None:
        """Begin once the window has settled."""
        self._pictures: set[int] = set()
        self._frames = self._sounds = 0
        self._loud = False
        self._sound = QAudioBufferOutput()
        self._sound.audioBufferReceived.connect(self._on_sound)
        QTimer.singleShot(START_MS, self._begin)

    def _begin(self) -> None:
        self._clip = Path(os.environ["IMERVUE_PROBE_CLIP"])
        try:
            page = self.main_window.video_edit_workspace
            page.load(str(self._clip))
            self._overlay = page._player                        # noqa: SLF001 - what is probed
            self._media = self._overlay._player                 # noqa: SLF001
            self._media.setAudioBufferOutput(self._sound)
            self._overlay._sink.videoFrameChanged.connect(self._on_frame)   # noqa: SLF001
            self._media.play()
        except Exception:  # noqa: BLE001  # reported; the program has to end either way
            self._finish(traceback.format_exc())
            return
        self._look()

    def _look(self, waited_ms: int = 0) -> None:
        """Finish when enough has played, on an error, or when nothing comes for a minute."""
        played = self._media.position() >= ENOUGH_MS
        if played or self._media.errorString() or waited_ms >= GIVE_UP_MS:
            self._finish()
            return
        QTimer.singleShot(LOOK_EVERY_MS, lambda: self._look(waited_ms + LOOK_EVERY_MS))

    def _on_frame(self, frame) -> None:
        image = frame.toImage()
        if not image.isNull():
            self._frames += 1
            self._pictures.add(hash(bytes(image.scaled(32, 18).constBits())))

    def _on_sound(self, buffer) -> None:
        self._sounds += 1
        self._loud = self._loud or any(bytes(buffer.constData()))

    def _finish(self, error: str = "") -> None:
        report = {"error": error}
        if not error:
            picture = self._overlay.current_frame()
            if picture is not None:
                picture.save(str(self._clip.with_name("frame.png")))
            report = {
                "error": self._media.errorString(), "position_ms": self._media.position(),
                "duration_ms": self._media.duration(), "frames": self._frames,
                "different_pictures": len(self._pictures), "sound_buffers": self._sounds,
                "sound_heard": self._loud}
        self._clip.with_name("report.json").write_text(json.dumps(report, indent=1), "utf-8")
        os._exit(0)


plugin_class = ExeVideoProbe
