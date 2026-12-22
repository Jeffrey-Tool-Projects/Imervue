"""Film Imervue's introduction, and take the pictures of the documentation, from the program.

    python scripts/make_intro.py --language en zh-tw
    python scripts/make_intro.py --language en --pictures       (the pictures as well)

The film is the program at work: its own main window opens a folder of sample landscapes
(``intro_photos.py``), and every rating, slider, brush stroke and cut goes through the widgets.
The window is never shown on the desktop, and settings, library and logs go to a scratch
folder. For each language this writes ``Description/Video/intro_<language>.mp4`` and
``Description/Images/intro_<language>.webp``, a short silent loop for pages without a player;
``--pictures`` also writes ``Description/Images/<language>/<name>.webp``. ``--draft`` films
few, rough pictures to check a change.
"""
from __future__ import annotations

import argparse
import contextlib
import ctypes
import json
import math
import multiprocessing
import os
import shutil
import string
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _folder in (ROOT, ROOT / "scripts"):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))

ALBUM = "2026 Autumn"
REPOSITORY = "github.com/Jeffrey-Tool-Projects/Imervue"
FPS = 30
PICTURE_WIDTH = 1600
LOOP_FPS = 8
LOOP = {"opening": (0.0, 3.9), "browse": (7.1, 10.4), "rate": (0.9, 5.0), "develop": (2.0, 6.6),
        "paint": (1.0, 7.8), "cut": (1.4, 6.6), "closing": (0.6, 3.8)}
"""What the short loop shows: from and to, in seconds of each scene."""


@dataclass(frozen=True)
class Words:
    """What one language's film says; each caption is a title and a line."""
    interface: str
    font: str
    lead: str
    open: tuple[str, str]
    look: tuple[str, str]
    rate: tuple[str, str]
    find: tuple[str, str]
    query: str
    develop: tuple[str, str]
    compare: tuple[str, str]
    paint: tuple[str, str]
    lapse: tuple[str, str]
    cut: tuple[str, str]
    export: tuple[str, str]
    closing: str
    systems: str


