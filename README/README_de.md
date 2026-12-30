<p align="center">
  <img src="https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/main/Imervue.ico" alt="Imervue-Logo" width="112" height="112">
</p>

<h1 align="center">Imervue</h1>

<p align="center">
  Durchsuchen, sortieren, entwickeln, malen und schneiden: ein Desktop-Programm für einen Ordner voller Bilder.
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README_zh-TW.md">繁體中文</a> ·
  <a href="README_zh-CN.md">简体中文</a> ·
  <a href="README_ja.md">日本語</a> ·
  <a href="README_ko.md">한국어</a> ·
  <a href="README_es.md">Español</a> ·
  <a href="README_fr.md">Français</a> ·
  <strong>Deutsch</strong> ·
  <a href="README_pt-BR.md">Português (BR)</a> ·
  <a href="README_ru.md">Русский</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/Imervue/"><img src="https://img.shields.io/pypi/v/Imervue" alt="PyPI-Version"></a>
  <a href="https://imervue.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/imervue/badge/?version=latest" alt="Status der Dokumentation"></a>
  <img src="https://img.shields.io/badge/python-%3E%3D3.11-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey" alt="Windows, macOS und Linux">
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT-Lizenz"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_en.mp4"><img src="../Description/Images/intro_en.webp" alt="Der Einführungsfilm: Bilder ansehen, bewerten, entwickeln, malen und Videos schneiden in Imervue" width="800"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_en.mp4"><strong>Einführungsfilm ansehen</strong></a> (gut eine Minute, ohne Ton, auf Englisch)<br>
  Auch auf: <a href="../Description/Video/intro_zh-tw.mp4">繁體中文</a>, <a href="../Description/Video/intro_zh-cn.mp4">简体中文</a>, <a href="../Description/Video/intro_ja.mp4">日本語</a>, <a href="../Description/Video/intro_ko.mp4">한국어</a>
</p>

Imervue öffnet auch große Fotoordner schnell, weil es sie auf der Grafikkarte zeichnet, und erledigt alles Weitere im selben Fenster: bewerten und aussortieren, taggen und suchen, nicht-destruktiv entwickeln, malen und Videos schneiden. Es läuft auf Ihrem eigenen Computer, braucht kein Konto und lässt Ihre Originaldateien unberührt, bis Sie es ausdrücklich anders wollen.

Das Projekt wird aktiv entwickelt und ist auf PyPI als Pre-Alpha gekennzeichnet.

## Fünf Übungen mit GIFs

[Laden Sie die 18 Landschaftsbilder herunter (ZIP, 10.4 MiB)](../Description/Examples/landscapes.zip). Entpacken Sie das Archiv und ziehen Sie den Ordner in Imervue. Speichern Sie für den Videoschnitt den [Einführungsfilm (MP4)](../Description/Video/intro_en.mp4).

