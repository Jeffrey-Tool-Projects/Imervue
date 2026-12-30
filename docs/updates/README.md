# docs/updates: update log index

`progress.md` holds only work that is **not done yet**. Everything that *was* done (what changed, measured numbers, decisions, snapshots) is recorded here: **one batch file per month**, one entry per piece of work, each entry with a fixed-format ID and tags, and one row per entry in the index below.

> No TODOs here. If an entry mentions something still open, it only points to it (e.g. "open item: `progress.md` #3"); the item itself lives in `progress.md`.

## How to query

Run from the repository root:

| To find | Command |
|---|---|
| every entry, one line each | `rg -n "^## U-2" docs/updates` |
| entries of one type | `rg -n "^## U-2.*#done" docs/updates` |
| entries with a topic tag | `rg -n "^## U-2.*#<tag>" docs/updates` |
| one day or one month | `rg -n "^## U-202609" docs/updates` |
| the full text of one entry | `rg -n -A 60 "^## U-20260922-01" docs/updates` |
| any keyword | `rg -n "keyword" docs/updates` |

Without `rg`: `git grep -n "^## U-2" -- docs/updates`, or in PowerShell `Select-String -Path docs/updates/*.md -Pattern '^## U-2'`.

## Entry format

```markdown
## U-YYYYMMDD-NN · YYYY-MM-DD · one-line title · #type #topic

- **What**: ...
- **Result / numbers**: ...
- **Files**: `path` ...
- **Evidence**: commit, file:line, link ...
- **Open items**: none / see `progress.md` ...
```

- **ID**: `U-` + date + two-digit sequence for that day. IDs are never renumbered or reused, so code comments and other documents can cite them.
- **Type tag** (exactly one): `#done` finished `progress.md` item, `#snapshot` measurement or inventory, `#decision`, `#incident`, `#migration`, `#docs`, `#release`.
- Topic tags are free-form (`#mcp`, `#wayland`, ...).
- Keep conclusions, numbers, files and evidence; drop the reasoning trail and dead ends.

## Batch rules

1. One file per month: `docs/updates/YYYY-MM.md`. Append new entries at the end.
2. Over about 800 lines, continue in `YYYY-MM-b.md` (then `-c`) and list it in the batch table below.
3. **Claim the ID under a lock.** Several sessions may write this log at the same time (for example parallel autonomous runs), and without a lock two of them pick the same number:
   1. `mkdir docs/updates/.id-lock`. Creating a directory is atomic, so only one writer succeeds. If it already exists, someone else is claiming: wait a few seconds and retry. A lock older than 10 minutes is stale and may be removed.
   2. Find the day's last number with `rg -n "^## U-YYYYMMDD" docs/updates` and write the heading line and the index row.
   3. `rmdir docs/updates/.id-lock`, then fill in the body. Git never tracks the empty lock directory.
   4. Before committing, `rg -c "^## U-<your ID>" docs/updates` must report one match in total. If not, renumber your entry under the lock and fix its index row. Whoever merges a branch renumbers entries that reuse an ID.
4. **One line per index row**: title only (about 60 characters), no summary.
5. Never rewrite a recorded entry. Correct it with a new `#decision` or `#incident` entry and add "→ corrected in U-..." to the old one.

## When a `progress.md` item is done

In the same commit: delete the item from `progress.md`, add a `#done` entry here that names it, and add its index row.

---

## Index (newest first)

