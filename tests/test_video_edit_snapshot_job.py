"""Ownership and final application shutdown for the Video Edit frame writer."""
from __future__ import annotations

from threading import get_ident

from PySide6.QtCore import QObject
from PySide6.QtGui import QImage
from shiboken6 import isValid

from Imervue.plugin.worker_retirement import drain_retiring_workers
from Imervue.video_edit.snapshot_job import SnapshotJob


def test_exit_drains_the_detached_frame_without_needing_gui_delivery(qapp, tmp_path, pump_until):
    owner = QObject()
    pixels = bytearray([15, 32, 61] * 8)
    image = QImage(pixels, 4, 2, 12, QImage.Format.Format_RGB888)
    original = image.copy()
    job = SnapshotJob(image, tmp_path / "clip.mp4", 1234)
    # A decoder can recycle its memory without triggering Qt's copy-on-write.
    pixels[:] = bytes(len(pixels))
    assert image.pixel(0, 0) != original.pixel(0, 0)
    delivered = []
    job.start_for(owner, lambda worker: delivered.append((get_ident(), worker.result)))
    try:
        drain_retiring_workers()
        assert not job.isRunning() and not delivered
        path = str(tmp_path / "clip_frame_00-01-234.png")
        assert QImage(path).pixel(0, 0) == original.pixel(0, 0)
        assert pump_until(lambda: bool(delivered))
        assert delivered == [(get_ident(), (True, path))]
    finally:
        if isValid(job):
            job.wait()
        owner.deleteLater()
