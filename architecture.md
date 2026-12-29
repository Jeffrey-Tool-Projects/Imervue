# Imervue Architecture

> Short overview of how Imervue is put together: what lives where, how it starts, and where to
> extend it. The detailed per-module map (every package and module, cross-cutting patterns in §10,
> persisted files in §11, known traps in §12) is [`architecture_explore.md`](architecture_explore.md),
> written in Traditional Chinese. This file does not repeat its tables.
>
> Last updated on 2026-12-28. See `git log -1 -- architecture.md`.

## 1. Purpose

Imervue is a PySide6 + OpenGL desktop application (Python >= 3.11; Windows, macOS, Linux) that
puts six workspaces behind one main window: a GPU-accelerated image browser and photo library,
a non-destructive "develop" editor (Modify tab), a raster paint / comic workspace, a video cutter
that exports through ffmpeg (Video Edit tab), and — opened on demand from Tools >
Workspaces — a 2D rigged puppet animator compatible with Live2D Cubism and a desktop-pet overlay
driven by the puppet runtime. Two non-GUI surfaces reuse the same image algorithms: a headless batch CLI and a Model
Context Protocol (MCP) stdio server. Heavy or crash-prone optional dependencies (ONNX runtime,
rembg, OpenCV, downloaded model weights) are kept out of the main program and shipped as plugins;
the exceptions, AI upscale and CLIP semantic search / auto-tag, offer to install onnxruntime on
first use and download their models at pinned revisions.

The file tree keeps filesystem comparison and metadata in `FileTreeSortProxy`, sort preferences in `file_tree_preferences`, and UI controls in `FileTreeSortMixin`. All main-window root changes use `tree.set_root_path` so per-folder sorting, cancellable recursive search and saved expansion/selection/scroll restore together. `FileTreeState` waits for directory loading; `FileTreeSearch` scans without touching Qt models from its worker and rejects stale result batches.

Deep Zoom plays a video through `gpu_image_view/video_player.py`: a QtMultimedia overlay above the GL view, started by `load_deep_zoom_image` and stopped (releasing the file) by `_clear_deep_zoom`. It paints `QVideoSink` frames itself instead of embedding a native `QVideoWidget`, never takes keyboard focus, and takes the animation keys from the key dispatcher; its arithmetic and saved preferences live in the Qt-free `video_playback.py`. When Qt finds no multimedia backend plugin the overlay says so instead of waiting silently, and the Windows EXE build fails if `ffmpegmediaplugin.dll` or the FFmpeg DLLs are missing from the bundle.

The Video Edit tab (`Imervue/video_edit/`) embeds the same overlay as its preview. Buttons and shortcuts share the same editing rules. `shortcuts.py` binds Ctrl+G in the focused editor or preview and adds the same command to its timeline menu. `time_dialog.py` reads the source or edited clock, using the trim parser. Pending input is discarded when the source or duration changes. Only the four arrow-key frame and time steps repeat while held. Editing, history and playback shortcuts fire once per press, including Space in the preview. The selected range takes priority when cuts overlap. `trim_dialog.py` validates exact source times or copies the current marks, and duplication inserts an independent range after the selected row. `segment_history.py` restores the list, selection and initial whole-video state together. The export controls stay outside the scrolling settings pane. `project.py` holds the ordered segments and `VideoExportSettings`. `ffmpeg_command.py` builds a single FFmpeg command and parses metadata and progress. When the frame rate is known, `_FramePlan` allocates frames from elapsed time at each join and keeps the picture visible at the start of a cut. Audio follows its own timestamps so rounding a cut to the nearest frame cannot insert a pause. `ExportWorker` rejects empty streams and checks the final frame count against the plan when both are available. `workers.py` runs probes and exports on QThreads. Cancelling interrupts ffmpeg even when a pipe is stalled. The worker reaps the child and commits the temporary output only on success. The tab accepts signals only from its current worker and hands any thread still exiting to `plugin.worker_retirement`. ffmpeg comes from `image/video_frames.find_ffmpeg()` (PATH, else `imageio-ffmpeg`), shared with the GIF / video dialog.

A successful file probe carries the source’s `FileState` in `ProbeResult`. The editor checks this
identity before remembering or clearing cuts, and the render worker checks it before and after
encoding. New cut lists record the device, file identity, size and nanosecond modification time.
Older lists use size and the original seconds timestamp until a verified restore records the
file identity. If the source changes, the current edit stays in memory. When the file returns,
the editor retries pending saves before reopening, switching videos or closing. Opening the same
path from the viewer reuses an unchanged edit and offers to reload a changed file. If a retry
still fails, `confirm_close_work` asks before the window discards those unsaved edits.

For late cuts and large jumps, the command can read up to four ranges of pictures from the same source. Each decoder seeks slightly before the first cut it needs. Original timestamps keep variable-rate frames aligned at joins. When the output includes sound, one continuous audio input supplies all the cuts, including silence before or after the recorded track. Nearby cuts still share a decoder.

Both timelines cache one transparent image of the segments. The playhead, marks and selection draw over it. Labels appear only where they fit. Hovering identifies the uppermost segment and its time range. The preview groups long lists of cuts by number and fills submenus when first opened.

**Save Frame** takes a copy of the displayed pixels, source path and player time when clicked. `SnapshotJob` encodes one PNG at a time in a worker. The editor keeps playing, and direct callers of `save_snapshot()` keep the synchronous path. The result updates the active status or a notification, preserving a newer export or warning. Shutdown detaches the tab while worker retirement lets the requested write finish.

`snapshot.py` stages the PNG in the video folder and preserves the time and serial when shortening a long stem. A Windows rename or a hard link on other systems leaves an occupied name alone. On volumes without hard links, the fallback opens a new file exclusively. A failed copy can leave an incomplete new file there. Removing it by name could erase another writer’s replacement.

**Preview Edit** (`P`) plays a temporary render on a separate timeline and leaves the source position, cut history and player preferences intact. `preview_plan.py` maps the finished timeline back to source ranges in edit order. It chooses 30 seconds around a position, extends through any edge fade, or includes the whole edit on request. `preview_dialog.py` renders only the latest requested section and reuses it for local seeks. It shares the export filters, using a small MP4 for picture previews (including silent GIF timing) and M4A for sound alone. The dialog owns this work outside Background Jobs. Closing stops playback and removes the preview. During cancellation the retirement thread also releases the temporary directory before final process exit.

Search result activation uses the main window's existing navigation path while tree location remains a separate operation. Sorting controls expose global/folder scope; image-filter feedback derives match counts and retained-current notices from the same filtered lists used by the viewer. Command-palette history stores bounded usage by command identity, and disabled actions explain their availability without closing the palette.

Modify save controls derive overwrite capability from the source format and keep explicit copy destinations separate. `paint_handoff` selects original pixels or the canonical full-resolution develop result, optionally baking annotations into a new Paint document. The existing original-image handoff remains available to programmatic callers.

`JobIndicator` opens the shared `JobRegistry` from the status bar. Puppet captures and recordings retain results in that registry, including failure details and actual output paths. `WebcamStatus` carries immutable lifecycle snapshots from the capture thread; the GUI pump updates controls, and stop retains a live worker until capture cleanup completes without blocking the UI.

## 2. Layers and directories

The tree follows one layering rule: **pure logic and Qt shells are separate**. Menus call dialogs
and workspaces; dialogs and workspaces call pure NumPy / Pillow / SQLite code that never imports Qt
and can run on worker threads, from the CLI, the MCP server, or plugins.

```
menu/                      builds QActions, opens dialogs
gui/  gpu_image_view/      Qt shells, OpenGL viewer
paint/  video_edit/        built-in painting and video-cutting workspaces
rigora.puppet / rigora.desktop_pet  external optional workspaces
image/  library/  export/  pure logic (no Qt)
native/                    optional C++ kernels behind NumPy fallbacks
system/ user_settings/ multi_language/ plugin/   infrastructure
```

