"""Play a clip in a packaged Imervue and check that pictures and sound come out.

    python scripts/check_exe_video.py

The unpacked program is expected in ``.audit/exe-under-test``. The clip is made with the ffmpeg the
program brings along, ``exe_video_probe.py`` plays it from inside the program, and the report,
the last frame and the program's log stay in ``.audit/exe-video-check``. A machine without a sound
card will do: the decoded sound is looked at, not the loudspeaker.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROGRAM = Path(".audit/exe-under-test")
WORK = Path(".audit/exe-video-check")
PROBE = Path(__file__).with_name("exe_video_probe.py")
TIMEOUT_S = 240
LEAST = {"position_ms": 2000, "frames": 20, "different_pictures": 10, "sound_buffers": 10}


def make_clip(ffmpeg: Path, target: Path) -> None:
    """Twenty seconds of a moving test picture with a very soft tone."""
    subprocess.run(
        [str(ffmpeg), "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=20",
         "-f", "lavfi", "-i", "sine=f=300:d=20", "-af", "volume=0.01", "-c:v", "libx264",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(target)], check=True)


def environment(work: Path) -> dict[str, str]:
    """The surroundings of the program: settings of its own, no window, the clip to play."""
    data = work / "data"
    data.mkdir(exist_ok=True)
    return {**os.environ, "LOCALAPPDATA": str(data), "APPDATA": str(data),
            "QT_QPA_PLATFORM": "offscreen", "IMERVUE_PROBE_CLIP": str(work / "clip.mp4")}


def problems(report: dict) -> list[str]:
    """What is wrong with *report*, in words; empty when the clip played."""
    if report.get("error"):
        return [f"the player reported: {report['error']}"]
    found = [f"{name} is {report.get(name, 0)}, at least {least} expected"
             for name, least in LEAST.items() if report.get(name, 0) < least]
    return found if report.get("sound_heard") else [*found, "the sound is silent"]


def play(command: list[str], work: Path) -> dict:
    """Run the program with the probe in it and return the probe's report."""
    done = subprocess.run([*command, "--new-window"], env=environment(work), check=False,
                          timeout=TIMEOUT_S)
    report = work / "report.json"
    if not report.is_file():
        return {"error": f"the program ended with {done.returncode:#x} before it could play"}
    return json.loads(report.read_text("utf-8"))


def main() -> int:
    """Check the program in ``.audit/exe-under-test``."""
    program, work = PROGRAM.resolve(), WORK.resolve()
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    [ffmpeg] = program.glob("imageio_ffmpeg/binaries/ffmpeg*.exe")
    make_clip(ffmpeg, work / "clip.mp4")
    shutil.copy(PROBE, program / "plugins")
    report = play([str(program / "Imervue.exe")], work)
    wrong = problems(report)
    sys.stdout.write(json.dumps(report, indent=1) + "\n" + "\n".join(wrong or ["The clip played."])
                     + "\n")
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())
