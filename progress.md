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

- [UNVERIFIED] Video playback in the Windows EXE: the next release bundles the Qt multimedia backend (U-20261210-01), and CI checks the files are present, but no packaged EXE has played a video yet.
  Next: in the EXE from the next release, open a video and confirm it plays with sound.

- [UNVERIFIED] Test-order dependency: `tests/test_main_window_layout.py` followed by `tests/test_text_fits_in_every_language.py::test_annotation_toolbox_and_panel_fit_their_labels[Japanese-1.0]` fails; each passes alone. Reproduced on 177db750, before the UX overhaul.
  Next: find the state the layout tests leave behind (UI scale, language or a font) and restore it in their fixture.

- CI "Actual OpenGL / Linux Mesa": `tests/test_workspace_lifecycle_gl.py::test_edit_switch_autosave_recover_and_cancel_close` segfaults inside `GPUImageView.__init__` (the window built right after `test_developed_handoff_preserves_native_paint_tabs_and_undo`). Not new: the same crash failed run 49351725215 on 2026-12-14, before the UX overhaul (1 of 17 runs then); since 2026-12-20 it hits about half the `dev` runs, which skips the `Imervue_dev` publish. Sending the deferred deletes in the fixture teardown (108af0f3) did not stop it; it passes on Windows GL.
  Next: reproduce in an ubuntu-24.04 container with xvfb + Mesa llvmpipe (Docker Desktop is installed); suspect a wrapper of the handoff window deleted twice by Python GC after Qt deleted it, and try `gc.collect()` before the next window or one process per lifecycle test.

### UX overhaul (planned 2026-12-20, branch `ux-overhaul`, worktree `D:\Codes\Imervue_ux`)

Owner decisions: Modify Ctrl+S keeps overwriting but asks once (with "don't ask again"); "Delete rejects" stays permanent but lists the files first; left-drag pans in deep zoom by default (rubber-band zoom moves to Ctrl+drag); merge flat and hierarchical tags and regroup collections; the main menu bar may hide on the Paint tab as long as the way back is shown.

- UX-1 shared infrastructure, still open (A notification centre and C multi-select / pointed tile are done, U-20261220-15 … -17; G covers close so far, -08): B command registry feeding menus / palette / shortcut editor / cheat sheet; D one filter model shown as chips; E tool-dialog shell v2 (source choice, live preview, EffectWorker, output row, metadata, remembered options, modeless); F batch-dialog shell (source widget, preview, background, per-file failures); G busy/dirty for Video Edit (undo, cut list) and image switches; H Paint `commit_document_edit` labels + History dock.
  Next: H, then E and F.
- UX-2 browse tab, still open (left-drag pan, tree Enter / Alt+Up, Esc theater, Menu key, cull badges, lettered labels, Ctrl+wheel size, the title and the slideshow are done, -18 … -21, -28): stable tree root instead of re-rooting on every click; compact filter bar (one search field + Filters ▾, chips only when active, date pickers, Missing only when > 0); hover preview off the GUI thread with an on/off and delay setting.
  Next: hover preview, then the filter bar with UX-1 D.
- UX-3 Modify: split "Develop" into recipe adjustments vs effects that write a copy; crop into the recipe; zoomable canvas shared by masks / heal / clone; one undo; hold-to-compare; Annotate dialog into the Modify tab; recipe dialogs through `EditRecipeCommand`.
  Next: after UX-1 E.
- UX-4 library: one tag store (flat → top-level hierarchical, migrated), collections (favourites / bookmarks / albums / staging tray), favourite separate from rating; modeless tag / staging / auto-tag panels; one auto-cull dialog; confirmations and an operation journal for in-place writes; thumbnail result lists.
  Next: design the tag migration first.
- UX-5 Paint: the Transform tool (Ctrl+T) has no visible handles and no commit — draw them, Enter applies, Esc cancels; hold-to-use tools, Shift constraints, Esc cancel; clipboard and Select All; lean default dock layout; animation playback as overlay with saved frames; Layers drag/drop and groups; editable text layers; per-tool options; save back beside the source; Ctrl+N dialog; recovery prompt in the main window.
  Next: after UX-1 H.
- UX-6 video, plugins, startup (cut-list undo / confirm, export notice and tab progress, plugin on/off and the load-failure notice are done, -23, -25, -26, -16): Video cut-list persistence / Background Jobs registration / context action / drop routing; downloader details, host-decided menu placement; window first then plugins; single instance; OS-locale first run; support bundle with the previous log.
  Next: after UX-1 A and G.
- UX-7 information architecture and accessibility (Paint hides the Imervue menu bar with a way back is done, -27): menu bar File/Edit/View/Image/Library/Tools/Plugins/Help with mnemonics and standard keys (keep `extra_tools.<key>` object names); Extra Tools regrouped; naming (Layouts vs Workspaces); searchable Preferences with live theme; shortcut editor search / clear / fixed keys; accessible names, tab order, theme colours instead of literals, scaled overlays; tool descriptions; live Filter / editor menus; native language names.
  Next: after UX-1 B.