| Path | Responsibility |
| --- | --- |
| `Imervue/__main__.py` | Process entry: frozen-build fixes (default OpenGL nt backend only on Windows), UTF-8 I/O, single-instance hand-over, settings/theme/UI-scale before any widget, main window |
| `Imervue/Imervue_main_window.py` | `ImervueMainWindow`: owns the tab widget and coordinates the six workspaces (Puppet and Desktop Pet tabs are added on demand by `main_window_feature_tabs.py`); its filter row, missing-file handling, folder watching, folder tabs, screen handling, view modes, status bar, browse modes, dock panels, workspace-tab switching and folder/file navigation with drag-and-drop come from the `Imervue/gui/main_window_*.py` mixins. The Imervue and Modify tabs are each a nested `QMainWindow` whose side panels are docks (`main_window_docks.py`) |
| `Imervue/menu/` | Menu construction only; `extra_tools_menu.py` builds the Image, Library and Tools menus (the former Extra Tools tree), `extra_tools_open_*.py` hold the `_open_<feature>()` entry points |
| `Imervue/gui/` | Qt dialogs and main-window widgets (develop panel, file tree, list/dual views, EXIF sidebar); most dialogs are shells over `Imervue/image/` |
| `Imervue/gpu_image_view/` | `GPUImageView` (tile wall + deep zoom) and its collaborators; `images/` is the load path, `actions/` the viewer actions |
| `Imervue/image/` | Pure image algorithms: develop `Recipe`, tone/colour, geometry, effects, I/O, metadata, caches |
| `Imervue/native/`, `setup.py` | Optional C++17 kernels (`_core.cpp`, `_develop.cpp`, `_effects.cpp`, `_blend.cpp`, shared `_common.hpp`; CPython C API + buffer protocol, row bands on threads) for per-pixel loops and whole-image repeats that are slow in Python: Paint's fills, labelling, lasso, image trace, selection grow / shrink and layer strokes, copy-move features, diffusion inpainting, the seam search, the Modify develop stages from white balance to film grain (3D LUT, local masks and the effects included; agreed tolerance ±1 per 8-bit channel, byte-identical in practice), the layer-stack blend, and Paint's brush in all 12 blend modes. Plugins reach them through a guarded import, so they still run on a host without them. `setup.py` builds them when `IMERVUE_BUILD_NATIVE=1`; every wrapper returns `None` when the extension is absent or `IMERVUE_NATIVE=0`, and the caller runs its NumPy reference implementation |
| `Imervue/library/` | SQLite library index and organising algorithms (smart albums, dedupe, culling, events) |
| `Imervue/export/` | Contact-sheet PDF, static web gallery, slideshow MP4 |
| `Imervue/paint/` | Paint tab: document model, canvas, brush engine, `tools/`, `docks/`, comic and animation features |
| `Imervue/video_edit/` | Video Edit tab with segment list and history, source and edited timelines, preview planning and playback, export settings and ffmpeg workers |
| `rigora.puppet` (external) | Puppet tab (opened from Tools > Workspaces): `.puppet` model and I/O, Cubism import, runtime (deformers, physics), GL canvas, live input drivers, outputs |
| `rigora.desktop_pet` (external) | Desktop Pet tab (control panel, opened from Tools > Workspaces) plus the separate top-level `PetWindow`; reuses the puppet runtime |
| `Imervue/system/` | App/OS infrastructure: frozen-safe paths (`app_paths.py`), logging, themes, UI scale, file association, batched trash |
| `Imervue/user_settings/` | Global settings dict (profiles, migration, debounced atomic save), the tag API (tags themselves live in the library index), albums, bookmarks, colour labels |
| `Imervue/multi_language/` | `language_wrapper` singleton and built-in dictionaries (`english.py` is the canonical key set) |
| `scripts/performance_*.py`, `docs/performance/` | Checkout-only benchmark entry point, isolated fixture/profile and native RSS helpers, actual GL frames; raw fixed-hardware baseline and acceptance targets. These tools are not shipped application commands |
| `Imervue/sessions/`, `Imervue/macros/`, `Imervue/external/` | Session/workspace save-restore, macro record/replay, external-editor launcher |
| `Imervue/plugin/` | Plugin base class, manager, downloader, pip installer, `WorkerHostMixin`, the plugin API version (`plugin_api.py`) and the shared tool dialog (`tool_dialog.py`) |
| `Imervue/mcp_server/` | MCP JSON-RPC 2.0 stdio server; no Qt, no optional dependencies |
| `Imervue/cli.py` | Headless batch CLI (NumPy + Pillow paths only, never starts Qt) |
| `plugins/` | Plugin sources (gitignored; tracked files need `git add -f`), mirrored to Imervue_Plugins |
| `tests/` | pytest suite, run from a checkout: neither the wheel nor the sdist carries it; shared fixtures in `tests/conftest.py`, GL skip marker in `tests/_qt_skip.py` |
| Rigora examples | Imeru and its desktop-pet script ship in `rigora/resources/examples/`; use `rigora.system.app_paths.examples_dir()` to locate installed assets. Authoring sources live in the Rigora repository. |
| `docs/`, `README.md`, `README/` | The READMEs are the entry page (install, first steps, command tables), the Sphinx docs the full manual; `README.md` and `docs/en` are canonical |
| `Description/`, `scripts/make_intro.py` | The introduction film (`Video/intro_<language>.mp4`), its animated version and the pictures (`Images/`) the READMEs and the manual show; the script films them from the running program |
| `Imervue.spec`, `Imervue_mac.spec`, `packaging/`, `exe/` | PyInstaller specs, AppImage / auto-py-to-exe config, frozen launch shim (`nuitka.md`, `pyinstaller.md` document builds) |
| `.github/workflows/` | `test.yml` (ruff + bandit lint job, Sphinx docs build with `-W`, pytest by layer with the C++ kernels built in place, the native wheels on pull requests, then `dev-version`, `native-wheels` and `publish-dev` on a push to `dev`), `release.yml` (stable release on a pull request merged into `main`), `native-wheels.yml` (reusable: the 16 platform wheels that carry the C++ kernels, built with cibuildwheel; never sees the PyPI token) |
| `.github/requirements/` | `publish.in` and the hash-locked `publish.txt` generated from it: the only thing the two jobs that hold the PyPI token install (the regenerating command is at the top of `publish.in`). `native-wheels.in` / `.txt` (cibuildwheel, delvewheel) and `native-build.in` / `.txt` (the setuptools inside every native build and the EXE job, the version `publish.txt` locks), also hash-locked |
| `scripts/` | Checkout-only helpers, never shipped in the wheel; `frozen_startup_probe.py` exercises frozen entry/native OpenGL import without Qt or a GL context. `dev_release.py` numbers the `Imervue_dev` release and decides whether a build differs from the published one (its pure-Python wheel, or native wheels the newest release lacks); `native_wheels.py` checks each runner's native wheels and loads one (`load` on an Intel Mac for the cross-built macOS x86_64 wheels), and checks the whole release set before upload |

Modern Dark/Light share palette-based surfaces, focus states and workspace navigation.
Paint embeds as `Qt.Widget` when parented, with a scrollable two-column `ToolPalette`
(`tool_palette.py`) and scalable, palette-aware SVG icons (`tool_icons.py`). Its default
right-side inspector tabs prioritize Color, Brush, Layers and Materials; the Window menu
retains the three logical workflow groups. `gui/panel_scroll.py` keeps Paint and Modify
dock contents accessible without forcing oversized windows. Saved layouts take precedence;
reset rebuilds the inspector and returns the movable tools to the left. First-show sizing
only runs when no saved layout was restored. `gui/browser_empty_state.py` follows viewer
paint/resize/show events to offer welcome, empty-folder and no-match recovery actions,
without polling or changing the image model.

Paint records time-lapses from the document. `PaintDocument.watch_damage` announces each
changed region. `TimelapseRecorder` saves the changed pixels, pen travel and painting time in
a temporary `TimelapseStore`. Pausing detaches the observer and queues the last stroke.
When the writer falls behind, a single extra snapshot keeps the latest state without waiting for disk I/O.
Resuming captures the current canvas once and resets the clock and travel baselines.
`TimelapseDialog` passes the recording and current settings to `TimelapsePreviewDialog`.
Its background reader samples up to 60 drawing frames plus one clean frame for the final hold.
It shares the exporter's frame planner and renderer. The preview uses the output timecode
and needs no intermediate file. Closing it cancels the read through `WorkerHostMixin`.
`TimelapseExportWorker` plans frames in batches by distance or time and sends them to ffmpeg.
Both the dialog and the disk check use `estimated_bytes`. The worker shares
`video_edit/workers.FfmpegExportWorker` with Video Edit. The editor records the destination’s
file identity, size and modification time when the user confirms the name, before any
low-space warning. The worker checks these values before encoding, before installing the
finished file and on each retry. A conflict discards the temporary output. A successful
installation stays recorded as a success even if a cancellation arrives during cleanup.

For a new file, Windows uses a rename that fails if the name is taken. POSIX uses a
hard link where available. When replacing a file or when links are unsupported, the
last metadata check and the rename are separate operations. A change in that interval,
or one that leaves all four metadata fields unchanged, can go undetected.

Save dialogs that append an extension use `gui.dialog_rows.save_path_with_suffix` to check
the final name. If the new name already exists, `may_replace` asks before writing it.

Paint routes Ctrl+O, Ctrl+S and Ctrl+Shift+S through the document file menu.
Each tab tracks its source and save destination separately. Saving a layered
document as a flat copy leaves its edits pending. External file drops offer
separate tabs or one centered layer per file in the current document.
Material drops keep their existing placement behavior.

## 3. Entry points and public interfaces

