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

- [UNVERIFIED] C++ kernels, stable release path: the dev channel is verified. Run 3 of `bbeb8a58` built the 16 native wheels, each runner loaded its own wheel, and `publish-dev` uploaded all 18 files of `Imervue_dev` 1.0.55. Installed from PyPI on Windows (Python 3.11, no VC++ runtime), the kernels load. `release.yml` (`native-wheels` on the tag, `publish-pypi`, the Nuitka EXE compiling the kernels and finding `_core*.pyd`) has not run yet. The macOS x86_64 wheels are cross-built on an arm64 runner and were never loaded.
  Next: on the next merge to `main`, check the Release run uploads 18 files and the EXE job's bundle check passes; load an x86_64 macOS wheel on an Intel Mac or under Rosetta when one is available.

- C++ kernels, what is left: every develop stage that was measured is now in C++, and so is the Paint "normal" brush blend. Not ported:
  - film grain's noise: NumPy's random generator, about 0.56 s of a 4K colour grain; a C++ generator would change the grain;
  - the 1D `.cube` path;
  - the layer-stack stage, which was not measured;
  - the other brush blend modes (`brush_dab._composite_in_place`);
  - the brush-kernel generation.
  Local masks still take 0.65 s for three masks at 4K, mostly their full-frame adjustments.
  Next: measure the layer stack and the non-normal brush modes; port them only if C++ wins, with a parity test.

- [UNVERIFIED] Flaky CI test: `tests/test_folder_scan_performance.py::test_slow_scan_publishes_accumulated_batches_and_cancel_stops_updates` failed on the `gui / Python 3.12` job for `4f19627a` (a commit that only changed `progress.md`) with `['first.png'] == ['first.png', 'second.png']`, and passed on `3f9c0e41` with the same code.
  Next: read the test's waits; if it races the scanner's batch timer, switch it to `pump_until` on the second batch, and rerun the job to confirm.
