"""Ask before closing would stop running work or lose annotations or video edits.

Paint and Puppet keep their own unsaved-work questions.
"""
from __future__ import annotations

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QMessageBox, QWidget

from Imervue.multi_language.language_wrapper import language_wrapper


def running_job_titles() -> list[str]:
    """Titles of the background jobs still running (none when no registry exists yet)."""
    registry = getattr(QCoreApplication.instance(), "_imervue_jobs", None)
    if registry is None:
        return []
    return [job.title for job in registry.jobs if not job.settled]


def busy_reasons(window, *, last_window: bool) -> list[str]:
    """What closing *window* would stop, one line each.

    Background jobs belong to the application and only stop with its last
    window; a Video Edit export belongs to the window itself.
    """
    lang = language_wrapper.language_word_dict
    reasons = running_job_titles() if last_window else []
    video = getattr(window, "_video_edit", None)
    if video is not None and getattr(video, "export_running", False):
        reasons.append(lang.get("close_busy_video_export", "Video Edit export"))
    return reasons


def _ask_quit_while_busy(parent: QWidget | None, reasons: list[str]) -> bool:
    """Show the "work is still running" question; True for Quit Anyway (Keep Working is default)."""
    lang = language_wrapper.language_word_dict
    text = lang.get("close_busy_text",
                    "{count} task(s) are still running:\n{tasks}\n\n"
                    "Quitting now stops them, and their unfinished work is lost.")
    tasks = "\n".join(f"• {reason}" for reason in reasons)
    box = QMessageBox(QMessageBox.Icon.Warning,
                      lang.get("close_busy_title", "Work Still Running"),
                      text.format(count=len(reasons), tasks=tasks),
                      QMessageBox.StandardButton.NoButton, parent)
    quit_button = box.addButton(lang.get("close_busy_quit", "Quit Anyway"),
                                QMessageBox.ButtonRole.DestructiveRole)
    keep = box.addButton(lang.get("close_busy_keep", "Keep Working"),
                         QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(keep)
    box.exec()
    answer = box.clickedButton() is quit_button
    box.deleteLater()
    return answer


def _ask_discard_annotations(parent: QWidget | None, paths: list[str]) -> bool:
    """List the images with unsaved Modify annotations; True for Discard and Quit."""
    from Imervue.gui.dialog_rows import confirm_paths
    lang = language_wrapper.language_word_dict
    return confirm_paths(
        parent, lang.get("close_annotations_title", "Unsaved Annotations"),
        lang.get("close_annotations_text",
                 "Annotations drawn in the Modify tab on these images aren't saved. "
                 "Quit and discard them?"),
        paths, lang.get("close_annotations_discard", "Discard and Quit"))


def _ask_quit_with_unsaved_cuts(parent: QWidget | None, path: str) -> bool:
    from Imervue.gui.dialog_rows import confirm_paths
    lang = language_wrapper.language_word_dict
    return confirm_paths(
        parent, lang.get("close_video_cuts_title", "Unsaved Video Edits"),
        lang.get("close_video_cuts_text",
                 "The latest changes to this cut list could not be saved. "
                 "Reconnect the original video to keep them. "
                 "Quit anyway and risk losing these changes?"),
        [path], lang.get("close_busy_quit", "Quit Anyway"))


def confirm_close_work(window, *, last_window: bool) -> bool:
    """Check running work, Modify annotations and this window's unsaved video edits."""
    reasons = busy_reasons(window, last_window=last_window)
    if reasons and not _ask_quit_while_busy(window, reasons):
        return False
    modify = getattr(window, "modify_panel", None)
    unsaved = getattr(modify, "unsaved_annotation_paths", None)
    paths = unsaved() if callable(unsaved) else []
    if paths and not _ask_discard_annotations(window, paths):
        return False
    video = getattr(window, "_video_edit", None)
    save_cuts = getattr(video, "save_pending_cuts", None)
    path = save_cuts() if callable(save_cuts) else None
    return path is None or _ask_quit_with_unsaved_cuts(window, path)