| Entry | File | Notes |
| --- | --- | --- |
| `py -m Imervue [--debug] [--software_opengl] [--new-window] [files...]` | `Imervue/__main__.py` | GUI application; a later launch hands its files to the running one (`system/single_instance.py`) |
| `py -m Imervue.cli <subcommand>` | `Imervue/cli.py` | Headless batch; `list-ops` lists subcommands; every MCP tool is also a subcommand (`Imervue/cli_tools.py`) |
| `py -m Imervue.mcp_server` | `Imervue/mcp_server/__main__.py` | Calls `run()` from `Imervue/mcp_server/server.py` (defined in `server_transport.py`) |
| `exe/start_Imervue.py` | — | Launch shim for frozen builds |
| PyPI packages `Imervue` (stable), `Imervue_dev` (dev channel) | `pyproject.toml`, `dev.toml`, `MANIFEST.in` | Both wheels install one top-level package, `Imervue`: package discovery includes `Imervue` and `Imervue.*` only. Neither distribution carries the test suite: `MANIFEST.in` prunes `tests/` from the sdist. Each release is an sdist, a pure-Python `py3-none-any` wheel (the fallback, running the NumPy code) and 16 platform wheels with the C++ kernels: CPython 3.11–3.14 on Windows x64 (repaired by delvewheel, which vendors `msvcp140.dll`), Linux x86_64 manylinux and macOS arm64 / x86_64; `scripts/native_wheels.py verify` refuses an upload that lacks any of them or mixes versions. Stable: a pull request merged into `main` runs `release.yml`: `release` bumps `pyproject.toml` and tags, `native-wheels` builds the tag, `publish-pypi` builds the sdist and pure wheel, adds the native wheels, checks and uploads, and the Nuitka EXE is built with the kernels compiled in place. Dev: `dev-version` writes `pyproject.toml` from `dev.toml` with the version from PyPI (newest release plus one patch, nothing committed back), `native-wheels` builds from it, and `publish-dev` runs after every test job, builds the rest and uploads when the commit is still the tip of `dev` and the pure wheel differs from the newest published one (or that release has no native wheels). Both publish jobs hold the PyPI token and install nothing but the hash-locked `.github/requirements/publish.txt` (`build`, `twine` and `setuptools`, wheels only; generated from `publish.in` beside it), then build with `python -m build --no-isolation`, so the build backend is the locked `setuptools` too; `tests/test_workflow_actions.py` fails on any other `pip install` in them, on an isolated build, and on a `build-system.requires` the lock does not satisfy |

Public interfaces other code or users depend on:

- **Plugin API** — subclass `ImervuePlugin` (`Imervue/plugin/plugin_base.py`) and override hooks:
  `on_plugin_loaded`, `on_plugin_unloaded`, `on_build_menu_bar`, `on_build_context_menu`,
  `on_build_main_tabs`, `on_image_loaded`, `on_folder_opened`, `on_image_switched`,
  `on_image_deleted`, `on_key_press`, `get_translations`, `on_pet_created`, `on_app_closing`, plus
  the class method `register_languages` (called before the main window is built). Author guide:
  `PLUGIN_DEV_GUIDE.md`. `on_pet_created(pet)` reaches plugins through
  `PluginManager.connect_pet_hooks` (the Desktop Pet tab's `pet_created` signal, and the pet that
  already exists at load / reload; the window calls it again when it builds the Desktop Pet workspace
  after the plugins loaded); the pet's plugin surface is listed in its docstring.
- **Language API** — `language_wrapper.register_language()` (from a plugin's
  `register_languages()`) and `merge_translations()`
  (`Imervue/multi_language/language_wrapper.py`). The Language menu switches at runtime through
  `Imervue/gui/live_language.py`, which retranslates every open window, plugin widgets included,
  by mapping each old-language string to the new one; text a plugin builds from dictionary values
  follows without a hook.
- **MCP tools** — `Imervue/mcp_server/tools.py` re-exports every handler and registers the tool set;
  handlers live in `tools_read.py` / `tools_edit.py` (write-side effects in
  `tools_edit_effects.py` / `tools_edit_grading.py`, re-exported by `tools_edit.py`), definitions in `tool_defs_read.py` /
  `tool_defs_edit.py`, output schemas in `tool_schemas.py`.
- **On-disk formats** — `.imervue` (Paint bundle), `.puppet`, `.imervue-session.json`, XMP
  sidecars, `user_setting.json`; locations in `architecture_explore.md` §11. `.puppet` is a public
  format: specification `https://github.com/Jeffrey-Tool-Projects/Rigora/blob/main/rigora/puppet/FORMAT.md`, JSON Schemas generated by
  `rigora/puppet/format_schema.py` into `docs/schemas/`, conformance check `puppet-validate`
  (MCP `puppet_validate`), stdlib reference reader `docs/examples/read_puppet.py`.

Paint animation/comic exports and MCP image writes use atomic replacement, preserving existing output on failure; Separate page-image exports commit individually; each CBZ or PDF commits as one file. Puppet batch exports reserve unique destinations before starting, and recording reports success only after writer close succeeds. File transfers publish without clobbering another writer, using exclusive creation when hardlinks are unsupported; moves delete the source only after the complete copy succeeds. Failed directory copies may retain partial destinations. Sidecars follow the same transfer rules.

Per-image CLI writers and GUI export/conversion share image.output_policy reservations and atomic commit. CLI cohort destinations are assigned before threads; explicit metadata uses the same EXIF/sRGB extras. Completed inline exports join JobRegistry; Batch Convert registers retryable workers (retry keeps originals). Composite PDF/MP4 and gallery members commit individually; a gallery directory is not an all-or-nothing transaction.

Manage Plugins includes window-scoped import/load outcomes and process-shared observed resource states. Pure plugin.status is safe from workers; normal load does not probe every optional dependency/model. Installations reserve destinations, preserve models/assets and roll back directory swaps. Dependency dialogs use WorkerHost retirement; application-owned dependency check helpers survive parent destruction. Explicit reload invalidates only plugin modules/bytecode, while provider-specific leases retain other window generations.

Profile snapshots, CRUD, switches and persistence share one RLock transaction; failed writes do not advance in-memory profile state. Library maintenance prunes only confirmed missing paths inside readable roots. Paint/session/VTS validate input shapes at their entry boundaries, MCP frames check output pixels before allocation, and gallery/WebDAV encode filename URL segments.

The main window explicitly calls idempotent Puppet/Desktop Pet shutdown after close confirmation, releasing live services, recording, timers and overlays before parent destruction. Auto-tag uses WorkerHost retirement and checks cancellation between images. Pip holds and reaps the real subprocess; cancellation and a deadline also cover silent stdout reads.

The packaged-video workflow (`exe-video.yml`) plays a clip inside the newest released Windows program after each release and fails when no picture or sound comes out.

The frozen-startup workflow builds Linux/macOS import probes from the unchanged entry source and checks its hash, native OpenGL backend and GL entry point without loading Qt. Native Windows, Linux and macOS probes passed on 2026-10-28; Linux/macOS artifacts were verified in CI run 40690538119. This does not verify the full GUI or rendering.

ThumbnailDiskCache construction starts a background inventory rather than enumerating all files on startup. Reads/writes remain usable; mutation tombstones and generations prevent stale accounting after rewrite/purge/clear. PNG writes use unique atomic siblings. Diagnostics can wait_ready/close explicitly; production startup does not join. Benchmark separates constructor latency from sequentially joined inventory/RSS.

The library keeps one serialized writer and one query-only WAL reader. Foreground calls read committed data without taking the scanner write lock; compound tag queries share a snapshot, while single SQL statements avoid extra transactions. An additive capture-time/mtime sort index removes full temporary sorts for limited searches; write-batch reads use the owning writer. Close/path switch acquire writer then reader locks. Fingerprint traversal uses bounded keyset pages rather than yielding a live SQL cursor. Public conn() remains the writer; callers using it directly own transaction/locking discipline.

GPU Develop stays an optional batch provider with CPU as the default of new export dialogs. Threshold/posterize recipes use the full CPU reference to prevent amplified upstream GPU rounding. Modify previews remain CPU; embedded ICC/EXIF are normalized by core decoding, then full preview/CPU export share the canonical uint8 sRGB recipe. wgpu and device ownership stay in the flat plugin, no model weights or mandatory dependency added. Expected dependency and driver failures during probing are logged and return no device, so status menus and backend discovery keep CPU available.

Modify uses a two-column SVG tool palette, Develop/Annotate property tabs and collapsible
advanced adjustments. Shared `gui/tool_icons.py` and `gui/workspace_widgets.py` provide scalable
icons and actionable onboarding. Existing scroll areas are never wrapped again. Puppet's
`workspace_ui.py` configures readable parameter rows and sizes its inspectors after first show;
its motion panel appears after a document is loaded. Desktop Pet keeps rig selection above four
independently scrollable settings categories, while its overlay remains lazy.

