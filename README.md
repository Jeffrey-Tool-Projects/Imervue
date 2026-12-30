<p align="center">
  <img src="https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/main/Imervue.ico" alt="Imervue logo" width="112" height="112">
</p>

<h1 align="center">Imervue</h1>

<p align="center">
  Browse, sort, develop, paint and cut: one desktop app for a folder full of pictures.
</p>

<p align="center">
  <strong>English</strong> ·
  <a href="README/README_zh-TW.md">繁體中文</a> ·
  <a href="README/README_zh-CN.md">简体中文</a> ·
  <a href="README/README_ja.md">日本語</a> ·
  <a href="README/README_ko.md">한국어</a> ·
  <a href="README/README_es.md">Español</a> ·
  <a href="README/README_fr.md">Français</a> ·
  <a href="README/README_de.md">Deutsch</a> ·
  <a href="README/README_pt-BR.md">Português (BR)</a> ·
  <a href="README/README_ru.md">Русский</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/Imervue/"><img src="https://img.shields.io/pypi/v/Imervue" alt="PyPI version"></a>
  <a href="https://imervue.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/imervue/badge/?version=latest" alt="Documentation status"></a>
  <img src="https://img.shields.io/badge/python-%3E%3D3.11-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey" alt="Windows, macOS and Linux">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT License"></a>
</p>

<p align="center">
  <a href="https://github.com/Jeffrey-Tool-Projects/Imervue/blob/dev/Description/Video/intro_en.mp4"><img src="https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Images/intro_en.webp" alt="The introduction film: browsing, rating, developing, painting and cutting video in Imervue" width="800"></a>
</p>

<p align="center">
  <a href="https://github.com/Jeffrey-Tool-Projects/Imervue/blob/dev/Description/Video/intro_en.mp4"><strong>Watch the introduction film</strong></a> (a little over a minute, no sound)<br>
  Also in: <a href="https://github.com/Jeffrey-Tool-Projects/Imervue/blob/dev/Description/Video/intro_zh-tw.mp4">繁體中文</a>, <a href="https://github.com/Jeffrey-Tool-Projects/Imervue/blob/dev/Description/Video/intro_zh-cn.mp4">简体中文</a>, <a href="https://github.com/Jeffrey-Tool-Projects/Imervue/blob/dev/Description/Video/intro_ja.mp4">日本語</a>, <a href="https://github.com/Jeffrey-Tool-Projects/Imervue/blob/dev/Description/Video/intro_ko.mp4">한국어</a>
</p>

Imervue opens large photo folders quickly by drawing them on the graphics card, and keeps the rest of the work in the same window: rating and culling, tags and search, non-destructive develop, painting, and cutting video. It runs on your own computer, needs no account, and leaves your original files alone until you tell it to write to them.

The project is under active development and marked Pre-Alpha on PyPI.

## Five GIF demos to try

[Download 18 landscapes (ZIP, 10.4 MiB)](https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Examples/landscapes.zip). Unzip the archive and drag the folder into Imervue. For the video exercise, save the [intro film (MP4)](https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Video/intro_en.mp4).

