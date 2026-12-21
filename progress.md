# progress.md: Imervue

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: S-10, X-9, X-10, X-18).

## Open

- [BLOCKED] Codacy file-complexity threshold: every runtime file that scored 80 or more is split (PR #111, fix/main-quality). Hosted Codacy still flags files above the current threshold of 20; at 60 about 50 files would remain, at 50 about 88.
  Next: the owner raises the threshold in the Codacy repository quality settings (the environment Codacy token returns HTTP 401 here), then decide whether the 60-80 band needs another pass. canvas_render.py remains at 68.

- user_setting_dict.py now measures 45 locally after the profile changes moved to profiles.py (38); it scored 76 on hosted Codacy before. The former puppet/webcam_tracker.py belongs to Rigora after extraction.
  Next: once the dev merge lands on main, confirm the hosted scores of both files are under 80.

- [UNVERIFIED] Video playback in the Windows EXE: the next release bundles the Qt multimedia backend (U-20261210-01), and CI checks the files are present, but no packaged EXE has played a video yet.
  Next: in the EXE from the next release, open a video and confirm it plays with sound.

- [UNVERIFIED] `tests/test_performance_benchmark.py::test_real_child_index_history_cache_report` failed once on CI (gui / Python 3.12, run 50674012362 at 8396fe0c) and passed on the five runs after it and locally; the child's error output was not captured then.
  Next: the test now puts the child's stdout and stderr in its failure message; if it fails again, read them there.
