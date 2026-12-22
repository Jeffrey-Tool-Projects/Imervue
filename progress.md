# progress.md: Imervue

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: S-10, X-9, X-10, X-18).

## Open

- [BLOCKED] Codacy is not analysing this repository any more: its last analysis is of 2026-11-02 (PR #116), under the former organisation `JeffreyChen-s-Utils`; the repository now lives under `Jeffrey-Tool-Projects`, where Codacy reports it as not found. Its file-complexity goal is still 20. Every runtime file that scored 80 or more was split (PR #111), and `user_settings/user_setting_dict.py` now measures 45 locally with `profiles.py` at 38 (lizard).
  Next: the owner adds `Jeffrey-Tool-Projects/Imervue` in Codacy (and raises the file-complexity threshold there); then check the hosted scores, which need a token or the dashboard.

- [UNVERIFIED] Video playback in the Windows EXE: release 1.0.118 (2026-12-21) contains Qt's FFmpeg plugin and every library it and those libraries ask for (checked file by file in `Imervue-windows-x64-1.0.118.zip`), but no one has played a video in it yet.
  Next: open a video in that EXE and confirm it plays with sound.

- [DECIDE] Time-lapse at the speed it was painted: the export spreads the drawing evenly over the film by the length of the lines, so slow and quick strokes look alike. A "real speed" choice needs the time of every change in the recording.
  Next: if wanted, store the capture time with each `Change` and add the choice to the export dialog; recordings made before keep today's spread.
