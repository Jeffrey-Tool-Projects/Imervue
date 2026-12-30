"""Qt dialog for the anime_cull two-stage screening plugin.

Plain ``QDialog`` (no ``QOpenGLWidget``), so it runs cleanly in headless CI.
"""
from __future__ import annotations

import contextlib
import logging
from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from Imervue.multi_language.language_wrapper import language_wrapper
from Imervue.plugin.pip_installer import ensure_dependencies

from anime_cull._constants import (
    DEFAULT_MAX_PERSONS,
    DEFAULT_MIN_PERSONS,
    DEFAULT_VL_MIN_CONFIDENCE,
    DEFAULT_VL_MODEL,
    DEFAULT_VL_URL,
    FILE_ACTION_COPY,
    FILE_ACTION_MOVE,
    FILE_ACTION_NONE,
    RECOMMENDED_VL_MODELS,
    REQUIRED_PACKAGES_LAYER1,
    REQUIRED_PACKAGES_WD14,
    SETTING_VL_MIN_CONF,
    SETTING_VL_MODEL,
    SETTING_VL_URL,
)
from anime_cull._engine import scan_folder
from anime_cull._rules import CullRules
from anime_cull._vl_client import VLConfig, list_local_models
from anime_cull._worker import AnimeCullWorker, CullJobConfig

logger = logging.getLogger("Imervue.plugin.anime_cull")


def _fmt_duration(seconds: float) -> str:
    s = int(seconds)
    if s < 60:
        return f"{s}s"
    m, s = divmod(s, 60)
    if m < 60:
        return f"{m}m {s:02d}s"
    h, m = divmod(m, 60)
    return f"{h}h {m:02d}m {s:02d}s"


def _load_vl_setting(key: str, default: str) -> str:
    try:
        from Imervue.user_settings.user_setting_dict import user_setting_dict
        val = user_setting_dict.get(key)
        return str(val).strip() if val else default
    except ImportError:
        return default


def _load_vl_float(key: str, default: float) -> float:
    try:
        from Imervue.user_settings.user_setting_dict import user_setting_dict
        val = user_setting_dict.get(key)
        return float(val) if val is not None else default
    except (ImportError, TypeError, ValueError):
        return default


def _save_vl_settings(url: str, model: str, min_conf: float) -> None:
    try:
        from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict
        user_setting_dict[SETTING_VL_URL] = url.strip()
        user_setting_dict[SETTING_VL_MODEL] = model.strip()
        user_setting_dict[SETTING_VL_MIN_CONF] = float(min_conf)
        schedule_save()
    except ImportError:
        logger.debug("Settings store unavailable; skipping VL config save")


