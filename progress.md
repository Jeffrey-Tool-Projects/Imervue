# progress.md: Imervue

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: S-10, X-9, X-10, X-18).

## Open

- [BLOCKED] Codacy file-complexity threshold: every runtime file that scored 80 or more is split (PR #111, fix/main-quality). Hosted Codacy still flags files above the current threshold of 20; at 60 about 50 files would remain, at 50 about 88.
  Next: the owner raises the threshold in the Codacy repository quality settings (the environment Codacy token returns HTTP 401 here), then decide whether the 60-80 band needs another pass. canvas_render.py remains at 68.

- File-tree follow-up: image_issue_panel.py:95 still calls the absent _FileTreeView._open_in_explorer helper.
  Next: migrate the caller to the shared reveal API with a behavior test and synchronized user documentation. A direct call with one selected path reproduces AttributeError before any OS launch.


- Interpreter verification can block inside Windows process creation for an invalid executable, before its subprocess timeout applies.
  Next: investigate a bounded, background-safe production probe with preserved interpreter-discovery behavior. The test-only ENOEXEC injection verifies error handling but does not fix or prove this runtime case; no OS dialog cause has been established.

- Pre-existing quirks pinned (not fixed) by the complexity-split contract tests: pip_install_workers._ImportWorker formats `{exc or type(exc).__name__}`, so an exception with an empty message shows as "name: "; control_tooltips_fields reuses an owner's help with its `&` read as a mnemonic, giving a double space; control_tooltips.ensure_tooltip raises AttributeError for a plain QObject.
  Next: fix each with a regression test and update the contract test that pins it (tests/test_pip_installer_contracts.py, tests/test_control_tooltips_contracts.py).

- More pre-existing quirks pinned (not fixed) by the split contracts: a press exactly at (0, 0) never starts a GPU-view drag-select (input_controller_tiles); with a selection, normal brush blend writes the brush RGB into fully transparent pixels outside it (alpha stays 0; brush_dab). The .codacy.yaml bandit entry for clip_search.py and the .bandit B403 comment about its torch pickle loading look stale (no subprocess or pickle code remains there).
  Next: confirm each with a focused test, fix or drop it, and update the contract that pins it.

- After the dev merge, user_setting_dict.py measures 83 locally; hosted Codacy previously scored it 76. The former puppet/webcam_tracker.py belongs to Rigora after extraction.
  Next: check their hosted scores once the merge lands on main and split the remaining Imervue module if it reaches 80.

- [UNVERIFIED] C++ kernels, release path: the PyPI releases now carry 16 native wheels (`.github/workflows/native-wheels.yml`), and the Nuitka EXE compiles the kernels first. Verified locally: a Windows cp311 / cp312 build with the workflow's settings, delvewheel's vendored `msvcp140.dll` loading on a machine without the VC++ runtime, and the installed wheel using the kernels. The Linux / macOS builds, `publish-dev` and the stable `release.yml` path have not run yet.
  Next: watch the first push to `dev` (dev-version, native-wheels on three OSes, publish-dev uploading 18 files) and fix what fails. On the next merge to `main`, check that `publish-pypi` uploads the full set and that the EXE job finds `_core*.pyd` in the bundle.

- C++ kernels, next candidates: the develop stages up to the tone curve are ported (a 4K recipe 4–5 s → 225 ms, byte-identical; the agreed rule is at most ±1 per 8-bit channel). Not yet measured: the later develop stages (split toning, 3D LUT, local masks, levels, channel mixer, gradient map, threshold / posterize, lens flare, film grain, layer stack) and the Paint brush compositing (`brush_dab._composite_normal_u8`, 0.4–1 ms per dab).
  Next: profile each of those at 4K with its slider set, and port the ones where C++ measures faster, keeping the ±1 rule and a parity test for each.

- [UNVERIFIED] Flaky CI test: `tests/test_folder_scan_performance.py::test_slow_scan_publishes_accumulated_batches_and_cancel_stops_updates` failed on the `gui / Python 3.12` job for `4f19627a` (a commit that only changed `progress.md`) with `['first.png'] == ['first.png', 'second.png']`, and passed on `3f9c0e41` with the same code.
  Next: read the test's waits; if it races the scanner's batch timer, switch it to `pump_until` on the second batch, and rerun the job to confirm.
