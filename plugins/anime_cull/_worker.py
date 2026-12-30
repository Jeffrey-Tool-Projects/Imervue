"""QThread batch worker for the anime_cull plugin."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from anime_cull._constants import FILE_ACTION_NONE
from anime_cull._engine import (
    apply_reject_action,
    evaluate_image,
    get_body_model,
    write_report,
)
from anime_cull._rules import CullRules
from anime_cull._vl_client import VLConfig
from anime_cull._wd14_tagger import get_wd14_tagger

logger = logging.getLogger("Imervue.plugin.anime_cull")


@dataclass(frozen=True)
class CullJobConfig:
    """Bundled configuration for one batch culling run."""

    rules: CullRules
    use_layer1: bool = True
    use_wd14: bool = True
    use_layer2: bool = False
    vl_config: VLConfig | None = None
    mark_reject: bool = True
    file_action: str = FILE_ACTION_NONE
    reject_dir: str | None = None
    scan_root: str | None = None


class AnimeCullWorker(QThread):
    """Run Layer-1 (+ optional Layer-2 local VL) screening off the GUI thread."""

    # (current_idx, total, filename, rejected_so_far, elapsed_sec, eta_sec)
    progress = Signal(int, int, str, int, float, float)
    # (processed, rejected, errors, report_path_or_empty)
    result_ready = Signal(int, int, int, str)

    def __init__(self, paths: list[str], job: CullJobConfig):
        super().__init__()
        self._paths = list(paths)
        self._job = job

    def _preload(self) -> bool:
        try:
            if self._job.use_layer1:
                get_body_model()
            if self._job.use_wd14:
                get_wd14_tagger()
            return True
        except Exception:  # noqa: BLE001 - worker must always report load failure
            logger.exception("Failed to load anime culling models")
            return False

    def _open_vl_client(self):
        if not self._job.use_layer2:
            return None
        import httpx
        timeout = self._job.vl_config.timeout if self._job.vl_config else 60.0
        return httpx.Client(timeout=timeout)

    def run(self):
        if not self._preload():
            self.result_ready.emit(0, 0, len(self._paths), "")
            return

        total = len(self._paths)
        processed = 0
        rejected = 0
        errors = 0
        report_entries: list[dict] = []
        t0 = time.monotonic()
        vl_client = None
        remaining = total

        try:
            vl_client = self._open_vl_client()
            for i, src in enumerate(self._paths):
                if self.isInterruptionRequested():
                    break
                name = Path(src).name
                elapsed = time.monotonic() - t0
                eta = elapsed / i * (total - i) if i > 0 else 0.0
                self.progress.emit(i, total, name, rejected, elapsed, eta)
                try:
                    verdict = evaluate_image(
                        src,
                        self._job.rules,
                        use_layer1=self._job.use_layer1,
                        use_wd14=self._job.use_wd14,
                        use_layer2=self._job.use_layer2,
                        vl_config=self._job.vl_config,
                        vl_client=vl_client,
                    )
                    processed += 1
                    if verdict.rejected:
                        rejected += 1
                        moved_to = apply_reject_action(
                            src,
                            verdict,
                            mark_reject=self._job.mark_reject,
                            file_action=self._job.file_action,
                            reject_dir=self._job.reject_dir,
                            scan_root=self._job.scan_root,
                        )
                        report_entries.append({
                            "path": src,
                            "moved_to": moved_to,
                            "stage": verdict.stage,
                            "person_count": verdict.person_count,
                            "reasons": list(verdict.reasons),
                            "details": verdict.details,
                        })
                except Exception as exc:  # noqa: BLE001 - one bad file must not abort batch
                    logger.error("Anime cull failed on %s: %s", src, exc)
                    errors += 1
                remaining -= 1
        except Exception:  # noqa: BLE001 - report unprocessed files to the dialog
            logger.exception("Anime culling stopped with %d files left", remaining)
            errors += remaining
        finally:
            if vl_client is not None:
                try:
                    vl_client.close()
                except Exception:  # noqa: BLE001 - preserve completed results
                    logger.exception("Could not close the anime culling client")

        report_path = ""
        if report_entries and self._job.reject_dir:
            try:
                report_path = write_report(self._job.reject_dir, report_entries)
            except Exception:  # noqa: BLE001 - report the counts even if the report failed
                logger.exception("Could not write cull report")

        self.result_ready.emit(processed, rejected, errors, report_path)