_SYSTEMS = "Windows、macOS、Linux"
LANGUAGES = {
    "en": Words(
        "English", "Segoe UI", "Browse, sort, develop, paint and cut",
        ("Open a folder", "The graphics card draws the wall, so big folders stay smooth"),
        ("Look closely", "A click opens a picture, the wheel zooms in"),
        ("Rate and sort out", "Stars, picks and rejects, one key each"),
        ("Find any command", "Type its name, in any menu"), "by rating",
        ("Develop", "Your original stays as it is until you save over it"),
        ("Before and after", "Hold the key to see the picture as it was"),
        ("Paint", "Brushes on layers, lines that end in a point"),
        ("Time-lapse", "Record a painting and export it as a video"),
        ("Cut video", "Mark the parts to keep"),
        ("Export", "MP4, WebM, GIF, or the sound alone"),
        "Free and open source", "Windows, macOS and Linux"),
    "zh-tw": Words(
        "Traditional_Chinese", "Microsoft JhengHei UI", "看圖、整理、修圖、繪圖、剪影片",
        ("開啟資料夾", "縮圖由顯示卡繪製，大資料夾也很順"),
        ("看清細節", "點一下開啟圖片，滾輪放大"),
        ("評分與挑選", "星級、保留、拒絕，各按一個鍵"),
        ("找到任何指令", "輸入名稱就好，不必記在哪個選單"), "依評分",
        ("修圖", "還沒覆寫之前，原圖不會改變"),
        ("修改前後", "按住按鍵，看原本的樣子"),
        ("繪圖", "筆刷搭配圖層，線條兩端可以收尖"),
        ("縮時影片", "錄下繪製過程，匯出成影片"),
        ("剪影片", "標出要留下的片段"),
        ("匯出", "MP4、WebM、GIF，或只留聲音"),
        "免費、開放原始碼", _SYSTEMS),
    "zh-cn": Words(
        "Chinese", "Microsoft YaHei UI", "看图、整理、修图、绘图、剪视频",
        ("打开文件夹", "缩略图由显卡绘制，大文件夹也很流畅"),
        ("看清细节", "点一下打开图片，滚轮放大"),
        ("评分与挑选", "星级、保留、拒绝，各按一个键"),
        ("找到任何命令", "输入名称就好，不必记在哪个菜单"), "按评分",
        ("修图", "还没覆盖之前，原图不会改变"),
        ("修改前后", "按住按键，看原来的样子"),
        ("绘图", "笔刷搭配图层，线条两端可以收尖"),
        ("延时视频", "录下绘制过程，导出成视频"),
        ("剪视频", "标出要留下的片段"),
        ("导出", "MP4、WebM、GIF，或只留声音"),
        "免费、开放源代码", _SYSTEMS),
    "ja": Words(
        "Japanese", "Yu Gothic UI", "見る、選ぶ、現像する、描く、動画を切る",
        ("フォルダーを開く", "サムネイルは GPU が描くので、大きなフォルダーも軽快"),
        ("細部まで見る", "クリックで画像を開き、ホイールで拡大"),
        ("評価して選ぶ", "星、採用、不採用を 1 つのキーで"),
        ("コマンドを探す", "名前を入力するだけ"), "評価で",
        ("現像", "上書き保存するまで、元の画像は変わりません"),
        ("調整前と調整後", "キーを押している間、元の画像を表示"),
        ("ペイント", "レイヤーに描くブラシ、先が細くなる線"),
        ("タイムラプス", "描く過程を記録して動画に書き出し"),
        ("動画を切る", "残す部分に印を付ける"),
        ("書き出し", "MP4、WebM、GIF、音声だけでも"),
        "無料、オープンソース", _SYSTEMS),
    "ko": Words(
        "Korean", "Malgun Gothic", "보고, 고르고, 보정하고, 그리고, 영상을 자르기",
        ("폴더 열기", "썸네일을 그래픽 카드가 그려서 큰 폴더도 부드럽게"),
        ("자세히 보기", "클릭해서 이미지를 열고 휠로 확대"),
        ("평가하고 고르기", "별점, 선택, 제외를 키 하나로"),
        ("명령 찾기", "이름만 입력하면 됩니다"), "평가별",
        ("보정", "덮어써서 저장하기 전에는 원본이 그대로"),
        ("보정 전과 후", "키를 누르고 있으면 원래 모습"),
        ("그리기", "레이어 위의 브러시, 끝이 뾰족해지는 선"),
        ("타임랩스", "그리는 과정을 기록해 영상으로 내보내기"),
        ("영상 자르기", "남길 부분을 표시"),
        ("내보내기", "MP4, WebM, GIF 또는 소리만"),
        "무료 오픈 소스", "Windows, macOS, Linux"),
}


# ---- the program, away from the user's own settings ----------------------------------------
@contextlib.contextmanager
def sample_drive(folder: Path) -> Iterator[Path]:
    """*folder* as a drive of its own on Windows, so its full path stays out of the picture."""
    if sys.platform != "win32":
        yield folder
        return
    for letter in reversed(string.ascii_uppercase):     # another film may take one meanwhile
        if not os.path.exists(f"{letter}:\\") and subprocess.run(
                ["subst", f"{letter}:", str(folder)], check=False,
                capture_output=True).returncode == 0:
            break
    else:
        raise OSError("no free drive letter for the sample folder")
    try:
        yield Path(f"{letter}:\\")
    finally:
        subprocess.run(["subst", f"{letter}:", "/D"], check=False)


