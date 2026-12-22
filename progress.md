# progress.md: Imervue

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: S-10, X-9, X-10, X-18).

## Open

- [BLOCKED] Codacy is not analysing this repository any more: its last analysis is of 2026-11-02 (PR #116), under the former organisation `JeffreyChen-s-Utils`; the repository now lives under `Jeffrey-Tool-Projects`, where Codacy reports it as not found. Its file-complexity goal is still 20. Every runtime file that scored 80 or more was split (PR #111), and `user_settings/user_setting_dict.py` now measures 45 locally with `profiles.py` at 38 (lizard).
  Next: the owner adds `Jeffrey-Tool-Projects/Imervue` in Codacy (and raises the file-complexity threshold there); then check the hosted scores, which need a token or the dashboard.

- [UNVERIFIED] Video playback in the Windows EXE: release 1.0.117 (2026-12-21) bundles the Qt multimedia backend and its build checked the files are present (artifact `imervue-windows-exe` of release run 50726260877), but no one has played a video in it yet.
  Next: open a video in that EXE and confirm it plays with sound.

- GUI rework, visual design and layout (U-20261222-01 and -02 did the themes and the thumbnail wall). Left, one commit each: the browse page's chrome (one location row with a size slider and grid / list switch, one filter row, one sort row, a quiet Image Info and jobs indicator when there is nothing to show), Modify (sliders that fill from their centre, a save copy action ahead of overwriting), Paint and Video Edit (tool palette and options bar backgrounds, the empty video page), and the hard-coded colours left in the toast, compare, hover preview and annotation views.
  Next: the browse page, in `Imervue/gui/main_window_layout.py`, `image_filter_bar.py` and `file_tree_sort_controls.py`.
