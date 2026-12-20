# progress.md: Imervue

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: S-10, X-9, X-10, X-18).

## Open

- `tests/test_modern_remaining_tabs.py` fails 3 cases locally (CI skips the file): the Desktop Pet panels are Rigora's `PanelScrollArea`, not Imervue's, and a Puppet slider is 280 px wide where the test wants `scaled_px(200)` at 150 %. Already failing at 8b0d6b8e, before the UX overhaul; it follows the installed Rigora version.
  Next: decide whether the test should accept Rigora's scroll area and its slider width, or Imervue should wrap the Rigora panels.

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



### UX overhaul (planned 2026-12-20, branch `ux-overhaul`, worktree `D:\Codes\Imervue_ux`)

Owner decisions: Modify Ctrl+S keeps overwriting but asks once (with "don't ask again"); "Delete rejects" stays permanent but lists the files first; left-drag pans in deep zoom by default (rubber-band zoom moves to Ctrl+drag); merge flat and hierarchical tags and regroup collections; the main menu bar may hide on the Paint tab as long as the way back is shown.

- UX-1 shared infrastructure, still open (A notification centre, C multi-select / pointed tile, G close / Video Edit undo / annotation drafts on image switch and H Paint edit labels / History dock and D one filter model are done, U-20261220-08, -15 … -17, -22, -23, -32, U-20261221-35): B command registry feeding menus / palette / shortcut editor (the cheat sheet already reads the live bindings, U-20261221-31); E tool-dialog shell v2 (source choice, live preview, output row, metadata, modeless; the Open button on save notices and remembered options are done, -24, U-20261221-15); F batch-dialog shell (source widget, preview, background, per-file failures).
  Next: E and F (tool and batch dialog shells), then B and D.
- UX-3 Modify (hold-to-compare, recipe dialogs through `EditRecipeCommand` and the Develop / Effects split and crop into the recipe and Annotate opening in the Modify tab are done, -01, -40, U-20261221-19, -20, -36): zoomable canvas shared by masks / heal / clone; one undo.
  Next: after UX-1 E.
- UX-4 library (one tag store, one auto-cull and modeless tag / staging / auto-tag panels, the overwrite journal and thumbnail result lists are done, -41, U-20261221-07, -08, -28, -29; favourites were already apart from ratings): collections (favourites / bookmarks / albums / staging tray).
  Next: design the tag migration first.
- UX-5 Paint (pan / Space hand / History dock, the Ctrl+N size dialog, Save As beside the source and the start-up recovery notice are done, -20, -22, U-20261221-02 … -04, the Transform box with Enter / Esc, -21, the clipboard and Select All, -22, Shift constraints and Esc cancel, -23, hold-to-use tool keys, -24, the lean default dock layout, -25, Layers drag to restack, -26, per-tool size and opacity, -33, layer groups, -34): animation playback as overlay with saved frames; editable text layers.
  Next: after UX-1 H.
- UX-7 information architecture and accessibility (Paint hides the Imervue menu bar with a way back, native language names, shortcut search and clear, searchable Preferences with a live theme, readable hint text, the built-in keys in the shortcut editor, live Filter submenus, spoken names for icon buttons and scaled overlay text the Window Layouts name and theme colours in the image editor are done, -27, -35, -36, U-20261221-05, -06, -11 … -14, -27, -30): menu bar File/Edit/View/Image/Library/Tools/Plugins/Help with mnemonics and standard keys (keep `extra_tools.<key>` object names); Extra Tools regrouped; gather the settings scattered elsewhere into Preferences; tab order; tool descriptions.
  Next: after UX-1 B.
