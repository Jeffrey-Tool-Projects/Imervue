import argparse
import contextlib
import os
import sys

# Nuitka 打包後 OpenGL_accelerate 的 Cython 擴展無法正常運作，
# 需在 import OpenGL 之前禁用 accelerate
if "__compiled__" in dir() or getattr(sys, "frozen", False):
    os.environ["PYOPENGL_ERROR_ON_COPY"] = "0"
    if sys.platform == "win32":
        os.environ.setdefault("PYOPENGL_PLATFORM", "nt")
    try:
        import OpenGL
        OpenGL.USE_ACCELERATE = False
    except ImportError:
        pass


def _force_utf8_streams() -> None:
    """Switch stdout / stderr to UTF-8 so CJK text is not printed as ``?``.

    A missing stream (windowed build) or one without ``reconfigure`` is skipped.
    A stream that is closed or not reconfigurable raises ``ValueError`` or
    ``io.UnsupportedOperation`` (an ``OSError``) and keeps its encoding; this
    runs before logging is configured, so there is nowhere to report it.
    """
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream and hasattr(stream, "reconfigure"):
            with contextlib.suppress(OSError, ValueError):
                stream.reconfigure(encoding="utf-8", errors="replace")


# 確保 Windows 上所有 I/O 使用 UTF-8，避免 CJK 文字顯示為 ?
if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    os.environ.setdefault("PYTHONUTF8", "1")
    _force_utf8_streams()


def _set_windows_app_user_model_id() -> None:
    """Set the Windows taskbar identity before the first window is created."""
    if sys.platform != "win32":
        return
    try:
        from ctypes import windll
        windll.shell32.SetCurrentProcessExplicitAppUserModelID("Imervue")
    except (ImportError, AttributeError, OSError):
        pass


def parse_args():
    parser = argparse.ArgumentParser(description="Start Imervue Application")

    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug mode"
    )
    parser.add_argument(
        "--software_opengl",
        action="store_true",
        help="Enable software opengl"
    )
    parser.add_argument(
        "--new-window",
        action="store_true",
        help="Start a separate Imervue even if one is already running"
    )
    parser.add_argument(
        "files",
        nargs="*",
        default=[],
        help="Image files or a folder to open (each file in a tab of its own)"
    )

    return parser.parse_args()


def launch_paths(files: list[str]) -> list[str]:
    """The given files and folders that exist, as absolute paths."""
    return [os.path.abspath(path) for path in files if os.path.exists(path)]


def _hand_over(paths: list[str]) -> bool:
    """Give *paths* to an Imervue that is already running; ``True`` when one took them."""
    from Imervue.system.single_instance import send_to_running_instance
    return send_to_running_instance(paths)


def _adopt_system_language(first_run: bool) -> None:
    """On the first run, start in the operating system's language when Imervue has it."""
    from PySide6.QtCore import QLocale

    from Imervue.system.first_run_language import adopt_system_language
    adopt_system_language(first_run=first_run, locale_names=list(QLocale.system().uiLanguages()))


def _listen_for_launches(window) -> None:
    """Let later launches hand their files to *window* instead of starting another copy."""
    from Imervue.system.single_instance import InstanceServer
    server = InstanceServer(window)
    server.open_requested.connect(window.open_launch_paths)
    server.listen()


def main() -> int:
    """Start the GUI and return the Qt exit code.

    Logging is configured before PySide6 is imported, so an import-time or
    startup failure still lands in ``imervue.log`` — a windowed frozen build
    leaves no other trace.
    """
    from Imervue.system.log_setup import install_exception_logging, setup_logging
    setup_logging()
    install_exception_logging()
    from Imervue.system.pillow_setup import configure_pillow
    configure_pillow()   # a 200 MP panorama and a file cut short both open

    args = parse_args()

    if args.software_opengl:
        os.environ["QT_OPENGL"] = "software"
        os.environ["QT_ANGLE_PLATFORM"] = "warp"

    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from Imervue.Imervue_main_window import ImervueMainWindow
    from Imervue.system.app_paths import icon_path as _app_icon_path

    _set_windows_app_user_model_id()
    app = QApplication(sys.argv)
    paths = launch_paths(args.files)
    single = not (args.new_window or args.debug)
    if single and _hand_over(paths):
        return 0
    icon = QIcon(str(_app_icon_path()))
    if not icon.isNull():
        app.setWindowIcon(icon)
    app.setQuitOnLastWindowClosed(False)

    # 套用使用者偏好的 UI 縮放（必須在主視窗建構前完成，否則 widget 已經量好尺寸）
    # Apply the saved UI scale percentage before any widget is laid out
    from Imervue.user_settings.user_setting_dict import read_user_setting, user_setting_dict
    from Imervue.system.ui_font import apply_ui_font
    from Imervue.system.ui_scale import load_and_apply_from_settings
    from Imervue.system.themes import load_and_apply_theme
    first_run = not read_user_setting().is_file()
    _adopt_system_language(first_run)
    load_and_apply_theme(app)
    apply_ui_font(app, str(user_setting_dict.get("language", "English")))
    load_and_apply_from_settings(app)

    window = ImervueMainWindow(debug=args.debug)
    # 視窗位置由 _restore_window_geometry() 在 __init__ 中自動還原
    # 首次啟動時會 showMaximized()，之後記住上次的位置/大小/螢幕
    if single:
        _listen_for_launches(window)

    # 從命令列開啟指定檔案/資料夾
    if paths:
        from Imervue.system.qt_timers import call_later
        call_later(100, window, lambda: window.open_launch_paths(paths))

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