Tooltips share a single application-owned event filter in `gui/control_tooltips.py`.
Each workspace fills its constructed controls once; Show/ToolTip events cover late dialogs,
menus and dynamic controls without polling. `gui/tooltip_text.py` resolves localized labels,
form context and authored descriptions. Custom help is preserved, generated numeric ranges,
shortcuts and tab names can refresh, and item help reads model roles without writing them.
Entered values are excluded. Transient Qt wrappers are checked before applying help.
The application help filter guards re-entry before reading the Qt event and resets
the guard in a finally block. Nested notifications on live receivers continue
through Qt normally; events whose receiver was deleted are consumed.
Help callbacks skip objects deleted while being inspected, while runtime errors on
live objects still propagate. Main and Paint keep their tab-bar wrappers alive and
use those references inside event filters instead of reacquiring them from Qt.

Progressive folder scans publish their first batch immediately, then use the owned
`images/folder_scan_updates.py` timer to merge bursts and publish the final sorted list once.
Switching paths or closing invalidates the scan generation and cancels pending updates.
Rename membership comparisons use sets. `ImageMetadataIndex` separates stat-only priming
from explicitly requested dimensions; list rows consume cached values and visible-row workers
fetch the rest. Grid browsing leaves the hidden table unpopulated until list mode is selected.
`image/browser_state_filter.py` parses the search conditions once per pass.
It checks filenames and library attributes before requesting file dates from
`ImageMetadataIndex`. A favourites search builds a set for that pass so the
next search sees any edits. The matcher preserves input order and repeated
paths. Single-photo checks still read the current rating and favourites.

`gui/image_filter_presence.py` checks the Missing count on a pool thread.
The filter bar waits 100 ms to group changes, keeps one running check and
remembers only the latest request. Each distinct path is checked once. Only
`FileNotFoundError` counts as missing, including repeated occurrences. Above
3,000 entries the button stays available without a count. Batch removal
cancels pending counts and checks the paths again before changing the view.
The missing count and the first 512 file lookups for a folder use the same
metadata index. Each request records which paths it can update. The GUI
thread retires a path from pending requests on a rewrite, recovery, move
or removal, then accepts the other results in the batch. The index keeps
weak references to requests so cancelled work leaves no permanent entries.

When the viewer reports a change, it clears the affected date, dimensions
and sampled hash before refreshing the list rows. The next date filter can
read the current file immediately. A background request also refreshes up
to 512 previously observed paths in the batch, starting with known rewrites.
Notifications arriving during that read share one follow-up batch. A missing
photo keeps its last known identity until the folder refresh checks for
a rename. A preview can arrive between a rename and that refresh, so the
index keeps recovery evidence separate from searchable data and the missing
count. It releases that evidence after a successful read or when a photo
leaves the folder. An older scan cannot clear a newer observation. For paths
without cached metadata, the count keeps rename hints only for the last list
it checked. A change in size, modification time or file ID invalidates the
old dimensions and sampled hash.

For an external rename, `browser_state_renames.py` groups the disappearing and
appearing paths by size, nanosecond modification time, extension and file ID
(device and nonzero inode). Each group must have one path on each side. When
both file IDs are unavailable, the other fields must uniquely match across
all changed paths. In that case an unrelated replacement can share the same
attributes. The watcher uses these pairs to move saved ratings, tags and notes.

In list mode, `gui/image_list_sync.py` matches each occurrence of a path to a table row.
Undo and folder updates reuse surviving rows, their selection and outstanding reads.
If a folder or filter removes a photo during deep zoom, the window refreshes the list
as soon as it opens the neighbouring photo. Escape looks up the last viewed path in
display order, keeping the current column, matching duplicate, and any multi-selection.
The model creates rows without probing every file. In the table, names, tooltips and
background colours use cached presence. A thumbnail request in the same paint supplies
the file status. Rows that only need a presence check use a background stat. Explicit
model queries for missing files still give an immediate answer. One pending request
tracks all interested occurrences of a path with persistent indexes. Sorting remaps
those indexes with the current selection.
A result reaches only the original request, even when a photo is restored at the
same path. Workers defer signal disposal to Qt. Model destruction drops pending
receivers even if a caller still holds the Python wrapper.
Completed empty scans clear the busy indicator.

File metadata keeps the raw timestamps used for ordering. The conversion helpers
in `image/file_times.py` return an unknown local date or time if the platform
cannot represent it. A successful stat still populates the index. Date filters
skip photos with unknown dates, while other filters and exports can still use
their size and dimensions. The date-only conversion avoids rounding the last
fraction of a second into the following day. The information dialog and sidebar
each get the file size and both timestamps from one stat.

The visible columns determine what each row needs. Even a partly visible preview
requests a thumbnail. With previews out of view, file size and modification time
need only a stat. A visible resolution column can request the oriented dimensions
without creating a thumbnail. The model reuses known attributes and lets an
active sort supply its column. If a column changes during a read, the replacement
waits until the old worker finishes. An unsuccessful detail read stays quiet on
repaint, but a preview request or file refresh can try again.

List view admits at most eight row reads to the shared Qt
thread pool, respecting a smaller pool limit. The remaining requests wait in
`image_list_fetch.py`. The table drops requests for rows that move out of view
during a scroll or a layout change. Another visible occurrence can keep the read
alive. Hiding or resetting the list cancels pending work. Submitted workers check
for cancellation before the file check and before decoding. They keep their slots
until completion, so repeated folder changes cannot overfill the pool.

Each list model keeps up to 512 thumbnail icons. Visible previews stay pinned,
even if the viewport itself exceeds this limit. The model evicts the least
recently used offscreen icons first. Each occurrence has its own slot, so
sorting or deleting duplicate paths preserves the other rows. Eviction keeps
the file details and lets a later paint request a fresh thumbnail. Each icon
keeps the file version from the worker’s initial stat until the model replaces
or evicts it. Failed reads share one placeholder with no version. A model
reset or destruction releases the cache.

The table answers only the item roles it supports. Alignment constants are shared,
and each cell formats just its own column. Ratings, colour labels and translated
missing-file notices come from the active profile and language at display time.

The thumbnail worker takes the original dimensions and EXIF orientation from the same
open image it scales. RAW files still need libraw for full dimensions. For a separate
size query, `image/dimensions.py` skips the pixel chunks of a still PNG and asks
Pillow to interpret any trailing EXIF or text metadata. It restores the file position
before returning. Animated PNGs, incomplete chunks and scans beyond the chunk or byte
limit use Pillow's regular reader.

Sorting by resolution, file size, or modification time also needs values for rows outside
the viewport. `image_list_sort_worker.py` reads missing dimensions or file attributes once
per distinct path. Each model runs at most one scan. The worker returns immutable values
without touching Qt rows, decoding thumbnails, or writing to the shared metadata index.
Reversing the order reuses the scan. Appending to the same folder keeps the active
batch. After it returns, the model requests only the new paths whose values are
still unknown, counting an unreadable path as tried. It sorts once at the end.
A new column, a new folder, or a changed file retires
the old request. Hiding the table pauses the scan. The GUI applies the latest order once
the values arrive and keeps rows with unknown values last in either direction.
The model signals a vertical sort to Qt so row selections need fewer persistent
indexes. The model identifies rows by object identity, including repeated paths,
and remaps only the cells that moved. A sort reads the current rating or colour
mapping once, so a later sort sees edits or a newly loaded profile.
During a pending sort, the table remembers navigation to the current cell. It
reveals that cell when the rows settle, provided the user has not scrolled away
or started a different sort. Removing the current row cancels this behaviour.

In the list menu, Open and Reveal use the row under the pointer or the selected row with
keyboard focus. Copy Path expands the full-row ranges in display order. Relocation tracks
one row through the menu and the file dialog with a persistent index. Both the table and
the viewer must still contain the old path. Only a confirmed missing file can be relinked.

`gui/image_issue_panel.py` keeps one list item per path and inserts each new
failure after existing entries with the same lowercase filename. Updating a
message preserves the item, selection and focus. Single-photo actions use the
first selected row in visual order, even when Qt splits a selection range.
A relocation dialog checks the original item and message before applying a
change. A path can disappear and fail again while the dialog is open.

`gui/image_view_removal.py` handles both explicit removals from the image issues
panel and confirmed absences in the batch menu. The batch checks each distinct
path once for removal. Pending deletions stay under the undo stack's control.
The viewer records the active photo and keyboard focus by row so duplicate
paths keep their place. It preserves the current search results and any open
photo retained outside the filter, then drops queued reads, retries and cache
entries for removed photos. When the open photo has gone, the viewer opens a
neighbour from those results or returns to the empty wall. Removing an
entry from the view leaves its file and saved library data intact.

`advance_after_mark` is off by default. For a single keyboard rating, pick or reject,
`review_advance.py` checks the active image and its neighbour before and after dispatch.
The table records the next visible row in a persistent index before applying a mark.
It resolves keyboard advance in that original order, then moves the edited row if its
rating or label controls the sort. A binary search locates a single row between stable
ties. Batch edits, repeated paths, and nested edits use a stable sort. Mouse clicks let
Qt handle selection before the rating changes.
An active thumbnail wall takes its targets from selection, focus or hover even if a zoomed
image remains in memory. The last item stays put regardless of the arrow-key loop setting.