| GIF mit englischer Oberfläche | Zum Ausprobieren |
|---|---|
| [Fotos bewerten](../Description/Images/en/rate.gif) | Wählen Sie `DSC_2101.jpg` und drücken Sie `5` für fünf Sterne. Geben Sie auch `DSC_2106.jpg` fünf Sterne. Mit `P` markieren Sie das ausgewählte Foto zur Übernahme. |
| [Fünf Sterne filtern](../Description/Images/en/filter.gif) | Drücken Sie `Ctrl+Shift+P` und suchen Sie nach `By Rating`. Wählen Sie ★★★★★ und drücken Sie `Enter`. Nur die beiden Fotos mit fünf Sternen bleiben sichtbar. |
| [Vorher und nachher vergleichen](../Description/Images/en/develop.gif) | Öffnen Sie `DSC_2106.jpg` in **Modify** und erhöhen Sie den Kontrast. Halten Sie `\` für die ursprünglichen Tonwerte gedrückt. Lassen Sie die Taste los, um die Änderung zu sehen. |
| [Blüten malen](../Description/Images/en/paint.gif) | Öffnen Sie `DSC_2101.jpg` in **Paint**. Malen Sie auf einer neuen Ebene einen dunklen Ast und tupfen Sie rosa Blüten darauf. Blenden Sie die Ebene aus, um wieder den See zu sehen. |
| [Video schneiden](../Description/Images/en/cut.gif) | Öffnen Sie die MP4-Datei in **Video Edit**. Drücken Sie bei `00:43` die Taste `I` und bei `00:49` die Taste `O`. Mit `A` fügen Sie den Abschnitt hinzu, mit `P` starten Sie die Vorschau. Exportieren Sie die sechs Sekunden als GIF. |

## Was Sie im Fenster finden

| Tab | Was Sie dort tun |
|---|---|
| **Imervue** | Ordner durchsuchen, Bilder und Videos ansehen, bewerten, aussortieren, taggen, suchen und im Stapel verarbeiten |
| **Modify** | Ein Foto mit Reglern, Kurven, LUTs und Masken entwickeln; zuschneiden, retuschieren und mit Anmerkungen versehen |
| **Paint** | Mit Brushes und Layern malen, Comics zeichnen, Frames animieren, PSD öffnen und speichern |
| **Video Edit** | Videos schneiden, auch weit auseinanderliegende Abschnitte vorab ansehen und als MP4, WebM, GIF oder Audio exportieren |
| **Puppet** | Eine 2D-Figur riggen und animieren; geöffnet über **Tools > Workspaces** |
| **Desktop Pet** | Diese Figur auf Ihren Desktop setzen; geöffnet über **Tools > Workspaces** |

## Installation

Sie brauchen Python 3.11 oder neuer und einen Grafiktreiber mit OpenGL. Ohne OpenGL starten Sie Imervue mit `--software_opengl`.

```bash
pip install Imervue
python -m Imervue
```

Unter Windows können Sie stattdessen das fertige Programm verwenden: Laden Sie `Imervue-windows-x64-<version>.zip` von der [Release-Seite](https://github.com/Jeffrey-Tool-Projects/Imervue/releases) herunter, entpacken Sie die Datei und starten Sie `Imervue.exe`.

So starten Sie Imervue aus dem Quellcode:

```bash
git clone https://github.com/Jeffrey-Tool-Projects/Imervue.git
cd Imervue
pip install -r requirements.txt
python -m Imervue
```

Einige Funktionen brauchen ein Paket, das nicht automatisch mitinstalliert wird. Fehlt eines, weist Imervue darauf hin und bietet oft gleich die Installation an.

| Paket | Was es ergänzt |
|---|---|
| `pillow-heif`, `pillow-jxl-plugin` | HEIC- / HEIF- und JPEG-XL-Dateien |
| `opencv-python<5` | HDR-Merge, Panorama, Focus-Stacking, Healing-Brush, Gesichtserkennung |
| `onnxruntime`, `huggingface_hub` | Suche per Beschreibung, automatische Tags, KI-Vergrößerung |
| `reportlab` | Print Layout |
| `sounddevice`, `mediapipe` | Lip-Sync und Webcam-Tracking für Puppets |
| [Rigora](https://github.com/Jeffrey-Tool-Projects/Rigora) | Die Arbeitsbereiche Puppet und Desktop Pet; ihre Tabs haben eine Schaltfläche **Install Rigora** |

Die PyPI-Wheels und das Windows-Programm enthalten kompilierte Kernel, die das Entwickeln und Paint beschleunigen. Wie Sie sie aus dem Quellcode erstellen, steht im [Benutzerhandbuch](https://imervue.readthedocs.io/en/latest/de/index.html).

## Erste Schritte

1. **Öffnen Sie einen Ordner** über **File > Open Folder** oder ziehen Sie ihn auf das Fenster.
2. **Klicken Sie auf eine Miniaturansicht**, um das Foto auf der ganzen Leinwand zu sehen. Das Mausrad zoomt, Ziehen verschiebt den Ausschnitt, die Pfeiltasten führen zum nächsten Foto und `Esc` zurück zur Wand.
3. **Sortieren Sie die Aufnahmen** mit der Tastatur: `1`–`5` bewerten, `P` wählt aus (Pick), `Shift+X` verwirft (Reject), `F1`–`F5` setzen eine Farbe. **More Filters** zeigt dann nur, was Sie sehen möchten. Eine gehaltene Markierungstaste oder `Delete` löst die Aktion nur einmal aus.
4. **Entwickeln Sie ein Foto** im Tab **Modify**; die Regler verändern die Datei nie. `E` öffnet den Tab direkt mit den Zeichenwerkzeugen.
5. **Speichern Sie** mit **Save copy…**, oder wählen Sie mehrere Fotos aus und öffnen Sie per Rechtsklick **Batch Operations** > **Batch Export**.

Sie finden einen Befehl nicht? `Ctrl+Shift+P` öffnet die Command Palette, die jeden Menüeintrag mit seiner Taste auflistet.

![Die Command Palette mit den Filtern nach Bewertung](../Description/Images/en/palette.webp)

## Ein genauerer Blick

### Durchsuchen und organisieren

![Ein geöffneter Ordner auf der Miniaturwand, mit Bewertungen, Farbetiketten und Culling-Markierungen](../Description/Images/en/browse.webp)

- Öffnet JPEG, PNG, TIFF, WebP, AVIF, GIF, SVG, PSD, JPEG 2000 und mehr, Kamera-RAW aller großen Hersteller und Videos mit Ton
- Miniaturwand, sortierbare Liste, zwei Bilder nebeneinander, Doppelseiten von rechts nach links für Manga und ein Spiegelfenster auf dem zweiten Monitor
- Fotomenü per Rechtsklick oder Umschalt + F10 öffnen
- Pfade in Listenreihenfolge kopieren und ein Foto auch bei sichtbarer Vorschau erneut öffnen
- Beim Neuverknüpfen oder Ausblenden von Fotos bleiben Bewertungen und Notizen erhalten
- Die Liste behält zuletzt angezeigte Vorschaubilder im Speicher und lädt nur sichtbare nach
- Auswahl beim Filtern und Umbenennen beibehalten und Vorschaubilder nach einem Dateiaustausch aktualisieren
- Wenn ein anderes Programm ein vorgeladenes Foto ersetzt, öffnet Imervue das neue Foto mit den dafür gespeicherten Anpassungen
- Beim Sortieren nach Auflösung, Dateigröße oder Änderungsdatum bleibt die Auswahl auch bei fehlenden Datumsangaben erhalten
- Beim Scrollen Bewertungen und Farbmarkierungen prüfen und nach einer Änderung die neue Position des Fotos sehen
- Beim Rückgängigmachen einer Löschung in der Liste bleiben Auswahl und Sortierung erhalten
- Mit Esc zum zuletzt betrachteten Foto zurückkehren und es auch nach dem Sortieren im Blick behalten
- Die meisten PNGs nach Auflösung sortieren, ohne die Bildpunkte zu dekodieren
- Sterne, Favoriten, Farbetiketten, Pick- / Reject-Markierungen, verschachtelte Tags, Alben, Lesezeichen und Notizen
- Nach Dateinamen, Änderungsdatum, Bewertung oder Favoriten filtern, während Imervue im Hintergrund nach fehlenden Fotos sucht
- Auf Wunsch nach dem Bewerten, Auswählen oder Verwerfen per Tastatur zum nächsten Foto wechseln
- Die Bildauswahl überspringt vorgemerkte Löschungen. Beim Löschen anderer Fotos im Dateibaum bleibt das aktuelle Foto geöffnet. Beim einzelnen Löschen von Fotos in großen Ordnern muss nicht jedes Mal der gesamte Vorschaubildindex neu aufgebaut werden.
- Auch im Filter ausgeblendete Fotos nach dem Löschen im Dateibaum wiederherstellen
- Ordner mit noch ausstehenden Löschvorgängen bleiben im Dateibaum erhalten
- Smart-Alben, Suche nach ähnlichen Bildern, Suche per Beschreibung sowie Zeitleisten-, Kalender- und Kartenansicht
- Fotos im Stapel umbenennen, konvertieren, exportieren, mit Geotags versehen oder Metadaten entfernen. Bewertungen und Tags bleiben beim Verschieben in Imervue oder bei einer erkannten Umbenennung erhalten.
- Bewertungen, Titel, Stichwörter und Farbetiketten werden über XMP mit Lightroom, Bridge, darktable und digiKam ausgetauscht
- Beim Löschen eines JPEG bleibt die gemeinsam mit der RAW-Datei genutzte XMP-Datei erhalten
- Geänderte oder nicht überprüfbare Fotos und Begleitdateien bleiben beim Löschen vorgemerkter Dateien erhalten. Auch in der Liste gleicht Imervue beim Drücken von Entf die Datei mit ihrem Vorschaubild ab.

### Entwickeln, ohne das Original zu verlieren

![Der Modify-Tab nach Änderungen an Belichtung, Kontrast und Sättigung](../Description/Images/en/modify.webp)

- Belichtung, Weißabgleich, Tonwertbereiche, Tonwertkurve, `.cube`-LUTs, Split-Toning, lokale Masken und Ebenen werden als Rezept zum Foto gespeichert, sodass Sie sie jederzeit ändern oder zurücksetzen können
- Eine Vorgabe auf die Auswahl anwenden oder nur ihre aktiven Einstellungen übernehmen. Kachelansicht und Filmstreifen zeigen die Änderungen
- Vorgaben speichern und umbenennen. Vor dem Überschreiben einer gleichnamigen Vorgabe fragt Imervue nach
- Neue Fotos in einem überwachten Ordner gruppenweise mit einer Vorgabe bearbeiten. Unterordner lassen sich einbeziehen
- Healing-Brush, Klonstempel, Objektivkorrektur, Rauschreduktion, HDR-Merge, Panorama und Focus-Stacking speichern eine neue Datei
- **Overwrite original** fragt vorher nach, und **File > Restore Overwritten Files…** holt die frühere Fassung zurück
- Erkennt Imervue, dass ein anderes Foto das Original ersetzt hat, bricht es das Überschreiben ab

### Malen und animieren

![Der Paint-Tab mit Werkzeugpalette und Farbpanel](../Description/Images/en/paint.webp)

- **Paint** bietet 27 Werkzeuge, druckempfindliche Brushes, Masken, Clipping und Mischmodi, Comic-Panels, Rasterfolien und Speedlines, einen Framestreifen mit Onion Skin, Zeitrafferaufzeichnung mit Pause, Vorschau und geschätzter Exportgröße und Autosave
- **Puppet** baut Rigs aus einem PNG oder PSD oder, mit Live2Ds eigenem SDK, aus einem Live2D-Cubism-Modell, zeichnet Motions auf und streamt an OBS; **Desktop Pet** lässt dieselben Rigs auf Ihrem Desktop laufen

### Videoschnitt

![Der Video-Edit-Tab mit zwei Segmenten auf der Zeitleiste](../Description/Images/en/video.webp)

- Segmente kürzen, teilen, duplizieren und umsortieren. Geschwindigkeit, Größe, Drehung und Lautstärke lassen sich ändern, ohne die Quelldatei anzutasten. Beim erneuten Öffnen des unveränderten Originals wird die Schnittliste wiederhergestellt.
- `P` zeigt die Vorschau. Mit `Ctrl+G` springen Sie im Original oder in der Vorschau zu einer Zeit. Gedrückthalten von `Delete` entfernt nur ein Segment.
- In langen Listen finden Sie Schnitte über ihre Nummer. Tonlücken bleiben in Vorschau und Export stumm.
- Auch bei stummgeschaltetem Video lässt sich die M4A-Lautstärke regeln. Der Export lässt sich schon vor der ersten Fortschrittsanzeige abbrechen.
- Unter Windows lassen sich Hunderte von Schnitten in der Vorschau abspielen und exportieren. Auch kurze Abschnitte mit Standbildern bleiben im Takt.
- Bei einer leeren Spur oder fehlenden Bildern behält der Videoeditor die vorhandene Datei bei. Ändert sich die Zieldatei während des Exports, brechen sowohl Video- als auch Zeitrafferexporte ab.
- Speichern Sie ein Bild als PNG im Videoordner und arbeiten Sie währenddessen weiter. Weitere Kopien erhalten eine Nummer. Zeigen Sie im Videoeditor auf die Speicherbestätigung, um den vollständigen Pfad zu sehen.

## Nützliche Tasten

| Taste | Aktion |
|---|---|
| `Left` / `Right` | Vorheriges / nächstes Bild |
| `Esc` | Zurück zu den Miniaturansichten |
| `F` / `Shift+Tab` | Vollbild / alles außer dem Bild ausblenden |
| `W` / `Shift+W` / `Home` | An Breite anpassen / an Höhe anpassen / ganzes Bild einpassen |
| `1`–`5` / `0` | Sterne / Favorit |
| `P` / `Shift+X` / `U` | Pick / Reject / Markierung entfernen |
| `F1`–`F5` | Farbetikett |
| `E` / `R` | Im Modify-Tab mit Anmerkungen versehen / im Uhrzeigersinn drehen |
| `Ctrl+F` / `Ctrl+G` | Nach Namen suchen / zu einer Bildnummer springen |
| `Ctrl+L` | Zwischen Raster und Liste wechseln |
| `Delete` / `Ctrl+Z` | Löschen / letzte verfügbare Aktion rückgängig machen. Wiederherstellen unter `File` > `Recycle Bin`. Pfade prüfen. Behaltene Fotos kehren an ihren Platz zurück |
| `Ctrl+Shift+P` | Command Palette |

**Help > Keyboard & Mouse Shortcuts** listet alle Tasten auf, und unter **File > Keyboard Shortcuts** ändern Sie sie.

## Kommandozeile

```bash
python -m Imervue photo.jpg          # ein Bild öffnen; mehrere Dateien öffnen sich in Tabs
python -m Imervue path/to/folder     # einen Ordner öffnen
python -m Imervue --new-window       # ein zweites Fenster starten, statt das offene zu verwenden
python -m Imervue --software_opengl  # ohne Grafikkarte ausführen
```

`Imervue.cli` führt die Bildwerkzeuge aus, ohne ein Fenster zu öffnen, etwa für Skripte und Server:

```bash
python -m Imervue.cli resize photos/ --max 1600 --out web/
python -m Imervue.cli watermark a.jpg --text "(c) Me" --corner bottom-right
python -m Imervue.cli crop a.jpg --x 0 --y 0 --width 800 --height 600
```

| Gruppe | Unterbefehle |
|---|---|
| Konvertieren und skalieren | `convert`, `resize`, `thumbnail`, `optimize`, `auto-orient`, `strip` |
| Kombinieren und kennzeichnen | `watermark`, `collage`, `anaglyph`, `frame` |
| Anpassen | `crop`, `rotate`, `levels`, `curve`, `auto-color-balance`, `channel-mixer`, `local-contrast`, `clahe`, `dehaze`, `split-toning`, `tone-equalizer`, `detail-equalizer`, `filmic-tonemap`, `graduated-density`, `lens-correction`, `defringe`, `film-negative` |
| Effekte | `dither`, `distort`, `painterly`, `solarize`, `glow`, `velvia`, `emboss`, `colormap`, `false-color`, `gradient-map`, `posterize`, `film-grain`, `pixel-sort`, `polar`, `kaleidoscope`, `frosted-glass` |
| Auswerten | `info`, `stats`, `metadata`, `xmp`, `gps`, `dominant-colors`, `sharpness`, `statistics`, `histogram`, `ocr`, `ela` |
| Ordner und Orte | `list-images`, `search`, `similar`, `collection-stats`, `reverse-geocode` |
| Video und Puppets | `video-frame`, `puppet-from-png`, `puppet-inspect`, `puppet-validate`, `puppet-schema` |
| Abläufe | `preset`, `pipeline`, `list-ops` |

`python -m Imervue.cli <subcommand> --help` listet die Optionen auf. Dateien werden neben der Quelle oder in `--out` gespeichert, und eine vorhandene Datei bleibt erhalten, solange Sie nicht `--overwrite` angeben.

## MCP-Server

Imervue enthält einen [Model-Context-Protocol](https://modelcontextprotocol.io)-Server, sodass ein KI-Assistent die Bildwerkzeuge ohne Fenster nutzen kann. Die `.mcp.json` des Repositorys richtet ihn für Clients ein, die Projekteinstellungen lesen; bei anderen fügen Sie dies in die MCP-Konfiguration des Clients ein:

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

| Gruppe | Werkzeuge |
|---|---|
| Lesen | `list_images`, `read_image_metadata`, `read_xmp_tags`, `image_thumbnail`, `extract_gps`, `reverse_geocode`, `ocr_text`, `extract_video_frame` |
| Analysieren | `image_statistics`, `quality_metrics`, `read_histogram`, `sharpness_score`, `dominant_colors`, `error_level_analysis` |
| Finden | `search_images`, `find_similar`, `collection_stats` |
| Konvertieren und kombinieren | `convert_format`, `resize_image`, `crop_image`, `rotate_image`, `apply_watermark`, `apply_frame`, `build_collage` |
| Anpassen | `levels_image`, `curve_image`, `auto_color_balance_image`, `channel_mixer_image`, `local_contrast_image`, `clahe_image`, `dehaze_image`, `split_toning_image`, `tone_equalizer_image`, `detail_equalizer_image`, `filmic_tonemap_image`, `graduated_density_image`, `lens_correction_image`, `defringe_image`, `film_negative_image` |
| Effekte | `solarize_image`, `glow_image`, `velvia_image`, `emboss_image`, `colormap_image`, `false_color_image`, `gradient_map_image`, `posterize_image`, `dither_image`, `pixel_sort_image`, `polar_image`, `kaleidoscope_image`, `frosted_glass_image`, `film_grain_image`, `distort_image` |
| Puppets | `puppet_from_png`, `puppet_inspect`, `puppet_validate`, `puppet_schema` |

Dazu kommen vier Prompts: `caption_image`, `suggest_edits`, `analyze_composition` und `flag_issues`.

## Plugins

**Plugins > Download Plugins** installiert Extras wie KI-Hintergrundentfernung, Entrauschen, Objektentfernung, GPU-Stapelexport, Teilen über die Cloud und eine spanische Oberfläche. Sie stammen aus [Imervue_Plugins](https://github.com/Jeffrey-Plugin-Repos/Imervue_Plugins), und die Liste kennzeichnet diejenigen, für die es ein Update gibt.

Um selbst eines zu schreiben, legen Sie in `plugins/` ein Paket an, dessen `__init__.py` den Namen `plugin_class` auf eine Unterklasse von `ImervuePlugin` setzt, und überschreiben die Hooks, die Sie brauchen:

| Hook | Aufruf |
|---|---|
| `on_plugin_loaded`, `on_plugin_unloaded` | Nach dem Start des Plugins und bevor es neu geladen oder sein Fenster geschlossen wird |
| `on_build_main_tabs`, `on_build_menu_bar`, `on_build_context_menu` | Beim Aufbau der Tabs, des Menüs Plugins und des Rechtsklickmenüs |
| `on_folder_opened`, `on_image_loaded`, `on_image_switched`, `on_image_deleted` | Wenn der Viewer Ordner öffnet und zwischen Bildern wechselt |
| `on_key_press` | Bei jedem Tastendruck; geben Sie `True` zurück, um ihn abzufangen |
| `on_pet_created` | Sobald das Fenster des Desktop Pet existiert |
| `on_app_closing` | Wenn das letzte Fenster geschlossen wird |
| `register_languages`, `get_translations` | Um eine Sprache oder Texte für eine vorhandene hinzuzufügen |

Die vollständige Referenz mit Beispielen steht in [PLUGIN_DEV_GUIDE.md](../PLUGIN_DEV_GUIDE.md).

## Sprachen, Einstellungen und Protokolle

Die Oberfläche gibt es auf Englisch, Chinesisch (traditionell und vereinfacht), Japanisch und Koreanisch sowie als Plugin auf Spanisch; **View > Language** schaltet sofort um. Sieben Themes finden Sie unter **File > Preferences**, Modern Dark ist der Standard.

Die Einstellungen liegen in `user_setting.json` neben dem Programm, und **File > Profiles** hält mehrere Sätze nebeneinander bereit. Wenn etwas schiefgeht, speichert **Help > Generate Support Bundle…** die Protokolle und Einstellungen als ZIP-Datei, ohne persönliche Pfade und Zugangsdaten; hängen Sie sie an Ihr [Issue](https://github.com/Jeffrey-Tool-Projects/Imervue/issues) an.

## Dokumentation

| Dokument | Inhalt |
|---|---|
| [Benutzerhandbuch](https://imervue.readthedocs.io/en/latest/de/index.html) | Alle Funktionen, Menüeinträge, Tasten und Optionen, in zehn Sprachen |
| [Puppet-Anleitung](../puppet_guide.md) | Schritt für Schritt vom ersten Rig bis zum Livestream mit OBS |
| [Plugin-Anleitung](../PLUGIN_DEV_GUIDE.md) | Plugins schreiben und veröffentlichen |
| [Architektur](../architecture.md) | Wie der Code aufgebaut ist, für alle, die mitentwickeln |
| [Sicherheitsrichtlinie](../SECURITY.md) | Eine Schwachstelle vertraulich melden |

## Lizenz

[MIT](../LICENSE). Copyright (c) 2026 JE-Chen. Mitgelieferte Komponenten Dritter sind in [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md) aufgeführt.
