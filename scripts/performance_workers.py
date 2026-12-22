"""Measure dialog response while a real QThread/cancellation hook remains blocked."""
from __future__ import annotations

import argparse
import sys
import tempfile
from functools import partial
from pathlib import Path
from threading import Event, current_thread, main_thread
from time import perf_counter, sleep

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from performance_support import isolated_profile, summarize, write_json  # noqa: E402

# How long a worker stays blocked when the request that should have returned waits for it instead.
_HOLD_LIMIT_S = 5


def _beat(beats: list, last: list) -> None:
    """Record the gap since the previous timer beat, in milliseconds."""
    now = perf_counter()
    beats.append((now - last[0]) * 1000)
    last[0] = now


def _reject_and_retire(app, dialog, beats: list) -> tuple[float, float, bool]:
    """Reject *dialog* while its worker is blocked; milliseconds until ``reject`` returned and
    until the worker had retired, and whether ``reject`` waited for it. UI heartbeat gaps are
    appended to *beats*."""
    from PySide6.QtCore import QTimer
    from Imervue.plugin.worker_retirement import _RETIRING
    worker = dialog._worker
    finished = []
    dialog.finished.connect(finished.append)
    timer = QTimer()
    timer.setInterval(10)
    last = [perf_counter()]
    timer.timeout.connect(partial(_beat, beats, last))
    worker.start()
    try:
        if not worker.entered.wait(10):
            raise TimeoutError("worker did not start")
        last[0] = begin = perf_counter()
        timer.start()
        dialog.reject()
        request = (perf_counter() - begin) * 1000
        waited = worker.ui_waited
        worker.released.set()
        while not finished or _RETIRING:
            if perf_counter() - begin > 30:
                raise TimeoutError("worker did not retire")
            app.processEvents()
            sleep(0.001)
        retirement = (perf_counter() - begin) * 1000
        if finished != [0]:
            raise RuntimeError("dialog lost original rejection")
        return request, retirement, waited
    finally:
        timer.stop()
        worker.cancelled.set()
        worker.released.set()
        if not worker.wait(30000):
            raise TimeoutError("worker join failed")
        dialog.deleteLater()
        app.processEvents()


def measure_retirement(*, repeats: int = 3, blocked_ms: int = 250) -> dict:
    """Use controlled uninterruptible boundaries, not claims about codec/model throughput."""
    from PySide6.QtCore import QThread
    from PySide6.QtWidgets import QApplication, QDialog
    from Imervue.plugin.worker_host import WorkerHostMixin

    app = QApplication.instance() or QApplication([])

    class Worker(QThread):
        def __init__(self, *, slow_stop):
            super().__init__()
            self.entered, self.cancelled, self.released = Event(), Event(), Event()
            self.slow_stop = slow_stop
            self.ui_waited = False

        def _boundary(self):
            # Held until the request has returned, so one that waits here shows at any speed.
            if not self.released.wait(_HOLD_LIMIT_S):
                self.ui_waited = True
            self.msleep(blocked_ms)

        def wait(self, *args):
            on_ui = current_thread() is main_thread()
            if on_ui and args != (0,) and not self.released.is_set():
                self.ui_waited = True
            return super().wait(*args)

        def run(self):
            self.entered.set()
            self.cancelled.wait(30)
            self._boundary()

        def stop(self):
            self.cancelled.set()
            if self.slow_stop:
                self._boundary()

    class Dialog(WorkerHostMixin, QDialog):
        pass

    cases = {}
    for name, slow_stop in (("decode_inference_io_boundary", False), ("blocking_stop", True)):
        requests, completed, beats, waits = [], [], [], []
        for _ in range(repeats):
            dialog = Dialog()
            dialog._worker = Worker(slow_stop=slow_stop)
            request, retirement, waited = _reject_and_retire(app, dialog, beats)
            requests.append(request)
            completed.append(retirement)
            waits.append(waited)
        cases[name] = {"ui_request": summarize(requests), "actual_retirement": summarize(completed),
                       "ui_heartbeat": summarize(beats), "ui_waited": any(waits)}
    return {"blocked_ms": blocked_ms, "cases": cases,
            "boundary": ("real QDialog/QThread; controlled 250ms boundary or blocking stop; "
                         "no GL/model/codec throughput; final process exit drain excluded")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    from performance_benchmark import environment
    with tempfile.TemporaryDirectory(prefix="imervue-workers-") as scratch, \
            isolated_profile(Path(scratch) / "profile"):
        report = {"environment": environment(),
                  "measurement": measure_retirement(repeats=args.repeats)}
        write_json(args.output, report)


if __name__ == "__main__":
    main()