Culling excludes images pending Undo when it plans a run, applies its flags and confirms
permanent removal. A dismissed automatic run discards its result. A confirmed purge keeps
its result handler connected until it has updated the index and the live view, even if the
dialog receives a close request. The full list and filtered view each lose just the paths
that disappeared. The thumbnail grid reuses surviving tiles, and Deep Zoom follows the
currently loading or displayed path when it survives.

File-tree previews use streaming `first_image_path` selection instead of sorting
all candidates, limit preview decoding to two workers, and disable custom system
folder-icon queries before enumeration to reduce competing disk work.

## 4. Main flows

1. **Startup** — `Imervue/__main__.py` `main()` → `setup_logging()` + `install_exception_logging()`
   (before the first PySide6 import) → `read_user_setting()` → `load_and_apply_theme()` / `apply_ui_font()` /
   `load_and_apply_from_settings()` (a profile still on the system look is moved to the Modern Dark
   default once) → `ImervueMainWindow`. For a saved plugin language,
   `apply_saved_language()` registers plugin languages before choosing one.
   Qt loads the matching catalogue at startup and on a live switch, including
   `qtbase_es` for Spanish when available. The window builds the Imervue, Modify, Paint and
   Video Edit tabs, the last two as empty pages whose workspace is built when the tab is first opened;
   Puppet and Desktop Pet get no tab until Tools > Workspaces opens one
   (`gui/main_window_feature_tabs.py`), except that a pet set to show on launch has its workspace built
   at once without a tab. `create_menu()` →
   a 50 ms timer (`_finish_startup`, so the window is on screen first) →
   `_init_plugin_system_example()` (`Imervue/integration_guide.py`) → the last folder opens → a notice offers
   Paint documents left by a crash (`gui/paint_recovery_notice.py`) →
   `PluginManager.discover_and_load()` → `InstanceServer` listens for later launches → optional
   `open_launch_paths()` for the files given on the command line (each in a tab). A launch while
   another Imervue runs (no `--new-window`) hands its paths to it over a per-user local socket and exits.
2. **Browse and view** — `open_path()` (`gpu_image_view/images/image_loader.py`) →
   `FolderScanWorker` + `gpu_image_view/tile_loader.py` fill the tile wall → selecting an image
   starts `LoadDeepZoomWorker`, which reads the recipe and source version together
   (`recipe_store.get_for_decode()`) before reserving decode memory →
   `GPUImageView` renders deep zoom; plugins receive `on_folder_opened` / `on_image_loaded`.
   The wall shares `TileViewport` candidates across drawing, decoding and texture admission.
   `ThumbnailQueue` admits only current viewport/buffer and explicit jobs within pool slots,
   coalesces filmstrip and retry work and checks the generation and indexed membership.
   Each wall or filmstrip request has a receiver on the GUI thread. The receiver
   holds weak references to the worker and view. It accepts a result only if that
   worker still owns the path. Removal, restoration and manual retry invalidate
   older requests, including pending retries at 200 and 400 ms. Each decode
   records size, modification time and an optional file ID before reading pixels.
   The folder sweep and open photo watcher compare IDs when both observations
   have one. A different ID reveals a replacement even if the size and time
   match. The disk cache includes the same ID in its key, so an older worker
   finishing late writes to a separate entry. With an ID, the first lookup
   after this change rebuilds an older thumbnail. Without one, the cache uses
   its original key. Original-size previews also use the version check, even
   though they skip the thumbnail disk cache.
   The folder refresh compares paths once, then passes the verified renames to
   both the metadata index and the viewer. Filter changes pass an empty mapping.
   Only callers that omit the mapping use the older signature comparison.
   A confirmed rename carries zoom and pan to the new path. The file watcher
   keeps its original signature so a later edit still triggers a reload.
   Previews and selection move only between visible rows. Departed paths and
   both ends of a rename lose their outstanding requests. If a filmstrip
   request still owns a worker slot, its replacement waits for that slot to
   clear and ignores any pixels from the old request.
   When a folder scan appends a batch, the queue checks the indexed prefix and adds
   only new positions. A single deletion from a verified list of unique photos
   records the gap in `ThumbnailPositions`. A lookup subtracts earlier gaps from
   the original slot. The queue compacts after at most 4,096 gaps and rebuilds
   for duplicates or mismatches. When prior folder positions still match, Undo
   can record the next photo's rank without walking every path in Python.
   Inserting restored photos keeps active workers. The viewport
   plan supplies progress without querying the thumbnail cache for the whole folder.
   Explicit refreshes also check for in-place reordering outside the paint loop.
   Full-size mode keeps bounded discovery of overlapping image extents. Escape preserves
   the managed warm cache and saved grid position; cold or stale sources initialize a queue.
   Neighbor prefetch uses actual pyramid bytes plus decoder/queued-result tickets under a
   shared process RAM cap and fair window quotas, independently of texture VRAM. Cancelled
   workers retain tickets until completion; stale identities and destroyed owners cannot
   deliver results. Refused promoted requests fall back to ordinary foreground loading.
   The viewer compares a prefetched photo with the version measured when the user
   opens it. This also supplies the file size for progressive loading. Thumbnail,
   preview and full-size workers look up saved edits when they start. The lookup
   returns the file version it used. If the file changes before decoding, the worker
   looks up the new photo once and recalculates any memory reservation. A second
   change stops that job before it can publish pixels. `install_deep_zoom` passes
   that version to the watcher when it displays the preview or full image.
   A version mismatch at delivery discards stale pixels or errors and starts a
   foreground load. Applying an edit retires that photo’s pending prefetch.
   When marking a deletion, the displayed full image takes precedence over its
   thumbnail. While only a loading thumbnail is visible, its version still applies.
   The viewer resolves a context menu once, in `menu/right_click_target.py`.
   A live selection wins. Otherwise mouse input uses the tile under the pointer
   and keyboard input uses the visible focus ring. In zoom mode the source
   follows the active photo. A hidden zoom decoder cannot supply grid actions.
   Export uses the captured path. Delete and rotation verify the target again
   when the user acts. A batch that reads the selection checks it first.
   The popup releases its actions on close, including when a plugin raises.
   List, viewer menu, issue panel and batch relinks check the current folder,
   pending deletions and both paths again after file selection. Each match needs
   a unique destination. A rediscovered file keeps its row and existing user data.
   The window remaps selection before filtering and discards the old previews.
   The viewer menu opens the confirmed replacement even outside the active filter.
   Other entry points retry only the active failed photo. Escape dismisses a
   failed load and retires its scheduled retries. The issue panel keeps one row
   per path and tracks full image, offline and thumbnail messages separately.
   Resolving a thumbnail cannot dismiss a full-image failure. Retry opens the first
   eligible full image in panel order, falling back to an offline file, and retries
   selected thumbnail failures separately. It skips hidden or pending deletions.
   The viewer sets its current row before starting a load. An offline retry drops
   only that photo from prefetch. A current foreground decode confirms recovery,
   lets the filmstrip request a preview and refreshes a stale cached thumbnail.
   Relinking updates the library before the profile and viewer. An inaccessible
   library or failed transaction leaves the old links available for retry. Only
   image records that move to a new location lose their file-derived fields.
   The next scan can identify different content even at the same size and mtime.
   A physical move or inferred rename still carries the image fields along.