| ID | Date | Title | Tags | Batch |
|---|---|---|---|---|
| U-20261230-01 | 2026-12-30 | Paint no longer loses strokes on vector and adjustment layers | #paint #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261229-43 | 2026-12-29 | Track the final frame count for each video export | #video #done | [2026-12-b](2026-12-b.md) |
| U-20261229-42 | 2026-12-29 | Confirm preset replacement and recover a missing preset during import | #viewer #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261229-41 | 2026-12-29 | Apply a preset to a batch of photos as they arrive | #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261229-40 | 2026-12-29 | Show saved adjustments when you browse back to an edited photo | #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261229-39 | 2026-12-29 | Save a preset batch in one step and keep the previous edits if saving fails | #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261229-38 | 2026-12-29 | Look up saved edits when a photo starts loading | #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261229-37 | 2026-12-29 | Check the list thumbnail when marking photos for deletion | #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261229-36 | 2026-12-29 | Check preloaded photos before displaying them | #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261229-35 | 2026-12-29 | Refresh previews when a replacement keeps the same size and date | #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261229-34 | 2026-12-29 | Refresh search dates when photos change or come back online | #viewer #library #done | [2026-12-b](2026-12-b.md) |
| U-20261229-33 | 2026-12-29 | Keep selections and previews with the right photo as filters change | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-32 | 2026-12-29 | Retry the original photo even when its thumbnail loads | #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261229-31 | 2026-12-29 | Keep ratings with the right photo after a batch rename | #library #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261229-30 | 2026-12-29 | Keep late thumbnails from replacing newer previews | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-29 | 2026-12-29 | Check for missing photos while you filter | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-28 | 2026-12-29 | Filter large folders by name and favourites faster | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-27 | 2026-12-29 | Keep selected photos in the image issues panel | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-26 | 2026-12-29 | Keep your place when removing photos from the view | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-25 | 2026-12-29 | Keep photo details when a file date cannot be displayed | #viewer #library #done | [2026-12-b](2026-12-b.md) |
| U-20261229-24 | 2026-12-29 | Read photo details without building hidden thumbnails | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-23 | 2026-12-29 | Keep recently viewed thumbnails without filling memory | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-22 | 2026-12-29 | Load the current page ahead of abandoned previews | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-21 | 2026-12-29 | Draw list cells with fewer lookups | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-20 | 2026-12-29 | Keep file checks out of list painting | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-19 | 2026-12-29 | Read thumbnail dimensions once and sort still PNGs faster | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-18 | 2026-12-29 | Keep relinks retryable and refresh the replacement photo in the library | #library #files #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261229-17 | 2026-12-29 | Relink photos from the thumbnail wall and leave failed loads with Esc | #viewer #files #done | [2026-12-b](2026-12-b.md) |
| U-20261229-16 | 2026-12-29 | Keep file reads in progress when more photos arrive | #performance #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261229-15 | 2026-12-29 | Keep the current photo visible after a delayed list sort | #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261229-14 | 2026-12-29 | Reduce the cost of sorting large photo selections | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-13 | 2026-12-29 | Keep existing photos and saved details when relinking missing files | #viewer #files #done | [2026-12-b](2026-12-b.md) |
| U-20261229-12 | 2026-12-29 | Return to the last photo viewed when you press Esc | #viewer #files #done | [2026-12-b](2026-12-b.md) |
| U-20261229-11 | 2026-12-29 | Keep the list sorted as you rate photos or change their colours | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-10 | 2026-12-29 | Use the clicked photo in the list menu and copy paths in display order | #viewer #files #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-09 | 2026-12-29 | Sort the entire photo list before thumbnails finish loading | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-08 | 2026-12-29 | Keep viewer menu actions on the photo you chose | #viewer #files #done | [2026-12-b](2026-12-b.md) |
| U-20261229-07 | 2026-12-29 | Protect queued files and keep folders with active deletions | #files #viewer #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261229-06 | 2026-12-29 | Avoid rebuilding the thumbnail index for every single deletion | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-05 | 2026-12-29 | Keep filtered photos recoverable and drain file tree deletions safely | #files #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261229-04 | 2026-12-29 | Open large lists without probing every file and discard outdated thumbnails | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-03 | 2026-12-29 | Keep changed files out of pending and permanent deletions | #files #viewer #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261229-02 | 2026-12-29 | Check shared XMP ownership once per folder in bulk deletions | #files #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261229-01 | 2026-12-29 | Check file identity before removal, retries and sidecar cleanup | #files #viewer #done | [2026-12-b](2026-12-b.md) |
| U-20261228-37 | 2026-12-28 | 清單復原保留選取與排序，只載入新增的列 | #viewer #performance #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-36 | 2026-12-28 | Return kept photos to the active folder after emptying pending deletions | #viewer #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-35 | 2026-12-28 | Keep the current photo and keyboard focus when deleting other files | #viewer #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-34 | 2026-12-28 | Review every file the system Recycle Bin refused | #viewer #fix #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261228-33 | 2026-12-28 | Undo the latest available edit or deletion | #viewer #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-32 | 2026-12-28 | Load visible thumbnails first as large folders change | #viewer #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261228-31 | 2026-12-28 | Keep failed deletions available for recovery | #viewer #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-30 | 2026-12-28 | Jump to a time in the original video or edited preview | #video #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261228-29 | 2026-12-28 | Review the files before emptying pending deletions | #viewer #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-28 | 2026-12-28 | Restore photos in order without moving the current view | #viewer #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-27 | 2026-12-28 | Limit video edits and playback toggles to one action per key press | #video #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-26 | 2026-12-28 | Recheck selected paths before restoring or deleting from the Recycle Bin | #viewer #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-25 | 2026-12-28 | Keep the current view and pending Undo intact when culling | #viewer #culling #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-24 | 2026-12-28 | Keep editing while a video frame is saved | #video #performance #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261228-23 | 2026-12-28 | Find cuts in long edits and read narrow timeline segments | #video #performance #accessibility #done | [2026-12-b](2026-12-b.md) |
| U-20261228-22 | 2026-12-28 | Protect earlier PNGs when saving a video frame | #video #files #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-21 | 2026-12-28 | Advance to the next photo after a rating, pick or reject | #viewer #shortcuts #preferences #accessibility #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261228-20 | 2026-12-28 | Keep long output names readable in confirmation messages | #video #viewer #accessibility #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-19 | 2026-12-28 | Apply photo marks and deletions once per key press | #viewer #shortcuts #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-18 | 2026-12-28 | Keep video cuts with the source that was opened | #video #files #ffmpeg #fix #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261228-17 | 2026-12-28 | Keep changes made to a destination during video export | #video #paint #timelapse #files #fix #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261228-16 | 2026-12-28 | Protect an existing video when a selection has no pictures | #video #ffmpeg #export #fix #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261228-15 | 2026-12-28 | Keep a still frame when a video cut starts partway through it | #video #ffmpeg #timing #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-14 | 2026-12-28 | Keep short recording gaps in Video Edit audio | #video #ffmpeg #audio #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-13 | 2026-12-28 | Keep short cuts on time in Video Edit | #video #ffmpeg #timing #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-12 | 2026-12-28 | Preview and export long cut lists on Windows | #video #ffmpeg #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-11 | 2026-12-28 | Play cuts entirely outside a source audio track | #video #preview #audio #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-10 | 2026-12-28 | Skip unused video frames between distant cuts | #video #performance #ffmpeg #done | [2026-12-b](2026-12-b.md) |
| U-20261228-09 | 2026-12-28 | Keep video mute independent of audio-only output | #video #audio #fix #done | [2026-12-b](2026-12-b.md) |
| U-20261228-08 | 2026-12-28 | Play the edited video before exporting | #video #ffmpeg #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261228-07 | 2026-12-28 | Keep video switching and cancellation responsive | #video #paint #ffmpeg #done | [2026-12-b](2026-12-b.md) |
| U-20261228-06 | 2026-12-28 | Check optional workspace layouts with and without Rigora | #tests #gui #rigora #done | [2026-12-b](2026-12-b.md) |
| U-20261228-05 | 2026-12-28 | Trim and duplicate video segments in place | #video #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261228-04 | 2026-12-28 | Preview a Paint time-lapse before export | #paint #timelapse #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261228-03 | 2026-12-28 | Confirm replacement after adding a file extension | #files #paint #video #done | [2026-12-b](2026-12-b.md) |
| U-20261228-02 | 2026-12-28 | Plan long videos in batches and honour cancellation | #paint #timelapse #video #performance #done | [2026-12-b](2026-12-b.md) |
| U-20261228-01 | 2026-12-28 | Pause a time-lapse and see the export size | #paint #timelapse #Imervue_Plugins #done | [2026-12-b](2026-12-b.md) |
| U-20261223-04 | 2026-12-23 | A time-lapse may last many hours; reminders when a disk runs short | #paint #timelapse #done | [2026-12](2026-12.md) |
| U-20261223-03 | 2026-12-23 | Time-lapse at the speed it was painted | #paint #timelapse #done | [2026-12](2026-12.md) |
| U-20261223-02 | 2026-12-23 | The last Pillow advisory accepted until 13.1.0 | #security #dependencies #decision #done | [2026-12](2026-12.md) |
| U-20261223-01 | 2026-12-23 | 1.0.120 released with Pillow 13; the playback check watches the clip | #release #packaging #tests #done | [2026-12](2026-12.md) |
| U-20261222-28 | 2026-12-22 | Security alerts on, a complexity goal that fits, and a test freed from the clock | #security #codacy #tests #done | [2026-12](2026-12.md) |
| U-20261222-27 | 2026-12-22 | Codacy's issue list cleared; it never stopped analysing | #codacy #quality #done | [2026-12](2026-12.md) |
| U-20261222-26 | 2026-12-22 | Pillow 13 closes 62 security advisories | #security #dependencies #done | [2026-12](2026-12.md) |
| U-20261222-25 | 2026-12-22 | Videos play in the released Windows program 1.0.119 | #packaging #video #done | [2026-12](2026-12.md) |
| U-20261222-24 | 2026-12-22 | A check plays a clip in the released Windows program | #ci #packaging #video #done | [2026-12](2026-12.md) |
| U-20261222-23 | 2026-12-22 | The introduction is filmed again with the present status bar | #docs #done | [2026-12](2026-12.md) |
| U-20261222-22 | 2026-12-22 | The release pull request's SonarCloud findings are fixed | #scripts #paint #quality #done | [2026-12](2026-12.md) |
| U-20261222-21 | 2026-12-22 | Paint's status bar no longer calls a recovery copy a saved file | #paint #ux #i18n #docs #done | [2026-12](2026-12.md) |
| U-20261222-20 | 2026-12-22 | Filming the introduction leaves nothing behind | #scripts #fix #done | [2026-12](2026-12.md) |
| U-20261222-19 | 2026-12-22 | A stroke keeps to its opacity, pressure and blend mode; eraser brushes erase | #paint #fix #i18n #docs #Imervue_Plugins #done | [2026-12](2026-12.md) |
| U-20261222-18 | 2026-12-22 | An introduction film, and new pictures in every README and manual | #docs #video #i18n #gui #fix #done | [2026-12](2026-12.md) |
| U-20261222-17 | 2026-12-22 | Visible player buttons and readable camera data | #video #viewer #gui #i18n #fix #done | [2026-12](2026-12.md) |
| U-20261222-16 | 2026-12-22 | Opening a picture and going back to the wall no longer ends the program | #viewer #fix #crash #i18n #done | [2026-12](2026-12.md) |
| U-20261222-15 | 2026-12-22 | Static-analysis findings and four known faults cleared | #quality #fix #paint #gui #ci #done | [2026-12](2026-12.md) |
| U-20261222-14 | 2026-12-22 | Strokes that start and end in a point, and a Density slider that works | #paint #feature #fix #docs #done | [2026-12](2026-12.md) |
| U-20261222-13 | 2026-12-22 | Show the whole stroke when events outrun the repaints | #paint #fix #done | [2026-12](2026-12.md) |
| U-20261222-12 | 2026-12-22 | Record a time-lapse of a painting and export it as a video | #paint #video #feature #done | [2026-12](2026-12.md) |
| U-20261222-11 | 2026-12-22 | Flatten only what a brush event changed | #paint #performance #done | [2026-12](2026-12.md) |
| U-20261222-10 | 2026-12-22 | Brush lines are as wide as set and lie between pixels | #done #fix #paint #docs | [2026-12](2026-12.md) |
| U-20261222-09 | 2026-12-22 | Pen pressure shapes a brush stroke all the way along | #done #fix #paint | [2026-12](2026-12.md) |
| U-20261222-08 | 2026-12-22 | READMEs and manual rewritten in ten languages for the current interface | #done #docs #i18n | [2026-12](2026-12.md) |
| U-20261222-07 | 2026-12-22 | The status bar no longer repeats "Loading 9/9…" on every repaint | #done #fix #gui #thumbnails | [2026-12](2026-12.md) |
| U-20261222-06 | 2026-12-22 | Theme colours around every picture, icons in the annotation window, whole text in the shortcut editors | #done #ux #gui #themes | [2026-12](2026-12.md) |
| U-20261222-05 | 2026-12-22 | Paint and Video Edit: one background, a card on the empty video page, readable toasts | #done #ux #paint #video | [2026-12](2026-12.md) |
| U-20261222-04 | 2026-12-22 | Modify: sliders that fill from their middle, saving a copy first, number fields readable again | #done #ux #modify #Imervue_Plugins | [2026-12](2026-12.md) |
| U-20261222-03 | 2026-12-22 | Browse page: one location row, one filter line, controls that wait until they are needed | #done #ux #browse #Imervue_Plugins | [2026-12](2026-12.md) |
| U-20261222-02 | 2026-12-22 | Thumbnail wall: centred, names under their photos, canvas in the theme's colour | #done #ux #wall | [2026-12](2026-12.md) |
| U-20261222-01 | 2026-12-22 | One design for every theme: neutral greys, drawn controls, one type scale | #done #ux #themes | [2026-12](2026-12.md) |
| U-20261221-60 | 2026-12-21 | Release 1.0.117 and what it settled in progress.md | #done #release | [2026-12](2026-12.md) |
| U-20261221-59 | 2026-12-21 | Closed: the interpreter-check hang and the C++ port list | #done #housekeeping | [2026-12](2026-12.md) |
| U-20261221-58 | 2026-12-21 | The macOS x86_64 wheels are loaded on an Intel Mac in CI | #done #ci #native | [2026-12](2026-12.md) |
| U-20261221-57 | 2026-12-21 | Settings profiles split out of user_setting_dict | #quality #settings | [2026-12](2026-12.md) |
| U-20261221-56 | 2026-12-21 | Menu bar: File, Edit, View, Image, Library, Tools, Plugins, Help | #done #ux #menus | [2026-12](2026-12.md) |
| U-20261221-55 | 2026-12-21 | Puppet and Desktop Pet follow Imervue's UI scale | #done #bug #rigora #a11y | [2026-12](2026-12.md) |
| U-20261221-54 | 2026-12-21 | Extra Tools regrouped by task: Batch holds only batch tools | #done #ux #menus | [2026-12](2026-12.md) |
| U-20261221-53 | 2026-12-21 | Menu bar: an Edit menu, View instead of Thumbnail Size, Alt-key mnemonics | #done #ux #menus #a11y | [2026-12](2026-12.md) |
| U-20261221-52 | 2026-12-21 | Command Palette: keyboard-only commands, keys, English names, every tab | #done #ux #commands | [2026-12](2026-12.md) |
| U-20261221-51 | 2026-12-21 | One shape for the batch dialogs: which photos, run in background, failures, output folder | #done #ux #batch | [2026-12](2026-12.md) |
| U-20261221-50 | 2026-12-21 | Apply an effect to every selected photo | #done #ux #tools | [2026-12](2026-12.md) |
| U-20261221-49 | 2026-12-21 | Effect dialogs show where the copy goes, and let you change it | #done #ux #tools | [2026-12](2026-12.md) |
| U-20261221-48 | 2026-12-21 | A live preview in the effect dialogs | #done #ux #tools | [2026-12](2026-12.md) |
| U-20261221-47 | 2026-12-21 | The apply-and-save tools open beside the window | #done #ux #tools | [2026-12](2026-12.md) |
| U-20261221-46 | 2026-12-21 | Tool copies keep the photo's camera, capture date, GPS and DPI | #done #ux #tools | [2026-12](2026-12.md) |
| U-20261221-45 | 2026-12-21 | Healing Brush and Clone Stamp share a zoomable, pannable canvas | #done #ux #retouch | [2026-12](2026-12.md) |
| U-20261221-44 | 2026-12-21 | Modify: one Undo order for strokes and develop edits | #done #ux #modify | [2026-12](2026-12.md) |
| U-20261221-43 | 2026-12-21 | Paint: each document keeps its own animation frames, saved in its .imervue file | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-42 | 2026-12-21 | Paint: animation playback previews frames over the canvas instead of overwriting the layer | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-41 | 2026-12-21 | Paint: editable text layers (and text is now an undo step) | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-40 | 2026-12-21 | A tab-order check over 27 dialogs | #done #ux #a11y #tests | [2026-12](2026-12.md) |
| U-20261221-39 | 2026-12-21 | Every Extra Tools entry says what it does on hover | #done #ux #menu | [2026-12](2026-12.md) |
| U-20261221-38 | 2026-12-21 | Preferences gathers the menu-only settings: RAW+JPEG stacking and clipboard auto-annotate | #done #ux #preferences | [2026-12](2026-12.md) |
| U-20261221-37 | 2026-12-21 | File > Collections gathers favourites, bookmarks, albums and the staging tray | #done #ux #library | [2026-12](2026-12.md) |
| U-20261221-36 | 2026-12-21 | E and Modify > Annotate open the Modify tab's Annotate page | #done #ux #modify | [2026-12](2026-12.md) |
| U-20261221-35 | 2026-12-21 | One browse filter: the Filter menu's choices become filter-row conditions | #done #ux #browse | [2026-12](2026-12.md) |
| U-20261221-34 | 2026-12-21 | Paint: Group Layer / Ungroup Layer / Show or Hide Group, and grouped rows say so | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-33 | 2026-12-21 | Paint: each brush-sized tool keeps its own size and opacity | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-32 | 2026-12-21 | Fix the Paint new-tab tooltip test left behind by the Ctrl+N move | #done #tests #paint | [2026-12](2026-12.md) |
| U-20261221-31 | 2026-12-21 | Instructions > Keyboard shows the keys as the user bound them | #done #ux #shortcuts | [2026-12](2026-12.md) |
| U-20261221-30 | 2026-12-21 | The image editor's panels follow the theme; a rule against bare text colours | #done #ux #theme | [2026-12](2026-12.md) |
| U-20261221-29 | 2026-12-21 | Search results show a thumbnail beside each photo | #done #ux #library | [2026-12](2026-12.md) |
| U-20261221-28 | 2026-12-21 | A copy before every in-place write, and File > Restore Overwritten Files… | #done #ux #safety | [2026-12](2026-12.md) |
| U-20261221-27 | 2026-12-21 | File > Workspaces… is now Window Layouts… | #done #ux #naming | [2026-12](2026-12.md) |
| U-20261221-26 | 2026-12-21 | Paint: drag a row in the Layers panel to restack the layers | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-25 | 2026-12-21 | Paint: a fresh layout opens four panels; the Window menu ticks follow open panels | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-24 | 2026-12-21 | Paint: hold a tool key to borrow the tool, let go to return | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-23 | 2026-12-21 | Paint: Shift squares shapes and snaps lines; Esc drops the drag in progress | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-22 | 2026-12-21 | Paint: Cut / Copy / Paste on the system clipboard and Select All on Ctrl+A | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-21 | 2026-12-21 | Paint: the Transform tool draws its box and handles; Enter applies, Esc drops | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-20 | 2026-12-21 | Modify: Apply Crop sets the recipe's crop instead of overwriting the photo | #done #ux #modify | [2026-12](2026-12.md) |
| U-20261221-19 | 2026-12-21 | Extra Tools: Develop keeps recipe adjustments, Effects holds the save-a-copy tools | #done #ux #menu | [2026-12](2026-12.md) |
| U-20261221-18 | 2026-12-21 | The host places a plugin's menu entries by its menu_section | #done #ux #plugin #api | [2026-12](2026-12.md) |
| U-20261221-17 | 2026-12-21 | Missing appears only when listed photos are gone | #done #ux #browse | [2026-12](2026-12.md) |
| U-20261221-16 | 2026-12-21 | Annotate's tool buttons are measured with their style sheet | #done #bug #testing | [2026-12](2026-12.md) |
| U-20261221-15 | 2026-12-21 | One-shot tools open with the settings they last ran with | #done #ux #tools | [2026-12](2026-12.md) |
| U-20261221-14 | 2026-12-21 | Viewer overlays and canvas labels follow the UI scale | #done #ux #accessibility | [2026-12](2026-12.md) |
| U-20261221-13 | 2026-12-21 | Icon-only buttons get a spoken name | #done #ux #accessibility | [2026-12](2026-12.md) |
| U-20261221-12 | 2026-12-21 | Filter > By Tag / By Album list what exists when opened | #done #ux #bug #browse | [2026-12](2026-12.md) |
| U-20261221-11 | 2026-12-21 | Shortcut editor lists the viewer's built-in keys and refuses reserved ones | #done #ux #shortcuts | [2026-12](2026-12.md) |
| U-20261221-10 | 2026-12-21 | Filter dates can be picked from a calendar | #done #ux #browse | [2026-12](2026-12.md) |
| U-20261221-09 | 2026-12-21 | Browse filter bar folds away all but the name search | #done #ux #browse | [2026-12](2026-12.md) |
| U-20261221-08 | 2026-12-21 | Tags & Albums, Staging Tray and Auto-Tag open beside the window | #done #ux #library | [2026-12](2026-12.md) |
| U-20261221-07 | 2026-12-21 | One auto-cull: three methods in the Culling dialog, all off the GUI thread | #done #ux #culling | [2026-12](2026-12.md) |
| U-20261221-06 | 2026-12-21 | Hint text keeps WCAG AA contrast on every theme | #done #ux #accessibility | [2026-12](2026-12.md) |
| U-20261221-05 | 2026-12-21 | Preferences: titled sections, a search field and a theme that applies at once | #done #ux #preferences | [2026-12](2026-12.md) |
| U-20261221-04 | 2026-12-21 | Paint crash recovery is offered at start-up with a Restore button | #done #ux #paint #recovery | [2026-12](2026-12.md) |
| U-20261221-03 | 2026-12-21 | Paint's Save As starts beside the photo it came from | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-02 | 2026-12-21 | Paint: Ctrl+N asks for the canvas size | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261221-01 | 2026-12-21 | Plugin downloader shows sizes and updates, and loads a plugin without a restart | #done #ux #plugin | [2026-12](2026-12.md) |
| U-20261220-43 | 2026-12-20 | The window shows before the plugins load | #done #ux #startup #plugin | [2026-12](2026-12.md) |
| U-20261220-42 | 2026-12-20 | Video exports appear in Background Jobs and can be cancelled there | #done #ux #video #jobs | [2026-12](2026-12.md) |
| U-20261220-41 | 2026-12-20 | One tag store: Tags & Albums tags live in the library with the hierarchical tags | #done #ux #library #tags | [2026-12](2026-12.md) |
| U-20261220-40 | 2026-12-20 | Modify: hold the backslash key to compare with the unadjusted photo | #done #ux #modify | [2026-12](2026-12.md) |
| U-20261220-39 | 2026-12-20 | Support bundle carries the previous run's log and asks where to save | #done #ux #support | [2026-12](2026-12.md) |
| U-20261220-38 | 2026-12-20 | The first run starts in the system's language | #done #ux #i18n #startup | [2026-12](2026-12.md) |
| U-20261220-37 | 2026-12-20 | One Imervue at a time: later launches hand their files to the running window | #done #ux #startup | [2026-12](2026-12.md) |
| U-20261220-36 | 2026-12-20 | Shortcut editor: search and a Clear button per row | #done #ux #shortcuts | [2026-12](2026-12.md) |
| U-20261220-35 | 2026-12-20 | Language menu names each language in its own script and ticks the one in use | #done #ux #i18n | [2026-12](2026-12.md) |
| U-20261220-34 | 2026-12-20 | Edit Video in the context menu; drops open on the tab they land on | #done #ux #video #browse | [2026-12](2026-12.md) |
| U-20261220-33 | 2026-12-20 | VRAM probe no longer overruns its buffer (Mesa / AMD heap corruption) | #done #bug #gl #ci | [2026-12](2026-12.md) |
| U-20261220-32 | 2026-12-20 | Video Edit keeps each video's cut list between sessions | #done #ux #video | [2026-12](2026-12.md) |
| U-20261220-31 | 2026-12-20 | The folder tree keeps its root when a folder inside it is opened | #done #ux #browse | [2026-12](2026-12.md) |
| U-20261220-30 | 2026-12-20 | Real GL job runs each case in its own process | #ci #testing | [2026-12](2026-12.md) |
| U-20261220-29 | 2026-12-20 | Hover preview decodes off the GUI thread and can be turned off or delayed | #done #ux #viewer #performance | [2026-12](2026-12.md) |
| U-20261220-28 | 2026-12-20 | Slideshow remembers its options, starts on the focused tile, Space pauses | #done #ux #viewer | [2026-12](2026-12.md) |
| U-20261220-27 | 2026-12-20 | The Paint tab hides the Imervue menu bar and says how to bring it back | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261220-26 | 2026-12-20 | Plugins can be turned off in Manage Plugins | #done #ux #plugin | [2026-12](2026-12.md) |
| U-20261220-25 | 2026-12-20 | Video exports announce themselves and show progress on the tab | #done #ux #video | [2026-12](2026-12.md) |
| U-20261220-24 | 2026-12-20 | A tool's saved copy can be opened from its toast | #done #ux #tools | [2026-12](2026-12.md) |
| U-20261220-23 | 2026-12-20 | Video Edit cut list can be undone; another video asks first | #done #ux #video | [2026-12](2026-12.md) |
| U-20261220-22 | 2026-12-20 | Paint History dock lists labelled steps and jumps to them | #done #ux #paint | [2026-12](2026-12.md) |
| U-20261220-21 | 2026-12-20 | Ctrl+wheel resizes thumbnails; the title bar names what is open | #done #ux #viewer | [2026-12](2026-12.md) |
| U-20261220-20 | 2026-12-20 | Thumbnails show pick and reject; colour labels carry a letter; badges scale | #done #ux #viewer #accessibility | [2026-12](2026-12.md) |
| U-20261220-19 | 2026-12-20 | Keyboard navigation: tree Enter, Alt+Up, Esc out of theater, Menu key | #done #ux #viewer | [2026-12](2026-12.md) |
| U-20261220-18 | 2026-12-20 | Deep zoom pans with a left drag; Ctrl+drag zooms to a region | #done #ux #viewer | [2026-12](2026-12.md) |
| U-20261220-17 | 2026-12-20 | Thumbnail wall: Ctrl/Shift multi-select, Ctrl+A, Delete and menu on the pointed tile | #done #ux #viewer | [2026-12](2026-12.md) |
| U-20261220-16 | 2026-12-20 | Deletes offer Undo; unexpected errors and plugin failures are shown | #done #ux #feedback | [2026-12](2026-12.md) |
| U-20261220-15 | 2026-12-20 | Toasts stack, carry an action and show on every tab | #done #ux #feedback | [2026-12](2026-12.md) |
| U-20261220-14 | 2026-12-20 | Paint pan ends reliably, Space is a temporary hand, [ ] show the size | #done #fix #ux #paint | [2026-12](2026-12.md) |
| U-20261220-13 | 2026-12-20 | Docs coverage reads escaped menu labels as shown | #incident #docs #menu | [2026-12](2026-12.md) |
| U-20261220-12 | 2026-12-20 | Menus and buttons show a literal ampersand | #done #fix #ux #menu | [2026-12](2026-12.md) |
| U-20261220-11 | 2026-12-20 | Welcome tour closes for good and tells the truth; What's New stops nagging | #done #fix #ux #startup | [2026-12](2026-12.md) |
| U-20261220-10 | 2026-12-20 | Plugin delete goes to the Recycle Bin and reports failures | #done #fix #ux #plugin | [2026-12](2026-12.md) |
| U-20261220-09 | 2026-12-20 | EXIF Strip makes copies by default and keeps JPEG compression | #done #fix #ux #metadata | [2026-12](2026-12.md) |
| U-20261220-08 | 2026-12-20 | Closing asks about running work; Modify keeps unsaved annotations | #done #fix #ux #develop | [2026-12](2026-12.md) |
| U-20261220-07 | 2026-12-20 | File menu names the pending-deletion commit and asks first | #done #fix #ux #menu | [2026-12](2026-12.md) |
| U-20261220-06 | 2026-12-20 | Paint filters, transforms and inserts are undoable and mark the tab | #done #fix #ux #paint | [2026-12](2026-12.md) |
| U-20261220-05 | 2026-12-20 | Ctrl+Z takes back the latest of a delete and a recipe edit | #done #fix #ux #viewer | [2026-12](2026-12.md) |
| U-20261220-04 | 2026-12-20 | Delete-rejects lists the files; auto-cull keeps hand-made flags | #done #fix #ux #library | [2026-12](2026-12.md) |
| U-20261220-03 | 2026-12-20 | Modify asks once before overwriting the original | #done #fix #ux #develop | [2026-12](2026-12.md) |
| U-20261220-02 | 2026-12-20 | Tool copies of JPEG and RAW sources save again | #done #fix #ux | [2026-12](2026-12.md) |
| U-20261220-01 | 2026-12-20 | Recipe dialogs commit through one undoable step | #done #fix #ux #develop | [2026-12](2026-12.md) |
| U-20261213-02 | 2026-12-13 | Paint image files, drawing controls and responsive layouts | #feature #paint #ui | [2026-12.md](2026-12.md) |
| U-20261213-01 | 2026-12-13 | Batch inputs, Paint saves, keyboard shortcuts and video export | #done #fix #video #paint #cli | [2026-12.md](2026-12.md) |
| U-20261210-04 | 2026-12-10 | Video Edit export over the edited video, and locked targets | #done #fix #video | [2026-12.md](2026-12.md) |
| U-20261210-03 | 2026-12-10 | Video Edit tab; Puppet and Desktop Pet open from Extra Tools > Workspaces | #feature #video #ui #i18n #docs | [2026-12.md](2026-12.md) |
| U-20261210-02 | 2026-12-10 | Release-workflow tests follow the publish-pypi job | #done #fix #tests #ci | [2026-12.md](2026-12.md) |
| U-20261210-01 | 2026-12-10 | Videos play in the Windows EXE again | #done #fix #viewer #release | [2026-12.md](2026-12.md) |
| U-20261209-04 | 2026-12-09 | Drag-select from the origin, brush colour outside the dab, stale clip_search suppressions | #done #fix #paint #viewer #native #quality | [2026-12.md](2026-12.md) |
| U-20261209-03 | 2026-12-09 | Fix three quirks the complexity-split contracts had pinned | #done #fix #ui #plugins | [2026-12.md](2026-12.md) |
| U-20261209-02 | 2026-12-09 | Reveal in the image load issues panel opens the file manager again | #done #fix #ui | [2026-12.md](2026-12.md) |
| U-20261209-01 | 2026-12-09 | Switch the interface language without restarting | #feature #i18n #ui | [2026-12.md](2026-12.md) |
| U-20261205-02 | 2026-12-05 | Bound the worker-retirement request time by the blocked boundary, not a fixed 50 ms | #done #fix #tests #flaky | [2026-12.md](2026-12.md) |
| U-20261205-01 | 2026-12-05 | Move every PySide6 pin to 6.12.1 together | #fix #deps #ci | [2026-12.md](2026-12.md) |
| U-20261204-10 | 2026-12-04 | First stable release with the C++ kernels (Imervue 1.0.110) | #done #release #native | [2026-12.md](2026-12.md) |
| U-20261204-09 | 2026-12-04 | Wait for the folder scan's second batch instead of a fixed 80 ms | #done #fix #tests #flaky | [2026-12.md](2026-12.md) |
| U-20261204-08 | 2026-12-04 | Port the brush blend modes and the layer-stack blend to C++ | #feature #performance #native #paint #develop | [2026-12.md](2026-12.md) |
| U-20261204-07 | 2026-12-04 | Port the later develop stages and the Paint brush blend to C++ | #feature #performance #native #develop #paint | [2026-12.md](2026-12.md) |
| U-20261204-06 | 2026-12-04 | Ship the C++ kernels in the PyPI wheels and the Windows EXE | #feature #release #native #packaging | [2026-12.md](2026-12.md) |
| U-20261204-05 | 2026-12-04 | Run the Modify develop sliders in C++ | #feature #performance #native #develop | [2026-12.md](2026-12.md) |
| U-20261204-04 | 2026-12-04 | Image trace closes the outline of a hole | #fix #paint | [2026-12.md](2026-12.md) |
| U-20261204-03 | 2026-12-04 | Port the remaining Python pixel loops to the C++ kernels | #feature #performance #native #Imervue_Plugins | [2026-12.md](2026-12.md) |
| U-20261204-02 | 2026-12-04 | Optional C++ kernels for Paint's bucket fill and region labelling | #feature #performance #native | [2026-12.md](2026-12.md) |
| U-20261204-01 | 2026-12-04 | Play videos in the viewer | #feature #video #viewer | [2026-12.md](2026-12.md) |
| U-20261127-02 | 2026-11-27 | Fix blank Tiles and a freeze restoring a folder in the Windows executable | #fix #thumbnails | [2026-11.md](2026-11.md) |
| U-20261127-01 | 2026-11-27 | Draw visible thumbnails before prefetch and PNG cache writes | #fix #performance #thumbnails | [2026-11.md](2026-11.md) |
| U-20261126-08 | 2026-11-26 | Install Rigora inside a frozen build, verified | #done #rigora #packaging | [2026-11.md](2026-11.md) |
| U-20261126-07 | 2026-11-26 | Move the wall's remaining GUI-thread work off it, and measure the fill | #fix #performance #thumbnails #snapshot | [2026-11.md](2026-11.md) |
| U-20261126-06 | 2026-11-26 | Take the remaining delete work off the GUI thread | #fix #performance #delete | [2026-11.md](2026-11.md) |
| U-20261126-05 | 2026-11-26 | Keep labels whole in every language | #fix #ui #i18n | [2026-11.md](2026-11.md) |
| U-20261126-04 | 2026-11-26 | Fill the thumbnail wall sooner | #fix #performance #thumbnails | [2026-11.md](2026-11.md) |
| U-20261126-03 | 2026-11-26 | Folder loading always finishes and points to Deep Zoom | #fix #ui #browse | [2026-11.md](2026-11.md) |
| U-20261126-02 | 2026-11-26 | Stop deletes from freezing the window | #fix #performance #delete | [2026-11.md](2026-11.md) |
| U-20261126-01 | 2026-11-26 | Install Rigora from inside Imervue, the packaged executable included | #feature #rigora #packaging | [2026-11.md](2026-11.md) |
| U-20261111-06 | 2026-11-11 | Complete external Rigora source migration | #done #rigora #Imervue_Plugins | [2026-11.md](2026-11.md) |
| U-20261111-05 | 2026-11-11 | Keep private Rigora distribution explicit | #decision #rigora | [2026-11.md](2026-11.md) |
| U-20261111-04 | 2026-11-11 | Move desktop pet plugin controllers to Rigora | #migration #Imervue_Plugins #rigora | [2026-11.md](2026-11.md) |
| U-20261111-03 | 2026-11-11 | Move Puppet implementation into optional Rigora package | #migration #rigora | [2026-11.md](2026-11.md) |
| U-20261111-02 | 2026-11-11 | Correct the initial Rigora extraction snapshot | #decision #rigora | [2026-11.md](2026-11.md) |
| U-20261111-01 | 2026-11-11 | Start Rigora extraction and revise Imeru art direction | #migration #docs #done | [2026-11.md](2026-11.md) |
| U-20261104-02 | 2026-11-04 | Keep the folder tree after Deep Zoom or theater mode | #fix #ui | [2026-11.md](2026-11.md) |
| U-20261104-01 | 2026-11-04 | Deep Zoom gives the image the whole window | #feature #ui | [2026-11.md](2026-11.md) |

## Batches

| File | Period | Entries |
|---|---|---:|
| [2026-09.md](2026-09.md) | 2026-09 | 278 |
| [2026-09-b.md](2026-09-b.md) | 2026-09 | 86 |
| [2026-09-c.md](2026-09-c.md) | 2026-09 | 36 |
| [2026-11.md](2026-11.md) | 2026-11 | 19 |
| [2026-12.md](2026-12.md) | 2026-12 | 157 |
| [2026-12-b.md](2026-12-b.md) | 2026-12 | 81 |
| [2026-10.md](2026-10.md) | 2026-10 | 108 |
| [2026-10-b.md](2026-10-b.md) | 2026-10 | 42 |