| GIF demo | Try it yourself |
|---|---|
| [Rate photos](https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Images/en/rate.gif) | Select `DSC_2101.jpg` and press `5` for five stars. Do the same for `DSC_2106.jpg`. Press `P` to mark a pick. |
| [Find five-star photos](https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Images/en/filter.gif) | Press `Ctrl+Shift+P`, type `By Rating`, choose ★★★★★ and press `Enter`. Only the two five-star photos remain. |
| [Compare edits](https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Images/en/develop.gif) | Open `DSC_2106.jpg` in **Modify** and raise the contrast. Hold `\` to see the original tones. Release it to see your edit. |
| [Paint blossoms](https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Images/en/paint.gif) | Open `DSC_2101.jpg` in **Paint**. Add a layer, draw a dark branch and dab pink blossoms on it. Hide the layer to see the lake alone. |
| [Trim a video](https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Images/en/cut.gif) | Open the MP4 in **Video Edit**. Press `I` at `00:43` and `O` at `00:49`. Press `A` to keep the range, then `P` to preview it. Choose GIF and export the six-second painting clip. |

## What is in the window

| Tab | What you do there |
|---|---|
| **Imervue** | Browse folders, view pictures and videos, rate, cull, tag, search and run batch jobs |
| **Modify** | Develop a photo with sliders, curves, LUTs and masks; crop, retouch and annotate it |
| **Paint** | Paint with brushes and layers, draw comics, animate frames, open and save PSD |
| **Video Edit** | Trim and preview video, including cuts far apart, and export as MP4, WebM, GIF or audio |
| **Puppet** | Rig and animate a 2D character; opened from **Tools > Workspaces** |
| **Desktop Pet** | Put that character on your desktop; opened from **Tools > Workspaces** |

## Install

You need Python 3.11 or later and a graphics driver with OpenGL. Without OpenGL, start with `--software_opengl`.

```bash
pip install Imervue
python -m Imervue
```

On Windows you can use the ready-made program instead: download `Imervue-windows-x64-<version>.zip` from the [releases page](https://github.com/Jeffrey-Tool-Projects/Imervue/releases), unpack it and run `Imervue.exe`.

To run from source:

```bash
git clone https://github.com/Jeffrey-Tool-Projects/Imervue.git
cd Imervue
pip install -r requirements.txt
python -m Imervue
```

Some features need a package that is not installed by default. Imervue says so when one is missing, and often offers to install it for you.

| Package | What it adds |
|---|---|
| `pillow-heif`, `pillow-jxl-plugin` | HEIC / HEIF and JPEG XL files |
| `opencv-python<5` | HDR merge, panorama, focus stacking, healing brush, face detection |
| `onnxruntime`, `huggingface_hub` | Search by description, automatic tags, AI upscale |
| `reportlab` | Print Layout |
| `sounddevice`, `mediapipe` | Lip-sync and webcam tracking for puppets |
| [Rigora](https://github.com/Jeffrey-Tool-Projects/Rigora) | The Puppet and Desktop Pet workspaces; their tabs have an **Install Rigora** button |

The PyPI wheels and the Windows program include compiled kernels that make develop and Paint faster. The [user guide](https://imervue.readthedocs.io/en/latest/en/index.html) explains how to build them from source.

## First steps

1. **Open a folder** with **File > Open Folder**, or drop one on the window.
2. **Click a thumbnail** to see the photo on the whole canvas. The wheel zooms, a drag pans, the arrow keys go to the next photo and `Esc` returns to the wall.
3. **Sort out the shoot** with the keyboard: `1`–`5` rate, `P` picks, `Shift+X` rejects, `F1`–`F5` set a colour. **More Filters** then shows only what you want. Holding a mark key or `Delete` triggers the action only once.
4. **Develop a photo** in the **Modify** tab; the sliders never touch the file. `E` opens the tab on its drawing tools.
5. **Save** with **Save copy…**, or select several photos and right-click > **Batch Operations** > **Batch Export**.

Can't find a command? `Ctrl+Shift+P` opens the Command Palette, which lists every menu entry with its key.

![The Command Palette with the filters for a rating](https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Images/en/palette.webp)

## A closer look

### Browse and organise

![A folder open on the thumbnail wall, with ratings, colour labels and cull flags](https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Images/en/browse.webp)

- Opens JPEG, PNG, TIFF, WebP, AVIF, GIF, SVG, PSD, JPEG 2000 and more, camera RAW from all major makers, and video with sound
- Thumbnail wall, sortable list, two pictures side by side, right-to-left double pages for manga, and a second-monitor mirror
- Open the photo menu with a right-click or Shift + F10
- Copy paths in list order. Retry a failed photo even after its thumbnail appears.
- Keep ratings and notes when relinking photos or removing them from view
- Browse file details without loading offscreen thumbnails, then scroll back to recent previews
- Keep selections when filtering or renaming photos and refresh previews when a file is replaced
- Open the updated photo with its own saved edits when another app replaces a preloaded file
- Keep your selection when sorting by resolution, file size or modified date, even if some dates are unavailable
- Review ratings and colour labels as you scroll. Edits update the sort order.
- Keep your selection and sort order when you undo a deletion in list view
- Press Esc to return to the last photo you viewed and keep it in sight as sorting finishes
- Sort most PNG photos by resolution without decoding their pixels
- Stars, favourites, colour labels, pick / reject flags, nested tags, albums, bookmarks and notes
- Filter by name, modified date, rating or favourites while Imervue checks for missing photos in the background
- Optionally move to the next photo after rating, picking or rejecting with the keyboard
- Culling skips pending deletions. Deleting other photos in the file tree keeps the current photo in view. You can delete photos one at a time in a large folder without rebuilding the whole thumbnail index on every press.
- Undo file tree deletions even when a filter hides the photo
- The file tree also keeps folders with unfinished deletions
- Smart albums, similar-image search, search by description, and timeline, calendar and map views
- Batch rename, convert, export, geotag and strip metadata. Photos keep their ratings and tags when moved in Imervue or when Imervue recognises a rename.
- Ratings, titles, keywords and colour labels are exchanged with Lightroom, Bridge, darktable and digiKam through XMP
- Deleting a JPEG keeps the XMP file shared with its RAW original
- Pending deletions skip photos and sidecars that changed or cannot be verified. List view also checks the file against its thumbnail when you press Delete.

### Develop without losing the original

![The Modify tab with exposure, contrast and saturation adjusted](https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Images/en/modify.webp)

- Exposure, white balance, tonal ranges, tone curve, `.cube` LUTs, split toning, local masks and layers are kept as a recipe for the photo, so you can change or reset them at any time
- Apply a preset to a selection in one save, or merge its active adjustments. The wall and filmstrip show the updated photos
- Save and rename presets. Imervue asks before replacing a preset with the same name
- Watch a folder for new photos and apply a preset to each incoming batch. You can include subfolders
- Healing, clone stamp, lens correction, noise reduction, HDR merge, panorama and focus stacking save a new file
- **Overwrite original** asks first, and **File > Restore Overwritten Files…** brings the earlier version back
- If Imervue detects that another photo has taken the original's place, it stops the overwrite

### Paint and animate

![The Paint tab with its tool palette and colour panel](https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Images/en/paint.webp)

- **Paint** has 27 tools, pressure-sensitive brushes, masks, clipping and blend modes, comic panels, tones and speedlines, a frame strip with onion skin, time-lapse recording with pause, resume, preview and export size estimates, and autosave
- **Puppet** builds rigs from a PNG or PSD, or from a Live2D Cubism model with Live2D's own SDK, records motions and streams to OBS; **Desktop Pet** runs the same rigs on your desktop

### Video Edit

![The Video Edit tab with two segments on the timeline](https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/dev/Description/Images/en/video.webp)

- Trim, split, duplicate and reorder segments. Adjust speed, size, rotation and volume without changing the source. Cuts are saved for the original video and return when you reopen it unchanged.
- Press `P` to preview the edit. Press `Ctrl+G` on either timeline to jump to a time. Holding `Delete` removes one segment per press.
- Choose a cut by number in long lists. Preview and export preserve gaps in the audio track as silence.
- Adjust the M4A volume even when video sound is off. You can cancel an export before progress appears.
- Preview and export hundreds of cuts on Windows. Short cuts stay on time, even when the picture holds still.
- Video Edit keeps your existing file if it detects an empty track or missing frames. Both video and time-lapse exports stop if the destination changes while encoding.
- Save the current frame as a PNG beside the video while you keep editing. Repeat saves get a number. Hover over the saved name in Video Edit for the full path.

## Keys worth knowing

| Key | Action |
|---|---|
| `Left` / `Right` | Previous / next picture |
| `Esc` | Back to the thumbnails |
| `F` / `Shift+Tab` | Full screen / hide everything but the picture |
| `W` / `Shift+W` / `Home` | Fit width / fit height / fit the whole picture |
| `1`–`5` / `0` | Stars / favourite |
| `P` / `Shift+X` / `U` | Pick / reject / clear the flag |
| `F1`–`F5` | Colour label |
| `E` / `R` | Annotate in Modify / rotate clockwise |
| `Ctrl+F` / `Ctrl+G` | Search by name / go to a number |
| `Ctrl+L` | Switch between grid and list |
| `Delete` / `Ctrl+Z` | Delete / undo the latest available action. Restore in `File` > `Recycle Bin`. Review paths first. Kept photos return to their folder |
| `Ctrl+Shift+P` | Command Palette |

**Help > Keyboard & Mouse Shortcuts** lists every key, and **File > Keyboard Shortcuts** changes them.

## Command line

```bash
python -m Imervue photo.jpg          # open a picture; several files open in tabs
python -m Imervue path/to/folder     # open a folder
python -m Imervue --new-window       # start a second window instead of using the open one
python -m Imervue --software_opengl  # run without a graphics card
```

`Imervue.cli` runs the image tools without opening a window, for scripts and servers:

```bash
python -m Imervue.cli resize photos/ --max 1600 --out web/
python -m Imervue.cli watermark a.jpg --text "(c) Me" --corner bottom-right
python -m Imervue.cli crop a.jpg --x 0 --y 0 --width 800 --height 600
```

| Group | Subcommands |
|---|---|
| Convert and size | `convert`, `resize`, `thumbnail`, `optimize`, `auto-orient`, `strip` |
| Combine and mark | `watermark`, `collage`, `anaglyph`, `frame` |
| Adjust | `crop`, `rotate`, `levels`, `curve`, `auto-color-balance`, `channel-mixer`, `local-contrast`, `clahe`, `dehaze`, `split-toning`, `tone-equalizer`, `detail-equalizer`, `filmic-tonemap`, `graduated-density`, `lens-correction`, `defringe`, `film-negative` |
| Effects | `dither`, `distort`, `painterly`, `solarize`, `glow`, `velvia`, `emboss`, `colormap`, `false-color`, `gradient-map`, `posterize`, `film-grain`, `pixel-sort`, `polar`, `kaleidoscope`, `frosted-glass` |
| Report | `info`, `stats`, `metadata`, `xmp`, `gps`, `dominant-colors`, `sharpness`, `statistics`, `histogram`, `ocr`, `ela` |
| Folders and places | `list-images`, `search`, `similar`, `collection-stats`, `reverse-geocode` |
| Video and puppets | `video-frame`, `puppet-from-png`, `puppet-inspect`, `puppet-validate`, `puppet-schema` |
| Chains | `preset`, `pipeline`, `list-ops` |

`python -m Imervue.cli <subcommand> --help` lists the options. Files are written beside the source or in `--out`, and an existing file is kept unless you pass `--overwrite`.

## MCP server

Imervue includes a [Model Context Protocol](https://modelcontextprotocol.io) server, so an AI assistant can use its image tools without a window. The repository's `.mcp.json` sets it up for clients that read project settings; for others, add this to the client's MCP configuration:

```json
{
  "mcpServers": {
    "imervue": {
      "type": "stdio",
      "command": "python",
      "args": ["-m", "Imervue.mcp_server"]
    }
  }
}
```

| Group | Tools |
|---|---|
| Read | `list_images`, `read_image_metadata`, `read_xmp_tags`, `image_thumbnail`, `extract_gps`, `reverse_geocode`, `ocr_text`, `extract_video_frame` |
| Analyse | `image_statistics`, `quality_metrics`, `read_histogram`, `sharpness_score`, `dominant_colors`, `error_level_analysis` |
| Find | `search_images`, `find_similar`, `collection_stats` |
| Convert and combine | `convert_format`, `resize_image`, `crop_image`, `rotate_image`, `apply_watermark`, `apply_frame`, `build_collage` |
| Adjust | `levels_image`, `curve_image`, `auto_color_balance_image`, `channel_mixer_image`, `local_contrast_image`, `clahe_image`, `dehaze_image`, `split_toning_image`, `tone_equalizer_image`, `detail_equalizer_image`, `filmic_tonemap_image`, `graduated_density_image`, `lens_correction_image`, `defringe_image`, `film_negative_image` |
| Effects | `solarize_image`, `glow_image`, `velvia_image`, `emboss_image`, `colormap_image`, `false_color_image`, `gradient_map_image`, `posterize_image`, `dither_image`, `pixel_sort_image`, `polar_image`, `kaleidoscope_image`, `frosted_glass_image`, `film_grain_image`, `distort_image` |
| Puppets | `puppet_from_png`, `puppet_inspect`, `puppet_validate`, `puppet_schema` |

It also offers four prompts: `caption_image`, `suggest_edits`, `analyze_composition` and `flag_issues`.

## Plugins

**Plugins > Download Plugins** installs extras such as AI background removal, denoise, object removal, GPU batch export, cloud sharing and a Spanish interface. They come from [Imervue_Plugins](https://github.com/Jeffrey-Plugin-Repos/Imervue_Plugins), and the list marks the ones with an update.

To write one, put a package in `plugins/` whose `__init__.py` sets `plugin_class` to a subclass of `ImervuePlugin`, and override the hooks you need:

| Hook | Called |
|---|---|
| `on_plugin_loaded`, `on_plugin_unloaded` | After the plugin starts, and before it is reloaded or its window closes |
| `on_build_main_tabs`, `on_build_menu_bar`, `on_build_context_menu` | While the tabs, the Plugins menu and the right-click menu are built |
| `on_folder_opened`, `on_image_loaded`, `on_image_switched`, `on_image_deleted` | As the viewer opens folders and moves through pictures |
| `on_key_press` | On each key press; return `True` to consume it |
| `on_pet_created` | When the desktop pet's window exists |
| `on_app_closing` | When the last window closes |
| `register_languages`, `get_translations` | To add a language, or strings for an existing one |

[PLUGIN_DEV_GUIDE.md](PLUGIN_DEV_GUIDE.md) has the full reference with examples.

## Languages, settings and logs

The interface comes in English, Traditional Chinese, Simplified Chinese, Japanese and Korean, and Spanish as a plugin; **View > Language** switches at once. Seven themes are under **File > Preferences**, with Modern Dark as the default.

Settings are kept in `user_setting.json` beside the program, and **File > Profiles** holds several sets side by side. When something goes wrong, **Help > Generate Support Bundle…** saves the logs and settings as a zip with personal paths and credentials removed; attach it to your [issue](https://github.com/Jeffrey-Tool-Projects/Imervue/issues).

## Documentation

| Read | For |
|---|---|
| [User guide](https://imervue.readthedocs.io/en/latest/en/index.html) | Every feature, menu entry, key and option, in ten languages |
| [Puppet guide](puppet_guide.md) | A walkthrough from the first rig to a live OBS stream |
| [Plugin guide](PLUGIN_DEV_GUIDE.md) | Writing and publishing plugins |
| [Architecture](architecture.md) | How the code is organised, for contributors |
| [Security policy](SECURITY.md) | Reporting a vulnerability privately |

## License

[MIT](LICENSE). Copyright (c) 2026 JE-Chen. Bundled third-party components are listed in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