class AnimeCullDialog(QDialog):
    """Configure and run two-stage anime pose / anatomy / person-count culling."""

    def __init__(self, main_gui, initial_paths: list[str] | None = None):
        super().__init__(main_gui.main_window)
        self._gui = main_gui
        self._lang = language_wrapper.language_word_dict
        self._paths: list[str] = list(initial_paths or [])
        self._worker: AnimeCullWorker | None = None
        self.setWindowTitle(self._lang.get(
            "anime_cull_title", "Anime Quality Cull — Pose, Anatomy & Person Filter"))
        self.setMinimumWidth(560)
        self._build_ui()
        if self._paths:
            self._folder_edit.setText(str(Path(self._paths[0]).parent))
            self._update_count()

    def _build_folder_row(self, layout):
        layout.addWidget(QLabel(self._lang.get("anime_cull_source_folder", "Source folder:")))
        row = QHBoxLayout()
        self._folder_edit = QLineEdit()
        self._folder_edit.setPlaceholderText(self._lang.get(
            "anime_cull_source_hint", "Choose a folder of anime images to screen..."))
        self._browse_btn = QPushButton(self._lang.get("export_browse", "Browse..."))
        self._browse_btn.clicked.connect(self._browse_folder)
        row.addWidget(self._folder_edit, 1)
        row.addWidget(self._browse_btn)
        layout.addLayout(row)

        self._recursive_check = QCheckBox(self._lang.get(
            "anime_cull_recursive", "Include subfolders"))
        self._recursive_check.toggled.connect(self._rescan_folder)
        layout.addWidget(self._recursive_check)

        self._count_label = QLabel("")
        layout.addWidget(self._count_label)

    def _build_layer1_group(self, layout):
        box = QGroupBox(self._lang.get(
            "anime_cull_layer1_group", "Layer 1 — Fast Local Anatomy & Person Count (YOLO)"))
        vbox = QVBoxLayout(box)
        self._layer1_check = QCheckBox(self._lang.get(
            "anime_cull_use_layer1", "Enable Layer 1 (body-part YOLO, fast)"))
        self._layer1_check.setChecked(True)
        vbox.addWidget(self._layer1_check)

        prow = QHBoxLayout()
        prow.addWidget(QLabel(self._lang.get("anime_cull_min_persons", "Min people:")))
        self._min_persons = QSpinBox()
        self._min_persons.setRange(0, 20)
        self._min_persons.setValue(DEFAULT_MIN_PERSONS)
        prow.addWidget(self._min_persons)
        prow.addSpacing(12)
        prow.addWidget(QLabel(self._lang.get("anime_cull_max_persons", "Max people:")))
        self._max_persons = QSpinBox()
        self._max_persons.setRange(0, 20)
        self._max_persons.setValue(DEFAULT_MAX_PERSONS)
        prow.addWidget(self._max_persons)
        prow.addStretch()
        vbox.addLayout(prow)

        self._extra_limbs_check = QCheckBox(self._lang.get(
            "anime_cull_extra_limbs", "Flag extra hands / feet (> 2 per person)"))
        self._extra_limbs_check.setChecked(True)
        self._missing_head_check = QCheckBox(self._lang.get(
            "anime_cull_missing_head", "Flag missing head / collapsed face"))
        self._missing_head_check.setChecked(False)
        self._extra_eyes_check = QCheckBox(self._lang.get(
            "anime_cull_extra_eyes", "Flag extra eyes (> 2 in one face)"))
        self._extra_eyes_check.setChecked(True)
        self._double_face_check = QCheckBox(self._lang.get(
            "anime_cull_double_face", "Flag overlapping double face"))
        self._double_face_check.setChecked(True)
        for cb in (
            self._extra_limbs_check, self._missing_head_check,
            self._extra_eyes_check, self._double_face_check,
        ):
            vbox.addWidget(cb)
        layout.addWidget(box)

    def _build_wd14_group(self, layout):
        box = QGroupBox(self._lang.get(
            "anime_cull_wd14_group",
            "WD14 Anime Tag Audit — Contradiction & Tail Check (CPU ONNX, 0 VRAM)"))
        vbox = QVBoxLayout(box)
        self._wd14_check = QCheckBox(self._lang.get(
            "anime_cull_use_wd14",
            "Enable WD14 tag audit (high-precision anime tag rules, ~1s/img)"))
        self._wd14_check.setChecked(True)
        self._wd14_xsec_mismatch_check = QCheckBox(self._lang.get(
            "anime_cull_wd14_xsec_mismatch",
            "Flag paizuri/oral/handjob or no-sex closeup paired with cross-section"))
        self._wd14_xsec_mismatch_check.setChecked(True)
        self._wd14_xsec_fert_check = QCheckBox(self._lang.get(
            "anime_cull_wd14_xsec_fert",
            "Flag cross-section and fertilization diagram appearing together"))
        self._wd14_xsec_fert_check.setChecked(True)
        self._wd14_mult_tails_check = QCheckBox(self._lang.get(
            "anime_cull_wd14_mult_tails",
            "Flag multiple unintended tails (ignores animal ears & twintails)"))
        self._wd14_mult_tails_check.setChecked(True)
        for cb in (
            self._wd14_check, self._wd14_xsec_mismatch_check,
            self._wd14_xsec_fert_check, self._wd14_mult_tails_check,
        ):
            vbox.addWidget(cb)
        layout.addWidget(box)

    def _build_layer2_rule_checks(self, vbox):
        self._cross_section_check = QCheckBox(self._lang.get(
            "anime_cull_cross_section_intercourse",
            "Cross-section inset requires visible main-scene intercourse"))
        self._cross_section_check.setChecked(True)
        self._weird_bg_check = QCheckBox(self._lang.get(
            "anime_cull_weird_background",
            "Flag bizarre / distorted background"))
        self._weird_bg_check.setChecked(True)
        self._tail_defects_check = QCheckBox(self._lang.get(
            "anime_cull_tail_defects",
            "Flag extra or broken / disconnected tails"))
        self._tail_defects_check.setChecked(True)
        self._deformed_hands_check = QCheckBox(self._lang.get(
            "anime_cull_deformed_hands",
            "Flag twisted / deformed hands & fingers"))
        self._deformed_hands_check.setChecked(True)
        for cb in (
            self._cross_section_check, self._weird_bg_check,
            self._tail_defects_check, self._deformed_hands_check,
        ):
            vbox.addWidget(cb)

    def _build_layer2_group(self, layout):
        box = QGroupBox(self._lang.get(
            "anime_cull_layer2_group",
            "Layer 2 — Local VL Pose & Defect Check (8 GB VRAM friendly)"))
        vbox = QVBoxLayout(box)
        self._layer2_check = QCheckBox(self._lang.get(
            "anime_cull_use_layer2",
            "Enable Layer 2 (local Ollama / LM Studio VL on Layer-1 passes)"))
        self._layer2_check.setChecked(False)
        vbox.addWidget(self._layer2_check)

        url_row = QHBoxLayout()
        url_row.addWidget(QLabel(self._lang.get("anime_cull_vl_url", "Local VL server URL:")))
        self._vl_url_edit = QLineEdit(_load_vl_setting(SETTING_VL_URL, DEFAULT_VL_URL))
        url_row.addWidget(self._vl_url_edit, 1)
        self._vl_test_btn = QPushButton(self._lang.get(
            "anime_cull_vl_test", "Test / Detect Models"))
        self._vl_test_btn.clicked.connect(self._test_vl_connection)
        url_row.addWidget(self._vl_test_btn)
        vbox.addLayout(url_row)

        model_row = QHBoxLayout()
        model_row.addWidget(QLabel(self._lang.get("anime_cull_vl_model", "VL model:")))
        self._vl_model_combo = QComboBox()
        self._vl_model_combo.setEditable(True)
        for name in RECOMMENDED_VL_MODELS:
            self._vl_model_combo.addItem(name)
        saved_model = _load_vl_setting(SETTING_VL_MODEL, DEFAULT_VL_MODEL)
        self._vl_model_combo.setCurrentText(saved_model)
        model_row.addWidget(self._vl_model_combo, 1)
        vbox.addLayout(model_row)

        conf_row = QHBoxLayout()
        conf_row.addWidget(QLabel(self._lang.get(
            "anime_cull_vl_min_conf", "VL min reject confidence:")))
        self._vl_conf_spin = QDoubleSpinBox()
        self._vl_conf_spin.setRange(0.50, 1.00)
        self._vl_conf_spin.setSingleStep(0.05)
        self._vl_conf_spin.setDecimals(2)
        self._vl_conf_spin.setValue(
            _load_vl_float(SETTING_VL_MIN_CONF, DEFAULT_VL_MIN_CONFIDENCE))
        conf_row.addWidget(self._vl_conf_spin)
        conf_row.addStretch()
        vbox.addLayout(conf_row)

        self._build_layer2_rule_checks(vbox)

        self._vl_status = QLabel(self._lang.get(
            "anime_cull_vl_hint",
            "8 GB VRAM (e.g. RTX 5060): recommended Ollama "
            "huihui_ai/qwen3.5-abliterated:4b (~5.4 GB VRAM, 100% GPU, no NSFW refusal)."))
        self._vl_status.setWordWrap(True)
        vbox.addWidget(self._vl_status)
        layout.addWidget(box)

    def _build_action_group(self, layout):
        box = QGroupBox(self._lang.get(
            "anime_cull_action_group", "Action on Rejected Images (non-destructive)"))
        vbox = QVBoxLayout(box)
        self._mark_reject_check = QCheckBox(self._lang.get(
            "anime_cull_mark_reject", "Mark as Reject in Imervue culling list"))
        self._mark_reject_check.setChecked(True)
        vbox.addWidget(self._mark_reject_check)

        frow = QHBoxLayout()
        frow.addWidget(QLabel(self._lang.get("anime_cull_file_action", "File handling:")))
        self._file_action_combo = QComboBox()
        self._file_action_combo.addItem(
            self._lang.get("anime_cull_action_none", "Keep in place (report only)"),
            FILE_ACTION_NONE)
        self._file_action_combo.addItem(
            self._lang.get("anime_cull_action_copy", "Copy rejected to _cull_rejected folder"),
            FILE_ACTION_COPY)
        self._file_action_combo.addItem(
            self._lang.get("anime_cull_action_move", "Move rejected to _cull_rejected folder"),
            FILE_ACTION_MOVE)
        frow.addWidget(self._file_action_combo, 1)
        vbox.addLayout(frow)
        layout.addWidget(box)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        self._build_folder_row(layout)
        self._build_layer1_group(layout)
        self._build_wd14_group(layout)
        self._build_layer2_group(layout)
        self._build_action_group(layout)

        self._progress = QProgressBar()
        self._progress.setFormat("%v / %m  (%p%)")
        self._progress.setVisible(False)
        layout.addWidget(self._progress)
        self._status_label = QLabel("")
        self._status_label.setWordWrap(True)
        layout.addWidget(self._status_label)
        self._time_label = QLabel("")
        layout.addWidget(self._time_label)

        btns = QHBoxLayout()
        btns.addStretch()
        self._cancel_btn = QPushButton(self._lang.get("export_cancel", "Cancel"))
        self._cancel_btn.clicked.connect(self.reject)
        self._start_btn = QPushButton(self._lang.get("anime_cull_start", "Start Screening"))
        self._start_btn.clicked.connect(self._start)
        btns.addWidget(self._cancel_btn)
        btns.addWidget(self._start_btn)
        layout.addLayout(btns)

    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, self._lang.get("anime_cull_source_folder", "Source folder:"))
        if folder:
            self._folder_edit.setText(folder)
            self._rescan_folder()

    def _rescan_folder(self):
        folder = self._folder_edit.text().strip()
        if not folder:
            return
        self._paths = scan_folder(folder, recursive=self._recursive_check.isChecked())
        self._update_count()

    def _update_count(self):
        count = len(self._paths)
        self._count_label.setText(self._lang.get(
            "anime_cull_count", "{count} image(s) queued for screening.").format(count=count))
        self._start_btn.setEnabled(count > 0)

    def _test_vl_connection(self):
        url = self._vl_url_edit.text().strip()
        try:
            models = list_local_models(url)
            current = self._vl_model_combo.currentText().strip()
            self._vl_model_combo.clear()
            for name in models or list(RECOMMENDED_VL_MODELS):
                self._vl_model_combo.addItem(name)
            if current:
                self._vl_model_combo.setCurrentText(current)
            self._vl_status.setText(self._lang.get(
                "anime_cull_vl_ok", "Connected — {count} model(s) found."
            ).format(count=len(models)))
        except Exception as exc:  # noqa: BLE001 - surface connection / validation error
            self._vl_status.setText(self._lang.get(
                "anime_cull_vl_err", "Connection failed: {error}").format(error=exc))

    def _reject_folder(self) -> str | None:
        root = self._folder_edit.text().strip()
        if not root:
            return None
        base = Path(root)
        return str(base.parent / f"{base.name or 'cull'}_cull_rejected")

    def _collect_job(self) -> CullJobConfig:
        min_p = self._min_persons.value()
        max_p = max(min_p, self._max_persons.value())
        rules = CullRules(
            min_persons=min_p,
            max_persons=max_p,
            check_extra_limbs=self._extra_limbs_check.isChecked(),
            check_missing_head=self._missing_head_check.isChecked(),
            check_extra_eyes=self._extra_eyes_check.isChecked(),
            check_double_face=self._double_face_check.isChecked(),
            check_wd14_mismatched_cross_section=self._wd14_xsec_mismatch_check.isChecked(),
            check_wd14_cross_section_and_fertilization=self._wd14_xsec_fert_check.isChecked(),
            check_wd14_multiple_tails=self._wd14_mult_tails_check.isChecked(),
            require_intercourse_with_cross_section=self._cross_section_check.isChecked(),
            check_weird_background=self._weird_bg_check.isChecked(),
            check_tail_defects=self._tail_defects_check.isChecked(),
            check_deformed_hands=self._deformed_hands_check.isChecked(),
        )
        vl_url = self._vl_url_edit.text().strip()
        vl_model = self._vl_model_combo.currentText().strip() or DEFAULT_VL_MODEL
        vl_min_conf = self._vl_conf_spin.value()
        _save_vl_settings(vl_url, vl_model, vl_min_conf)
        return CullJobConfig(
            rules=rules,
            use_layer1=self._layer1_check.isChecked(),
            use_wd14=self._wd14_check.isChecked(),
            use_layer2=self._layer2_check.isChecked(),
            vl_config=VLConfig(
                base_url=vl_url, model=vl_model, min_confidence=vl_min_conf),
            mark_reject=self._mark_reject_check.isChecked(),
            file_action=self._file_action_combo.currentData(),
            reject_dir=self._reject_folder(),
            scan_root=self._folder_edit.text().strip() or None,
        )

    def _set_controls_enabled(self, enabled: bool):
        for w in (
            self._start_btn, self._browse_btn, self._recursive_check,
            self._layer1_check, self._min_persons, self._max_persons,
            self._extra_limbs_check, self._missing_head_check,
            self._extra_eyes_check, self._double_face_check,
            self._wd14_check, self._wd14_xsec_mismatch_check,
            self._wd14_xsec_fert_check, self._wd14_mult_tails_check,
            self._layer2_check, self._vl_url_edit, self._vl_model_combo,
            self._vl_conf_spin, self._vl_test_btn, self._cross_section_check,
            self._weird_bg_check, self._tail_defects_check,
            self._deformed_hands_check, self._mark_reject_check,
            self._file_action_combo,
        ):
            w.setEnabled(enabled)

    def _start(self):
        if not self._paths:
            return
        job = self._collect_job()
        if not job.use_layer1 and not job.use_wd14 and not job.use_layer2:
            return
        self._set_controls_enabled(False)
        self._status_label.setText(self._lang.get(
            "anime_cull_installing", "Installing dependencies..."))

        def _launch():
            self._progress.setMaximum(len(self._paths))
            self._progress.setValue(0)
            self._progress.setVisible(True)
            self._status_label.setText("")
            self._worker = AnimeCullWorker(self._paths, job)
            self._worker.progress.connect(self._on_progress)
            self._worker.result_ready.connect(self._on_finished)
            self._worker.finished.connect(self._cleanup)
            self._worker.start()

        pkgs: list[tuple[str, str]] = []
        if job.use_layer1:
            pkgs.extend(REQUIRED_PACKAGES_LAYER1)
        if job.use_wd14:
            for item in REQUIRED_PACKAGES_WD14:
                if item not in pkgs:
                    pkgs.append(item)
        if pkgs:
            ensure_dependencies(self._gui.main_window, pkgs, _launch)
        else:
            _launch()

    def _on_progress(self, current: int, total: int, name: str,
                     rejected: int, elapsed: float, eta: float):
        self._progress.setValue(current)
        self._status_label.setText(f"{current + 1}/{total}  {name}")
        eta_str = _fmt_duration(eta) if current > 0 else "..."
        self._time_label.setText(self._lang.get(
            "anime_cull_time",
            "Elapsed: {elapsed}    ETA: {eta}    Rejected: {rejected}",
        ).format(elapsed=_fmt_duration(elapsed), eta=eta_str, rejected=rejected))

    def _on_finished(self, processed: int, rejected: int, errors: int, report_path: str):
        self._progress.setValue(len(self._paths))
        msg = self._lang.get(
            "anime_cull_done",
            "Done — {processed} screened, {rejected} rejected, {errors} failed.",
        ).format(processed=processed, rejected=rejected, errors=errors)
        if report_path:
            msg += "\n" + self._lang.get(
                "anime_cull_report_saved", "Report saved to: {path}"
            ).format(path=report_path)
        self._status_label.setText(msg)
        self._time_label.setText("")
        self._set_controls_enabled(True)
        if hasattr(self._gui.main_window, "toast"):
            toast = self._gui.main_window.toast
            (toast.info if errors else toast.success)(msg)

    def _cleanup(self):
        self._worker = None

    def _stop_worker(self):
        worker = self._worker
        if worker is not None and worker.isRunning():
            worker.requestInterruption()
            with contextlib.suppress(RuntimeError, TypeError):
                worker.disconnect()
            worker.wait()
        self._worker = None

    def reject(self):
        self._stop_worker()
        super().reject()

    def closeEvent(self, event):
        self._stop_worker()
        super().closeEvent(event)
