# progress.md: Imervue

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: S-10, X-9, X-10, X-18).

## Open

- [BLOCKED] Codacy file-complexity threshold: every runtime file that scored 80 or more is split (PR #111, fix/main-quality). Hosted Codacy still flags files above the current threshold of 20; at 60 about 50 files would remain, at 50 about 88.
  Next: the owner raises the threshold in the Codacy repository quality settings (the environment Codacy token returns HTTP 401 here), then decide whether the 60-80 band needs another pass. canvas_render.py remains at 68.

- [UNVERIFIED] Interpreter verification can block inside Windows process creation for an invalid executable, before its subprocess timeout applies.
  Next: find a reproducer first. On 2026-12-09 `_verify_python` returned False within 40 ms, on the main thread and on a worker thread, for a text file, 64 zero bytes, a truncated `MZ` header, `MZ` plus garbage and an empty file, all named `.exe`. Without a case that blocks, a thread-bounded probe would only add a leaked thread; no OS dialog cause has been established.

- After the dev merge, user_setting_dict.py measures 83 locally; hosted Codacy previously scored it 76. The former puppet/webcam_tracker.py belongs to Rigora after extraction.
  Next: check their hosted scores once the merge lands on main and split the remaining Imervue module if it reaches 80.

- [UNVERIFIED] C++ kernels, macOS x86_64 wheels: they are cross-built on an arm64 runner and were never loaded; the other 14 native wheels load on their runners, and `Imervue` 1.0.110 shipped all 16.
  Next: on an Intel Mac or an x86_64 Python under Rosetta, put the x86_64 wheels in a folder and run `python scripts/native_wheels.py check <folder>`, which loads the one that Python can install.

- C++ kernels, what is left (small): every measured develop stage, the layer-stack blend and all 12 brush blend modes run in C++. Not ported:
  - film grain's noise (NumPy's random generator, about 0.56 s of a 4K colour grain); a C++ generator would change the grain;
  - the 1D `.cube` path;
  - the image layer's Pillow decode and resize (about 0.4 s at 4K);
  - the brush-kernel generation.
  Next: none planned. Port one of these only if a profile shows it matters, with a parity test.

- Five `tests/test_release_workflow.py` tests fail on `dev` (already at 168812a5): `test_twine_upload_uses_token_username`, `test_upload_runs_twine_check_before_upload`, `test_release_installs_the_hash_locked_tooling_before_the_bump`, `test_release_builds_with_the_locked_backend` and `test_release_stashes_pypi_artefacts` look for the PyPI build and upload steps in the `release` job, and `next()` finds none (`StopIteration`).
  Next: find the job that now holds those steps in `release.yml` and point the `release_steps` lookups at it.

- [UNVERIFIED] Video playback in the Windows EXE: the next release bundles the Qt multimedia backend (U-20261210-01), and CI checks the files are present, but no packaged EXE has played a video yet.
  Next: in the EXE from the next release, open a video and confirm it plays with sound.
