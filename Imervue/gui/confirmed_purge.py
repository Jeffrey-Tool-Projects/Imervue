"""Keep confirmed deletion results deliverable until the dialog can safely close."""
from __future__ import annotations

from Imervue.gui._apply_save import finalize_worker
from Imervue.plugin.worker_host import WorkerHostMixin
from Imervue.system.trash_ops import FilePurgeWorker


class ConfirmedPurgeMixin(WorkerHostMixin):
    """Wait for both result handling and thread exit without blocking the GUI."""

    _purge_joined = False

    def _busy(self) -> bool:
        return self._worker is not None or getattr(self, "_worker_retiring", False)

    def _stop_worker(self) -> bool:
        if not isinstance(self._worker, FilePurgeWorker):
            return super()._stop_worker()
        if not getattr(self, "_worker_retiring", False):
            self._retire_workers([self._worker], cancel=False)
        return True

    def _worker_retired(self) -> None:
        # A nested event loop can deliver the join while the result updates the view.
        if isinstance(self._worker, FilePurgeWorker):
            self._purge_joined = True
            return
        super()._worker_retired()

    def _finish_confirmed_purge(self, *, close: bool) -> None:
        if not getattr(self, "_worker_retiring", False):
            worker = self._worker
            finalize_worker(self)
            # A live thread was handed to the retirement owner, which deletes it after join.
            if isinstance(worker, FilePurgeWorker) and not getattr(self, "_worker_retiring", False):
                worker.deleteLater()
            if close:
                self.accept()
            return
        self._worker = None
        if self._purge_joined:
            self._purge_joined = False
            super()._worker_retired()