3. **Edit and delete** — single-image tool: `_open_<feature>()` in `menu/extra_tools_open_*.py` →
   `gui/<feature>_dialog.py` → `EffectWorker` (`gui/_apply_save.py`) → `image/<feature>.py` → saved
   copy. Modify tab: slider edits → `Recipe` (`image/recipe.py`) persisted by `image/recipe_store.py`.
   The recipe store keeps content keys for the 8,192 most recently used paths.
   A hit requires the same size, modification time and file ID, including agreement
   on whether the ID is available. On a miss the store checks the open file against
   the initial observation before sampling it. File reads run outside the cache lock.
   The preset dialog trims names before checking for collisions. Saving over an
   existing name requires confirmation. Before prompting and again after reading
   the recipe, the dialog samples the photo directly. This catches changes to the
   sampled bytes even when the file ID, size and timestamp stay the same. It also
   checks the destination preset before saving. A read-only lookup of the current
   and legacy keys distinguishes a photo with no adjustments from one whose edits
   cannot be read. Saving a preset validates the serialized adjustments using the
   same checks as loading one. Renaming to a name in use leaves both
   entries intact. A successful save or rename selects the stored name in the list.
   Live language changes leave preset names alone. Photo Workflow identifies the
   chosen preset by its stored name so that a translated prompt can have the same
   text as a user preset without changing which one is applied.
   For a preset batch, the store snapshots the preset and ordered paths, then reads
   the current and legacy keys outside the lock. If a rewrite calls `rekey` during
   sampling, the store retries once. A second conflict stops the batch before saving.
   Under the lock, the store stages master recipes and key migrations on a shallow
   copy, leaving named variants untouched. A single JSON file replacement makes
   the batch visible to later readers. A failed save leaves the previous recipes
   in memory and the selection available for retry.
   The store returns independent copies of curves, layers and nested settings,
   including values from newer releases. Editing a working copy cannot change a
   stored recipe, a named preset or a virtual copy through a shared list.
   The viewer receives a `RecipeChanges` record with accepted paths, master keys
   and, for a merge, the adjusted fields. Undo and redo send one change through
   the same route. Workers report which master they read. The viewer matches
   resident thumbnails, prefetched frames, the active image and the Modify panel
   separately. Copies can share a master, and a thumbnail can outlive a file
   replacement. Merging keeps draft edits outside the preset's fields when the
   panel is still bound to that master. In-memory annotation drafts use both
   path and master. The panel checks the bound photo before committing, closing,
   cropping or deleting and again after confirming an overwrite. Saving a copy
   marks only the annotations included in that copy. An undo command checks the
   master it edited before replaying an adjustment.
   A retired thumbnail worker keeps its slot until its last signal. The wall,
   filmstrip and full-resolution backfill request fresh pixels as needed. The
   original-size wall keeps its first measured cell width through these updates.
   Modify preview: a per-panel latest-generation scheduler coalesces requests, renders reduced
   then full pixels on the global pool, and installs prepared QImages through queued UI signals.
   Geometry stays full-size; saves/destructive effects resolve canonical pixels first. Jobs own
   immutable source/recipe data and their application-owned signal sender survives panel destruction.
   Paint: entering its tab preserves the open documents; File > Open Current Image in Paint
   and image navigation from the Paint main-tab bar decode first, then open a new document.
   A failed decode leaves every document unchanged. The Deep Zoom E key opens annotations.
   Photo workflow: a modeless per-window review dialog retains a pure PhotoWorkflow cohort,
   ordered checked paths, presentation-only cull filter and existing develop/export preset names.
   Library Search appends highlighted results (or all), preserving folder browsing and its own
   retained query/results. Pick/reject flags commit in the existing index; external flags are
   reconciled before bulk actions. Bounded 500-row pages and optional 800px source comparison
   keep presentation separate from full checked targets. Preset application and Batch Export
   receive the same non-rejected sources without changing viewer selection or folder context.
   Watched Folder requires a readable preset before it takes its initial inventory.
   If a preset becomes unavailable during a watch, the dialog holds the arrivals
   until the user chooses a valid preset and retries. The observer and the scan
   both honor the subfolder option. An interrupted scan leaves the last complete
   inventory intact. The dialog sends arrivals to the preset store in groups
   and updates the count and viewer only for accepted paths. On a save failure,
   it keeps the preset, pending paths and completed master identities for an
   explicit retry. Copies of a completed master leave the queue without another
   write. On Windows the dialog waits if it detects an active writer. Incomplete
   scans offer a rescan. Late events from earlier sessions are ignored. Closing or
   stopping the dialog clears the pending work and stops the observer.
   Paint file state: document_status belongs to the canvas's actual document identity and
   keeps source, editable save destination, flat export and per-document recovery result
   separate from the canonical tab dirty map. document_files saves a specified tab or all
   modified tabs as atomic .imervue bundles, without switching selection. Close prompts use
   native saves; cancellation/failure leaves remaining modified documents open. Successful
   Undo/Redo always marks modifications again. Native open creates a new tab after decoding;
   PSD imports install full documents, and raster drops preserve a dirty active document.
   Explicit native saves are synchronous; periodic recovery remains on its background queue.
   Paint history: dispatcher gestures and explicit layer/material commands commit complete
   editable content per document; restore keeps the document's listeners and surviving
   layer identities while restoring structure, properties, masks, vectors and selections.
   Immutable 256px tiles share unchanged pixels; instrumented brush/eraser commits only
   scan damaged tiles, while unknown edits compare every array. The 512 MiB budget counts
   baseline, both branches, pixel payloads, Python metadata and the weak tile index. Older
   states are pruned; an oversized baseline clears history while preserving live content.
   Snapshot materialization makes independent arrays for background consumers.
   Paint recovery: periodic autosave covers every dirty tab, with stable document identities
   and independent eight-version retention. Timers enqueue immutable committed snapshots to
   one background writer per workspace, coalescing the latest pending version per document.
   Materialization/compression/writing leave the UI; history-disabled documents first capture
   an independent UI copy. Application-owned senders survive destruction and cancelled late
   files are discarded; explicit synchronous snapshot APIs remain available.
   Restore opens new modified tabs, falling back
   to older readable versions without replacing edits. Native metadata keeps panel layouts.
   Delete: soft delete in `gpu_image_view/actions/delete.py` → `commit_pending_deletions()` →
   one batch through `system/trash_ops.py`. `actions/delete_observation.py` records
   file identities and candidate sidecars at marking time. For more than eight paths
   a dedicated reader takes the snapshots while short-lived, nonrecursive directory
   watches on Windows and Linux detect changes before the reader catches up.
   A changed or unwatchable group stays on disk. Platforms without watch support
   and local groups over the Windows watch budget use immediate snapshots.
   Undo cancels a reader only after its last pending row is restored.
   The same `DeletionGuard` follows a batch through the bin, any offer to delete
   permanently, explicit purge and shutdown. It checks metadata just before
   each operation. It cannot lock the filesystem between a check and the OS call
   or track edits inside the descendants of a marked directory.
   `gui/deletion_notice.py` offers a read-only list of protected paths. The bin
   shows it directly after purge, as does the main window during shutdown.
   The Recycle Bin binds each visible row to its
   original pending action, path, kind and position. Restore and Delete Forever recheck
   the selection against the live stack, including after a confirmation dialog returns.
   The viewer and file tree call `delete_image_rows` for visible photos. The tree
   also consults the unfiltered list. It groups filtered and visible photos by
   folder order into one undo entry, updating only visible rows. Pending entries,
   descendants of selected folders and paths already in the OS queue are excluded.
   A folder stays in place if it contains a pending or queued path. In a mixed
   selection, the tree reserves loose files and records their identities before
   viewer or plugin callbacks run. Only these files go directly to the system bin.
   `gui/file_tree_trash.py` merges the original observations for each worker batch.
   The queue pauses during confirmation. A retry and the shutdown drain check
   the same observations. The tree shares `start_delete_worker` with the File menu.
   The operation records its result before the thread exits.
   The GUI delivers it after exit. Closing the tree disarms unfinished callbacks,
   waits for active operations and sends queued requests to the bin once.
   `actions/delete_view.py` remaps the current and focused indices after removal.
   It keeps a surviving decoder, opens the next or previous neighbour for a removed
   target and releases playback, watchers and stale loads for an empty view.
   The table drops affected rows in place. Plugins receive a copy of the paths.
   Restore and Undo share `gpu_image_view/actions/restore.py`. Only the removed photos
   carry saved folder positions. When a refresh has dropped them, the positions fill the
   gaps while the live folder and filter decide what is visible. The thumbnail queue,
   keyboard focus and current image follow the restored list.
   Ctrl+Z compares the latest recoverable deletion with the recipe undo position.
   Completed, empty and in-flight actions stay out of that decision. The notification
   button also checks the identity of the action so it cannot restore a different batch.
   The File menu lists each path once before emptying pending deletions. Confirmation
   is valid only for that viewer, those pending actions and their original paths.
   The shared path list distinguishes duplicate names and exposes the current path
   to keyboard and screen reader users.
   Recycle Bin permanent deletion uses the same path list. Selected rows stay hidden
   through folder refreshes while the worker runs. On completion, failed rows regain
   their original undo positions and surviving folder positions account for removals.
   The Recycle Bin and Culling dialogs share `ConfirmedPurgeMixin`. A close request
   takes effect after the GUI handles the result and the worker exits, in either order.
   When the operating system cannot move a file to its bin, both synchronous and
   background deletion use the full reviewed list of distinct paths. The safe button
   is labelled Keep Them. Large fonts can use more screen width for the warning.
   `gui/pending_commit.py` keeps a File menu batch on the original viewer until the
   bin result, any follow-up decision and the final worker exit. It removes only
   the owned actions, rebases surviving folder positions and restores kept images
   through the current filter. Shutdown consumes each recorded result once and
   skips view updates after teardown.
4. **Batch export** — `gui/batch_export_dialog.py` `_ExportWorker` opens the renderer chosen under
   *Render on* (`image/develop_backends.open_renderer()`; none for the CPU) → per image
   `gui/export_source.open_export_source(path, renderer)` → `develop_backends.render()` (the
   renderer, or `Recipe.apply` on the CPU, also when the renderer fails on that image) →
   `image/save_formats.save_image()`; the renderer is closed when the loop ends.

Background task results use pure `system/job_state.JobState` and the application-owned
`gui/background_jobs.JobRegistry`. Batch export, library scans, AI upscale, shared plugin
transforms and plugin downloads publish committed items and failure reasons. Registration
detaches QWidget parenting; polling preserves actual thread lifetime even after dialog destruction
or WorkerHost signal disconnection. Failed-only retries capture settings, create separate attempts,
and exclude successful or cancelled items. The shared modeless panel opens outputs and exports
complete JSON reports while bounding visible details to 500 rows. Plugin installs are atomic items.
The last main window explicitly drains retained jobs and retiring workers before plugin unload
and os._exit, which bypasses aboutToQuit; secondary windows keep other jobs running.