def start_program(scratch: Path, album: Path, words: Words):
    """Imervue's application and main window, with *album* open; nothing shows on the desktop."""
    for name, place in (("LOCALAPPDATA", "data"), ("USERPROFILE", "home"), ("HOME", "home"),
                        ("XDG_DATA_HOME", "data"), ("XDG_CONFIG_HOME", "data")):
        (scratch / place).mkdir(exist_ok=True)
        os.environ[name] = str(scratch / place)
    settings = scratch / "user_setting.json"
    settings.write_text(json.dumps({
        "language": words.interface, "theme": "modern_dark", "theme_modern_offered": True,
        "user_last_folder": str(album), "onboarding_shown": True, "thumbnail_size": 256,
        "video_player": {"muted": True}}), encoding="utf-8")
    import OpenGL
    OpenGL.ERROR_CHECKING = False       # asked after every call, a picture takes four times as long
    from Imervue.system import app_paths
    from Imervue.user_settings import user_setting_dict as store
    app_paths.user_settings_path = store._user_settings_path = lambda: settings   # noqa: SLF001
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from Imervue.gui import onboarding_dialog, whats_new_dialog
    from Imervue.system.pillow_setup import configure_pillow
    from Imervue.system.themes import load_and_apply_theme
    from Imervue.system.ui_font import apply_ui_font
    from intro_stage import WINDOW, HiddenWindows
    whats_new_dialog.show_whats_new_if_upgraded = lambda *_a, **_k: False
    onboarding_dialog.show_onboarding_if_first_run = lambda *_a, **_k: False
    configure_pillow()
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    app.installEventFilter(HiddenWindows(app))
    store.read_user_setting()
    load_and_apply_theme(app)
    apply_ui_font(app, words.interface)
    from Imervue.Imervue_main_window import ImervueMainWindow
    window = ImervueMainWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.showNormal()
    window.resize(*WINDOW)
    return app, window


def sample_video(ffmpeg: str, photos: list[Path], target: Path) -> Path:
    """A clip of three slow pans over the pictures, with a soft tone."""
    shots = [photos[8], photos[4], photos[3]]
    inputs = [part for shot in shots for part in ("-loop", "1", "-t", "5", "-i", str(shot))]
    pans = ";".join(
        f"[{i}:v]scale=1600:-2,crop=1280:720:"
        f"x='(iw-ow)*{'t/5' if i % 2 == 0 else '(1-t/5)'}':y=(ih-oh)*0.45,setsar=1,fps=30[v{i}]"
        for i in range(len(shots)))
    joined = "".join(f"[v{i}]" for i in range(len(shots)))
    subprocess.run(
        [ffmpeg, "-y", "-v", "error", *inputs, "-f", "lavfi", "-t", "15", "-i", "sine=f=220",
         "-filter_complex", f"{pans};{joined}concat=n={len(shots)}[v]", "-map", "[v]",
         "-map", f"{len(shots)}:a", "-c:v", "libx264", "-g", "15", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-shortest", str(target)], check=True)
    return target


# ---- output --------------------------------------------------------------------------------
def loop_filter(starts: dict[str, float]) -> str:
    """ffmpeg's filters for the loop: the parts of ``LOOP`` in a row, small, few a second."""
    parts = "+".join(f"between(t,{starts[scene] + first:.2f},{starts[scene] + last:.2f})"
                     for scene, (first, last) in LOOP.items() if scene in starts)
    return (f"fps={LOOP_FPS},select='{parts}',setpts=N/({LOOP_FPS}*TB),"
            "scale=800:-2:flags=lanczos")


def make_loop(ffmpeg: str, film: Path, target: Path, starts: dict[str, float]) -> None:
    """The best moments of the film as an animated WebP."""
    subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(film), "-vf", loop_filter(starts),
                    "-c:v", "libwebp_anim", "-loop", "0", "-quality", "72",
                    "-compression_level", "4", "-an", str(target)], check=True)


def end_process() -> None:
    """End this process at once: the window's own shutdown asks questions nobody answers."""
    if sys.platform == "win32":
        # os._exit lets every library say goodbye first, and the media ones may wait forever.
        kernel = ctypes.WinDLL("kernel32")
        kernel.TerminateProcess(ctypes.c_void_p(-1), 0)
    os._exit(0)


@dataclass(frozen=True)
class Job:
    """What the process of one film is asked for."""

    language: str
    output: Path
    draft: bool = False
    pictures: bool = False
    scenes: tuple[str, ...] = ()