## 5. Extension points

| To add | Touch |
| --- | --- |
| A main-program image tool | `Imervue/image/<feature>.py` (pure) + `Imervue/gui/<feature>_dialog.py` (shell, usually on `Imervue/gui/_apply_save.py`) + `_open_<feature>()` in `Imervue/menu/extra_tools_open_*.py`, wired in `Imervue/menu/extra_tools_menu.py` |
| A dialog that owns a `QThread` | Inherit `WorkerHostMixin` from `Imervue/plugin/worker_host.py`; cancellation hooks and joins run on a retained retirement thread, with controls paused and dialog completion deferred until actual exit. Hooks must cancel flags/subprocesses without GUI access; final application exit drains remaining threads. Do not hand-write teardown |
| A plugin dialog that runs one image transform on OK | Inherit `ToolDialogMixin` from `Imervue/plugin/tool_dialog.py` (it includes `WorkerHostMixin`): set `output_suffix` and the toast keys, return the transform from `_transform()`, name optional packages in `_required_packages()`; the plugin then needs plugin API 2 in its `plugin.json` |
| Main-program code that plugins import | Raise `PLUGIN_API_VERSION` in `Imervue/plugin/plugin_api.py` and list what the version adds in its docstring; plugins using it declare `{"min_api_version": N}` in `plugin.json` (`tests/test_plugin_api.py` checks the bundled ones) |
| A develop step | A row in `_STAGES` of `Imervue/image/recipe.py` (keep the `to_dict` / `from_dict` round trip). A stage between `white_balance` and `tone_curve` also needs the GPU Develop plugin (`plugins/gpu_develop/params.py` `GPU_STAGES`), which renders nothing on the GPU until its span matches |
| A develop renderer (another device for the recipe) | A `BackendProvider` registered with `Imervue.image.develop_backends.register()` from a plugin's `on_plugin_loaded`; it must return what `Recipe.apply` does and may run any span through `Recipe.apply_stages()` (reference: `plugins/gpu_develop/`) |
| A plugin | `plugins/<name>/__init__.py` (sets `plugin_class`) + `plugins/<name>/<name>_plugin.py`; all pure logic inside the plugin directory |
| A language | Plugin calling `language_wrapper.register_language()` from its `register_languages()` class method (reference: `plugins/spanish_translation/`); new UI keys go into `Imervue/multi_language/english.py` first |
| An MCP tool | Handler in `Imervue/mcp_server/tools_read.py` or `tools_edit.py` (an edit-side effect in `tools_edit_effects.py` / `tools_edit_grading.py`, re-exported from `tools_edit.py`; shared edit helpers in `tools_edit_support.py`), its entry in the matching `tool_defs_*.py`, a re-export in `tools.py`, and `Imervue/mcp_server/tool_schemas.py` (parity enforced by `tests/test_mcp_tool_schemas.py`); its CLI name in `BRIDGED` in `Imervue/cli_tools.py`, which builds the subcommand from the schema (`tests/test_cli_tools.py` fails until every MCP tool has one) |
| A CLI subcommand | A `_SUBCOMMANDS` row in `Imervue/cli_parser.py` plus a `_WRITE_SPEC` or `_MULTI_COMMANDS` entry in `Imervue/cli.py` or a `_REPORTERS` entry in `Imervue/cli_reports.py`; one that mirrors an MCP tool comes from `Imervue/cli_tools.py` instead |
| A Paint tool or dock | `Imervue/paint/tools/`, `Imervue/paint/docks/`, routed by `Imervue/paint/tool_dispatcher.py` |
| A theme | a `ThemeColours` set registered in `Imervue/system/themes.py`; every theme shares the stylesheet of `Imervue/system/modern_theme.py` and the drawn controls of `theme_controls.py`. Hand-painted surfaces read `themes.active_colours()` |
| A panel of the Imervue or Modify tab | `add_dock()` in `Imervue/gui/main_window_docks.py` (a stable object name, its group in `panel_docks()`, its place in `reset_panel_layout()`) |

## 6. Cross-project boundaries

Rigora (`https://github.com/Jeffrey-Tool-Projects/Rigora`) owns the Puppet and
Desktop Pet implementation, native services, translations and packaged examples.
Imervue retains tabs, CLI commands and MCP tools through the optional external package.
`Imervue/system/rigora_integration.py` initializes Rigora settings, imports relevant
legacy preferences once, synchronizes language, connects the host job registry and
flushes settings at shutdown. Missing Rigora produces an installation notice with an
Install Rigora button. No legacy runtime remains in Imervue. Rigora has no PyPI release;
the button installs `RIGORA_REQUIREMENT`, the source archive of the public repository at
the commit tagged v0.1.1, with `--no-deps` (also from the packaged executable, into
`lib/site-packages`). A new Rigora release that Imervue should install updates that commit;
a release that needs a package Imervue does not already depend on, or a stdlib/Qt module
the frozen builds do not carry (they add `PySide6.QtOpenGL` and `wave` for it), also
updates the build commands. A sibling checkout still installs with
`python -m pip install "../Rigora[gui]"`.
Rigora owns its settings file and model cache (`RIGORA_SETTINGS_PATH`, `RIGORA_DATA_DIR`).
The `.puppet` MIME and published Imervue schema identifiers remain stable.

- **WaywardCrown (portrait generator)** imports `Imervue.paint.painterly.paint` and
  `PainterlyOptions` (`tools/artgen/portrait_paint.py` there), from an installed Imervue or
  from this working tree on `sys.path`, to paint its rendered portrait busts over in oil. It
  passes an RGB `uint8` image, the options by keyword (`radii`, `threshold`, `max_length`,
  `impasto`, `bristle`, `seed`) and an `importance` map, and relies on the result being
  deterministic for a seed. Renaming the module, the function or those options, or changing
  what a seed paints, needs the same change there and a re-run of its portraits.

- **FrontEngine (optional downstream)** consumes the version 1 `.puppet` archive through
  `rigora.puppet.document_io.load_puppet`, `rigora.puppet.canvas.PuppetCanvas`,
  `MotionPlayer`, `IdleDriver`, `InputEngine`, and
  `rigora.desktop_pet.pet_script` loader/engine. FrontEngine uses an authorized
  Rigora checkout or wheel installed separately; it validates container versions/resources before loading and owns
  window geometry, timers and settings without creating Imervue's PetWindow.
  PUPPET entries in FrontEngine scene v1 reference these archives; `.fescene` packages
  copy the referenced assets. Imervue does not read the FrontEngine scene envelope.
  Renaming these runtime imports or changing the container requires coordinated updates
  to `FrontEngine/frontengine/utils/imervue/` and its interchange tests.

- **Imervue_Plugins (distribution repo).** `Imervue/plugin/plugin_downloader.py` lists the repo with
  one recursive git-tree call on `main` (`REPO_TREE_URL`), accepts only the categories `plugins` and
  `languages` (`PLUGIN_CATEGORIES`), and downloads only the files directly inside
  `<category>/<plugin>/` from raw.githubusercontent into `plugins_dir()` (`<app_dir>/plugins/`).
  A plugin or file name that is not one plain path component on every platform (`..`, a
  backslash, a character Windows forbids) is skipped when listing and refused when downloading.
  Downloaders released before this change still treat every top-level non-dot directory as a
  category, so the distribution repo must not add other directories until those are out of use.
  Any change under `plugins/<name>/` here must be copied to `D:\Codes\Imervue_Plugins` and pushed
  to `main`; keep every runtime-required file flat (nested `models/`, `assets/` are never fetched).
  Language plugins sit under `languages/` there, the rest under `plugins/`.
- **Plugin API version.** A plugin's optional `plugin.json` (`{"min_api_version": N}`, read by
  `Imervue/plugin/plugin_api.py`) names the main-program surface it needs; without the file it needs
  1. The downloader refuses a plugin needing more than `PLUGIN_API_VERSION` before swapping it into
  place, and the plugin manager skips it without importing it. Version 2 added
  `Imervue.plugin.tool_dialog` and `Imervue.image.develop_backends`; the nine tool-dialog plugins,
  `ai_object_remove`, `cloud_share` and `gpu_develop` declare it. Installs released before the
  manifest ignore it, so on them such a plugin fails at import time and is skipped (logged). Keep the
  file name, the key and every name an API version lists, or raise the version and change the
  plugins in the same round.
- **Tool submenu names** (the submenus of Image, Library and Tools, once Extra Tools). Plugins in Imervue_Plugins place menu entries with
  `main_window.findChild(QMenu, "extra_tools.<key>")` (`develop_submenu`, `retouch_submenu`, ...;
  names set by `Imervue/menu/extra_tools_menu.py` `submenu_object_name`). Never rename or drop one;
  `tests/test_plugin_menu_placement.py` covers the plugins that use them.
- **Plugin dependencies.** `Imervue/plugin/pip_installer.py` installs a plugin's pip packages at
  runtime, including in frozen builds. Every install runs under the constraints in
  `Imervue/plugin/pip_constraints.py`, which keep all OpenCV distributions below 5: they share one
  `cv2` directory, and OpenCV 5 dropped the Haar cascades face detection needs.
- **Helpers plugins import instead of copying.** Plugins in Imervue_Plugins (`ai_background_remover`,
  `object_splitter`, `safety_review`) call `from Imervue.plugin.pip_installer import _find_python` to
  get an interpreter with pip, and import `_subprocess_kwargs` from the same module for their child
  processes. Both live in `Imervue/plugin/python_finder.py`; `pip_installer` re-exports them, and
  `tests/test_python_finder.py` checks the re-export. Nine image plugins (`ai_colorize`,
  `ai_denoise`, `ai_motion_deblur`, `ai_portrait_relight`, `ai_smart_resize`, `ai_style_transfer`,
  `ai_outpaint`, `npr_filters`, `portrait_mode`) build their dialog on
  `Imervue.plugin.tool_dialog.ToolDialogMixin`, which loads the input with
  `Imervue.gui._apply_save.load_rgba` (an HxWx4 RGBA array as the viewer shows it: RAW developed at
  full size, sRGB, EXIF-upright) through `EffectWorker`, saves `<stem>_<suffix>.png` under a free
  name (`output_path`), and toasts with `notify_saved`. `ai_object_remove` imports `load_rgba`
  from `_apply_save` and `output_path` / `show_toast` from `tool_dialog`; `cloud_share` imports
  `show_toast`; `ai_motion_deblur` and `ai_portrait_relight` import `make_slider`, `ai_colorize` and
  `ai_style_transfer` `slider_row`. Keep these names, the mixin's attributes (`output_suffix`,
  `failed_key`, `failed_text`, `done_key`, `done_text`) and hooks (`_transform`,
  `_required_packages`, `_commit`, `_notify_failure`) working, or change the plugins in the same
  round. `WorkerHostMixin` defers dialog completion until actual worker exit; its
  cancellation hooks now run off the UI thread and must operate only thread-safe
  flags/subprocesses. Existing bundled consumers satisfy that contract without
  changed import paths or constructor arguments. The video worker retains its encoder
  process for cancellation, including cancellation during startup. Video and background-removal
  subprocess workers reap their child in `finally` on both success and failure. `finalize_worker` retains the
  same callable surface and uses passive background retirement for successful
  custom done packets; non-Qt adapters retain their synchronous contract.
- **Desktop pet plugin surface.** `pet_integrations` (Desktop Pet Integrations) subclasses
  `IntegrationController` from `rigora.desktop_pet.pet_feature_base` and calls
  `Imervue.system.local_origin.is_allowed_origin`; it relies on the `on_pet_created` hook and on the
  pet window's `play_group`, `speak`, `speak_notification`, `speech_on`, `setting`, `persist`,
  `add_integration`, `remove_integration` and `integration`. It keeps its options in the pet's settings
  under `obs_*`, `twitch_*`, `webhook_*` and `win_notifications_*`. Keep these names, or change the
  plugin in the same round. The shared origin policy rejects opaque `null` origins even with
  a valid token; absent origins from native clients and localhost web origins remain allowed,
  subject to each server's authentication. Browser tools opened from disk may send `null`
  and should instead be served on localhost. On an install older than `on_pet_created` the plugin loads but the pet
  never gets the integrations.
- **GPU Develop plugin surface.** `gpu_develop` (in Imervue_Plugins) registers a
  `BackendProvider` with `Imervue.image.develop_backends.register` / `unregister`, renders with
  `Recipe.normalized()`, `Recipe.apply_stages(arr, first, last)` and `STAGE_NAMES` from
  `Imervue.image.recipe`, `is_zero` from `Imervue.image.recipe_adjustments`, and installs `wgpu` with
  `Imervue.plugin.pip_installer.ensure_dependencies`. Keep these names and the stage names from
  `white_balance` to `tone_curve`, or change the plugin in the same round; a pipeline whose span
  differs makes the plugin offer no GPU. An install older than `develop_backends` fails to load the
  plugin (logged) and keeps exporting on the CPU.
- **External services.** Every download made by the plugin downloader and pip installer goes through
  an HTTPS-only guard; model downloads from Hugging Face must pin a revision. Codacy and SonarCloud
  analyse only the `main` branch.
- **Published `.puppet` schema URLs.** Every saved `.puppet` names its schemas in `$schema` as
  `https://raw.githubusercontent.com/JeffreyChen-s-Utils/Imervue/main/docs/schemas/<name>.schema.json`,
  and the schemas carry those URLs as `$id`; editors and other programs fetch them. Keep
  `docs/schemas/` at that path on `main`, and regenerate the files (never hand-edit) when
  `format_schema.py` changes; `tests/test_puppet_format_schema.py` fails when they differ.
- No code dependency on any other repository in this workspace.

## 7. Design constraints

Summaries only; `CLAUDE.md` is the source of truth.

- Every change ships with unit tests and passes `py -m pytest tests/`, `py -m ruff check .` and
  `py -m bandit -c pyproject.toml -r Imervue/ plugins/` (CLAUDE.md "Definition of Done"); both
  gates cover the gitignored, force-added `plugins/`.
- `architecture_explore.md` is updated in the same commit when structure or responsibility changes
  (CLAUDE.md "Architecture Map").
- Commits, PRs, code comments and docs carry no tool or model attribution and no `Co-Authored-By`
  (CLAUDE.md "No AI Attribution").
- Files stay within 1000 lines; no duplicated blocks or repeated literals, no `TODO`, no `print()`
  (log through `Imervue/system/log_setup.py`), no `assert` for runtime validation, Qt resources are
  released (CLAUDE.md "Code Quality").
- Pure-helper tests plus Qt smoke tests on the shared fixtures; tests never write the real
  `user_setting.json` (CLAUDE.md "Unit Tests").
- Test modules that build `QOpenGLWidget` subclasses import the `tests/_qt_skip.py` marker
  (CLAUDE.md "Qt / OpenGL tests on headless CI").
  The separate `test.yml` real-gl job uses Linux/Xvfb/Mesa with actual contexts;
  it requires ten successful, unskipped rendering/workspace lifecycle cases and
  renderer evidence before dev publication. Windows keeps its headless guard.
  Fresh isolated-process probes cover background document saves and a crash
  between bundle/metadata commits. See `docs/testing-real-gl.md` for the selection
  and report verification; software GL establishes correctness, not GPU speed.
- A feature becomes a plugin only for heavy optional dependencies, failure isolation or independent
  release cadence (CLAUDE.md "Plugins vs Main Program").
- Plugin changes are mirrored to Imervue_Plugins `main` (CLAUDE.md "Mirror plugin changes to the
  distribution repo").
- Every `urlopen` goes through a module-level `_https_urlopen` guard; Hugging Face downloads pin a
  revision (CLAUDE.md "Network & Supply-Chain Safety").
- Suppressions name the tool-specific code with a justification; `.bandit` and `pyproject.toml`
  `[tool.bandit]` stay in sync (CLAUDE.md "Suppressions & Skip Configuration").
- All deletes batch through `Imervue/system/trash_ops.py` (CLAUDE.md "Environment Gotchas").
  A caller can supply a `system/deletion_guard.py` guard with the original file and sidecar
  observations. Before a mark, `actions/delete_observation.py` compares each preview’s
  size, modification time and available file ID with the file at that path. In
  list view, the active table supplies versions for the selected paths from its
  preview cache. If two rows show different versions of the same photo, the
  guard protects that path. Opening a photo from the list gives the displayed
  image priority again. While a thumbnail reloads, the original pixels keep
  their version. The resulting guard follows the
  entire operation, including fallback. Workers check
  each entry again before removal or retry. Protected names are reported separately
  so they cannot become candidates for permanent deletion. The check uses filesystem
  metadata, which cannot make a later shell operation atomic.

## 8. When to update this file

Update it in the same commit when:

- a top-level package or directory is added, removed, renamed, or changes responsibility;
- an entry point, the startup sequence, or the tab layout changes;
- the plugin hook set, the downloader contract, or the distribution-repo layout changes;
- an extension point in §5 moves, or a new cross-project dependency appears;
- a hard rule in `CLAUDE.md` is added, removed, or renamed.

Module-level changes (new module, changed purpose, line counts, traps) belong in
`architecture_explore.md`, not here. Refresh the "Last verified" line whenever this file is edited.

Plugin API 3 adds `Imervue.plugin.status` and optional `develop_backends.unregister(key, provider=...)`. Legacy unregister(key) still clears the key; provider-specific unregister releases only its generation. GPU Develop declares min_api_version 3 in the mirrored manifest. No new heavy dependency enters core startup.