def film_one(job: Job, scratch: Path, drive: Path) -> None:
    """Film one language in this process, with the sample pictures on *drive*."""
    os.environ["QT_SCALE_FACTOR"] = str(1920 / 1280)     # a pixel of the film each
    from imageio_ffmpeg import get_ffmpeg_exe
    from PySide6.QtCore import Qt

    code, words = job.language, LANGUAGES[job.language]
    video, images = job.output / "Video", job.output / "Images"
    video.mkdir(parents=True, exist_ok=True)
    (images / code).mkdir(parents=True, exist_ok=True)
    ffmpeg = get_ffmpeg_exe()
    fps = 6 if job.draft else FPS
    photos = sorted((drive / ALBUM).glob("*.jpg"))
    clip = sample_video(ffmpeg, photos, drive / "Evening walk.mp4")
    app, window = start_program(scratch, drive / ALBUM, words)
    from intro_scenes import Film
    from intro_stage import Encoder, Stage
    target = video / f"intro_{code}.mp4"
    encoder = Encoder(ffmpeg, target, fps, draft=job.draft)
    stage = Stage(app, window, encoder, fps=fps, font=words.font)
    film = Film(stage, words, photos, clip, REPOSITORY)
    film.play(job.scenes)
    encoder.close()
    print(f"{target.name}: {stage.now:.1f} s, {target.stat().st_size / 1e6:.1f} MB")
    if not job.draft:
        make_loop(ffmpeg, target, images / f"intro_{code}.webp", film.starts)
    if job.pictures:
        for picture, image in stage.stills.items():
            small = image.scaledToWidth(PICTURE_WIDTH, Qt.TransformationMode.SmoothTransformation)
            if not small.save(str(images / code / f"{picture}.webp"), "WEBP", 90):
                raise OSError(f"could not write the picture {picture}")
    sys.stdout.flush()
    end_process()


def film_apart(job: Job, photos: Path) -> int:
    """Film one language in a process of its own; returns its exit code.

    The scratch profile and the drive letter are this process's, so they go away
    however that one ends.
    """
    with tempfile.TemporaryDirectory(prefix="imervue-intro-", ignore_cleanup_errors=True) as name:
        shelf = Path(name) / "shelf"
        shutil.copytree(photos, shelf / ALBUM)
        with sample_drive(shelf) as drive:
            process = multiprocessing.get_context("spawn").Process(
                target=film_one, args=(job, Path(name), drive))
            process.start()
            process.join()
            return process.exitcode


def main() -> int:
    """Film the languages named on the command line, each in a process of its own."""
    from intro_photos import make_photos
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--language", nargs="+", choices=sorted(LANGUAGES), default=["en"])
    parser.add_argument("--output", type=Path, default=ROOT / "Description")
    parser.add_argument("--pictures", action="store_true", help="write the pictures as well")
    parser.add_argument("--draft", action="store_true", help="few, rough pictures")
    parser.add_argument("--scene", nargs="*", default=[], help="only these scenes")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="imervue-intro-photos-") as name:
        photos = Path(name)
        make_photos(photos)
        failed = 0
        for code in options.language:       # the others are filmed even when one fails
            job = Job(code, options.output.resolve(), options.draft, options.pictures,
                      tuple(options.scene))
            failed += film_apart(job, photos) != 0
    return min(failed, 1)


def curve(points: list[tuple[float, float]], steps: int = 24) -> list[tuple[float, float]]:
    """A smooth line through *points* (Catmull-Rom)."""
    ends = [points[0], *points, points[-1]]
    line = []
    for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:], strict=False):
        for step in range(steps):
            t = step / steps
            line.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t
                                     + (3 * q - p - 3 * r + s) * t ** 3)
                              for p, q, r, s in zip(a, b, c, d, strict=True)))
    return [*line, points[-1]]


def ring(centre: tuple[float, float], radius: float, count: int, turn: float = 0.0):
    """*count* points around *centre*."""
    return [(centre[0] + radius * math.cos(turn + math.tau * k / count),
             centre[1] + radius * math.sin(turn + math.tau * k / count)) for k in range(count)]


if __name__ == "__main__":
    raise SystemExit(main())
