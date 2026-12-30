Imervue-Benutzerhandbuch
========================

Imervue ist ein Desktop-Programm für Ordner voller Bilder: Sie durchsuchen und sortieren sie,
entwickeln sie, ohne die Originale anzutasten, malen, schneiden Videos und animieren eine 2D-Figur.
Vier Tabs sind beim Start da, zwei weitere Arbeitsbereiche öffnen Sie über ``Tools`` > ``Workspaces``.

.. raw:: html

   <video controls preload="metadata" width="100%" src="../_static/intro_en.mp4#t=0.1"></video>

`Einführungsfilm ansehen <https://github.com/Jeffrey-Tool-Projects/Imervue/blob/main/Description/Video/intro_en.mp4>`__ (gut eine Minute, ohne Ton, auf Englisch)

.. list-table::
   :header-rows: 1
   :widths: 18 82

   * - Tab
     - Wofür er da ist
   * - **Imervue**
     - Bilder durchsuchen, ansehen, organisieren und finden, dazu Stapelverarbeitung. Siehe
       *Bilder öffnen*, *Bilder durchsuchen* und *Bilder organisieren*.
   * - **Modify**
     - Ein Foto mit Reglern, Kurven, LUTs und Masken entwickeln und Anmerkungen einzeichnen. Siehe
       *Bilder bearbeiten (Modify-Tab)*.
   * - **Paint**
     - Mit Brushes und Layern malen, Comics zeichnen und Frames animieren. Siehe
       *Paint-Arbeitsbereich (Paint-Tab)*.
   * - **Video Edit**
     - Ein Video in Segmente schneiden und exportieren. Siehe
       *Video-Edit-Arbeitsbereich (Video-Edit-Tab)*.
   * - **Puppet**
     - Eine 2D-Figur riggen und animieren. Siehe *Puppet-Arbeitsbereich (Puppet-Tab)*.
   * - **Desktop Pet**
     - Diese Figur auf Ihrem Desktop zeigen. Siehe
       *Desktop-Pet-Arbeitsbereich (Desktop-Pet-Tab)*.

Neu bei Imervue? Lesen Sie *Erste Schritte* und schlagen Sie den Rest nach, wenn Sie ihn brauchen.
Die Referenzkapitel am Ende führen jede Taste, jeden Menüeintrag, jede Kommandozeilen-Option und
jedes MCP-Werkzeug auf.

.. contents:: Inhaltsverzeichnis
   :depth: 2
   :local:

----

Imervue installieren
--------------------

Imervue braucht Python 3.11 oder neuer und einen Grafiktreiber mit OpenGL. Auf einem Computer ohne
OpenGL starten Sie es mit ``--software_opengl``. Installieren Sie es von PyPI::

   pip install Imervue
   python -m Imervue

Für Windows gibt es außerdem ein fertiges Programm, das kein Python braucht: Laden Sie
``Imervue-windows-x64-<version>.zip`` von der
`Release-Seite <https://github.com/Jeffrey-Tool-Projects/Imervue/releases>`_ herunter, entpacken Sie
die Datei und starten Sie ``Imervue.exe``.

Optionale Pakete
^^^^^^^^^^^^^^^^

Zum alltäglichen Durchsuchen und Entwickeln genügen die Pakete, die Imervue selbst installiert. Die
folgenden ergänzen den Rest; fehlt eines, weist das Werkzeug, das es braucht, darauf hin und bietet
oft gleich die Installation an.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Paket
     - Was es ergänzt
   * - ``pillow-heif``, ``pillow-jxl-plugin``
     - HEIC- / HEIF- und JPEG-XL-Dateien
   * - ``opencv-python<5``
     - HDR Merge, Panorama Stitch, Focus Stacking, Healing Brush, Rauschreduktion, Begradigen und
       Face Detection
   * - ``onnxruntime``, ``huggingface_hub``
     - Semantic Search, CLIP-Labels in Auto-Tag und die KI-Modelle von AI Image Upscale
   * - ``reportlab``
     - Print Layout
   * - ``sounddevice``
     - Lip-Sync per Mikrofon für Puppets
   * - ``mediapipe``
     - Webcam-Tracking für Puppets, zusammen mit ``opencv-python``

Kompilierte Kernel
^^^^^^^^^^^^^^^^^^

Für die Entwicklung, Paint und mehrere Werkzeuge gibt es die Berechnungen pro Pixel wahlweise auch in
C++, bei großen Bildern 3- bis 300-mal schneller. Die PyPI-Pakete für Windows x64, Linux x86_64 und
macOS unter Python 3.11 bis 3.14 enthalten diese Kernel, das Windows-Programm ebenfalls. In einem
Quellcode-Checkout erstellen Sie sie mit einem C++17-Compiler (unter Windows Visual Studio Build
Tools)::

   IMERVUE_BUILD_NATIVE=1 python setup.py build_ext --inplace

Ohne sie führt Imervue dieselben Schritte in Python aus, mit identischen Ergebnissen;
``IMERVUE_NATIVE=0`` erzwingt das.

Puppet und Desktop Pet (Rigora)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Puppet und Desktop Pet laufen mit `Rigora <https://github.com/Jeffrey-Tool-Projects/Rigora>`_, einem
eigenen Paket, das nicht auf PyPI liegt. Fehlt es, zeigen beide Tabs die Schaltfläche
**Install Rigora**: Sie lädt ein festgelegtes Release herunter, installiert es und öffnet den
Arbeitsbereich. Das funktioniert auch im Windows-Programm; dort landet Rigora in
``lib/site-packages`` neben dem Programm. In einem Checkout können Sie stattdessen
``python -m pip install "../Rigora[gui]"`` ausführen und Imervue neu starten. Der Rest von Imervue
funktioniert auch ohne Rigora.

----

Erste Schritte
--------------

1. Öffnen Sie einen Ordner über ``File`` > ``Open Folder`` oder ziehen Sie ihn auf das Fenster. Seine
   Bilder erscheinen als Wand aus Miniaturansichten.
2. Klicken Sie auf eine Miniaturansicht, um das Bild auf der ganzen Leinwand zu sehen. Das Mausrad
   zoomt, Ziehen verschiebt den Ausschnitt, die Pfeiltasten führen zum nächsten Bild und ``Esc``
   zurück zur Wand.
3. Sortieren Sie die Bilder nebenbei: ``1`` bis ``5`` vergeben Sterne, ``P`` wählt aus (Pick),
   ``Shift + X`` verwirft (Reject), und ``F1`` bis ``F5`` setzen eine Farbe. **More Filters** über der
   Wand zeigt nur die Bilder, die Sie sehen möchten.
4. Drücken Sie ``E`` oder öffnen Sie den Tab **Modify**, um ein Bild zu entwickeln oder mit
   Anmerkungen zu versehen. Die Datei ändert sich nur, wenn Sie **Overwrite original** wählen;
   **Save copy…** lässt sie unberührt.
5. Um mehrere Bilder auf einmal zu exportieren, wählen Sie sie auf der Wand aus und öffnen dann per
   Rechtsklick ``Batch Operations`` > ``Batch Export``.

Fünf Übungen mit GIFs
^^^^^^^^^^^^^^^^^^^^^

:download:`Laden Sie die 18 Landschaftsbilder herunter (ZIP, 10.4 MiB) <../../Description/Examples/landscapes.zip>`. Entpacken Sie das Archiv und ziehen Sie den Ordner in Imervue. Speichern Sie für den Videoschnitt den `Einführungsfilm (MP4) <../_static/intro_en.mp4>`__.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - GIF mit englischer Oberfläche
     - Zum Ausprobieren
   * - :download:`Fotos bewerten <../../Description/Images/en/rate.gif>`
     - Wählen Sie ``DSC_2101.jpg`` und drücken Sie ``5`` für fünf Sterne. Geben Sie auch ``DSC_2106.jpg`` fünf Sterne. Mit ``P`` markieren Sie das ausgewählte Foto zur Übernahme.
   * - :download:`Fünf Sterne filtern <../../Description/Images/en/filter.gif>`
     - Drücken Sie ``Ctrl+Shift+P`` und suchen Sie nach ``By Rating``. Wählen Sie ★★★★★ und drücken Sie ``Enter``. Nur die beiden Fotos mit fünf Sternen bleiben sichtbar.
   * - :download:`Vorher und nachher vergleichen <../../Description/Images/en/develop.gif>`
     - Öffnen Sie ``DSC_2106.jpg`` in **Modify** und erhöhen Sie den Kontrast. Halten Sie ``\`` für die ursprünglichen Tonwerte gedrückt. Lassen Sie die Taste los, um die Änderung zu sehen.
   * - :download:`Blüten malen <../../Description/Images/en/paint.gif>`
     - Öffnen Sie ``DSC_2101.jpg`` in **Paint**. Malen Sie auf einer neuen Ebene einen dunklen Ast und tupfen Sie rosa Blüten darauf. Blenden Sie die Ebene aus, um wieder den See zu sehen.
   * - :download:`Video schneiden <../../Description/Images/en/cut.gif>`
     - Öffnen Sie die MP4-Datei in **Video Edit**. Drücken Sie bei ``00:43`` die Taste ``I`` und bei ``00:49`` die Taste ``O``. Mit ``A`` fügen Sie den Abschnitt hinzu, mit ``P`` starten Sie die Vorschau. Exportieren Sie die sechs Sekunden als GIF.

Das Hauptfenster
^^^^^^^^^^^^^^^^

- **Folders** (links): der Ordnerbaum. Klicken Sie auf einen Ordner, um die Bilder darin zu
  durchsuchen.
- **Mitte**: die Miniaturwand oder das geöffnete Bild. Die Zeile darüber enthält den Pfad des Ordners,
  einen Regler für die Größe der Miniaturansichten und den Umschalter Grid / List.
- **Image Info** (rechts): die Aufnahmedaten des geöffneten Bildes, seine Sterne, seine Notizen und
  die Schaltflächen zum Bearbeiten der Metadaten.
- **Statusleiste** (unten): Position im Ordner, Zoom, Abmessungen und Dateigröße des geöffneten Bildes
  sowie die Schaltfläche **Background Jobs**.
- **Menüleiste**: ``File``, ``Edit``, ``View``, ``Image``, ``Library``, ``Tools``, ``Plugins`` und
  ``Help``. ``Alt`` mit dem unterstrichenen Buchstaben öffnet ein Menü. Paint hat eigene Menüs, dort
  ist die Hauptmenüleiste ausgeblendet; ``View`` > ``Show Imervue Menu Bar`` in Paint holt sie zurück.

Lassen Sie den Mauszeiger kurz auf einer Schaltfläche, einem Menü- oder einem Listeneintrag ruhen, um
zu sehen, was dahintersteckt und welche Taste dazugehört.

Panels, Themes und Einstellungen
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Die Panels Folders und Image Info sowie die Panels Tools und Adjustments des Modify-Tabs lassen sich
verschieben: Ziehen Sie eines an seiner Titelleiste an einen anderen Rand, auf ein anderes Panel oder
aus dem Fenster heraus. ``View`` > ``Panels`` blendet sie ein und aus, und ``Reset Panel Layout`` dort
bringt alles an seinen Platz zurück.

``File`` > ``Preferences`` enthält das Theme, die Skalierung der Oberfläche, die Speichergrenze für die
Grafikkarte und die Hilfen beim Durchsuchen; ganz oben steht ein Suchfeld. Es gibt sieben Themes:
**Modern Dark** ist der Standard, **Modern Light** sein helles Gegenstück, und jedes Theme ist sofort
zu sehen, wenn Sie es auswählen. **Confirmations** holt dort die Rückfragen zurück, die Sie mit
**Don't ask again** abgeschaltet haben.

Unter **Preferences** > **Browsing** können Sie den automatischen Wechsel nach einer Bewertung oder einer Pick- oder Reject-Markierung einschalten. Die Option ist zunächst aus. Das Tastenkürzel führt in Deep Zoom, vom fokussierten Miniaturbild oder von einer einzelnen ausgewählten Listenzeile aus zum nächsten Foto in der angezeigten Reihenfolge. Beim Entfernen einer Bewertung, beim Markieren einer Gruppe und am letzten Foto bleiben Sie an Ort und Stelle. In kleinen Fenstern können Sie durch die Einstellungen scrollen. Suche und Schaltflächen bleiben sichtbar. Mit ``Ctrl + F`` kehren Sie in den Einstellungen zum Suchfeld zurück.

``File`` > ``Profiles`` hält mehrere Sätze von Einstellungen nebeneinander bereit, zum Beispiel einen
für die Arbeit und einen für zu Hause.

Befehle finden
^^^^^^^^^^^^^^

.. image:: ../../Description/Images/en/palette.webp
   :alt: Die Command Palette mit den Filtern nach Bewertung

``Ctrl + Shift + P`` oder die Suchschaltfläche neben den Tabs öffnet die **Command Palette**
(Befehlspalette). Tippen Sie einen Teil des Namens ein, um einen Befehl auszuführen; jeder Menüeintrag
steht dort mit seiner Taste, und der englische Name findet ihn in jeder Oberflächensprache. Ein
Befehl, der gerade nicht möglich ist, nennt den Grund. Die Befehle, die Sie am häufigsten verwenden,
stehen oben.

Hintergrundjobs
^^^^^^^^^^^^^^^

Stapelexporte, Bibliotheksscans, KI-Vergrößerungen, Videoexporte und Plugin-Downloads laufen im
Hintergrund, während Sie weiterarbeiten. Die Statusleiste zeigt, wie viele laufen oder fehlgeschlagen
sind; ein Klick darauf oder ``Library`` > ``Workflow`` > ``Background Jobs`` zeigt die Einzelheiten:

- die Dateien, die jeder Job geschrieben hat, und bei jeder fehlgeschlagenen den Grund
- **Cancel** bricht ab, sobald der laufende Schritt beendet ist
- **Retry failed items** führt nur die fehlgeschlagenen Einträge noch einmal aus
- **Save full report** schreibt alle Ergebnisse in eine JSON-Datei

Beim Schließen fragt Imervue nach, wenn noch ein Job läuft oder eine Anmerkung nicht gespeichert ist.

Protokolle und Support
^^^^^^^^^^^^^^^^^^^^^^

Imervue schreibt für jede Sitzung ein Protokoll in ``imervue.log`` neben dem Programm oder, wenn dieser
Ordner schreibgeschützt ist, in ``%LOCALAPPDATA%\Imervue`` (außerhalb von Windows in
``~/.cache/imervue``). Das Protokoll der vorherigen Sitzung bleibt als ``imervue.previous.log``
erhalten, ist also auch nach einem Absturz noch da. ``Help`` > ``Generate Support Bundle…`` speichert
beide Protokolle, Systemangaben und Ihre Einstellungen als ZIP-Datei, ohne persönliche Pfade und
Zugangsdaten. Hängen Sie diese Datei an, wenn Sie ein Problem melden.

----

Bilder öffnen
--------------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Methode
     - Vorgehen
   * - Ordner öffnen
     - ``File`` > ``Open Folder``, dann ein Verzeichnis wählen
   * - Einzelnes Bild öffnen
     - ``File`` > ``Open File``, dann eine Datei wählen
   * - Drag & Drop
     - Bild oder Ordner direkt ins Fenster ziehen
   * - Aus Explorer öffnen
     - Bild rechtsklicken > ``Open with Imervue`` (Dateizuordnung erforderlich)
   * - Zuletzt geöffnete Dateien
     - ``File`` > ``Recent`` > Zuletzt verwendete Ordner / Zuletzt verwendete Bilder, um einen Ordner oder ein Bild wieder zu öffnen

Unterstützte Formate
^^^^^^^^^^^^^^^^^^^^^

- **Standard**: PNG, JPEG (.jpg, .jpeg, .jpe, .jfif, .jif), BMP, TIFF, WebP, GIF, APNG, SVG
- **RAW**: CR2 / CR3 / CRW (Canon), NEF / NRW (Nikon), ARW / SRF / SR2 (Sony), DNG (Adobe), RAF (Fujifilm), ORF (Olympus / OM System), RW2 (Panasonic), RWL (Leica), PEF (Pentax), SRW (Samsung), 3FR (Hasselblad), IIQ (Phase One), MEF (Mamiya), MOS (Leaf), ERF (Epson), MRW (Minolta), KDC / DCR (Kodak)
- **Moderne Formate**: AVIF (eingebaut); HEIC / HEIF mit dem optionalen ``pillow-heif``; JPEG XL mit dem optionalen ``pillow-jxl-plugin``
- **Weitere**: ICO, TGA, DDS, QOI, JPEG 2000 (.jp2 / .j2k / .jpf / .jpx), Netpbm (PPM / PGM / PBM / PNM), PCX, PSD (das zusammengeführte Bild) — zum Ansehen; Drehen an Ort und Stelle und anderes Zurückschreiben werden abgelehnt, Änderungen gehen über Speichern unter / Export

So werden Dateien gelesen
^^^^^^^^^^^^^^^^^^^^^^^^^

- **Farbe**: Ein Bild mit eingebettetem Farbprofil (Display P3 vom Handy, Adobe RGB, CMYK oder ein
  Graustufenprofil) wird für die Anzeige nach sRGB umgerechnet. Bilder ohne Profil werden so gezeigt,
  wie sie gespeichert sind.
- **Ausrichtung**: Ein Foto, das die Kamera nur als gedreht markiert hat, erscheint überall aufrecht.
- **16-Bit- und Gleitkomma-Graustufen**: Scans, Tiefenkarten und wissenschaftliche Aufnahmen zeigen
  ihre echte Helligkeit, statt fast weiß oder schwarz zu erscheinen.
- **Sehr große Bilder**: Wie groß ein Panorama sein darf, hängt vom Arbeitsspeicher des Computers ab;
  bei 16 GB sind es etwa 1,4 Gigapixel.
- **Beschädigte Dateien**: Ein JPEG, PNG, TIFF, GIF oder BMP, das vorzeitig endet, öffnet sich mit dem
  Teil, der sich lesen ließ.
- **Anderswo geänderte Dateien**: Speichert ein anderes Programm über ein Bild, zeigt Imervue die neue
  Fassung innerhalb weniger Sekunden.
- **Versteckte Dateien**: Dateien, die Windows als versteckt markiert, und Namen mit führendem Punkt
  tauchen in Ordnern, Stapelwerkzeugen und Scans nicht auf. Öffnen Sie eine davon gezielt, wird sie
  trotzdem angezeigt.

----

Bilder durchsuchen
------------------

Miniaturansicht-Raster-Modus
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. image:: ../../Description/Images/en/browse.webp
   :alt: Ein geöffneter Ordner auf der Miniaturwand, mit Bewertungen, Farbetiketten und Culling-Markierungen

Nach dem Öffnen eines Ordners werden alle Bilder als Miniaturansichten angezeigt. Jedes Foto steht
direkt über seinem Dateinamen.

Klicken Sie mit der rechten Maustaste auf eine Miniaturansicht, um das Menü für dieses Foto zu öffnen. Mit der Tastatur setzen Sie den Fokus auf das Foto und drücken Umschalt + F10. Sind bereits Fotos ausgewählt, gilt das Menü in beiden Fällen für die Auswahl.

Sie können schon blättern, während Imervue einen großen Ordner einliest. Wenn Fotos hinzukommen oder wiederhergestellt werden, lädt Imervue vorrangig die sichtbaren Miniaturen und setzt bereits laufende Ladevorgänge fort. Beim einzelnen Löschen von Fotos in großen Ordnern muss nicht jedes Mal der gesamte Vorschaubildindex neu aufgebaut werden.

Wenn Sie andere Fotos im Dateibaum löschen, bleiben das angezeigte oder gerade geladene Foto und der Tastaturfokus im Raster erhalten. Löschen Sie das geöffnete Foto, öffnet sich das nächste verbleibende Foto, am Ende der Liste das vorherige. Nach dem Löschen des letzten Fotos stoppt die Wiedergabe und das leere Raster erscheint.

Fotos aus der Liste des geöffneten Ordners landen beim Löschen im Dateibaum zunächst im Papierkorb von Imervue, auch wenn ein Filter sie ausblendet. Sie können den Vorgang bei aktivem Filter rückgängig machen. Erneutes Löschen eines vorgemerkten Eintrags verschiebt ihn nicht vorzeitig in den Systempapierkorb. Dateien außerhalb der Liste gelangen weiterhin direkt dorthin.

Stellen Sie vorgemerkte Einträge im Ordner wieder her oder schließen Sie ihre Löschung ab, bevor Sie den Ordner löschen. Auch Dateien, die direkt in den Systempapierkorb wandern, werden vor dem Entfernen erneut geprüft. Wird eine Datei in der Warteschlange oder während einer Rückfrage ersetzt, bleibt die neue Datei erhalten.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Aktion
     - Methode
   * - Scrollen
     - Mausrad
   * - Schwenken (Pan)
     - Mittlere Maustaste gedrückt halten und ziehen
   * - In Vollansicht wechseln
     - Linksklick auf eine Miniaturansicht
   * - Miniaturansichtgröße ändern
     - Der Regler über den Fotos, ``Ctrl`` + Mausrad oder eine Größe im Menü ``View``
   * - Miniaturansichtdichte
     - ``View`` > ``Thumbnail Density`` > Kompakt / Standard / Locker
   * - Hover-Vorschau-Popup
     - Cursor 500 ms auf einer Miniaturansicht ruhen lassen für eine größere Vorschau; in ``Preferences`` abschalten oder die Verzögerung ändern
   * - Mehrere Bilder auswählen
     - Ein Rechteck darum aufziehen; ``Ctrl``-Klick fügt eine Miniaturansicht hinzu oder entfernt sie,
       ``Shift``-Klick wählt die Reihe ab der zuletzt angeklickten, ``Ctrl + Space`` die fokussierte und
       ``Ctrl + A`` alle
   * - Löschen oder das Menü öffnen
     - ``Delete`` löscht die Auswahl oder, ohne Auswahl, die Miniaturansicht unter dem Zeiger; ein
       Rechtsklick öffnet das Menü der angeklickten Miniaturansicht
   * - Mit der Tastatur zwischen Miniaturansichten wechseln
     - Pfeiltasten bewegen einen Fokusrahmen und scrollen ihn in den sichtbaren Bereich; ``Enter`` öffnet das Bild

Die Markierungen auf einer Miniaturansicht zeigen, was Sie mit dem Bild gemacht haben:

- ein farbiger Streifen mit dem Anfangsbuchstaben der Farbe am linken Rand: das Farbetikett
- Sterne unten links: die Bewertung
- ein Herz oben links: ein Favorit; ein Stern oben rechts: ein Lesezeichen
- ein grünes ✓: ausgewählt (Pick); ein rotes ✕ auf abgedunkeltem Bild: verworfen (Reject)

Die Filterzeile
^^^^^^^^^^^^^^^

.. image:: ../../Description/Images/en/filter.webp
   :alt: Die Miniaturwand, gefiltert auf fünf Sterne; die Bedingung steht als Chip unter dem Suchfeld

Das Feld über den Miniaturansichten filtert den Ordner nach Dateinamen. **More Filters** öffnet weitere
Felder für Tag, Bewertung und Datum; jedes Datumsfeld hat eine Kalenderschaltfläche. Jede aktive
Bedingung erscheint als Chip, den Sie entfernen können, und **Clear filters** entfernt alle auf einmal.
Auch die Bedingungen aus ``Library`` > ``Filter`` stehen hier und wirken mit den übrigen zusammen.

Imervue prüft im Hintergrund, ob Fotos fehlen. Wenn Einträge fehlen, zeigt die Schaltfläche **Missing** ihre Anzahl an. Bei mehr als 3.000 Einträgen erscheint die Schaltfläche ohne Zahl. Dateien mit fehlenden Zugriffsrechten bleiben in der Liste.

Wenn Sie Fotos im geöffneten Ordner mit einem anderen Programm umbenennen, prüft Imervue die Datei-IDs, sofern sie verfügbar sind. So bleiben Bewertungen, Tags und Notizen auch bei gleicher Dateigröße und Änderungszeit dem richtigen Foto zugeordnet. Bleiben mehrere Möglichkeiten, behält Imervue die Daten am alten Pfad. Sind beide IDs unbekannt, genügt eine eindeutige Übereinstimmung bei Größe, Änderungszeit und Dateiendung. Dann kann Imervue eine Ersatzdatei mit einer umbenannten Datei verwechseln.

Kombinieren Sie einen Dateinamen mit einem Zeitraum, um die Suche weiter einzugrenzen. Imervue prüft das Datum nur bei Fotos, die den übrigen Bedingungen entsprechen. Der Datumsfilter bezieht sich auf das Änderungsdatum der Datei. Sobald Imervue erkennt, dass sich ein Foto geändert hat oder wieder verfügbar ist, gilt bei der nächsten Suche das aktuelle Änderungsdatum.

Der Ordnerbaum
^^^^^^^^^^^^^^

Die Bedienelemente über dem Baum sortieren ihn nach Name, Datum, Größe oder Dateityp, und der Pfeil
kehrt die Reihenfolge um. Das Menü daneben hält Ordner am Anfang, gibt dem aktuellen Ordner eine eigene
Reihenfolge oder setzt sie zurück. ``Alt + Up`` wechselt in den übergeordneten Ordner.

Tippen Sie in **Search file tree…**, um Dateien und Ordner nach Namen zu finden; mit
**Include subfolders** wird auch in Ordnern gesucht, die Sie noch nicht geöffnet haben. ``Enter`` oder
ein Doppelklick öffnet einen Treffer, und **Locate in tree** zeigt, wo er im Baum liegt.

Listenmodus (Detailansicht)
^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Ctrl + L``, der Umschalter über den Fotos und ``View`` > ``Browse Mode`` wechseln zwischen dem Raster
und einer Liste mit den Spalten Preview · Label · Rating · Name · Resolution · Size · Type · Modified.
Klicken Sie auf eine Spaltenüberschrift, um danach zu sortieren. Ein Doppelklick auf eine Zeile oder
``Enter`` öffnet das Bild, ``Esc`` führt zurück zur Liste.
Sie können Bewertungen und Farbmarkierungen schon prüfen, während die Vorschaubilder laden.

Die Liste zeigt zuerst die Dateinamen. Sie können direkt ans Ende eines großen Ordners scrollen, während Imervue im Hintergrund nach fehlenden Fotos sucht und Vorschaubilder lädt. Beim Scrollen oder Ordnerwechsel überspringt Imervue ausstehende Vorschaubilder, die nicht mehr sichtbar sind. Imervue behält die zuletzt angezeigten Vorschaubilder im Speicher. Wenn Sie weit zurückscrollen, lädt Imervue manche Vorschaubilder erneut. Die Dateidetails bleiben dabei sichtbar.

Scrollen Sie nach rechts, bis die Vorschaubilder aus dem Blickfeld verschwinden. Dann können Sie Dateigröße und Änderungsdatum prüfen, ohne neue Vorschaubilder zu erstellen. Ist die Spalte für die Auflösung sichtbar, liest Imervue auch die Bildmaße. Scrollen Sie für die Vorschau wieder nach links.

Bei den meisten Fotos ermittelt Imervue die Bildmaße und erstellt das Vorschaubild in einem Durchgang. Beim Sortieren nach Auflösung kann es die Pixeldaten der meisten nicht animierten PNGs überspringen.

Wenn Sie ein Foto wiederherstellen oder in einem anderen Programm überschreiben, aktualisiert Imervue beim Erkennen der Änderung die Miniaturwand und den Filmstreifen. Verspätete Ergebnisse früherer Ladeversuche überschreiben die neue Vorschau nicht mehr.

Beim Weiterblättern prüft Imervue, ob sich das nächste Foto seit dem Vorladen geändert hat. In diesem Fall lädt Imervue es neu. Wenn du eine Bearbeitung anwendest, bricht Imervue das Vorladen der alten Version dieses Fotos ab. Wird die Datei in der Warteschlange ersetzt, prüft Imervue zu Beginn des Ladens, welche Anpassungen für das neue Foto gespeichert sind. Bei Fotos, die du vor dem Laden überspringst, entfällt diese Suche.

Auch bei gleichem Namen, gleicher Größe und gleichem Änderungszeitpunkt kann Imervue das geöffnete Foto und seine Vorschau aktualisieren, wenn das Dateisystem eine andere Datei-ID meldet. Fehlt die ID oder bleibt sie gleich, kann der Austausch unbemerkt bleiben. Wenn du Entf drückst, vergleicht Imervue die Datei mit dem geöffneten Foto oder dem Vorschaubild im Raster oder in der Liste. Erkennt Imervue, dass die Datei ersetzt wurde, bleibt die neue Datei erhalten. Das gilt auch, solange das alte Vorschaubild noch auf seine Aktualisierung wartet.

Nach einem Filterwechsel behalten die weiterhin sichtbaren Fotos ihre Vorschaubilder und ihre Auswahl. Erkennt Imervue eine Umbenennung, bleiben Fokus und Auswahl beim Foto, solange es den Filter erfüllt. Belegt ein anderes Foto den alten Dateinamen, verwirft Imervue die frühere Vorschau und ausstehende Ladevorgänge für diesen Namen.

Klicken Sie auf die Spaltenüberschrift für Auflösung, Dateigröße oder Änderungsdatum, um die gesamte Liste zu sortieren. Für die Auflösung zählt die Gesamtzahl der Pixel. Drei Punkte in der Überschrift zeigen an, dass Imervue die Dateidaten im Hintergrund liest. Sie können weiterblättern oder eine andere Spalte wählen. Fotos ohne Wert für diese Spalte stehen in beiden Sortierrichtungen am Ende. Fotos, die beim Einlesen des Ordners hinzukommen, werden gleich mit einsortiert. Die bereits erfassten Dateidaten bleiben dabei erhalten.

Ein Strich (—) bedeutet, dass Ihr System das Änderungsdatum der Datei nicht anzeigen kann. Imervue kann weiterhin nach dem gespeicherten Zeitstempel sortieren und nach Dateigröße oder Bildmaßen filtern. Datumsfilter lassen dieses Foto aus.

Um dieselben Fotos in einer anderen Reihenfolge zu vergleichen, wählen Sie sie aus und klicken Sie auf eine andere Spaltenüberschrift. Auch bei identischen Dateinamen bleiben die Auswahl und die aktive Zelle bei den jeweiligen Fotos.

Klicken Sie in der Liste mit der rechten Maustaste auf ein Foto, um es zu öffnen oder im Ordner anzuzeigen. Fehlt die Datei, können Sie den neuen Speicherort angeben. Öffnen Sie das Menü per Tastatur, gilt die Aktion für die ausgewählte Zeile mit Fokus. Beim Kopieren der Pfade bleibt die Reihenfolge aller ausgewählten Zeilen erhalten.

Ist die neue Datei bereits in der Liste, bleiben ihre Zeile, Bewertungen und Notizen erhalten. Imervue überspringt mehrdeutige Treffer und wieder aufgetauchte Originale. Schlägt das Aktualisieren der Bibliothek fehl, bleiben die Pfade für einen erneuten Versuch unverändert. Aktivieren Sie beim Scannen des Ordners die pHash-Berechnung, um die Abmessungen und die Daten für die Ähnlichkeitssuche zu aktualisieren.

Klicken Sie in der Miniaturansicht oder der Großansicht mit der rechten Maustaste auf das fehlende Foto und geben Sie den neuen Speicherort an. Die Datei öffnet sich auch dann, wenn der aktuelle Filter sie ausblenden würde. Schlägt das Laden fehl, kehren Sie mit ``Esc`` zurück und stoppen die automatischen Versuche. Im Bereich für Ladeprobleme können Sie es erneut versuchen.

Sie können fehlende Fotos aus der Ansicht entfernen oder im Bereich für Ladeprobleme einzelne Einträge auswählen und entfernen. Dateien, Bewertungen und Notizen bleiben erhalten. Wenn Sie das geöffnete Foto aus der Ansicht entfernen, öffnet Imervue ein benachbartes Foto aus der aktuellen Ergebnisliste. Ist die Ansicht leer, kehren Sie zur Miniaturansicht zurück. Bei neuen Fehlermeldungen bleiben die anderen Fotos im Bereich für Ladeprobleme ausgewählt. Wenn Sie den Speicherort anzeigen oder ein Foto neu verknüpfen, verwendet Imervue die oberste ausgewählte Zeile.

Wenn sich ein Foto nicht öffnen lässt, wählen Sie die Zeile im Bereich **Image load issues** aus und klicken Sie auf **Retry**. Der Fehler bleibt auch bei sichtbarer Vorschau erhalten. Bei mehreren ausgewählten Fotos öffnet Imervue das erste in der Liste, das noch zu den aktuellen Ergebnissen gehört. Die übrigen ausgewählten fehlerhaften Vorschaubilder werden einzeln neu geladen. Zum Löschen vorgemerkte Fotos werden übersprungen.

``Delete`` entfernt die markierten Zeilen und ``Ctrl + Z`` holt sie zurück, und die Tasten für Bewertung (``1`` – ``5``), Favorit (``0``), Culling (``P`` / ``Shift + X`` / ``U``) und Farbe (``F1`` – ``F5``) markieren sie, wie im Grid. Eigene Tastenkürzel haben Vorrang vor den voreingestellten Farbtasten. Eine gehaltene Markierungstaste oder ``Delete`` löst die Aktion nur einmal aus.

Wenn Sie nach Bewertung oder Farbmarkierung sortieren, wechseln die Fotos beim Bearbeiten dieser Werte an ihre neue Position. Nach einem Klick auf einen Stern bleibt das Foto ausgewählt. Ist der automatische Wechsel aktiviert, wählt eine Bewertung per Tastatur das nächste sichtbare Foto der bisherigen Reihenfolge aus.

Wenn Sie eine Löschung in der Liste rückgängig machen, werden die Fotos entsprechend der aktuellen Sortierung eingefügt. Sichtbare Zeilen bleiben ausgewählt und der Cursor bleibt auf demselben Foto, sofern es noch sichtbar ist.

Drücken Sie ``Esc``, um in der Liste zum zuletzt betrachteten Foto zurückzukehren. Das gilt auch bei anderer Sortierung. Verschwindet das Foto durch einen Filter oder eine Aktualisierung des Ordners, folgt der Cursor dem stattdessen geöffneten Foto. Sind bei der Rückkehr mehrere Zeilen ausgewählt, bleibt diese Auswahl bestehen. Wenn Sie während des Sortierens mit ``Esc`` zurückkehren oder die Pfeiltasten verwenden, bleibt das aktuelle Foto danach sichtbar. Wenn Sie selbst scrollen, bleibt die Liste an der gewählten Stelle.

Deep-Zoom-Modus
^^^^^^^^^^^^^^^

Klicken Sie auf eine Miniaturansicht, um das Bild auf der ganzen Leinwand zu öffnen.

.. image:: ../../Description/Images/en/deepzoom.webp
   :alt: Ein an das Fenster angepasstes Bild, darunter der Filmstreifen

Die Panels **Folders** und **Image Info** sowie die Filterzeile klappen zu Symbolschaltflächen neben dem
Dateinamen ein. Ein Klick darauf holt das jeweilige Panel zurück; wenn Sie Deep Zoom verlassen, kehren
alle wieder. Der Filmstreifen am unteren Rand zeigt die benachbarten Bilder, und eine Minimap erscheint,
sobald Sie über das ganze Bild hinaus hineinzoomen.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Aktion
     - Methode
   * - Heran-/Herauszoomen
     - Mausrad oder Touchpad-Pinch
   * - Schwenken
     - Mittlere Maustaste halten, oder mit der linken Taste ziehen, oder auf dem Touchpad mit zwei Fingern scrollen; ``Ctrl``-Ziehen rahmt einen Bereich zum Hineinzoomen ein
   * - Zwischen Fenstergröße und 100 % wechseln
     - Doppelklick auf das Bild
   * - Vorheriges Bild
     - ``Left Arrow`` (oder auf Touchpad nach rechts wischen)
   * - Nächstes Bild
     - ``Right Arrow`` (oder auf Touchpad nach links wischen)
   * - Ordnerübergreifender Sprung
     - ``Ctrl + Shift + Left`` / ``Right`` zum vorherigen/nächsten Geschwisterordner mit Bildern
   * - Verlauf vor / zurück
     - ``Alt + Left`` / ``Alt + Right`` (wie im Browser)
   * - Übergeordneter Ordner
     - ``Alt + Up``
   * - Kontextmenü per Tastatur
     - Die Taste ``Menu`` oder ``Shift + F10``
   * - Zu Bildnummer springen
     - ``Ctrl + G``
   * - Zufälliges Bild
     - ``X``
   * - An Breite anpassen
     - ``W``
   * - An Höhe anpassen
     - ``Shift + W``
   * - Zoom zurücksetzen
     - ``Home``
   * - Zurück zu Miniaturansichten
     - ``Esc``
   * - Vollbild
     - ``F`` (erneut drücken zum Verlassen)
   * - Theatermodus
     - ``Shift + Tab`` blendet Menü / Status / Baum / Tabs aus für ablenkungsfreies Betrachten
   * - OSD-Info-Overlay
     - ``F8`` zeigt Dateiname / Größe / Typ; ``Ctrl + F8`` zeigt ein Debug-HUD (VRAM / Cache / Threads)
   * - Pixel-Ansicht
     - ``Shift + P`` — ab 400 % Zoom wird RGB / HEX unter dem Cursor angezeigt, dazu ein Pixelraster, sobald höchstens 40.000 Bildpixel auf dem Bildschirm sind
   * - Farbmodi
     - ``Shift + M`` wechselt zwischen Normal / Grayscale / Invert / Sepia; die Datei bleibt unverändert

Geteilte Ansicht & Doppelseitenlesen
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Zwei Bilder nebeneinander direkt im Hauptfenster anzeigen, ohne den Vergleichsdialog zu öffnen:

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Aktion
     - Tastenkürzel
   * - Geteilte Ansicht (zwei Bilder)
     - ``Shift + S``
   * - Doppelseite (aktuell + nächstes)
     - ``Shift + D``
   * - Doppelseite, rechts nach links (Manga)
     - ``Ctrl + Shift + D``
   * - Zurück zum vorherigen Modus
     - ``Esc``

Im Doppelseitenmodus bewegen die Pfeiltasten jeweils zwei Bilder weiter. Die RTL-Variante
tauscht die beiden Panels, sodass Seite 1 rechts erscheint.

Multi-Monitor-Fenster
^^^^^^^^^^^^^^^^^^^^^

Drücken Sie ``Ctrl + Shift + M``, um auf Ihrem Zweitbildschirm ein rahmenloses zweites Fenster
zu öffnen, das das aktuell im Hauptbetrachter angezeigte Bild spiegelt. Das Hauptfenster
durchsucht unabhängig weiter — nützlich für Ausstellungen, Dual-Screen-Editier-Workflows oder
Kundenpräsentationen. Drücken Sie ``Ctrl + Shift + M`` erneut zum Schließen, oder ``Esc``
innerhalb des zweiten Fensters.

Bildvergleich
^^^^^^^^^^^^^

Wählen Sie im Miniaturansichten-Modus 2 oder 4 Bilder aus, dann Rechtsklick > ``Compare Images``
(oder wählen Sie sie in der Liste des Dialogs aus).

Der Dialog hat vier Tabs:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Tab
     - Zweck
   * - **Side-by-side**
     - 2 oder 4 Bilder gleichzeitig anzeigen; jedes skaliert automatisch in seinem Bereich.
   * - **Overlay**
     - Zwei Bilder mit Alpha-Schieberegler mischen (0 → nur A, 100 → nur B). Erfordert genau 2 ausgewählte Bilder.
   * - **Difference**
     - Pro-Pixel ``|A − B|``-Visualisierung mit Gain-Schieberegler (0,10× – 20×) zur Verstärkung feiner Unterschiede.
   * - **A | B Split**
     - Vorher-/Nachher-Split-Ansicht mit einem zieh­baren vertikalen Trenner. Trenner ziehen, um zwischen den
       beiden Bildern zu wischen; ideal für Anpassungen am Entwicklungs-Recipe oder zum Vergleichen von Exporten.
       Erfordert genau 2 ausgewählte Bilder.

Wenn die zwei Bilder unterschiedliche Größen haben, wird ``B`` mit Lanczos auf
die Abmessungen von ``A`` neu abgetastet. Sehr große Bilder werden intern auf
2048 px Langseite gedeckelt, damit Overlay / Differenz interaktiv bleiben.

.. seealso::
   Für Inline-Vergleich ohne Öffnen eines Dialogs verwenden Sie **Split View**
   (``Shift + S``) oder **Doppelseitenlesen** (``Shift + D`` / ``Ctrl + Shift + D``),
   beschrieben im Abschnitt Durchsuchen.

Diashow
^^^^^^^

Drücken Sie ``S`` oder Rechtsklick > ``Slideshow``, um eine automatische Diashow zu starten.

- Einstellbares Intervall pro Bild
- Optionaler Fade-Übergang zwischen Bildern (beides wird für die nächste Diashow gemerkt). Auf der Wand gestartet, beginnt sie bei der ausgewählten oder fokussierten Kachel; ``Space`` pausiert und setzt fort, ``Esc`` beendet.

RGB-Histogramm
^^^^^^^^^^^^^^

Drücken Sie ``H`` im Deep-Zoom-Modus, um ein RGB-Histogramm über das Bild zu legen. Erneut drücken zum Ausblenden.

Animations-Wiedergabe
^^^^^^^^^^^^^^^^^^^^^

Beim Öffnen von GIF-, APNG- oder animierten WebP-Dateien wird die Animation automatisch abgespielt. Eine Animation, die dekodiert mehr als
512 MB bräuchte, wird beim Abspielen Bild für Bild dekodiert; das Öffnen friert das
Fenster also nicht ein und füllt nicht den Speicher.
Ein Bild mit 10 ms oder weniger wird wie in Browsern 100 ms lang gezeigt – viele GIFs sind darauf ausgelegt.

Ein mehrseitiges TIFF – ein gescanntes Dokument – wird nicht abgespielt: Es zeigt eine Seite nach der anderen, geblättert mit ``,`` und ``.``, und die Anzeige nennt die Seitenzahl. Bilder, die keine Animation sind, laufen ebenfalls nie ab: die Vorschau, die eine Kamera in ein JPEG einbettet (MPF), die Ebenen einer PSD und das Standardbild eines APNG – das Standbild für Programme ohne APNG-Unterstützung.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Taste
     - Aktion
   * - ``Space``
     - Abspielen / Pause
   * - ``,``
     - Vorheriger Frame
   * - ``.``
     - Nächster Frame
   * - ``]``
     - Beschleunigen
   * - ``[``
     - Verlangsamen

Video-Wiedergabe
^^^^^^^^^^^^^^^^

Ein Video (MP4, MOV, AVI, MKV, WebM, M4V, WMV, FLV, MPG/MPEG), das Sie in der Kachelansicht oder im Dateibaum öffnen, läuft im Viewer mit Ton. Eine Leiste am unteren Rand enthält Play / Pause, eine Suchleiste mit verstrichener und gesamter Zeit, Stumm, Lautstärke, Wiedergabegeschwindigkeit und Wiederholen. Ein Klick ins Bild startet oder pausiert, ein Doppelklick schaltet den Vollbildmodus um, das Mausrad ändert die Lautstärke. Lautstärke, Stumm und Wiederholen bleiben zwischen Sitzungen erhalten. Die Pfeiltasten wechseln weiterhin zur vorherigen oder nächsten Datei, und der Wechsel in einen anderen Tab pausiert das Video. Eine Datei, die das Medien-Backend nicht abspielen kann, behält ihr Vorschaubild und zeigt den Grund an. Der *Video-Edit-Arbeitsbereich (Video-Edit-Tab)* schneidet und exportiert ein Video.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Taste
     - Aktion
   * - ``Space``
     - Play / Pause
   * - ``,``
     - 5 Sekunden zurück
   * - ``.``
     - 5 Sekunden vor
   * - ``]``
     - Schneller (bis 4×)
   * - ``[``
     - Langsamer (bis 0,25×)

Touchpad-Gesten
^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Geste
     - Aktion
   * - Pinch
     - Heran-/Herauszoomen im Deep Zoom (am Pinch-Zentrum verankert)
   * - Horizontales Wischen
     - Vorheriges / nächstes Bild

----

Bilder organisieren
-------------------

Bewertungen und Favoriten
^^^^^^^^^^^^^^^^^^^^^^^^^

Die Tasten bewerten das in Deep Zoom gezeigte Bild. Im Grid bewerten sie die markierten Miniaturen, sonst die mit den Pfeiltasten gewählte, sonst die unter der Maus – dieselben Fotos, die ein Farbetikett oder eine Culling-Markierung nehmen würde. Haben alle schon diese Bewertung, entfernt die Taste sie.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Aktion
     - Taste
   * - Favorit umschalten
     - ``0``
   * - Mit 1 -- 5 Sternen bewerten
     - ``1`` ``2`` ``3`` ``4`` ``5`` (erneut drücken zum Löschen)

Farbetiketten (F1 -- F5)
^^^^^^^^^^^^^^^^^^^^^^^^

Farbkennzeichen, getrennt von der 1 -- 5-Sterne-Bewertung gespeichert. Nützlich für schnelle
Kategorisierung (z. B. rot = Ausschusskandidaten, grün = Auswahl, blau = zu retuschieren).

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Aktion
     - Taste
   * - Rot / Gelb / Grün / Blau / Lila
     - ``F1`` / ``F2`` / ``F3`` / ``F4`` / ``F5`` (gleiche Taste erneut zum Löschen; bei einer
       Auswahl wird nur gelöscht, wenn jedes ausgewählte Bild diese Farbe schon hat)
   * - Stapelanwendung auf Auswahl
     - Mehrere Miniaturansichten auswählen, dann entsprechende F-Taste drücken
   * - Nach Farbe filtern
     - ``Library`` > ``Filter`` > ``By Color Label`` > Farbe / Beliebiges Etikett / Kein Etikett wählen

Die Statusleiste zeigt einen farbigen Chip für das aktuelle Bild. Miniaturansichten zeigen
einen farbigen Streifen am linken Rand. Die **Listenansicht** hat eigene Spalten **Label**
und **Rating**, nach denen sortiert werden kann — Klick in eine Zelle der Sternespalte
setzt die Bewertung, ohne die Liste zu verlassen.

Culling (Pick / Reject)
^^^^^^^^^^^^^^^^^^^^^^^

Drücken Sie ``P``, um das geöffnete Bild oder die ausgewählten Miniaturansichten als Pick zu markieren,
``Shift + X``, um sie zu verwerfen (Reject), und ``U``, um die Markierung zu entfernen. ``Library`` >
``Filter`` > ``By Cull State`` zeigt dann nur die Picks, die Rejects oder die Bilder ohne Markierung.

``Library`` > ``Workflow`` > ``Culling`` kann einen Ordner für Sie vorsortieren. Das Auto-Culling behält
aus jeder Gruppe ähnlicher Bilder das schärfste oder verwirft die unscharfen oder die Bilder geringer
Qualität; eine von Hand gesetzte Markierung ändert es nie. **Delete all rejects** löscht die verworfenen
Dateien endgültig von der Festplatte, nachdem sie aufgelistet wurden.

Fotos, die im Papierkorb auf das Löschen warten, sind von der Auswahl ausgeschlossen. Schließen verwirft eine noch nicht angewandte automatische Auswahl. Nach Bestätigung der endgültigen Löschung schließt sich das Fenster erst nach der Aktualisierung. Filter und Reihenfolge bleiben erhalten. Wird das geöffnete Foto gelöscht, öffnet sich nach Möglichkeit ein anderes sichtbares Foto.

Foto-Workflow
^^^^^^^^^^^^^

``Library`` > ``Workflow`` > ``Photo Workflow`` führt eine Reihe von Fotos in einem einzigen Fenster von
der Suche bis zum Export:

1. Fügen Sie die Ergebnisse von ``Library Search`` hinzu, aus beliebig vielen Ordnern.
2. Vergleichen Sie die markierten Fotos und wählen Sie sie aus oder verwerfen Sie sie. **Pick** hakt ein
   Foto an; **Reject** entfernt das Häkchen und löscht nichts.
3. Wenden Sie eines Ihrer Entwicklungs-Presets auf die angehakten Fotos an.
4. Übergeben Sie sie mit einem Export-Preset an Batch Export.

Ein Filter blendet Fotos nur aus: Angehakte bleiben dabei, und der Zähler nennt, wie viele gerade
ausgeblendet sind. Die Zusammenstellung ist auch nach dem Schließen und erneuten Öffnen des Fensters
noch da, bis Sie **Clear workflow** wählen.

Lesezeichen
^^^^^^^^^^^

Häufig verwendete Bilder als Lesezeichen für schnellen späteren Zugriff speichern.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Aktion
     - Methode
   * - Lesezeichen hinzufügen / entfernen
     - ``B`` im Deep-Zoom-Modus drücken
   * - Lesezeichen verwalten
     - ``Library`` > ``Collections`` > ``Bookmarks``

Tags und Alben
^^^^^^^^^^^^^^

Gruppieren Sie Ihre Bilder mit Tags und Alben. Ein Name mit Schrägstrich, etwa ``trip/day1``, ist ein
Unter-Tag, und es sind dieselben Tags, die *Hierarchische Tags* als Baum zeigt. Der Manager öffnet sich
neben dem Hauptfenster, sodass Sie währenddessen weiter Bilder auswählen können.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Aktion
     - Methode
   * - Manager öffnen
     - ``T`` drücken oder ``Library`` > ``Collections`` > ``Tags & Albums``
   * - Bild taggen
     - In Deep Zoom Rechtsklick > ``Tags``; für ausgewählte Miniaturansichten Rechtsklick >
       ``Batch Operations`` > ``Add to Tag``
   * - Zu Album hinzufügen
     - In Deep Zoom Rechtsklick > ``Albums``; für ausgewählte Miniaturansichten Rechtsklick >
       ``Batch Operations`` > ``Add to Album``
   * - Nach einzelnem Tag / Album filtern
     - ``Library`` > ``Filter`` > ``By Tag`` / ``By Album``
   * - Multi-Tag-Filter (AND / OR)
     - ``Library`` > ``Filter`` > ``Multi-Tag Filter…`` — mehrere Tags oder Alben anhaken, Beliebig (OR) oder Alle (AND) wählen
   * - Aufräumen
     - **Clean Up…** im Manager vergisst die Einträge von Dateien, die nicht mehr existieren, und führt
       Namen zusammen, die sich nur in Groß-/Kleinschreibung unterscheiden (der mit mehr Bildern behält
       seine Schreibweise), nachdem Sie die Anzahlen bestätigt haben. Einen Tag oder ein Album so anzulegen
       oder umzubenennen, dass sich sein Name von einem anderen nur in Groß-/Kleinschreibung oder
       Leerzeichen unterscheidet, wird abgelehnt, ebenso ein Name mit Tabulator oder Zeilenumbruch

Sortieren und Filtern
^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Funktion
     - Menü
   * - Nach Name sortieren (natürliche Reihenfolge: ``img2`` vor ``img10``)
     - ``Library`` > ``Sort`` > ``By Name``
   * - Nach Änderungsdatum sortieren
     - ``Library`` > ``Sort`` > ``By Modified Date``
   * - Nach Erstellungsdatum sortieren
     - ``Library`` > ``Sort`` > ``By Created Date``
   * - Nach Aufnahmedatum sortieren (EXIF-Zeit der Kamera; ohne sie das Änderungsdatum)
     - ``Library`` > ``Sort`` > ``By Date Taken``
   * - Nach Dateigröße sortieren
     - ``Library`` > ``Sort`` > ``By File Size``
   * - Nach Auflösung sortieren
     - ``Library`` > ``Sort`` > ``By Resolution``
   * - Aufsteigend / Absteigend
     - ``Library`` > ``Sort`` > ``Ascending`` / ``Descending``
   * - Nach Erweiterung filtern
     - ``Library`` > ``Filter`` > ``By Extension`` > ``JPEG`` / ``PNG`` / ``RAW`` usw.
   * - Nach Bewertung filtern
     - ``Library`` > ``Filter`` > ``By Rating``
   * - Nach Farbetikett filtern
     - ``Library`` > ``Filter`` > ``By Color Label`` (Alle / Beliebiges Etikett / Kein Etikett / Rot / Gelb / Grün / Blau / Lila)
   * - Erweiterter Filter
     - ``Library`` > ``Filter`` > ``Advanced Filter…`` — Auflösungsbereich, Dateigrößenbereich, Ausrichtung (Querformat / Hochformat / Quadrat), Änderungsdatumbereich
   * - Filter zurücksetzen
     - ``Library`` > ``Filter`` > ``Clear Filter`` — entfernt alle Bedingungen. Die Einträge für Endung, Bewertung, Farbmarkierung, Auswahlstatus und Tag landen als entfernbare Bedingungen in der Filterzeile über den Vorschaubildern und kombinieren sich miteinander und mit einer Namenssuche

Suche
^^^^^

Drücken Sie ``Ctrl + F`` oder ``/`` und tippen Sie ein Stichwort, um Bilder im
aktuellen Ordner per Dateiname zu durchsuchen.

Die Suche verwendet **Fuzzy-Matching** mit Drei-Stufen-Ranking
(Präfix > Teilstring > Teilfolge) und **Teilstring-Hervorhebung** in den
Ergebnissen. ``Enter`` oder Doppelklick springt zu einem Bild.

Um nach **Bildnummer** statt Name zu springen, ``Ctrl + G`` für den
Gehe-zu-Dialog drücken.

----

Dateien verwalten
-----------------

Imervue kümmert sich um alles, was zu einem Foto gehört. Bewertung, Tags, Farbetikett, Notizen und
Sidecar-Dateien gehen mit, wenn Sie es hier umbenennen, verschieben oder löschen.

Kopieren und Einfügen
^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Aktion
     - Methode
   * - Bild in Zwischenablage kopieren
     - ``Ctrl + C`` im Deep-Zoom-Modus
   * - Zwischenablagenbild einfügen
     - ``File`` > ``Paste from Clipboard`` öffnet es im Annotationseditor (nichts wird gespeichert);
       ``Ctrl + V`` speichert es als ``pasted_<timestamp>.png`` im aktuellen Ordner und öffnet es, oder
       öffnet einen in die Zwischenablage kopierten Dateipfad
   * - Zwischenablage automatisch überwachen
     - ``File`` > ``Auto-annotate Clipboard Images`` (umschalten)

.. note::
   Wenn die automatische Überwachung aktiviert ist, öffnet sich der Annotationseditor
   jedes Mal automatisch, wenn ein neues Bild in der Zwischenablage erscheint
   (z. B. aus einem Screenshot-Tool).

Bilder löschen
^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Aktion
     - Methode
   * - Aktuelles Bild löschen
     - ``Delete`` drücken
   * - Ausgewählte Bilder löschen
     - Mehrere auswählen, dann ``Delete`` oder Rechtsklick > ``Delete Selected Images``

Gelöschte Fotos verschwinden sofort aus der Ansicht. ``Ctrl + Z`` macht die letzte Bearbeitung oder vorgemerkte Löschung rückgängig. Bereits wiederhergestellte Fotos und laufende Löschvorgänge werden übersprungen. Die Schaltfläche in der Meldung stellt nur die noch ausstehenden Fotos dieser Löschung wieder her, solange es die letzte widerrufbare Löschung ist.

Die Dateien
wandern in den Papierkorb des Systems, wenn Sie Imervue schließen oder ``File`` >
``Empty Pending Deletions to Recycle Bin`` wählen. Dort wird zuerst angezeigt, wie viele es sind.

Prüfen Sie vor dem Leeren der Löschliste die Dateien. Bei gleichem Namen sehen Sie den vollständigen Pfad. Wählen Sie eine Zeile aus, um den Pfad zu lesen oder zu kopieren. Abbrechen ist voreingestellt. Wenn sich die Einträge ändern, öffnen Sie den Befehl erneut, um die neue Liste zu prüfen.

Vor dem Löschen vergleicht Imervue die vorgemerkten Dateien mit den zuvor erfassten Angaben. Geänderte oder nicht überprüfbare Dateien sowie neue oder bearbeitete Sidecars bleiben erhalten. Prüfen Sie die übersprungenen Pfade, bevor Sie erneut löschen. Ist ein Foto noch zum Löschen vorgemerkt, stellen Sie es zuerst wieder her.

Über **Review** in der Benachrichtigung sehen Sie die Pfade der behaltenen Dateien. Im Papierkorb und beim Schließen des Fensters erscheint die Liste direkt. Prüfen Sie die Dateien auf einer nicht überwachbaren Netzwerkfreigabe erneut und markieren Sie höchstens acht auf einmal zum Löschen.

Wenn der Papierkorb des Systems Dateien nicht aufnehmen kann, prüfen Sie die vollständige Liste. **Keep Them** ist voreingestellt. Mit Enter oder Esc bleiben die Dateien an ihrem Ort. **Delete Forever** löscht alle aufgeführten Einträge endgültig, einschließlich des Inhalts der aufgeführten Ordner.

Wenn Sie die vorgemerkten Löschungen im Menü **File** ausführen, erscheinen behaltene Fotos wieder in der ursprünglichen Reihenfolge im Ordner. Ihr aktueller Filter bleibt wirksam. Löschungen, die Sie währenddessen vornehmen, können Sie weiterhin rückgängig machen.

Unter ``File`` > ``Recycle Bin`` können Sie einzelne Einträge wiederherstellen oder endgültig löschen. Wenn sich ein ausgewählter Eintrag ändert, wird die Liste aktualisiert. Prüfen Sie dann die Pfade und wählen Sie die Einträge erneut aus.

Prüfen Sie die Pfade vor dem endgültigen Löschen. Einträge, die sich nicht löschen lassen, erscheinen wieder in der Liste. Sie können sie wiederherstellen oder es erneut versuchen. Wenn Sie während des Löschens auf Schließen klicken, schließt sich der Dialog nach der Aktualisierung der Liste.

Beim Wiederherstellen und mit ``Ctrl + Z`` bleiben der Filter und das angezeigte Foto erhalten. Auch bei schrittweiser Wiederherstellung gilt die Reihenfolge des Ordners. Wenn Sie Fotos aus einem anderen Ordner wiederherstellen, bleibt der aktuelle Ordner geöffnet.

Speicherkarten, USB-Sticks und Netzlaufwerke haben keinen Papierkorb. Dort gelöschte Dateien bleiben
erhalten, bis Sie Imervue schließen; dann listet Imervue sie auf und fragt, ob sie endgültig gelöscht
werden sollen.

Beim Löschen eines Fotos werden auch die zugehörigen Dateien ``IMG.JPG.xmp`` und ``IMG.JPG.annotations.json`` entfernt. Imervue behält ``IMG.xmp``, wenn eine andere Datei wie etwa das RAW-Foto mit demselben Basisnamen ``IMG.*`` sie noch benötigt oder der Ordner nicht geprüft werden kann. Das gilt auch beim Löschen mehrerer Fotos.

Stapeloperationen
^^^^^^^^^^^^^^^^^

Im Miniaturansichten-Modus mehrere Bilder auswählen, dann Rechtsklick > ``Batch Operations``:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Funktion
     - Beschreibung
   * - Stapel-Umbenennen
     - Umbenennen mit Vorlagen: ``{name}``, ``{n}``, ``{ext}``
   * - Verschieben / Kopieren
     - Bilder in einen anderen Ordner verschieben oder kopieren
   * - Alle drehen
     - Alle ausgewählten Bilder auf einmal drehen
   * - Stapelexport
     - Format konvertieren und in großen Mengen skalieren
   * - GIF / Video erstellen
     - Die Auswahl als GIF oder MP4 animieren (siehe *GIF / Video erstellen*)
   * - Nach Ort taggen
     - Die nächstgelegene Stadt samt Land jedes geotaggten Fotos in seine XMP-Stichwörter aufnehmen
   * - Stichwörter indizieren
     - Die XMP-Stichwörter der Auswahl in die Bibliothek übernehmen
   * - Auto-Culling: unscharf
     - Die unscharfen Fotos als Reject markieren
   * - Auto-Culling: geringe Qualität
     - Das schwächste Viertel der Auswahl (Schärfe, Belichtung, Kontrast) als Reject markieren
   * - Automatisch nach EXIF drehen
     - Von jedem Foto eine aufrecht gedrehte PNG-Kopie als ``<name>_oriented.png`` speichern
   * - Zu PDF / TIFF kombinieren…
     - Die Auswahl in Ansichtsreihenfolge zu einer mehrseitigen PDF- oder TIFF-Datei zusammenfügen
   * - In datierte Ordner importieren…
     - Die Auswahl nach Aufnahmedatum (EXIF, sonst Dateidatum) in ``YYYY/MM``-Ordner kopieren;
       eine dort bereits vorhandene Datei behält ihren Namen, die neue erhält ``_1``
   * - Zu Tag hinzufügen
     - Dasselbe Tag auf alle ausgewählten Bilder anwenden
   * - Zu Album hinzufügen
     - Alle ausgewählten Bilder in ein Album legen

Verschieben oder Kopieren überschreibt nie eine gleichnamige Datei: Sie kommt als
``name_1.ext`` an. Ein in Imervue umbenanntes oder verschobenes Foto —
Stapel-Umbenennen, Token-Stapel-Umbenennen, Ordnerbaum, Verschieben / Kopieren,
Zwei-Fenster-Ansicht, Staging-Ablage, Bild-Organizer — behält Bewertung, Favorit,
Tags, Farbetikett, Titel, Beschreibung, Bibliotheksnotiz und Auswahl-Markierung
(ein umbenannter oder verschobener Ordner die aller Fotos darin). Seine Sidecars
wandern mit: ``IMG.xmp``, ``IMG.JPG.xmp`` und ``IMG.JPG.annotations.json``. Ein
``IMG.xmp``, das das RAW eines RAW-+-JPEG-Paars noch nutzt, wird kopiert statt
verschoben.

Ein Foto, das in einem anderen Programm umbenannt wird, während sein Ordner in
Imervue geöffnet ist, behält dieselben Daten; Daten, die der neue Name schon hatte,
bleiben unverändert.

Rotation und Spiegelung
^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Aktion
     - Tastenkürzel
     - Menü
   * - 90° im Uhrzeigersinn drehen
     - ``R``
     - Rechtsklick > Modify > Im Uhrzeigersinn drehen
   * - 90° gegen Uhrzeigersinn drehen
     - ``Shift + R``
     - Rechtsklick > Modify > Gegen den Uhrzeigersinn drehen
   * - Horizontal spiegeln
     - --
     - Rechtsklick > Modify > Horizontal spiegeln
   * - Vertikal spiegeln
     - --
     - Rechtsklick > Modify > Vertikal spiegeln
   * - Verlustfreie Rotation
     - --
     - Rechtsklick > Verlustfreie Rotation > Verlustfrei im / gegen den Uhrzeigersinn drehen. Nur ein JPEG ist wirklich
       verlustfrei (sein Orientierungs-Tag ändert sich); PNG / BMP / TIFF / WebP /
       GIF werden dekodiert, gedreht und neu gespeichert (ein verlustbehaftetes WebP wird neu kodiert);
       Kamera-RAW, HEIC und Mehrbilddateien werden abgelehnt

Überschriebene Dateien wiederherstellen
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Bevor Imervue ein Foto überschreibt — eine Bearbeitung oder Anmerkungen über dem Original, Metadaten, die an Ort und Stelle entfernt oder geändert werden, eine Drehung, die neu kodiert werden muss —, legt es eine Kopie ab. ``File`` > ``Restore Overwritten Files…`` listet die Kopien, die neueste zuerst, und legt eine zurück; das Foto im aktuellen Zustand wird ebenfalls aufbewahrt, sodass sich eine Wiederherstellung rückgängig machen lässt. Die neuesten 200 Kopien bleiben erhalten, bis zu 2 GB.

Prüfe das Foto vor dem Speichern, wenn die in Modify geöffnete Datei ausgetauscht wurde. Erkennt Imervue den Austausch, bricht es das Überschreiben auch während der Bestätigung ab. Ungespeicherte Anmerkungen gehören zum ursprünglichen Foto. Lege es unter demselben Pfad ab und öffne es vor dem Beenden von Imervue erneut, um die Anmerkungen wiederzusehen.

----

Bilder exportieren
------------------

Einzelexport
^^^^^^^^^^^^

Ein Bild öffnen (Deep Zoom), dann Rechtsklick > ``Export / Save As``.

- Format wählen: PNG, JPEG, WebP, BMP, TIFF; AVIF, wenn Pillow AVIF unterstützt, HEIC und JPEG XL, wenn ``pillow-heif`` / ``pillow-jxl-plugin`` installiert ist
- Qualität anpassen (für verlustbehaftete Formate)
- Metadaten wählen: alle, alle außer dem Standort (Standard) oder keine. Kamera, Objektiv und Aufnahmedatum bleiben erhalten; die Wahl wird gespeichert, und der Batch-Export bietet dieselbe Option
- Geschätzte Dateigröße in der Vorschau
- Speicherort wählen. Der vorgeschlagene Name ist noch frei (``photo_1.png`` neben ``photo.png``); eine vorhandene Datei – vor allem das Foto selbst – wird erst nach Rückfrage ersetzt

Export-Presets
^^^^^^^^^^^^^^

Der Stapelexport (unten) hat eine **Preset**-Liste, die Größe, Format und Qualität für
gängige Ziele einträgt; bei **Custom** legen Sie die Werte selbst fest:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Preset
     - Ausgabe
   * - **Web — 1600 px JPEG**
     - Lange Kante bis 1600 px, JPEG-Qualität 85.
   * - **4K Web — 3840 px JPEG**
     - Lange Kante bis 3840 px, JPEG-Qualität 90.
   * - **Print — 300 DPI PNG**
     - Volle Auflösung, PNG, 300 dpi.
   * - **Instagram — 1080×1080 square**
     - Quadratischer Zuschnitt aus der Mitte, 1080 × 1080, JPEG-Qualität 90.
   * - **Thumbnail — 400 px JPEG**
     - Lange Kante bis 400 px, JPEG-Qualität 80.

Wasserzeichen
^^^^^^^^^^^^^

Der Stapelexport kann außerdem ein Text-Wasserzeichen auf jede exportierte Kopie zeichnen:
den Text, seine Position (eine Ecke oder die Mitte) und seine Deckkraft. Die Originaldateien
werden nie verändert.

Stapelexport
^^^^^^^^^^^^

Mehrere Bilder auswählen, dann Rechtsklick > ``Batch Operations`` > ``Batch Export``.

Der Dialog öffnet sich neben dem Fenster und beginnt mit den ausgewählten Fotos oder, ohne Auswahl, mit
allen Fotos der Ansicht. Ist ein Name schon vergeben, wird eine Nummer angehängt, sodass keine Datei
ersetzt wird. **Run in Background** blendet den Dialog aus, während der Job weiterläuft; danach zeigen
**Open Output Folder** und **Show Failures**, was daraus geworden ist. Die Einstellungen bleiben
gespeichert.

- Einheitliche Formatkonvertierung
- Maximale Breite / Höhe setzen (automatische Seitenverhältnisskalierung)
- Qualitätskontrolle
- Echtzeit-Fortschrittsbalken
- **Render on**: die CPU oder eine dedizierte GPU, wenn das Plugin GPU Develop installiert ist (siehe unten)

GPU-Develop-Plugin
^^^^^^^^^^^^^^^^^^

Das Plugin **GPU Develop** (``Plugins`` > ``Download Plugins``, Kategorie ``plugins``, Name ``gpu_develop``) beschleunigt den Batch-Export optional. ``Plugins`` > ``GPU Develop…`` installiert beim ersten Mal ``wgpu`` und nennt das Gerät. CPU ist Standard; die GPU unter **Render on** ausdrücklich wählen.

- Weißabgleich, Belichtung, Lichter / Schatten, Weiß / Schwarz, Helligkeit, Kontrast, Dynamik, Sättigung und die Tonwertkurve laufen auf der GPU; Drehung, Spiegelungen, der Zuschnitt und alles nach der Tonwertkurve (Split-Toning, LUT, Masken, Tonwerte und der Rest) bleiben auf der CPU
- Verwendet wird nur eine dedizierte GPU, nie eine integrierte GPU oder ein Software-Renderer; unter Windows zuerst über Vulkan, dann über Direct3D 12
- Ein Bild, bei dem die GPU scheitert, wird auf der CPU gerendert, sodass der Export trotzdem abgeschlossen wird
- Farben können um eine Rundungsstufe von denen der CPU abweichen. Ein Rezept mit Threshold oder
  Posterize, bei dem das sichtbar würde, wird auf der CPU gerendert

GIF / Video erstellen
^^^^^^^^^^^^^^^^^^^^^

Mehrere Bilder auswählen, dann Rechtsklick > ``Batch Operations`` > ``Create GIF / Video``.

- GIF- und MP4-Ausgabe; MP4 verwendet das ffmpeg im PATH, sonst das mit der Standardabhängigkeit ``imageio-ffmpeg`` gebündelte
- Per Drag Frames neu anordnen
- Bilder pro Sekunde (FPS) festlegen
- Eigene Abmessungen
- Loop-Option: endlos wiederholen oder, wenn aus, einmal abspielen
- Vorgeschlagen wird ``output.gif`` neben dem ersten Bild, nummeriert (``output_1.gif``), wenn der Name vergeben ist; ein eingetippter, bereits vorhandener Name wird erst nach Rückfrage ersetzt

Web-Galerie
^^^^^^^^^^^

``Tools`` > ``Export`` > ``Web Gallery`` schreibt die ausgewählten Bilder (oder den ganzen
Ordner) als eigenständige Website: ``index.html`` mit Lightbox, JPEG-Miniaturansichten und Kopien
der Originale, sofern Sie **Originale in voller Größe kopieren** nicht abwählen. Seitentitel sowie
Größe und Qualität der Miniaturansichten legen Sie selbst fest. Mit kopierten Originalen braucht
die Seite keinen Server: Öffnen Sie sie direkt von der Festplatte oder legen Sie sie auf einen
beliebigen statischen Host. Ohne sie zeigen die Links zur vollen Größe auf die Bilder auf Ihrer
eigenen Festplatte.

Aktivieren Sie **Kunden-Review**, wenn Sie Feedback zur Galerie einholen möchten. Unter jedem Bild
erscheint ein Kommentarfeld; die Notizen bleiben im Browser des Prüfers, und die Schaltfläche
**Export comments** der Seite speichert sie alle in einer einzigen JSON-Datei.

Druck-Layout
^^^^^^^^^^^^

``Tools`` > ``Export`` > ``Print Layout`` komponiert mehrere Bilder auf einem
mehrseitigen PDF mit konfigurierbarer Seitengröße, Ausrichtung, Raster, Rändern,
Rinne und Schnittmarken. Erfordert ``reportlab``.

----

Bibliotheks- und Metadatenverwaltung
------------------------------------

Imervue führt einen SQLite-gestützten Index unter ``%LOCALAPPDATA%/Imervue/library.db``
(Windows) bzw. ``~/.cache/imervue/library.db`` (POSIX) für ordnerübergreifende Suche,
hierarchische Tags, Smart-Alben, perzeptuelle Hashes, Notizen und Cull-Flags.
Alles unten Befindliche liegt in den Menüs ``Image``, ``Library`` und ``Tools``, sofern nicht anders
vermerkt. Sie ordnen die Werkzeuge in funktionsgruppierte Untermenüs — ``Image``: ``Develop (Non-Destructive)``,
``Effects (Save a Copy)``, ``Retouch & Transform`` und ``Multi-Image``; ``Library``: ``Collections``,
``Sort`` und ``Filter``, danach ``Library & Metadata`` und ``Workflow``; ``Tools``: ``Workspaces``,
``Batch``, ``Views`` und ``Export`` —, sodass jeder Pfad unten als ``<Menü>`` > ``<Untermenü>`` > ``<Werkzeug>`` angezeigt wird.

Bibliothekssuche
^^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Library Search`` ermöglicht das Hinzufügen
eines oder mehrerer **Root-Ordner** zu einem globalen Index, der in einem Hintergrundthread
gecrawlt wird. Sobald ein Root indiziert ist, können Sie ihn nach Dateiname,
Mindestbreite / -höhe und Dateigröße durchsuchen (bis zu 2000 Treffer); ein Doppelklick
auf einen Treffer öffnet ihn. Ein erneuter Scan liest nur Dateien, die seit dem letzten Scan neu sind oder sich geändert
haben, und bei aktiviertem **Compute perceptual hash** auch früher ohne Hash indizierte
Dateien; die gelesenen Dateien werden in mehreren Threads gleichzeitig dekodiert.

Library Search, Find Similar Images und Semantic Search zeigen neben jedem Treffer ein Vorschaubild, das im Hintergrund geladen wird.

Rechtsklick > ``Search by Query…`` filtert den aktuellen Ordner mit einer kompakten Abfragesprache, zum Beispiel ``kw:beach rating:>=4 type:video place:Paris``. ``place:`` nimmt eine Stadt, ein Land oder beides (``Paris``, ``France``, ``Paris, France``); ein Wert mit Leerzeichen steht in doppelten Anführungszeichen (``place:"Rio de Janeiro"``).

Smart-Alben
^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Smart Albums`` speichert Filterregeln
(Erweiterungen, Mindestabmessungen, Farbetiketten, Bewertung, Favoriten, Cull-Status,
hierarchische Tags, Namens-Teilstring) unter einem freundlichen Namen. Erneutes Anwenden
eines Albums filtert den aktiven Ordner nach den gespeicherten Regeln.

Ähnliche-Bilder-Suche
^^^^^^^^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Find Similar Images`` führt einen 64-Bit-DCT-pHash
auf dem aktuellen Deep-Zoom-Bild (oder der ersten ausgewählten Kachel) aus und listet
nahe Treffer aus dem Index, sortiert nach Hamming-Distanz. Stellen Sie
``Max Hamming distance`` ein, um das Netz zu verbreitern oder zu straffen.

Semantische Suche (CLIP)
^^^^^^^^^^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Semantic Search`` ermöglicht das Eintippen einer natürlichsprachigen
Phrase (zum Beispiel *"golden retriever in snow"* oder *"neon street at night"*) und
gibt die Bilder des geöffneten Ordners geordnet zurück. Jedes Bild wird mit einem
CLIP-Vision-/Language-Encoder eingebettet und neben seinem Pfad gespeichert; eine
Textabfrage wird in denselben Vektorraum eingebettet und per Kosinus-Ähnlichkeit verglichen.

Embeddings werden in ``%LOCALAPPDATA%/Imervue/clip_cache.npz`` (Windows) bzw. ``~/.cache/imervue/clip_cache.npz`` (POSIX) als einzelnes kompaktes ``.npz``-Archiv gecacht. Der Dialog durchsucht den geöffneten Ordner: Er bettet nur die Bilder ein, die der Cache noch nicht hat oder die sich seitdem geändert haben (Größe oder Änderungszeit), sodass eine erneute Suche im selben Ordner sofort beginnt; die Ergebnisse stammen nur aus diesem Ordner.

.. note::
   Semantische Suche führt CLIP ViT-B/32 auf ``onnxruntime`` aus, ohne PyTorch. Wenn Sie
   sie zum ersten Mal ohne ``onnxruntime`` öffnen, bietet Imervue an, es zu installieren;
   das Modell (etwa 150 MB, int8-quantisiert) wird dann einmalig in einer festgelegten
   Revision von Hugging Face heruntergeladen und danach aus dem lokalen Cache gelesen. Es
   läuft über CUDA auf einer NVIDIA-GPU, wenn ``onnxruntime`` CUDA unterstützt, sonst auf
   der CPU; eine integrierte GPU wählt es nie. Von einem anderen Modell gecachte Embeddings
   werden neu berechnet.

Auto-Tag
^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Auto-Tag Images`` wendet heuristische Tags
unter ``auto/...`` an (``photo`` / ``document`` / ``screenshot`` / ``graphic`` /
``landscape`` / ``portrait``), abgeleitet aus Farbsättigung, Kanten und Form des Bildes, so wie der
Betrachter es anzeigt. Läuft in einem Worker-Thread mit Live-Fortschrittsbalken.

Sobald die Semantische Suche das CLIP-Modell heruntergeladen hat, vergibt Auto-Tag die
Labels stattdessen per Zero-Shot mit diesem Modell: bis zu drei aus ``photo``,
``document``, ``screenshot``, ``graphic``, ``illustration``, ``portrait``, ``landscape``,
``animal``, ``food`` und ``text``, das ähnlichste zuerst. Ein Bild, das CLIP nicht lesen
kann, erhält die heuristischen Tags, und Auto-Tag startet den Download nie selbst.

Hierarchische Tags
^^^^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Hierarchical Tags`` verwaltet baumstrukturierte
Tags wie ``animal/cat/british``. Wählen Sie ein Tag, um jedes Bild unter diesem Zweig
(Nachfahren inbegriffen) zu sehen. Aktuelle Auswahl mit einem Klick taggen oder enttaggen.
Hierarchische Tags leben im Bibliotheksindex und ergänzen das flache Tag-System im
Rechtsklick-Menü.

Rechtsklick > ``Batch Operations`` > ``Index Keywords`` (bei ausgewählten Miniaturansichten)
übernimmt die XMP-Stichwörter der Auswahl in die Bibliothek. Eine von Lightroom oder
darktable geschriebene Stichwort-Hierarchie (``lr:hierarchicalSubject``,
``Places|Taiwan|Taipei``) wird als Tag-Pfad
``Places/Taiwan/Taipei`` abgelegt; lose Stichwörter ``Places`` / ``Taiwan`` /
``Taipei``, die nur ihre Ebenen wiederholen, kommen nicht noch einmal hinzu.

Zeitleisten-Ansicht
^^^^^^^^^^^^^^^^^^^

``Tools`` > ``Views`` > ``Timeline View`` gruppiert das aktuelle Bildset nach Tag,
Monat oder Jahr (datumsgruppiert). Das Datum stammt aus EXIF ``DateTimeOriginal``,
danach aus ``DateTimeDigitized``, danach aus ``DateTime`` und andernfalls aus der
Datei-Änderungszeit. Doppelklicken Sie auf ein beliebiges Bild, um es in Deep Zoom
zu öffnen.

Kalenderansicht
^^^^^^^^^^^^^^^

``Tools`` > ``Views`` > ``Calendar View`` zeigt ein ``QCalendarWidget``, in
dem Tage hervorgehoben werden, an denen Fotos aufgenommen wurden (EXIF
``DateTimeOriginal`` → ``DateTimeDigitized`` → ``DateTime`` → Datei-mtime).
Auswählen eines Datums listet seine Bilder; Doppelklick öffnet eines im
Hauptbetrachter.

Kartenansicht
^^^^^^^^^^^^^

``Tools`` > ``Views`` > ``Map View`` plottet die geotaggten Bilder des geöffneten
Ordners auf einer interaktiven Leaflet + OpenStreetMap-Karte, mit einer Markierung pro
nächstgelegener Stadt samt der Anzahl der Bilder dort (benötigt
``PySide6.QtWebEngineWidgets``). Ohne WebEngine fällt der Dialog auf eine Liste dieser
Orte mit ihrer Anzahl und ihren Koordinaten zurück, damit das Feature auf minimalen
Installationen verwendbar bleibt.

GPS-Geotag
^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``GPS Geotag`` liest beliebige vorhandene
EXIF-GPS-Tags und lässt Sie neue Dezimalgrad-Koordinaten bearbeiten oder setzen.
Ein JPEG wird ohne Zusatzpaket direkt beschrieben: nur sein EXIF-Block ändert sich, Pixel,
übrige Tags und Vorschaubild bleiben erhalten. WebP wird genauso behandelt; andere Formate lassen sich nicht taggen.

Der **EXIF-Editor** (Schaltfläche ``Edit EXIF`` im Panel Image Info) ändert Beschreibung, Künstler, Copyright, Kamerahersteller / -modell und Kommentar. Ein JPEG oder WebP braucht kein Zusatzpaket, und nur sein EXIF-Block wird neu geschrieben; andere Formate zeigen an, warum sie nicht bearbeitbar sind. **Describe** neben der Beschreibung bittet ein Vision-Modell auf Ihrem eigenen Computer um einen Alternativtext aus einem Satz und setzt ihn ins Feld, wo Sie ihn bearbeiten können, bevor Sie auf **Save** klicken: Dafür muss `Ollama <https://ollama.com>`__ auf ``localhost:11434`` mit einem Vision-Modell laufen (``ollama pull llava``); antwortet keines, meldet der Dialog das und lässt das Feld unverändert. Das Bild wird nur an diesen lokalen Server gesendet.

Bildbezogene Notizen
^^^^^^^^^^^^^^^^^^^^

Das Panel Image Info hat für das geöffnete Bild ein Feld **Notes** (Notizen). Was Sie eintippen, wird
laufend gespeichert und geht mit, wenn Sie das Bild in Imervue umbenennen oder verschieben.

Metadaten-Export
^^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Export Metadata (CSV / JSON)`` schreibt eine
Zeile pro Bild in der aktuellen Ansicht mit EXIF, Abmessungen, Farbetikett, Bewertung,
Favorit, hierarchischen Tags, Cull-Status und Notizen. Nützlich, um Cull-Entscheidungen
in eine Tabelle oder einen externen Workflow einzuspeisen.

XMP-Sidecars
^^^^^^^^^^^^

Imervue kann Adobe-XMP-Sidecar-Dateien (``photo.jpg`` ↔ ``photo.xmp``) lesen und
schreiben, sodass Bewertungen, Titel, Beschreibungen, Stichwörter und Farbetiketten
mit Adobe Bridge und anderen XMP-fähigen Foto-Managern sauber hin- und herwandern.

Beim Speichern wird in eine vorhandene Sidecar-Datei eingefügt: nur diese Felder ändern sich, dort gespeicherte Entwicklungseinstellungen, Zuschnitt und Verlauf eines RAW-Entwicklers bleiben erhalten, und eine nicht lesbare Sidecar-Datei wird nie überschrieben.

Neben ``photo.xmp`` (Lightroom, Bridge) wird auch die von darktable und digiKam
geschriebene ``photo.jpg.xmp`` gelesen und aktualisiert, wenn sie die einzige
Sidecar-Datei ist. Farbetiketten werden in Lightrooms Wörtern (``Red`` … ``Purple``)
und in Bridges (``Select``, ``Second``, ``Approved``, ``Review``, ``To Do``)
verstanden. Eine neue oder geänderte Farbe wird so exportiert, wie Lightroom sie
schreibt; eine Sidecar-Datei, die für dieselbe Farbe bereits Bridges Wort enthält,
behält dieses Wort. Ein Etikett ohne Farbe (ein eigenes) bleibt in der
Sidecar-Datei stehen.

Ein abgelehntes Foto — ``xmp:Rating`` -1 in Lightroom, Bridge und darktable —
wird als Culling-**Reject** ohne Sterne importiert, und ein Reject wird als -1
exportiert. Eine nicht abgelehnte Sidecar-Datei hebt ein Reject auf; ein Pick
bleibt unberührt.

Eine Datei ohne Sidecar wird aus dem gelesen — und importiert —, was sie selbst
einbettet: ihrem XMP-Paket (JPEG, PNG, WebP, TIFF, CR3, RW2, RWL, ORF, RAF), dann ihrem EXIF-``Rating`` /
``RatingPercent``. Dort speichert Lightroom Bewertung und Stichwörter eines JPEG,
und dort legen der Windows-Explorer und manche Kameras ihre Sterne ab. Eine
vorhandene Sidecar-Datei hat Vorrang.

``Library`` > ``Library & Metadata`` > ``XMP Sidecars`` hat zwei Schaltflächen, die für jedes
Bild in der aktuellen Ansicht gelten:

- **Export sidecars** — schreibt Bewertung / Titel / Beschreibung / Stichwörter /
  Farbetikett jedes Bildes in seinen Sidecar.
- **Import sidecars** — liest sie zurück in Imervues eigene Datensätze.

Exportiert wird die Bewertung, die die Sterne im Panel Image Info zeigen.

Token-Stapel-Umbenennen
^^^^^^^^^^^^^^^^^^^^^^^

``Tools`` > ``Batch`` > ``Token Batch Rename`` öffnet eine Live-Vorschau-Tabelle,
in der Sie eine Vorlage wie ``{date:yyyymmdd}_{camera}_{counter:04}{ext}`` eingeben
und genau sehen, wozu jede Datei umbenannt wird. Konflikte werden hervorgehoben, damit
nichts überschrieben wird. Unterstützte Token: ``{name} {ext} {counter[:NN]}
{date[:fmt]} {width} {height} {wxh} {size_kb} {camera} {year} {month} {day}
{hour} {minute}``. Ein neuer Name, den gerade eine andere ausgewählte
Datei trägt, ist kein Konflikt: Neunummerieren (``002`` → ``003``, während ``003`` →
``004``) oder das Tauschen zweier Namen benennt die ganze Auswahl um. Batch Rename
verhält sich genauso.

Staging-Tray
^^^^^^^^^^^^

``Library`` > ``Workflow`` > ``Staging Tray`` ist ein ordnerübergreifender Korb.
Beliebige Kacheln zur Schale hinzufügen (die Liste überlebt Neustarts), dann den
gesamten Inhalt der Schale in einen Zielordner mit einem Klick verschieben oder
kopieren. Nützlich, um Picks aus vielen Shoots vor dem Export zu sammeln.

Dual-Pane-Dateimanager
^^^^^^^^^^^^^^^^^^^^^^

``Library`` > ``Workflow`` > ``Dual-Pane File Manager`` öffnet eine Zwei-Baum-
Dual-Pane-Ansicht. Wählen Sie in jedem Pane einen Ordner und verschieben / kopieren
Sie die Auswahl dazwischen, ohne Imervue zu verlassen.

Drag-out zu externen Apps
^^^^^^^^^^^^^^^^^^^^^^^^^

Drücken und ziehen Sie von einer **ausgewählten** Kachel, um die Datei in Explorer,
Chrome, Discord oder jede App zu droppen, die Datei-URLs akzeptiert. Die Drag-Vorschau
ist die Kachel-Miniaturansicht.

----

Bilder bearbeiten (Modify-Tab)
------------------------------

Öffnen Sie ein Bild und wechseln Sie zum Tab **Modify**, oder drücken Sie ``E``, um direkt zu dessen
Seite Annotate zu gelangen. Sie können auch ein Foto auf den Tab ziehen. Mit ``Left Arrow`` und
``Right Arrow`` wechseln Sie zum vorherigen und nächsten Bild, ohne den Editor zu verlassen.

.. image:: ../../Description/Images/en/modify.webp
   :alt: Der Modify-Tab: links die Werkzeuge, in der Mitte das Foto, rechts die Anpassungen

Links liegt das Panel **Tools**. Das Panel **Adjustments** rechts enthält die Schaltflächen zum
Speichern und zwei Seiten: **Develop** für Licht und Farbe, **Annotate** für die Zeichenwerkzeuge.

Entwicklungsregler
^^^^^^^^^^^^^^^^^^

Die ersten vier Regler sind immer zu sehen; **Advanced adjustments** klappt die übrigen auf. Ein Regler
füllt sich von der Mitte aus; einer ohne Füllung ist also unverändert. Ein Doppelklick setzt einen
Regler auf 0 zurück.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Schieberegler
     - Funktion
   * - Belichtung
     - Gesamthelligkeit anpassen
   * - Helligkeit
     - Helle und dunkle Bereiche feinabstimmen
   * - Kontrast
     - Unterschied zwischen hell und dunkel anpassen
   * - Sättigung
     - Farbintensität anpassen
   * - Weißabgleich — Temperatur
     - Warm- / Kalttonverschiebung (blau → gelb); nützlich für Mischlicht oder Innenaufnahmen
   * - Weißabgleich — Tönung
     - Magenta- / Grünverschiebung; korrigiert Leuchtstoffstiche
   * - Lichter
     - Ausgefressene Lichter retten oder helle Bereiche weiter pushen
   * - Schatten
     - Details in dunklen Tonbereichen anheben oder stauchen
   * - Weiß
     - Nach rechts die hellsten Töne bis zum Weiß strecken; nach links Weiß zu einem Grau abdunkeln
   * - Schwarz
     - Nach links die dunkelsten Töne bis zum Schwarz drücken; nach rechts Schwarz zu einem blassen Grau anheben
   * - Dynamik (Vibrance)
     - Sättigungsbewusste Verstärkung — schützt Hauttöne und bereits gesättigte Farben

Anpassungen sind **nicht-destruktiv**. Sie werden als Rezept zum Bild gespeichert und angewendet, sobald
es angezeigt oder exportiert wird; Sie können sie also jederzeit ändern, auch nach einem Neustart.
Halten Sie ``\`` auf der Leinwand gedrückt, um das Foto ohne sie zu sehen.

**Apply Crop** legt den Zuschnitt nur im Rezept ab und funktioniert daher auch bei Kamera-RAW und HEIC.
Ein zweiter Zuschnitt verengt den ersten; ``Ctrl + Z`` oder **Reset** holt den Rest zurück.

Speichern und rückgängig machen
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Schaltfläche
     - Funktion
   * - **Save copy…** (``Ctrl + Shift + S``)
     - Schreibt das Bild mit Entwicklung und Anmerkungen in eine neue Datei. Das Original bleibt
       unberührt
   * - **Overwrite original** (``Ctrl + S``)
     - Schreibt das Ergebnis über die Datei und behält ihre EXIF- und XMP-Daten und ihre Auflösung.
       Vorher fragt Imervue nach; ein Häkchen bei **Don't ask again** erspart die Frage. Kamera-RAW,
       HEIC sowie animierte und mehrseitige Dateien werden nie überschrieben; das Ergebnis kommt in
       eine neue Datei
   * - **Undo** / **Redo** (``Ctrl + Z`` / ``Ctrl + Y``)
     - Geht Striche und Anpassungen zurück und wieder vor, in der Reihenfolge, in der Sie sie gemacht
       haben
   * - **Reset**
     - Setzt alle Anpassungen zurück

Nicht gespeicherte Anmerkungen bleiben bei ihrem Bild, wenn Sie zu einem anderen wechseln. Die frühere
Fassung einer überschriebenen Datei lässt sich zurückholen, siehe
*Überschriebene Dateien wiederherstellen*.

Werkzeuge, die eine Kopie speichern
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Die Werkzeuge unter ``Image`` > ``Effects (Save a Copy)`` und ``Retouch & Transform`` schreiben ihr
Ergebnis neben das Original, unter einem neuen Namen wie ``photo_clahe.png``; das nächste heißt dann
``photo_clahe_1.png``. Die Kopie behält Kamera, Aufnahmedatum, Standort und Auflösung. Der Hinweis, der
danach erscheint, hat eine Schaltfläche **Open**. Jedes Werkzeug öffnet sich mit den Einstellungen, die
Sie zuletzt verwendet haben.

Panel Tools
^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Werkzeug
     - Beschreibung
   * - Auswahl
     - Vorhandene Anmerkungen auswählen; ziehen zum Verschieben
   * - Rechteck
     - Rechtecke zeichnen
   * - Ellipse
     - Ellipsen oder Kreise zeichnen
   * - Linie
     - Gerade Linien zeichnen
   * - Pfeil
     - Pfeile zeichnen
   * - Freihand
     - Freie Form zeichnen
   * - Text
     - Text zum Bild hinzufügen
   * - Mosaik
     - Ausgewählte Region pixeln
   * - Weichzeichnen
     - Gauß-Weichzeichnung auf ausgewählte Region
   * - Zuschneiden
     - Den Bereich aufziehen, der bleiben soll, dann auf **Apply Crop** klicken
   * - Drehen / Spiegeln
     - Das Bild um 90° drehen oder spiegeln

Brush-Typen (Seite Annotate)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Brush
     - Effekt
   * - Stift
     - Standard-dünne Linie, der gebräuchlichste Brush
   * - Marker
     - Dickere, halbtransparente Striche
   * - Bleistift
     - Dünne, leicht verblasste Linie
   * - Textmarker
     - Breit und stark transparent, wie ein echter Textmarker
   * - Spray
     - Verstreuter Punkt-Effekt
   * - Kalligrafie
     - Strichstärke variiert mit der Richtung
   * - Aquarell
     - Weicher, verblendeter Nasskanten-Effekt
   * - Kohle
     - Rauer, strukturierter Strich
   * - Wachsmalstift
     - Wachsige, kreideartige Textur

Zeichnungseigenschaften (Seite Annotate)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Eigenschaft
     - Beschreibung
   * - Farbe
     - Auf den Farbtupfer klicken, um eine Zeichenfarbe auszuwählen
   * - Strichbreite
     - Schieberegler ziehen, um die Liniendicke anzupassen (1 -- 40)
   * - Deckkraft
     - Transparenz anpassen (0 % -- 100 %)
   * - Schrift
     - Schriftart für das Textwerkzeug wählen
   * - Schriftgröße
     - Textgröße anpassen (6 -- 200 px)

Ein Bild an Paint übergeben
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``File`` > ``Open Current Image in Paint`` öffnet das Bild als neues Paint-Dokument. Sie wählen zwischen
dem Original und der entwickelten Fassung und legen fest, ob die Anmerkungen mitkommen. Dokumente, die
in Paint schon geöffnet sind, bleiben unverändert.

----

Erweiterte Entwicklung und Compositing
--------------------------------------

Tonwertkurve
^^^^^^^^^^^^

``Image`` > ``Develop (Non-Destructive)`` > ``Tone Curve`` öffnet einen
Kurveneditor mit ziehbaren Punkten und vier Kanälen (RGB, R, G, B). Linksklick auf
eine leere Leinwand fügt einen Punkt hinzu; ziehen zum Verschieben; Rechtsklick zum
Löschen. Punkte werden mit einem monotonen kubischen Spline interpoliert und im
Recipe des Bildes gespeichert, sodass die Kurve zur Renderzeit nicht-destruktiv
angewendet wird.

.cube-LUT anwenden
^^^^^^^^^^^^^^^^^^

``Image`` > ``Develop (Non-Destructive)`` > ``Apply .cube LUT`` lässt Sie eine beliebige
Adobe-``.cube``-Datei wählen (3D bis 65³, 1D bis 65.536 Punkte). ``LUT_1D_INPUT_RANGE`` /
``LUT_3D_INPUT_RANGE`` von DaVinci Resolve legt den Eingabebereich genauso fest wie ``DOMAIN_MIN`` /
``DOMAIN_MAX``. Der Intensitätsregler mischt das Ergebnis mit dem Original. Die LUT und ihre Intensität
werden im Rezept gespeichert.

Split-Toning
^^^^^^^^^^^^

``Image`` > ``Develop (Non-Destructive)`` > ``Split Toning`` gibt Schatten und Lichtern eigene Farbtöne,
mit getrennter Sättigung je Bereich und einem Balance-Drehpunkt. Die Einstellung wird im Rezept
gespeichert und nach der Tonwertkurve angewendet.

Lokale Anpassungsmasken
^^^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Develop (Non-Destructive)`` > ``Local Adjustment Masks`` legt Pinsel-, Radial- oder
Linearverlaufsmasken über das Bild. Jede Maske hat eigene Korrekturen für Belichtung, Helligkeit,
Kontrast, Sättigung, Temperatur und Tönung sowie einen Regler für eine weiche Kante. Die Masken werden
im Rezept gespeichert, die Datei bleibt also unberührt.

Soft-Proof
^^^^^^^^^^

``Image`` > ``Develop (Non-Destructive)`` > ``Soft Proof`` lädt ein ICC-Profil,
konvertiert das Bild durch es hindurch und zurück und hebt in Magenta die Pixel hervor,
die bei diesem Round-Trip beschnitten wurden — eine schnelle Außer-Gamut-Prüfung vor
dem Druck.

Virtuelle Kopien
^^^^^^^^^^^^^^^^

``Library`` > ``Workflow`` > ``Virtual Copies`` gibt jedem Bild benannte Recipe-
Snapshots. Schnappen Sie die aktuelle Bearbeitung, experimentieren Sie weiter, und
wechseln Sie später zu einer früheren Variante zurück. Varianten sitzen neben dem
Master-Recipe im Recipe-Store und überleben das Zurücksetzen des Masters auf Identität.

Healing-Brush
^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Healing Brush`` zeigt das aktuelle
Bild an das Fenster angepasst: das Mausrad zoomt um den Zeiger, Mitteltaste- oder
Leertaste-Ziehen verschiebt, ein Doppelklick passt es wieder ein (der Clone Stamp ebenso). Linksklick fügt einen runden Spot hinzu;
Rechtsklick auf einen existierenden Spot entfernt ihn; der Radius-Schieberegler
setzt die Größe neuer Spots. Beim Anwenden füllt OpenCV-Inpainting (Telea für
Geschwindigkeit, Navier-Stokes für weicheres Verblenden) jede maskierte Region
aus umliegenden Pixeln und das Ergebnis wird in eine neue Datei gespeichert.

Klonstempel
^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Clone Stamp`` kopiert ein federngefedertes
Quell-Patch auf ein Ziel — das Hartkanten-Pendant zum Healing-Brush. Shift+Klick legt
die Quelle fest, ein normaler Klick stempelt, Rechtsklick macht rückgängig. Das
Ergebnis wird in eine neue Datei geschrieben, sodass das Original intakt bleibt.

Zuschneiden / Begradigen
^^^^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Crop / Straighten`` kombiniert ein
normalisiertes (0..1) Zuschnitt-Rechteck mit einem Begradigungs-Winkel von bis zu ±15°.
Die Ausgabe wird auf das größte innere Rechteck zugeschnitten, sodass gedrehte Fotos
keine schwarzen Ecken haben.

Automatisches Begradigen
^^^^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Auto-Straighten`` erkennt den dominanten
Horizont oder vertikale Linien per Hough-Liniendetektion und schlägt eine Rotation
vor. Ein Klick wendet die Begradigung an; Sie können den Winkel zuvor anpassen, falls
die Auto-Detektion die falsche Referenz wählt.

Objektivkorrektur
^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Lens Correction`` stellt vier reine
Numpy-Schieberegler bereit: radiale Verzerrung ``k1`` (Tonne / Kissen),
Vignetten-Anhebung und kanalweise chromatische Aberrations-Radialskalierung für
Rot und Blau. Das korrigierte Bild, so groß wie das Original, wird als neue Datei
gespeichert.

Rauschreduktion / Schärfen
^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Noise Reduction / Sharpening`` wendet
eine bilaterale (kantenwahrende) Rauschreduktion gefolgt von einem Unsharp-Mask-Schärfen
an. "Nur Luminanz" lässt Farbrauschen intakt, glättet aber Körnung ohne
Chroma-Kanten zu verschmieren.

Himmel / Hintergrund
^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Sky / Background`` ersetzt erkannten Himmel
durch einen Gradient oder entfernt den Hintergrund nach transparent / weiß. Wenn ``rembg``
(U²-Net) installiert ist, kommt die Vordergrundmaske aus dem Segmentierungsnetzwerk;
andernfalls wird die heuristische HSV-Regel verwendet.

Gesichtserkennung
^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Face Detection`` sucht im aktuellen Bild mit OpenCVs
Haar-Cascade für Frontalgesichter und zeichnet jeden Fund als Rechteck ein. Doppelklicken Sie auf eine
Zeile der Liste, um den Namen einer Person einzugeben; **Save** speichert die Namen im Rezept. Gefunden
werden Gesichter, die in die Kamera schauen; wer darauf zu sehen ist, erkennt die Funktion nicht.
Benötigt OpenCV 4 (``pip install "opencv-python<5"``): OpenCV 5 enthält die Haar-Cascades nicht mehr,
und der Dialog weist dann darauf hin, statt zu suchen.

HDR-Merge
^^^^^^^^^

``Image`` > ``Multi-Image`` > ``HDR Merge`` kombiniert zwei oder mehr
belichtungsgereihte Aufnahmen über OpenCVs Mertens-Belichtungsfusion zu einem
einzigen Bild. Die optionale "Align exposures"-Checkbox führt zuerst
``cv2.AlignMTB`` aus, um leichtes Verwackeln auszugleichen. Die Ausgabe wird in
eine vom Benutzer gewählte Datei gespeichert — keines der Quellbilder wird berührt.

Panorama-Stitching
^^^^^^^^^^^^^^^^^^

``Image`` > ``Multi-Image`` > ``Panorama Stitch`` umhüllt die High-Level-
``Stitcher``-API von OpenCV. Wählen Sie **Panorama**-Modus für Landschaften /
Stadtansichten oder **Scans**-Modus für flache Dokumente und Kunstwerke. Schwarze
Kanten, die durch das Warp entstehen, können automatisch zugeschnitten werden.

Focus-Stacking
^^^^^^^^^^^^^^

``Image`` > ``Multi-Image`` > ``Focus Stacking`` verschmilzt mehrere Aufnahmen,
die bei unterschiedlichen Fokusabständen aufgenommen wurden. Für jedes Pixel wählt
der Algorithmus den Eingaberahmen mit der höchsten lokalen Schärfe (Laplacian-Varianz)
und glättet dann die Auswahlmaske mit einer Gauß-Überblendung, um Nähte zu vermeiden.
ECC-Ausrichtung ist standardmäßig aktiv für leichte Handheld-Versätze.

Tonwert- und Kreativeffekte
^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Effects (Save a Copy)`` bündelt eine Reihe von Einmal-Effekten,
die angewendet und gleich gespeichert werden. Jeder ist ein schlanker Schieberegler-Dialog
über einer reinen NumPy-Transformation (Frame & Caption zeichnet mit Pillow; dieselbe
Logik steht auch als MCP-Werkzeug bereit):

``Velvia``, ``Emboss``, ``Kaleidoscope``, ``Polar Coordinates``, ``Frosted Glass``, ``Graduated Density``, ``Defringe``, ``Film Negative``, ``Filmic Tone Map``, ``Tone Equalizer`` und ``Detail Equalizer`` zeigen oben im Dialog eine Live-Vorschau des Fotos, die kurz nach jeder Änderung mit demselben Effekt neu gezeichnet wird, den Apply & Save ausführt. Ihre Zeile **Save to** zeigt den Namen der Kopie und lässt einen anderen Ort oder Namen wählen. Sind mehrere Miniaturen ausgewählt, bietet die Liste **Apply to** **The N selected photos** an: dieselben Einstellungen laufen im Hintergrund über jedes Foto, mit einer Kopie daneben; ein fehlschlagendes Foto wird gemeldet, die übrigen laufen weiter.

- **Graduated Density** — ein linearer Neutraldichte-Gradient, festgelegt über Winkel,
  Härte und Versatz, optional eingefärbt; dunkelt Himmel oder Vordergrund ohne
  manuelle Maske ab.
- **Tone Equalizer** — eigene Belichtung pro Luminanzzone (je ein Schieberegler von
  Schwarz bis Weiß) über einer geglätteten Maske, sodass die Anpassung den Tonwerten
  der Szene folgt.
- **Detail Equalizer** — ein Verstärkungsregler pro Frequenzband (feine Textur →
  grober Kontrast), die mehrskalige Alternative zu einem einzelnen Klarheitsregler.
- **Filmic Tone Map** — ein sanftes Abrollen der Lichter nach Reinhard oder Hable mit
  Kontrast um einen Drehpunkt und Sättigungswiederherstellung, für kontrastreiche
  Einzelbelichtungen.
- **Velvia** — eine luminanzgewichtete Sättigungsanhebung, die gedämpfte Farben
  verstärkt und bereits gesättigte Farben sowie die Schatten schont.
- **Film Negative** — ein gescanntes Farbnegativ umkehren und dabei die automatisch
  geschätzte orange Filmbasis herausrechnen, mit einem Schieberegler für das
  Ausgabe-Gamma.
- **Defringe** — violette / grüne Farbsäume durch chromatische Aberration entlang
  kontrastreicher Kanten entsättigen; flächige Farben bleiben unberührt.
- **Emboss** — ein Relief mit gerichtetem Licht aus dem Luminanz-Höhenfeld
  (Azimut / Elevation / Tiefe + Graustufen-Schalter).
- **Polar Coordinates** — das Bild zu einer Scheibe aufwickeln oder abwickeln (der
  Tiny-Planet- bzw. Polarinversions-Look).
- **Kaleidoscope** — einen Winkelsektor zu ``n``-facher Symmetrie spiegeln.
- **Frosted Glass** — eine deterministische, über einen Seed reproduzierbare lokale
  Pixelstreuung.
- **Frame & Caption** — ein Passepartout-Rand in beliebiger Farbe, ein optionaler
  breiterer unterer Streifen im Polaroid-Stil und eine darin eingebrannte
  Bildunterschrift in eigener Farbe.

----

Paint-Arbeitsbereich (Paint-Tab)
--------------------------------

**Paint** ist ein Mal-Arbeitsbereich mit Layern, Brushes, Comic-Werkzeugen und Frame-Animation. Jede
Zeichnung öffnet sich in einem eigenen Tab und behält ihren eigenen Rückgängig-Verlauf; beim ersten
Besuch erscheint eine leere Leinwand.

.. image:: ../../Description/Images/en/paint.webp
   :alt: Der Paint-Tab: links die Werkzeugpalette, daneben die Leinwand und die Panels Color, Brush, Layers und History

Die Werkzeuge liegen links, die Optionen des aktuellen Werkzeugs über der Leinwand und die Panels
rechts. Ziehen Sie den Griff oben an der Werkzeugpalette, um sie an einem anderen Rand anzudocken oder
frei schweben zu lassen.

Das Menü ``Window`` blendet die vierzehn Panels ein und aus. Vier sind anfangs geöffnet: Color, Brush,
Layers und History.

- **Drawing** — Farbe, Brush, Bucket, Swatches
- **Canvas** — Layers, Navigator, Verlauf, Pages, Animation, Histogramm
- **Library** — Materialien, Stamps, Pose, Referenz

Praktische Tasten beim Zeichnen: ``Tab`` blendet alle Panels aus, ``,`` / ``.`` wechseln die Brush-Art,
``0–9`` setzen die Deckkraft in Schritten von 10 %, ``Alt+[`` / ``Alt+]`` wechseln den aktiven Layer,
und ein Rechtsklick auf die Leinwand öffnet ein kurzes Menü. Alle übrigen stehen unter
*Tastenkürzel-Referenz*.

Werkzeugpalette (linke Leiste)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - Werkzeug
     - Tastenkürzel
     - Zweck
   * - Brush
     - ``B``
     - Mit dem aktiven Brush-Typ malen
   * - Radierer
     - ``E``
     - Aktiven Layer alphabasiert löschen
   * - Füllen (Eimer)
     - ``G``
     - Flutfüllen mit Toleranz / zusammenhängend / alle Layer abtasten. Im
       Bucket-Dock füllt **Auto-fill closed regions** jeden
       geschlossenen Bereich der Linienzeichnung (des Referenz-Layers, sonst
       des aktiven) mit der Vordergrundfarbe; **Base colours on a new layer**
       gibt jedem Bereich eine eigene flache Farbe — die Swatches-Farben,
       sofern das Dock welche zeigt — auf einem neuen Layer unter der
       Linienzeichnung und lässt die Linien und den Raum um die Zeichnung
       leer. Dunkle Linien auf weißem Papier funktionieren ebenso gut wie
       Linien auf Transparenz
   * - Pipette
     - ``I``
     - Vordergrundfarbe von der Leinwand aufnehmen
   * - Verschieben
     - ``V``
     - Aktiven Layer oder Auswahl verschieben
   * - Rechteck / Lasso / Zauberstab / Schnellauswahl
     - ``M`` / ``L`` / ``W``
     - Auswahlwerkzeuge mit Modi Ersetzen / Hinzufügen / Subtrahieren / Schnitt;
       beim Lasso rastet **Magnetic** in der Optionsleiste den Umriss beim
       Loslassen an der stärksten Kante des Layers innerhalb von 10 px ein
   * - Text
     - ``T``
     - Klick öffnet den Dialog **Add Text** (Schrift / Größe / Farbe / Fett /
       Kursiv); der Text kommt auf eine eigene Ebene, die Layer > Edit Text… wieder öffnet, um
       Wörter oder Aussehen zu ändern (Malen darauf macht sie zu reinen Pixeln)
   * - Gradient
     - ``U``
     - Linear- / Radial- / Winkel- / Diamantgradientfüllung, von der Vordergrund-
       zur Hintergrundfarbe oder entlang eines gespeicherten Verlaufs mit mehreren
       Farbstopps, gewählt unter **Colours** in der Optionsleiste; **Edit…**
       daneben legt diese Verläufe an, ändert und löscht sie (Name, Farbstopps mit
       Position und Deckkraft); sie bleiben zwischen Sitzungen erhalten
   * - Weichzeichnen / Verschmieren
     - ``R`` (Verschmieren)
     - Lokale Pixelmanipulation
   * - Dodge / Burn / Sponge
     -
     - Dunkelkammer-Toning, gewichtet durch den Brush — Dodge hellt die Mitteltöne
       auf und Burn dunkelt sie ab, Sponge entsättigt; keine Optionen
   * - Pen (Bezier)
     - ``P``
     - Vektorpfad mit Anker- / Griff-Bearbeitung; **Smooth** in der
       Optionsleiste legt statt gerader Linien eine einzige glatte Kurve durch
       alle angeklickten Punkte
   * - Klonstempel
     - ``S``
     - Alt+Klick legt die Quelle fest, dann ziehen, um mit Größe / Härte /
       Deckkraft des Brushs zu stempeln
   * - Sprechblase
     - ``Ctrl + B``
     - Rahmen aufziehen, um einen Comic-/Manga-Ballon zu zeichnen (ohne Schwanz)
   * - Rechteck / Ellipse / Linie / Polygon
     - ``Shift + R/E/I/P``
     - Vektorgrundformen mit Strich + Füllung; mit gehaltener ``Shift``-Taste ein Quadrat / Kreis oder eine Linie in 45°-Schritten, ``Esc`` verwirft die gerade gezogene Form
   * - Zuschneiden
     - ``C``
     - Freies Zuschneiden — Rechteck aufziehen; beim Loslassen wird die Leinwand zugeschnitten
   * - Transformieren
     - ``Ctrl + T``
     - Ein Rahmen um die Auswahl (oder die sichtbaren Pixel der Ebene) mit acht Skalier-Griffen, einem Dreh-Griff und verschiebbarem Inneren; ``Enter`` wendet ihn als ein Rückgängig-Schritt an, ``Esc`` verwirft ihn
   * - Hand
     - ``H``
     - Leinwand mit Cursor schwenken ; ``Space`` gedrückt halten ergibt mit jedem Werkzeug eine vorübergehende Hand, Ziehen mit der mittleren Taste schwenkt ebenfalls
   * - Zoom
     - ``Z``
     - Klicken zum Heranzoomen, Alt+Klick zum Herauszoomen

Farben
^^^^^^

Das Panel **Color** hat einen Ring für den Farbton, darin ein Dreieck für die Abstufung, ein Hex-Feld
und Regler unter **Color channels**. Der Hintergrund-Slot steht anfangs auf „keine Farbe“; damit malen
Sie Transparenz.

Das Panel **Swatches** zeigt Ihre zuletzt verwendeten Farben oder eine Palette: die eingebauten
Standard, Pastel und Manga oder eine eigene. **Save as Palette…** speichert die zuletzt verwendeten
Farben unter einem Namen, und **Delete Palette** entfernt eine Ihrer eigenen. ``Filter`` >
``Match Swatches…`` malt den Layer in den hier gezeigten Farben neu.

Brushes
^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Brush
     - Effekt
   * - Bleistift
     - Dünne, leicht texturierte Graphitlinie
   * - Stift
     - Scharfe kantenglättete Linie, der Alltags-Brush
   * - Marker
     - Breite, halbtransparente Striche, die sich aufbauen
   * - Airbrush
     - Streupunkte, die sich zu einem weichen Sprühnebel aufbauen
   * - Aquarell
     - Nasse Kante mit hellerem Inneren, wie am Rand gesammeltes Pigment
   * - Sumi
     - Tusche im Kalligrafie-Stil mit Trockenpinsel-Kanten

Wachsmalstift, Textmarker und Sumi-Kalligrafie sind Brush-Presets, die auf diesen
Arten aufbauen. Jeder Brush bietet Größe / Deckkraft / Härte / Dichte / Mischmodus im
**Brush-Dock**; die obere **Optionsleiste** bietet Größe / Deckkraft / Härte.
Der Stiftdruck des Tabletts skaliert Größe und Deckkraft des Brushs über die Kurve aus
``Settings`` > ``Pressure Curve…`` (Punkte ziehen, per Klick hinzufügen, per Rechtsklick
entfernen oder mit Linear / Weich / Hart beginnen); eine Maus zeichnet mit vollem Druck.
**Scatter** im Brush-Dock versetzt jeden Tupfer um bis zu den eingestellten Anteil
der Brush-Größe neben den Strich, **Colour jitter** verschiebt Farbton, Sättigung und
Helligkeit jedes Tupfers, und **Follow pen tilt** verschmälert die Spitze quer zu
der Richtung, in die sich ein Tablett-Stift neigt, und dreht sie mit (beim Preset
Sumi-Kalligrafie ist es eingeschaltet); ein Pixel-Art-Brush behält seine quadratische
Spitze.
``Edit`` > ``Capture Brush Tip…`` verwandelt eine Auswahl in eine eigene
Brush-Spitze.

**Start taper** und **End taper** im Brush-Dock lassen eine Linie wie bei einer Tuschefeder
in einer Spitze beginnen und enden, über so viele Pixel, wie Sie einstellen. Das gilt auch
für die Maus. Das Ende wird schmaler, sobald Sie den Stift abheben. **Opacity** ist das
Höchste, was ein Strich deckt: Wo er sich selbst kreuzt, wird er nicht dunkler, und ein
leicht aufgesetzter Stift deckt weniger. **Density** ist der Anteil davon, den jeder Tupfer
aufträgt: Bei 50 % baut sich die Farbe mit den überlappenden Tupfern bis zur Deckkraft auf,
was zu einer Airbrush passt. ``Erase``, der letzte Mischmodus, lässt einen Brush wegnehmen,
was da ist; die Presets Eraser soft und Eraser hard nutzen ihn.

Das **Materials-Dock** listet Ihre eigenen Materialien vor den eingebauten
Rasterfolien und Texturen: Bilder im Ordner ``materials`` im Programmordner von
Imervue (ein direkter Unterordner namens ``texture``, ``tone``, ``pattern``,
``brush_tip`` oder ``pose`` ordnet sie dieser Kategorie zu) sowie die von Ihnen
erfassten Brush-Spitzen. ``Edit`` > ``Save Selection as Material…``
speichert den ausgewählten Teil des sichtbaren Bildes dort unter einem Namen und
einer Kategorie Ihrer Wahl (Pixel außerhalb der Auswahl werden transparent, und ein
früheres Material gleichen Namens bleibt erhalten); es erscheint sofort im Dock.

Layer
^^^^^

Der **Layer-Dock** bietet Miniaturansichten, Sichtbarkeitsschalter, Inline-Umbenennung,
Neuanordnen mit den Buttons ↑ / ↓ (oder ``Ctrl + ]`` / ``Ctrl + [``, oder eine Zeile ziehen) sowie Mischmodus +
Deckkraft des aktiven Layers. Das ``Layer``-Menü ergänzt:

- **Neu / Vektor / Duplizieren / Nach unten zusammenführen** (``Ctrl + Shift + N`` /
  ``Ctrl + Shift + V`` / ``Ctrl + J`` / ``Ctrl + E``).
  Vektor- und Einstellungsebenen speichern keine Pixel. Was du dort mit einem
  anderen Werkzeug als dem Zeichenstift malst, kommt auf eine neue Ebene direkt darüber, als ein Rückgängig-Schritt.
  Werkzeuge, die Pixel verändern, etwa der Radierer, nennen den Grund und bieten bei einer Vektorebene an, sie in eine normale umzuwandeln.
- **Gruppen** — Group Layer (``Ctrl + G``) legt die aktive Ebene in eine neue Gruppe, Ungroup Layer (``Ctrl + Shift + G``) nimmt sie heraus (eine leere Gruppe verschwindet), Show / Hide Group schaltet die ganze Gruppe; eine gruppierte Zeile lautet ``▸ Group 1 / name`` (``▹``, solange ausgeblendet)
- **Masken** — Maske hinzufügen / Aus Auswahl / Invertieren / Anwenden / Löschen
  (``Ctrl + Shift + M`` fügt hinzu; ``Ctrl + Alt + Shift + M`` fügt aus Auswahl hinzu)
- **Schnittmaske** — Clipping des aktiven Layers umschalten, der dann an das Alpha
  des Layers darunter geklippt wird (``Ctrl + Alt + G``)
- **Layereffekte** — Schlagschatten · Außerer Schein · Kontur; Effekte löschen
- **Referenz-Layer** — einen Layer als die Quelle anheften, mit deren Farben der
  **Fill**-Eimer abgleicht
- **1-Bit-Layer** — den aktiven Layer in einen binären Strichzeichnungs-Layer umschalten
- **Divide Layer by Colour** — einen flachen Farb-Layer in einen Layer pro Farbe
  aufteilen für einfaches Neufüllen mit dem Eimer
- **Gradient Map** — Untermenü mit Presets (Sepia / Sonnenuntergang / Cyanotype …)

Auswahlen
^^^^^^^^^

Verwenden Sie die Rechteck- / Lasso- / Zauberstab- / Schnellauswahl-Werkzeuge, dann
**Stroke Selection…** im **Edit**-Menü, um die Auswahl in der Vordergrundfarbe
zu umranden, mit Breite und Platzierung aus dem Dialog. ``Q`` schaltet **Quick Mask Mode** um — mit jedem Brush in Rot malen,
um die Auswahlkante zu verfeinern, dann erneut ``Q`` drücken, um zurück zur Auswahl zu konvertieren.

Rückgängig und Verlauf
^^^^^^^^^^^^^^^^^^^^^^^

Alles, was ein Dokument verändert, lässt sich rückgängig machen: Striche, Layer, Masken, Auswahlen,
Filter und Änderungen der Bildgröße. Das Panel **History** führt die Schritte mit Namen auf; ein Klick
auf einen Schritt bringt Sie dorthin zurück oder wieder vor. Jedes Dokument behält bis zu 50 Schritte,
ein sehr großes weniger.

Animation
^^^^^^^^^

Der **Animation-Dock** verwandelt das Dokument in einen Framestreifen:

- ``+ Frame`` speichert das auf eine Ebene reduzierte Bild als neuen Frame.
- Klicken Sie eine Frame-Miniaturansicht an, um sie in den aktiven Layer zu laden.
- ``Onion Skin`` (Ansicht-Menü) überlagert den vorherigen Frame mit niedrigem Alpha.
- ``▶ Play`` durchläuft die Frames mit der gewählten FPS als Vorschau über der Leinwand; die Ebenen bleiben unverändert, und ein Klick auf einen Frame lädt ihn weiterhin in die aktive Ebene. Jedes Dokument (Tab) hat seine eigenen Frames, gespeichert in seiner ``.imervue``-Datei.
- ``Export…`` speichert die Frames als animiertes GIF, WebP oder PNG — der
  gewählte Dateityp bestimmt das Format, ein Name ohne Dateityp wird zum GIF — wobei
  jeder Frame einen Takt der gewählten FPS dauert. WebP wird verlustfrei geschrieben;
  GIF reduziert jeden Frame auf 255 Farben und macht kaum sichtbare Pixel transparent.

Zeitraffervideo
^^^^^^^^^^^^^^^

.. image:: ../../Description/Images/en/timelapse.webp
   :alt: Das Exportfenster eines Zeitraffers mit Format, Länge, Größe und Qualität

**File > Time-lapse > Record Time-lapse** zeichnet auf, wie die aktuelle Leinwand gemalt wird, um daraus ein Video zu exportieren:

- Ein roter Punkt in der Statusleiste zeigt, dass die Aufzeichnung läuft. Ein Klick darauf beendet sie und führt zum Export; das Häkchen am Menüeintrag zu entfernen beendet sie ebenfalls.
- Aufgezeichnet werden nur Änderungen, Pausen fehlen also im Video. Die Aufzeichnung gehört zu dem Tab, in dem sie begann; wird er geschlossen, endet sie.
- Mit **Pause Recording** überspringen Sie einen Teil der Arbeit. **Resume Recording** übernimmt alle Änderungen aus der Pause auf einmal. Klicken Sie während der Pause auf die Anzeige in der Statusleiste, um nur den Teil vor der Pause zu exportieren.
- Beim Export wählen Sie MP4, WebM oder GIF, wie lange das Zeichnen dauert (oder wie viel schneller es abläuft), wie lange das fertige Bild am Ende stehen bleibt, die längere Seite und die Bildrate. **Show the brush** zeichnet einen Ring, wo der Brush gerade arbeitet. Das Exportfenster aktualisiert die Bildanzahl und die geschätzte Dateigröße, sobald Sie die Einstellungen ändern. Beim Wechsel des Formats merkt sich das Fenster die Bildrate für Videos und GIFs getrennt, bis Sie es schließen.
- Falls durch das Anhängen der Dateiendung eine vorhandene Datei überschrieben würde, fragt Imervue vorher nach.
- **Pace** bestimmt, wie das Video fortschreitet. **Even** richtet sich nach der gezeichneten Menge; schnell und langsam gemalte Teile laufen deshalb im gleichen Tempo. **As it was painted** richtet sich nach der Zeit, die jeder Teil gebraucht hat: Schnelle Striche bleiben schnell, langsame langsam, und bei einer Geschwindigkeit von 1× läuft das Video so schnell, wie Sie gemalt haben. Pausen von mehr als 2 Sekunden werden auf 2 Sekunden gekürzt.
- Die Aufzeichnung bleibt erhalten, bis Sie eine neue beginnen oder Imervue schließen; mit **Export Time-lapse…** lässt sie sich also noch einmal in anderer Größe ausgeben. Bevor eine nie exportierte Aufzeichnung gelöscht wird, fragt Imervue nach.
- Das Video kann so lang sein, wie das Malen gedauert hat, auch viele Stunden. Imervue warnt, wenn der Speicherplatz knapp wird: während der Aufzeichnung, vor einem Export, der vielleicht nicht passt, und während des Exports. Bei 512 MB freiem Platz endet die Aufzeichnung; was bis dahin aufgezeichnet wurde, bleibt erhalten.
- Der Export läuft im Hintergrund und braucht wie der Tab Video Edit ffmpeg.
  Ändert sich die Zieldatei während des Exports, bricht Imervue ab, bevor es sie ersetzt. Prüfen Sie die Datei und versuchen Sie es erneut oder wählen Sie einen anderen Namen.

Mit **Preview…** prüfen Sie vor dem Speichern das Tempo und die Pinselposition. Drücken Sie die Leertaste (``Space``), um die Wiedergabe anzuhalten oder fortzusetzen. Mit dem Regler springen Sie zu einer bestimmten Stelle. Die Vorschau zeigt ausgewählte Bilder in höchstens acht Sekunden. Die angezeigte Geschwindigkeit gilt nur für die Vorschau, der Zeitcode für das exportierte Video. Mit der linken und rechten Pfeiltaste wechseln Sie zwischen den Einzelbildern der Vorschau.

.. image:: ../../Description/Images/en/timelapse_preview.webp
   :alt: Zeitraffervorschau mit Wiedergabetaste, Positionsregler und Zeitcode des Videos

Manga-Menü
^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Aktion
     - Beschreibung
   * - Panel Cutter
     - ``Ctrl + Shift + P`` — Leinwand in ein Raster aus Comic-Panels aufteilen mit konfigurierbaren Zeilen / Spalten / Rinnen / Rahmen / Rand; ist **Snap to panel** in der Optionsleiste des Brushs aktiviert, bleibt danach jeder Strich in dem Panel, in dem er beginnt (bis sich die Leinwandgröße ändert)
   * - Tone-Layer umschalten
     - Aktiven Layer in einen Screentone- (Halbton-Punkt-) Layer konvertieren
   * - Seitenzahlen stempeln
     - Seitenzahlen über Mehrseitendokumente hinzufügen
   * - Speedlines
     - Radiale / Parallele / Burst-Speedline-Generatoren
   * - Action Flash
     - Manga-Style-Explosion / Impact-Burst-Overlay
   * - Text entlang der Auswahl…
     - Legt Text entlang des Umrisses der Auswahl auf einen neuen Layer — Text, Schrift, Größe, Farbe, Fett und Kursiv kommen aus dem Dialog **Text hinzufügen**

Filter
^^^^^^

Die Filter mit nur einem Schieberegler — Tontrennung, Schwellenwert, In Halbton
konvertieren und Farbe angleichen — zeigen beim Ziehen eine Live-Vorschau auf den
mittleren 480 × 480 Pixeln des Layers in voller Größe; OK wendet den Wert auf den
ganzen Layer an. Die übrigen öffnen einen schlichten Parameter-Dialog mit OK / Abbrechen:

- **Levels** — Schieberegler für Schwarzpunkt / Weißpunkt / Gamma
- **Curves** — ein Preset (S-Kurve, Schatten anheben, Lichter komprimieren) mit einem Stärke-Schieberegler
- **Posterize** — Farbe in N Stufen quantisieren
- **Threshold** — bei Cut-Off in reines Schwarz / Weiß konvertieren
- **Auto Color Balance** — Farbstiche per Grey-World / White-Patch neutralisieren
- **Film Grain** — Luminanzrauschen mit anpassbarer Größe und Menge
- **Convert to Halftone** — Zeitungs-Punktraster
- **Match Colour** — fragt nach einem Referenzbild und gibt dem Layer dann
  dessen Farbstimmung (jeder Kanal übernimmt Mittelwert und Streuung der Referenz);
  **Strength** blendet von unverändert bis zur vollen Angleichung
- **Match Swatches** — malt jedes Pixel in der nächstgelegenen Farbe des
  Swatches-Docks neu (zuerst Farben auswählen oder importieren)

Anzeigehilfen
^^^^^^^^^^^^^

- **Pixel Grid** (``Ctrl + Shift + '``) — Ein-Pixel-Raster bei hohem Zoom überlagern
- **Snap to Pixel / Edges** — Snap to Pixel setzt Pinsel- und Radiertupfer mit harten Kanten auf ganze Pixel; Snap to Edges zieht Punkte an nahe Leinwand- oder Layer-Kanten
- **Onion Skin** — überlagert den vorherigen Animations-Frame
- **Bleed Guides** — Druck-Beschnitt- / Sicherheitszonen-Linien
- **Leinwand drehen** (``Ctrl + Shift + H``) — Ansichtsrotation ohne Rasterisierung
- Der Paint-Tab blendet die Imervue-Menüleiste aus, da Paint eine eigene hat; **View > Show Imervue Menu Bar** holt sie zurück, und beim ersten Besuch einer Sitzung sagt das ein Hinweis mit **Show It**.

Datei-I/O
^^^^^^^^^

- **New Canvas…** (``Ctrl + N``) — ein neuer Tab in der gewählten Größe: ein Papier-, Manga- oder Bildschirm-Preset (A4, B5-Mangaseite, 1080p, 4K …), eines, das Sie mit **Save as Preset…** gespeichert haben, oder eine beliebige Breite und Höhe bis 16384 px, auf weißem oder transparentem Hintergrund (**New Tab** behält den weißen Standard von 1024 × 1024 bei)
- **Open Document…** (``Ctrl + O``) — PNG, JPEG, WebP, TIFF, BMP, PSD und ``.imervue``. Sie können
  Dateien auch auf die Leinwand ziehen, als neue Dokumente oder als Layer des geöffneten
- **Save Document…** (``Ctrl + S``) / **Save Document As…** (``Ctrl + Shift + S``) — eine
  ``.imervue``-Datei behält alles, was Sie bearbeiten können. Der vorgeschlagene Name ist nie der des
  Fotos, mit dem Sie begonnen haben. **Save All Documents** speichert jeden geänderten Tab
- **Open PSD…** / **Save as PSD…** — liest und schreibt PSD-Layer und Mischmodi. Manches, etwa Masken,
  kann eine PSD-Datei nicht aufnehmen; Paint schlägt dann vor, zusätzlich als ``.imervue`` zu speichern
- **Export image…** — flachlegen und als PNG, JPEG, WebP, TIFF oder BMP speichern, je nach gewähltem Dateityp (JPEG und BMP, die keine Transparenz kennen, auf Weiß).
- **Export pages → CBZ** / **→ PDF** — die Seiten eines Comic-Projekts exportieren; **Save Comic Project…** speichert den ganzen Comic, jede Seite mit ihren Layern, in einer einzigen ``.imervue-proj``-Datei, und **Open Comic Project…** holt ihn zurück
- **Import brush preset…**, **Import palette…** — Brushes und Paletten aus anderen Installationen oder Anwendungen übernehmen
- **Autosave** — alle 2 Minuten sichert Paint einen Snapshot jedes geänderten Dokuments und behält je
  Dokument die acht neuesten. Endete eine Sitzung vorzeitig, bietet ein Hinweis beim nächsten Start an, sie mit
  **Restore** wiederherzustellen; **File > Restore Autosave** tut das jederzeit, jeweils in einem neuen
  Tab

Workspace-Layouts
^^^^^^^^^^^^^^^^^

``Settings`` > ``Workspace Layouts…`` listet die eingebauten Layouts
**Default**, **Drawing**, **Comic** und **Compact** sowie Ihre eigenen.
**Save current…** speichert unter einem Namen, welche der Docks Layers /
Farbe / Brush / Navigator / Verlauf / Referenz angezeigt werden; das Anwenden
eines Layouts blendet diese Docks ein oder aus und holt das erste angezeigte nach
vorn. Werkzeugoptionen und Dock-Größen werden nicht gespeichert.

----

Video-Edit-Arbeitsbereich (Video-Edit-Tab)
------------------------------------------

.. image:: ../../Description/Images/en/video.webp
   :alt: Der Video-Edit-Tab mit zwei Segmenten auf der Zeitleiste

Der **Video Edit**-Tab (nach Paint) schneidet ein Video in Segmente und exportiert das Ergebnis
mit ffmpeg — der ``imageio-ffmpeg``-Binärdatei, von der Imervue ohnehin abhängt, oder einem
``ffmpeg`` im ``PATH``. Wechseln Sie in den Tab, während der Viewer ein Video zeigt, wird es
geladen; ``Open Video…`` wählt eine andere Datei, und ``Use Viewer's Video`` übernimmt das
aktuelle Video des Viewers. Die Originaldatei wird nie verändert. Ein Rechtsklick auf ein Video im Viewer oder auf der Miniaturansicht bietet ``Edit Video``, und ein auf diesen Tab gezogenes Video öffnet sich hier; ein auf Modify gezogenes Foto öffnet sich dort zum Entwickeln. Beim Öffnen eines anderen Videos endet der vorherige Lesevorgang.

* **Preview** — der eigene Player des Viewers: Play / Pause, Suchleiste, Lautstärke,
  Geschwindigkeit und Wiederholen. Die Zeitleiste darunter zeigt die behaltenen Segmente, die
  In- / Out-Marken und den Abspielkopf; Klicken oder Ziehen darauf springt an die Stelle.
* **Cut** — ``Mark In`` / ``Mark Out`` setzen einen Bereich am Abspielkopf, und ``Add In–Out``
  behält ihn als Segment: Das erste ersetzt die Vorgabe mit dem ganzen Video, weitere kommen
  hinzu. ``Split at Playhead`` teilt das Segment unter dem Abspielkopf in zwei. Die Liste
  **Segments** verschiebt sie (``Up`` / ``Down``), entfernt sie oder stellt sie wieder her
  (``Whole Video``), und der Export fügt sie in Listenreihenfolge zusammen. Die Schnittliste wird pro Video gespeichert und kehrt zurück, wenn dieselbe, unveränderte Datei erneut geöffnet wird; ``Whole Video`` fängt neu an.
  Wenn die Quelldatei geändert wurde oder fehlt, bleibt die aktuelle Schnittliste im Editor. Vorschau und Export werden angehalten. Stellen Sie das Original wieder her oder öffnen Sie das Video erneut und bestätigen Sie das Ersetzen der Schnittliste.
  Falls beim Schließen noch Änderungen ungespeichert sind, brechen Sie das Schließen ab und stellen Sie den Zugriff auf das Originalvideo wieder her.
* Ein Doppelklick auf ein Segment oder ``Trim…`` ändert Anfang und Ende, ohne das Segment zu verschieben. Geben Sie Sekunden oder einen Zeitcode wie ``1:02.350`` ein oder übernehmen Sie die Marken mit ``Use In–Out``. Lassen Sie mindestens 100 ms stehen. ``Duplicate`` fügt die Kopie direkt nach der ausgewählten Zeile ein. Bei Überlappungen hat das ausgewählte Segment beim Teilen Vorrang.
* ``Preview Edit…`` (``P``) spielt die Segmente in Ausgabereihenfolge mit den gewählten Einstellungen für Tempo, Bild und Ton ab. Die nummerierte Zeitleiste zeigt den gesamten Schnitt. Klicken Sie auf eine Stelle oder wählen Sie unter ``Jump to`` einen Übergang, um zwei Sekunden davor zu starten. Bei längeren Videos umfasst die Vorschau zunächst 30 Sekunden und schließt angeschnittene Blenden vollständig ein. Klicken Sie auf eine andere Stelle oder wählen Sie ``Preview Full Edit``. Die Vorschau nutzt eine temporäre MP4-Datei mit bis zu 854 × 480 Pixeln oder eine M4A-Datei für reinen Ton. Bei GIFs sehen Sie die Abfolge ohne Ton vor der Palettenumwandlung. Schließen beendet die Vorbereitung und löscht die Vorschau.
  Bei langen Listen wählen Sie unter ``Jump to`` zuerst einen Nummernbereich und dann die Schnittstelle. Zeigen Sie auf einer der beiden Zeitleisten auf ein Segment, um Nummer, Anfangs- und Endzeit zu sehen. Das funktioniert auch bei sehr schmalen Segmenten.
  In der Vorschau und beim Export bleiben Abschnitte vor Beginn und nach Ende der Tonspur sowie kurze Aussetzer in der Aufnahme stumm. So bleiben Bild und Ton danach synchron.
* **Output** — MP4 (H.264 + AAC), WebM (VP9 + Opus), GIF (mit erzeugter Palette) oder nur
  Audio (M4A); Geschwindigkeit 0,25×–4× (der Ton behält seine Tonhöhe), Drehen um 90° / 180° /
  270°, Spiegeln, Auflösung (nie vergrößert), Bildrate, Qualität, Ton entfernen, Lautstärke
  0–200 % sowie Ein- / Ausblenden. Die Einstellungen bleiben gespeichert, und die Ausgabelänge
  wird angezeigt.
  Bei M4A lässt sich die Lautstärke der ursprünglichen Tonspur einstellen. Beim Wechsel zurück zu MP4 oder WebM gilt wieder die vorherige Einstellung zum Entfernen des Tons.
  Liegen die Abschnitte weit auseinander, kann der Editor beim Dekodieren ungenutzte Bilder überspringen. Der Ton bleibt auf einer durchgehenden Zeitachse, damit Pausen und Übergänge an der richtigen Stelle bleiben.
  Unter Windows können Sie auch Hunderte von Abschnitten auf einmal in der Vorschau ansehen und exportieren.
  Jeder Schnitt wird anhand der bis dahin verstrichenen Gesamtzeit auf das nächstgelegene Ausgabebild gelegt. So summieren sich Rundungsfehler nicht und es entstehen keine zusätzlichen Tonpausen an den Schnittstellen.
  Beginnt ein Abschnitt mitten in einem Standbild, bleibt das gerade sichtbare Bild erhalten. Mit der Originalbildrate bleiben auch die Bewegungen nach einem langen Standbild flüssig.
* ``Export…`` — läuft im Hintergrund mit Fortschrittsbalken und ``Cancel``.
  Der Export schreibt zunächst in eine temporäre Datei. Bei einem Abbruch, einer leeren Spur oder zu wenigen Bildern bleibt die vorhandene Zieldatei erhalten. Verlängern Sie in diesem Fall den Abschnitt oder verschieben Sie seinen Anfang.
  Lange Dateinamen von Videos und Einzelbildern behalten ihre Endung. Zeigen Sie für den vollständigen Pfad auf die Speicherbestätigung, für Einzelheiten auf die Fehlermeldung und für den ganzen Text auf die gekürzte Benachrichtigung.
  Ändert sich die Zieldatei während des Exports, bricht Imervue ab, bevor es sie ersetzt. Prüfen Sie die Datei und versuchen Sie es erneut oder wählen Sie einen anderen Namen.
  ``Show in Folder`` zeigt
  das Ergebnis. Der Tab-Titel zeigt dabei den Prozentsatz, und nach dem Ende erscheint ein Hinweis mit ``Show in Folder``, auch auf einem anderen Tab. ``Background Jobs`` zeigt den Fortschritt an. Sie können den Export dort oder hier im Tab abbrechen, noch bevor ffmpeg einen Fortschritt meldet.
* ``Save Frame…`` — speichert das angezeigte Bild als PNG neben dem Video
  (``clip_frame_01-02-345.png``), ohne ein früheres zu überschreiben.
  Das Bild und der Zeitpunkt werden beim Klicken erfasst. Während die PNG-Datei gespeichert wird, können Sie das Video weiter abspielen oder bearbeiten.
  Ist der Name belegt, enden die nächsten Kopien auf ``_1.png``, ``_2.png`` usw. Bei langen Namen wird nur der Videoname gekürzt. Die Zeitangabe bleibt erhalten.
  Wenn Sie den Tab wechseln oder einen Export starten, informiert eine Benachrichtigung über das Ergebnis. Bei Erfolg können Sie die PNG-Datei direkt über die Benachrichtigung im Ordner auswählen.

Die Tasten stehen unter *Tastenkürzel-Referenz*.

----

Puppet-Arbeitsbereich (Puppet-Tab)
----------------------------------

Der **Puppet**-Tab, geöffnet über ``Tools`` > ``Workspaces`` > ``Puppet``, ist ein
von Grund auf neu entwickeltes
2D-Rigging-Puppet-Animationssystem: Mesh-Deformations-Rigs, Parameter, Motions, Physik,
Ausdrücke, Pose-Gruppen, Lippensynchronisation und Webcam-Tracking, **ohne proprietäres SDK**,
**ohne** ``live2d-py`` und mit einem vollständig offenen
``.puppet``-Dateiformat.

.. note::

   Das vollständige End-to-End-Tutorial — von einer frischen Installation bis zu
   einem Live-OBS-Stream oder einem gebackenen MP4 — befindet sich in
   ``puppet_guide.md`` im Repo-Wurzelverzeichnis (mit
   ``puppet_guide.zh-TW.md`` und ``puppet_guide.zh-CN.md``-Spiegeln).
   Dieser Abschnitt ist die Referenz; der Guide ist die Schritt-für-Schritt-Anleitung.

::

   +-----------+----------------------+----------------+
   | Toolbar   |                      |   Parameters-  |
   +-----------+   GL-Leinwand        |     Dock       |
   |           |                      |                |
   +-----------+----------------------+                |
   |               Motions-Dock                        |
   +---------------------------------------------------+

Die Docks rechts teilen sich einen Tab-Bereich: **Parameters** (ein Schieberegler pro Parameter), **Expressions** (jede Expression ein- oder ausschalten), **Pose** (wählen, welches Mitglied jeder Pose-Gruppe sichtbar ist — eine Gruppe zeigt ihr erstes Mitglied, bis ein anderes gewählt wird) und **Bones** (die Deformer-Hierarchie).

End-to-End-Workflow
^^^^^^^^^^^^^^^^^^^

1. **PNG importieren** — ``File`` > ``Import PNG…`` führt
   ``puppet.auto_mesh.puppet_from_png`` aus: alphabegrenztes triangulisiertes Raster,
   ein Drawable, sofort renderbar.
2. **Deformer hinzufügen** — ``Edit`` > ``Add Rotation Deformer`` (Anker + Winkel) oder
   ``Add Warp Deformer`` (Zeilen × Spalten bilineares Gitter; Vertices außerhalb der
   Grenzen werden unverändert durchgereicht).
3. **Parameter hinzufügen** — ``Edit`` > ``Add Parameter`` fügt einen Schieberegler zum rechten
   **Parameters**-Dock mit automatisch benannter ID hinzu (``Param1``, ``Param2``, …).
4. **Keys setzen** — den Schieberegler auf ein Extrem ziehen, die Form des Deformers
   im Code anpassen, **Set key** drücken. Bei neutralem und
   gegenüberliegendem Extrem wiederholen. Die Runtime interpoliert nun Deformerfelder
   zwischen benachbarten Keys, wenn der Schieberegler bewegt wird. **Set key** speichert
   nur Deformer-Formen: **Edit mesh** verschiebt die Ruhe-Vertices des Drawables
   dauerhaft, daher wird eine Mesh-Bearbeitung nicht als Key gespeichert.
5. **Speichern** — ``Save As…`` schreibt das Rig + Texturen + Motions + Ausdrücke +
   Physik in ein einzelnes ``.puppet``-Zip, das Sie teilen oder später über
   ``Open Puppet…`` öffnen können.

Ein durchgearbeitetes Beispiel ausprobieren
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Imeru** (``../Rigora/examples/puppet/imeru.puppet``). Imeru ist Imervues eigene Ganzkörperfigur, neu gezeichnet im modernen Anime-Stil mit fließendem petrolfarbenem Haar, taillierter asymmetrischer Jacke, gerafften Ärmeln, mehrlagiger Seitenschärpe und detaillierten Stiefeln. Das Modell mit 1024 × 1664 Pixeln verwendet die transparenten Originalillustrationen unter ``../Rigora/examples/puppet/imeru/artwork/``. Durchgehende Körper- und Ärmelnetze erhalten die Zeichnung bei Kopf-, Haar- und Armbewegungen; separate Gesichtsgrafiken ermöglichen Blinzeln, Blickbewegungen und Sprechen. Standard-Eingabeparameter, acht Bewegungen, sieben Ausdrücke sowie Kopf- und Körperinteraktionen bleiben erhalten. ``py -3 ../Rigora/examples/puppet/imeru/build.py`` erstellt das Archiv aus den gespeicherten Grafiken. Öffnen über **File > Examples > Imeru** oder **Open Puppet…**.

Das Rig trägt jeden Cubism-Standardparameter (``ParamAngleX/Y/Z``,
``ParamEyeLOpen/ROpen``, ``ParamBreath``, ``ParamMouthOpenY``, …) plus
``ParamArmLA/LB/RA/RB`` für die Arme, sodass jeder Standard-Eingabetreiber
(Webcam, Blinzeln, Lippensynchronisation, Cursor-Look-At) es ohne
rigspezifische Konfiguration steuert. Acht Motions sind in der Datei
enthalten: zwei loopende Idle-Motions in der Gruppe ``Idle``, ``tap_head`` in
``TapHead`` und ``shy`` in ``TapBody`` (ein Klick auf ihren Kopf oder Körper
spielt sie ab) sowie ``greet``, ``wave``, ``surprised`` und ``sleepy`` in
``Gesture``; dazu kommen sieben Expressions (smile, happy, surprised, sad,
angry, blush, sleepy).

Öffnen Sie den Puppet-Tab, klicken Sie **Open Puppet…**, zeigen Sie auf
``imeru.puppet`` — die Figur erscheint zentriert. Ziehen Sie einen
beliebigen Parameter-Schieberegler, um ein Gelenk zu bewegen, oder klicken
Sie eine der Motions im Motions-Dock — Einzelklick bindet die Motion und
startet sofort die Wiedergabe.

**Das mitgelieferte Beispiel ausführen, Schritt für Schritt:**

1. Imervue starten. Aus dem Quellcode: ``python -m Imervue``. Aus dem
   gepackten Build: die ausführbare Datei / App-Bundle ``Imervue`` ausführen.
   Das ``examples/``-Verzeichnis ist in die Nuitka- und PyInstaller-Builds
   gebündelt; eine pip- / Wheel-Installation enthält es nicht (in einem
   Quellcode-Checkout liegen die Rigs in ``../Rigora/examples/puppet/``).
2. Wählen Sie ``Tools`` > ``Workspaces`` > ``Puppet``.
3. **File > Examples > Imeru** (oder die **Examples ▾**-Dropdown
   in der Toolbar). Das Rig wird zentriert geladen und der
   Parameter-Dock füllt sich mit seinen Schiebereglern.
4. Im unteren **Motions**-Dock einen beliebigen Motion-Eintrag einzeln klicken
   (``idle_look``, ``wave``, ``tap_head`` …).
   Die Wiedergabe beginnt sofort; erneutes Klicken startet sie neu, die
   **Stop**-Schaltfläche des Docks stoppt die Wiedergabe, und die Wahl einer
   anderen Motion blendet zu ihr über.
5. Schalten Sie die Live-Eingabeschalter in der Toolbar um, um das Rig
   aus Ihren eigenen Eingaben zu steuern — **Drag-track head**, damit sich
   Kopf und Augen zum Cursor drehen, während er sich über die Leinwand
   bewegt, **Auto-blink** für zyklisches Augenschließen,
   **Auto idle** + **Idle motions** für Atmung + zufällige Idle-Clips,
   **Mic lip-sync** für Mundöffnung aus Mikrofon-RMS, **Webcam tracking**
   für vollständigen Kopf + Augen + Mund vom MediaPipe FaceLandmarker.
6. **Reset to rest** in der Toolbar stoppt jede Motion, schaltet jeden
   Live-Treiber ab, löscht Ausdrücke / Pose-Overrides und setzt jeden
   Parameter auf seinen Standard zurück — die kanonische
   "Von vorne anfangen"-Aktion.
7. Um später ein anderes Rig zu öffnen: **File > Open Puppet…** wählt ein
   beliebiges ``.puppet``-Zip von der Festplatte; **File > Examples ▾**
   bleibt an die mitgelieferte Liste gebunden.

``.puppet``-Dateiformat (v1)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Eine ``.puppet``-Datei ist ein Zip-Archiv:

::

   imeru.puppet
   ├── puppet.json              # erforderlich — Manifest, Drawables, Deformer, Parameter
   ├── textures/
   │   ├── face.png             # referenziert durch drawables[].texture
   │   └── body.png
   ├── motions/                 # optional
   │   ├── idle.json
   │   └── wave.json
   ├── expressions/             # optional
   │   └── smile.json
   └── physics.json             # optional

Beispiel ``puppet.json`` auf Top-Level::

   {
     "version": 1,
     "size": [2048, 2048],
     "drawables": [ ... ],
     "deformers": [ ... ],
     "parameters": [ ... ],
     "motions": ["idle", "wave"],
     "expressions": ["smile"],
     "pose": {"groups": [ ... ]},
     "physics": "physics.json"
   }

Die vollständige Spezifikation (Drawables, Deformer, Parameter, Motions, Ausdrücke,
Pose, Physik) liegt unter `Rigora FORMAT.md <https://github.com/Jeffrey-Tool-Projects/Rigora/blob/main/rigora/puppet/FORMAT.md>`_ im Repo. Nur JSON +
PNG — kein proprietäres Binärformat, vollständig diff-fähig via git.

Das Format ist offen und maschinell prüfbar:

- Ein gespeichertes ``.puppet`` beginnt mit einem unkomprimierten ``mimetype``-Eintrag,
  der ``application/vnd.imervue.puppet+zip`` enthält, sodass ein Programm es an
  seinen ersten Bytes erkennen kann, und jede JSON-Datei nennt ihr JSON Schema in ``$schema``.
- Vier JSON Schemas (Draft 2020-12) — ``puppet``, ``motion``, ``expression``
  und ``physics`` — sind in ``docs/schemas/`` veröffentlicht; Editoren, die
  ``$schema`` folgen, prüfen eine Datei schon während der Eingabe.
- ``python -m Imervue.cli puppet-validate ../Rigora/examples/puppet/imeru.puppet`` (MCP
  ``puppet_validate``) prüft eine Datei gegen die Schemas, die Regeln des Loaders
  und die Rig-Prüfungen; ``puppet-schema`` (MCP ``puppet_schema``) gibt ein Schema aus.
- ``docs/examples/read_puppet.py`` liest ein ``.puppet`` allein mit der
  Python-Standardbibliothek, als Referenz für andere Programme; die Spezifikation und
  die Schemas stehen unter der MIT-Lizenz, sodass jedes Programm das Format lesen
  oder schreiben darf.
- Eine Datei mit einer neueren Formatversion wird unter Angabe der verwendeten Version
  abgelehnt, sodass ein älteres Imervue zum Aktualisieren auffordert, statt sie falsch
  zu lesen.

Toolbar-Referenz
^^^^^^^^^^^^^^^^

Die Toolbar enthält **Examples ▾**, die sechs Live-Schalter, **Edit mesh**,
**Record…** und **Reset to rest**. Jeder andere Eintrag unten ist ein Punkt
des Menüs **File**, **Edit**, **Live**, **Output** oder **Tools**; diese
Menüs enthalten auch die Einträge der Toolbar.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Aktion
     - Zweck
   * - Open Puppet… / Examples ▾
     - Ein ``.puppet`` von der Festplatte laden (Menü **File**), oder eines der
       unter ``../Rigora/examples/puppet/`` gebündelten Rigs über **Examples ▾** wählen
       (die Toolbar-Schaltfläche, auch unter **File**)
   * - Import PNG… / Import PSD… / Import Cubism…
     - Auto-Mesh einer PNG, Layer-Aufspaltung einer PSD, oder
       Sample-and-Reconstruct eines Cubism-Rigs. Der Cubism-Picker akzeptiert
       sowohl ``.moc3`` als auch ``.model3.json``; ohne offenes Rig führt
       jeder Pfad die vollständige ``.moc3 → .puppet``-Konvertierung aus
       (vom Benutzer bereitgestelltes Cubism Native SDK). Wenn man
       ``.model3.json`` wählt, während ein Rig geladen ist, werden dessen
       reine JSON-Metadaten (Motions / Ausdrücke / Physik) stattdessen in
       das aktive Dokument zusammengeführt.
   * - Recent
     - Ein kürzlich geöffnetes Puppet schnell wieder öffnen
   * - Save As…
     - Das aktuelle Rig als ``.puppet``-Zip schreiben
   * - Add Rotation Deformer / Add Warp Deformer / Add Parameter
     - Rig aus dem Menü **Edit** heraus authoring
   * - Drag-track head
     - Kopf und Augen drehen sich zum Cursor, während er sich über die
       Leinwand bewegt: Cursor-Offset → ``ParamAngleX`` / ``ParamAngleY`` +
       ``ParamEyeBallX`` / ``ParamEyeBallY``
   * - Auto-blink
     - Cosinus-Close→Open-Zyklus auf ``ParamEyeLOpen`` / ``ParamEyeROpen``
       etwa alle 4,5 s (Force-Write-Pfad umgeht das No-Change-Skip der
       Leinwand, sodass konkurrierende Treiber das Blinzeln nicht abwürgen)
   * - Mic lip-sync
     - Mikrofon-RMS → ``ParamMouthOpenY`` (benötigt ``sounddevice``)
   * - Lip-sync from Audio File…
     - Menü **Live**: eine WAV (8-, 16- oder 32-Bit-PCM) in eine Motion namens
       ``lipsync_<file>`` umwandeln, die ``ParamMouthOpenY`` mit der Lautstärke
       öffnet, 30-mal pro Sekunde (Keys ohne Beitrag werden verworfen), und die
       WAV als ihren Sound abspielt; sie ersetzt eine gleichnamige Motion und
       wird im Motions-Dock ausgewählt. Benötigt keine optionale Abhängigkeit
   * - Webcam tracking
     - MediaPipe Tasks API FaceLandmarker → Kopf-Yaw / Pitch / Roll +
       Augen + Mund (benötigt ``opencv-python`` + ``mediapipe``;
       öffnet einen Live-Vorschau-Dialog mit erkannten Landmarken)
   * - Auto idle / Idle motions
     - Atemzyklus + Drift auf Standardparametern, plus optionaler Zufalls-
       Zykler durch Idle-Gruppen-Motions
   * - Edit mesh
     - Vertices der Leinwand per Click-and-Drag verfeinern
   * - Record motion
     - Nur im Menü **Output**: Parameteränderungen in eine neue ``Motion``
       aufnehmen und dem Dokument hinzufügen — Take backen, kein manuelles
       Key-Authoring
   * - Capture frame… / Record… / Export all motions…
     - Eine einzelne PNG speichern, eine GIF- / WebM- / MP4-Aufnahme umschalten,
       oder jede Motion im Rig in eine eigene Datei batch-rendern (alle über
       denselben Charakter-Only-Off-Screen-Renderpfad, der für das Streaming
       verwendet wird). Ein aufgenommener Frame behält die eigene Größe des
       Rigs (lange Seite höchstens 4096 px) auf transparentem Hintergrund;
       eine Aufnahme oder ein Batch-Export passt den Charakter in 1080 px auf
       Weiß ein, da GIF- / WebM- / MP4-Frames keinen Alphakanal tragen
   * - Output > Virtual camera / NDI output
     - Live-Streaming-Surfaces — siehe *Live-Streaming an OBS* unten
   * - Reset to rest
     - Den Motion-Player snap-stoppen, jeden Live-Treiber abschalten,
       Ausdrücke / Pose-Gruppen löschen, Parameter-Standards wiederherstellen
   * - Fit to Window
     - Menü **Tools**: das Puppet auf der Leinwand neu zentrieren + neu skalieren
   * - Repair Rig
     - Menü **Tools**: in jedem Drawable defekte und flächenlose Dreiecke
       verwerfen, doppelte Vertices mit gleicher Position und UV zusammenführen
       (eine Texturnaht bleibt getrennt), Vertices entfernen, die kein Dreieck
       nutzt — Bone-Weights und Vertex-Morphs folgen den verbleibenden
       Vertices — und die Bone-Weights jedes Vertex so anpassen, dass sie
       sich zu 1 summieren; die Statusleiste meldet, was sich geändert hat

Eigene Motions aufzeichnen
^^^^^^^^^^^^^^^^^^^^^^^^^^

Um eine eigene Aufnahme zu erfassen, statt Keyframes von Hand zu authoring:

1. **Output > Record motion** umschalten — ein Namensdialog erscheint.
2. Während der Aufnahme Schieberegler ziehen, **Webcam tracking** aktivieren,
   Physik laufen lassen, alles was Parameterwerte schreibt.
3. **Record motion** wieder abschalten — der Recorder bäckt den aufgenommenen
   30-Hz-Stream in eine ``Motion`` mit einem Linear-Segment-Track pro Parameter,
   der sich tatsächlich bewegt hat (Parameter, die flach blieben, werden verworfen).
   Die neue Motion erscheint sofort im unteren **Motions**-Dock, bereit zum
   Abspielen / Loopen / Speichern.

So gespeicherte eigene Motions wandern denselben JSON-``motions/<name>.json``-Payload
hin und zurück wie authorierte.

**Edit > Edit motion…** öffnet die Timeline der Motion, die der Player gerade
hält: einen Key oder ein Bezier-Handle ziehen, den gewählten Track mit **Ease**
und **Apply to Track** zu einem benannten Easing umformen (31 Kurven; elastic
und bounce werden zu 16 linearen Keys pro Segment) oder eine 30-Hz-Aufnahme mit
**Simplify Keys** ausdünnen, das jeden Key verwirft, der innerhalb der Toleranz
(ein Prozentsatz des Bereichs jedes Parameters) von der Linie durch seine
Nachbarn liegt.

Live-Streaming an OBS
^^^^^^^^^^^^^^^^^^^^^

Zwei Ausgabewege, beide rendern das Puppet allein (kein Schachbrett-Hintergrund,
kein Editor-Chrome) in einen Off-Screen-Framebuffer, bevor sie es an die
Streaming-Surface übergeben. Die Ausgabe wird auf 1080 px Langseite gedeckelt,
damit Cubism-Native-Leinwände (oft 3000–8000 px hoch) nicht von
DirectShow-Virtual-Camera-Treibern abgewiesen werden.

**A. Virtuelle Kamera** — erscheint als Webcam in der *Video-Capture-Geräte*-
Quellenliste von OBS. ``pip install pyvirtualcam`` plus plattformspezifischer
Treiber: OBS Studio 26+ liefert den *OBS Virtual Camera*-Treiber unter Windows /
macOS (in OBS einmal *Start Virtual Camera* klicken zum Registrieren); Linux
verwendet ``v4l2loopback-dkms`` + ``modprobe v4l2loopback exclusive_caps=1 card_label="Imervue"``.
Der Menüschalter **Output > Virtual camera** öffnet den Stream.

DirectShow / AVFoundation / v4l2loopback sind nur RGB — kein Alphakanal — also
füllt Imervue den Bereich außerhalb des Charakters mit **Magenta #FF00FF** als
Chroma-Key. Entfernen Sie es in OBS über den Color-Key-Filter:

1. Rechtsklick auf die Video-Capture-Geräte-Quelle > **Filter**
2. **Effektfilter > + > Color Key**
3. **Key Color Type** = ``Custom Color``,
   **Custom Color** = HEX ``FF00FF``,
   **Similarity** = ``80–300``,
   **Smoothness** = ``30–50``

Der Filter klebt an der Quelle, sodass der Chroma-Key automatisch wieder
angewendet wird, sobald die virtuelle Kamera fortgesetzt wird.

**B. NDI-Ausgabe** — Sub-50-ms-LAN-Broadcast mit RGBA, sodass OBS / vMix
direkt über ihre eigenen Szenen ohne Chroma-Key-Pass komponieren. ``pip install ndi-python`` +
die `NDI Tools <https://ndi.video/tools/>`_-Runtime + das
`obs-ndi <https://github.com/obs-ndi/obs-ndi/releases>`_-Plugin.
Der Menüschalter **Output > NDI output** sendet die Quelle (Standardname *Imervue Puppet*).

``ndi-python`` liefert nur eine Quelldistribution; pip baut es bei der
Installation aus C++. Windows-Benutzer benötigen Visual Studio Build Tools 2022
(mit C++-Workload), CMake im PATH und das NDI SDK von
<https://ndi.video/for-developers/ndi-sdk/> am Standardspeicherort installiert,
mit der Umgebungsvariable ``NDI_SDK_DIR`` darauf zeigend.

Siehe ``puppet_guide.md`` § 1.2 für die vollständige Schritt-für-Schritt-Anleitung
plus die Troubleshooting-Liste (Kamera zeigt Magenta, ndi-python-CMake-Fehler,
Virtual-Camera-Streckung usw.).

Optionale Abhängigkeiten
^^^^^^^^^^^^^^^^^^^^^^^^^

* ``sounddevice`` — Mikrofonaufnahme für Lippensynchronisation
* ``opencv-python`` + ``mediapipe`` — Webcam-Gesichts-Tracking
* ``imageio-ffmpeg`` — MP4- / WebM-Aufnahme (bereits für Slideshow-Video geliefert)
* ``pyvirtualcam`` — Virtual-Camera-Ausgabe (siehe *Live-Streaming an OBS*)
* ``ndi-python`` — NDI-Ausgabe (siehe *Live-Streaming an OBS*)
* Vom Benutzer bereitgestellte Cubism Native SDK DLL — ``.moc3 → .puppet``-
  Konvertierung (Live2Ds Free Material License verbietet Weiterverteilung;
  Benutzer legen das SDK unter ``<cwd>/sdk/`` ab oder setzen die Umgebungsvariable
  ``CUBISM_CORE_DLL``)

Der Puppet-Tab degradiert elegant, wenn ein Python-Paket fehlt — der
entsprechende Schalter bleibt aus und der Abhängigkeits-Installer öffnet sich
und bietet an, es zu installieren; sobald es installiert ist, schaltet sich der
Schalter wieder ein. Ein Texthinweis erscheint nur, wenn das Paket vorhanden
ist, aber das Gerät oder der Treiber versagt.
``File > Install dependencies…`` installiert jedes optionale Python-Paket auf einen Schlag.

----

Desktop-Pet-Arbeitsbereich (Desktop-Pet-Tab)
--------------------------------------------

Über ``Tools`` > ``Workspaces`` > ``Desktop Pet`` geöffnet, stellt das **Desktop Pet** jede ``.puppet``-Figur als
rahmenloses, transparentes Overlay auf Ihrem Desktop dar. Der Tab
selbst ist ein Bedienpanel; die eigentliche Figur ist ein
separates Fenster auf oberster Ebene, das die gesamte
Puppet-Laufzeit teilt (Bewegungen, Ausdrücke, Physik,
Idle-Treiber, Mikrofon-/Webcam-Eingabe). Das Pet kann auf Klicks
reagieren, timergesteuerte Animationen ausführen, Ihrem Cursor
folgen, sich ausblenden, während eine andere App im Vollbildmodus
läuft, und eigene Zeilen sprechen, die Sie in einer JSON-Datei
verfassen.

Schnellstart
^^^^^^^^^^^^

1. Wählen Sie ``Tools`` > ``Workspaces`` > ``Desktop Pet``.
2. Klicken Sie auf **Load bundled Imeru**, um die
   mitgelieferte Figur zu verwenden, oder auf **Open Puppet…**,
   um Ihre eigene ``.puppet``-Datei auszuwählen.
3. Das Overlay erscheint auf Ihrem Desktop und das Kontrollkästchen
   **Show pet on desktop** wird automatisch aktiviert. (Wenn Sie
   das Pet einmal ausblenden möchten, ohne Imervue zu schließen,
   deaktivieren Sie das Kästchen oder verwenden Sie das
   System-Tray-Symbol.)
4. Ziehen Sie die Figur an die gewünschte Stelle. Loslassen in
   der Nähe eines Bildschirmrandes lässt sie bündig einrasten.
5. Wählen Sie die gewünschten **Live drivers** — Idle-Atmung,
   Blinzeln, Cursor-Verfolgung, Mikrofon-Lippensynchronisation,
   Webcam-Tracking — entweder im Workspace-Tab oder im
   Rechtsklick-Menü des Pets.

Alles, was Sie einstellen, übersteht den nächsten Start, sodass
Schritt 5 eine einmalige Entscheidung pro Rig / Persona ist.

Rig laden
^^^^^^^^^

Der Tab bietet drei Lademöglichkeiten:

* **Open Puppet…** — wählen Sie eine beliebige
  ``.puppet``-Datei von der Festplatte.
* **Load bundled Imeru** — die Figur, die mit Rigora mitgeliefert wird.
* **Letztes Rig** — das zuvor geladene Rig wird beim
  Imervue-Start aus dem Einstellungsfeld ``last_rig_path``
  automatisch wiederhergestellt; der Desktop-Pet-Tab
  instanziiert das Overlay unsichtbar neu, sodass das Pet einen
  Klick entfernt im gleichen Zustand bereitsteht, in dem Sie es
  verlassen haben.

Ein erfolgreiches Laden aktiviert **Show pet on desktop**
automatisch, damit das Pet sofort erscheint. Der Fehlerpfad lässt
das Kontrollkästchen unverändert und schreibt die Fehlermeldung
in das Statuslabel des Tabs.

Das Overlay-Fenster
^^^^^^^^^^^^^^^^^^^

Die Figur lebt in einem Fenster oberster Ebene, getrennt vom
Imervue-Hauptfenster. Das Fenster ist rahmenlos, hat keinen
Taskleisten-Eintrag und bleibt (standardmäßig) über allen anderen
Fenstern.

.. list-table:: Fensterverhalten
   :header-rows: 1
   :widths: 28 72

   * - Verhalten
     - Detail
   * - Rahmenloses Overlay
     - Keine Fenster-Chrome, keine Minimieren-/Schließen-
       Schaltflächen, kein Taskleisten-Eintrag. Die Figur ist
       die gesamte sichtbare Oberfläche.
   * - Transparenter Hintergrund
     - Alles, was die Figur nicht abdeckt, ist vollständig
       transparent. Der Desktop / die App hinter dem Pet
       erscheint pixelgenau durch.
   * - Ziehen zum Verschieben
     - Mit der linken Maustaste irgendwo auf den Körper drücken,
       ziehen, loslassen. Das Ziehen wird nur dann als Klick
       erkannt, wenn sich der Cursor weniger als sechs Pixel
       bewegt hat — weitere Bewegung macht aus der Geste eine
       Verschiebung und der Klick-Handler wird nicht ausgelöst.
   * - Randeinrastung
     - Loslassen in der Nähe eines Bildschirmrandes
       (Standard: innerhalb von 24 px), und das Pet "klickt"
       bündig an diesem Rand. Der Schwellenwert ist von 0 (aus)
       bis 200 (sehr klebrig) konfigurierbar. Die Einrastung
       läuft unabhängig auf jeder Achse, sodass das Ziehen in
       eine Ecke gleichzeitig an beiden Rändern andockt.
   * - Überschuss-Klemmung
     - Ein Ziehen, das über einen Bildschirmrand hinausgeht,
       wird zurück nach innen geklemmt. Sie können das Pet
       nicht außerhalb des Bildschirms stranden lassen, wo Sie
       es nicht mehr greifen könnten.
   * - Click-Through-Modus
     - Wenn aktiviert, gehen alle Mausereignisse durch das Pet
       hindurch zu dem, was sich dahinter befindet. Die Figur
       ist weiterhin sichtbar, kann aber nicht gezogen,
       rechtsgeklickt oder zum Auslösen von Bewegungen
       verwendet werden. Aktivieren Sie diesen Modus, wenn das
       Pet rein dekorativ ist.
   * - Position sperren
     - Deaktiviert das Ziehen zum Verschieben, ohne den
       Click-Through zu beeinflussen. Nützlich, wenn Sie das
       Pet genau dorthin platziert haben, wo Sie es haben
       möchten, und versehentliche Ziehbewegungen es nicht
       verschieben sollen.
   * - Immer im Hintergrund
     - Schaltet das Pet von immer-oben auf immer-unten um. Das
       Pet sitzt hinter allen anderen Fenstern als
       Desktop-Widget. Deaktiviert außerdem das
       Fokus-Akzeptanz-Flag, damit ein Klick auf das Pet es
       nicht nach vorne holt.
   * - Bei Vollbild ausblenden
     - Eine 1-Hz-Hintergrundabfrage beobachtet das
       Vordergrundfenster auf dem Monitor des Pets. Wenn dieses
       Fenster ≥ 99 % des Bildschirms mit einer
       Pro-Rand-Toleranz von ≤ 4 px abdeckt (was sowohl
       echtes Vollbild als auch randlose Fenstermodus-Spiele
       erfasst), blendet sich das Pet automatisch aus. Wenn der
       Vollbildmodus endet, erscheint das Pet wieder an seiner
       vorherigen Position. Der Detektor verwendet unter
       Windows die Win32-API ``GetWindowRect``; unter macOS /
       Linux ist er ein Leerlauf (das Pet bleibt sichtbar).
   * - Pausiert beim Ausblenden
     - Der ~30 FPS Paint-Tick, der 1-Hz-Skript-Tick und die
       Vollbild-Abfrage (außer wenn das Vollbild das Pet
       ausgeblendet hat) halten bei ``hideEvent`` an und starten
       beim nächsten ``showEvent`` neu. Die Timer der
       Live-Treiber (Blinzeln, Idle, Idle-Bewegungen, Blick)
       laufen weiter.
   * - Größen-Voreinstellungen
     - Klein (200 × 300), Mittel (320 × 480), Groß (480 × 720).
       Das Pet skaliert um sein aktuelles Zentrum, sodass eine
       Größenänderung es nicht verschiebt. Die Einrastung läuft
       nach der Größenänderung erneut.
   * - Deckkraft-Schieberegler
     - 10 – 100 %. Wirkt auf Fensterebene (über
       ``setWindowOpacity``), sodass das gesamte Pet ausblendet,
       nicht nur die Textur. Die Untergrenze von 10 % existiert,
       damit Sie das Pet immer noch sehen und greifen können —
       vollständig unsichtbar könnten Sie es verlieren.
   * - Positions-Erinnerung
     - Die ``(x, y)``-Koordinaten nach der Einrastung werden
       bei jedem Loslassen gespeichert, zusammen mit dem
       Monitor, auf dem das Pet steht. Beim nächsten Start
       kehrt das Pet zu dieser Position zurück, geklemmt in
       diesen Monitor. Wenn der Monitor fehlt (Sie haben ihn
       seit dem letzten Start abgesteckt), geht das Pet auf den
       ersten Bildschirm, mit seiner gespeicherten Position in
       ihn geklemmt. Die rechte untere Ecke wird nur verwendet,
       wenn nie eine Position gespeichert wurde.

Interaktionsmodell
^^^^^^^^^^^^^^^^^^

Das Pet reagiert über drei unabhängige Kanäle auf Mauseingaben.

**Linksklick auf den Körper**

Die Klickposition wird in Puppet-Canvas-Koordinaten zurück
abgebildet (Pan / Zoom des Canvas wird rückgängig gemacht) und
durch die vorhandene ``hit_test``-Pipeline geführt. Das Ergebnis
steuert das Verhalten wie folgt:

#. Wenn eine ``HitArea`` das angeklickte Zeichnungsobjekt
   abdeckt UND diesem Bereich eine Bewegung zugeordnet ist,
   wird die Bewegung abgespielt.
#. Unabhängig davon, ob eine Bewegung abgespielt wurde, kann
   das Pet eine Sprechblase einblenden — siehe Abschnitt
   *Pet-Skript* für die Auswahlpriorität der Zeile.
#. Wenn kein Trefferbereich den Klick abdeckt, greift das Pet
   auf eine Begrüßung zurück (aus der ``greetings``-Liste des
   Skripts oder dem eingebauten Fallback).

Eine Ziehgeste unterdrückt den Klick-Handler, sodass das
Verschieben des Pets keine Sprechblase einblendet. Das Drücken
spielt eine Bewegung aus der ``Drag``-Gruppe des Rigs ab und das
Loslassen nach einem Ziehen eine aus seiner ``Land``-Gruppe,
sofern das Rig diese Gruppen hat.

**Rechtsklick an beliebiger Stelle auf dem Körper**

Öffnet ein Kontextmenü mit folgender Struktur:

* **Hide pet** — Top-Level-Aktion, die das Overlay schließt.
* **Live drivers**-Untermenü — sieben aktivierbare Umschalter
  (Auto idle, Idle motions, Auto-blink, Drag-track head, Mouse
  gaze, Mic lip-sync, Webcam tracking). Der Aktivierungszustand
  spiegelt den Zustand der Live-Treiber wider, sodass das Menü
  zeigt, was gerade läuft.
* **Play motion**-Untermenü — gefüllt aus der
  ``document.motions``-Liste des aktiven Rigs. Bei Auswahl
  eines Eintrags wird diese Bewegung abgespielt; dabei wird
  keine ``motion_lines``-Zeile gesprochen (diese antworten nur
  auf einen Klick auf einen Trefferbereich).
* **Apply expression**-Untermenü — gefüllt aus
  ``document.expressions`` des Rigs. Jeder Eintrag ist abgehakt,
  solange sein Ausdruck aktiv ist; die Auswahl fügt das
  Parameter-Overlay des Ausdrucks hinzu, eine erneute Auswahl
  entfernt es wieder.
* **Pose**-Untermenü — ein Untermenü pro Pose-Gruppe des Rigs
  (beschriftet mit dem Anzeigenamen der Gruppe, sonst mit ihrer ID),
  das die Mitglieder der Gruppe auflistet; das sichtbare Mitglied ist
  abgehakt, die Auswahl eines anderen zeigt stattdessen dieses an.
  Deaktiviert, wenn das Rig keine Pose-Gruppen hat.
* Fünf aktivierbare Top-Level-Umschalter: **Lock position**,
  **Click-through**, **Always on bottom**, **Hide on fullscreen**,
  **Speech bubble** — schneller Zugriff auf dieselben Umschalter
  im Workspace-Tab.
* **Size**-Untermenü — Klein / Mittel / Groß; die aktuelle
  Voreinstellung ist angekreuzt.

Die Bewegungs- / Ausdrucks-Untermenüs sind deaktiviert, wenn
kein Rig geladen ist.

**System-Tray-Symbol**

Ein Tray-Symbol (nur auf Plattformen mit Tray-Unterstützung
instanziiert) bietet eine vierte Oberfläche für die häufigsten
Aktionen:

* Linksklick schaltet die Sichtbarkeit des Pets um.
* Rechtsklick öffnet ein Menü mit **Show pet** (aktivierbar),
  **Click-through**, **Open puppet…**, **Hide pet**.
* Die aktivierbaren Show- / Click-through-Einträge spiegeln den
  Aktivierungszustand des Workspaces über ``sync_visibility`` /
  ``sync_click_through`` wider, sodass sie synchron bleiben,
  unabhängig davon, wo der Benutzer den entsprechenden Schalter
  umlegt.

Live-Treiber
^^^^^^^^^^^^

Jeder Live-Treiber wird beim ersten Aktivieren träge erstellt,
sodass ein ruhendes Pet null Timer- / Thread-Kosten für Treiber
verursacht, die Sie nie einschalten. Der Zustand jedes Treibers
wird gespeichert; aktivieren, Imervue schließen und neu starten
stellt das Rig mit denselben laufenden Treibern wieder her. Das
Overlay selbst erscheint beim Start nur, wenn **Show the pet when
Imervue starts** in der Window-Gruppe des Tabs angekreuzt ist.

.. list-table::
   :header-rows: 1
   :widths: 22 50 28

   * - Treiber
     - Was er tut
     - Optionale Abhängigkeit
   * - **Auto idle**
     - Atem + subtiles Driften auf Standardparametern
       (``ParamBreath`` usw.), damit die Figur lebendig aussieht,
       wenn sonst nichts animiert.
     - keine
   * - **Idle motions**
     - Wählt zufällig eine Bewegung aus der ``Idle``-Gruppe des
       Rigs und spielt sie ab — eine sofort beim Einschalten,
       danach alle paar Sekunden. Tritt zurück, solange eine
       Nicht-Idle-Bewegung läuft.
     - keine
   * - **Auto-blink**
     - Schließt und öffnet die Augen auf einer weichen
       Kosinuskurve etwa alle 4,5 s. Der Treiber erzwingt das
       Schreiben des Parameters, damit andere Treiber, die
       Augenöffnungswerte berühren, das Blinzeln nicht
       unterdrücken.
     - keine
   * - **Drag-track head**
     - Kopf + Augen drehen sich zum Cursor, während er sich
       über das Pet bewegt. Steuert
       ``ParamAngleX`` / ``ParamAngleY`` / ``ParamEyeBallX`` /
       ``ParamEyeBallY``.
     - keine
   * - **Mouse gaze**
     - Augen und Kopf folgen dem Cursor überall auf dem
       Bildschirm, relativ zur Mitte des Pets (die Augen führen).
       Steuert dieselben vier Parameter.
     - keine
   * - **Mic lip-sync**
     - Die RMS-Amplitude des Mikrofons steuert
       ``ParamMouthOpenY``.
     - ``sounddevice``
   * - **Webcam tracking**
     - MediaPipe FaceLandmarker liest Ihre Webcam mit ~30 FPS
       und steuert Kopfpose + Augenöffnungs- + Mundöffnungs-
       Parameter. Für das Pet öffnet sich kein Vorschaufenster
       (die Kameravorschau gehört zum Puppet-Tab).
     - ``opencv-python`` + ``mediapipe``

Die beiden Treiber mit optionalen Abhängigkeiten degradieren
elegant: Wenn das benötigte Paket nicht installiert ist, springt
das Kontrollkästchen beim Umschalten zurück und das Statuslabel
des Workspaces zeigt einen Hinweis "install sounddevice" /
"install opencv-python + mediapipe".

Pet-Skript — eigene Stimme und geplante Ereignisse
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Die Sprechblase des Pets greift auf eine JSON-Datei zurück, die
Sie verfassen und über die Gruppe **Pet script** im Tab laden
können. Das Skript steuert fünf Dinge:

* **Greetings** — standardmäßige Klickzeilen, wenn nichts
  Spezifischeres passt.
* **Time-of-day greetings** — Begrüßungen für das Tageszeitband
  der lokalen Uhr (``morning`` 05–11 Uhr, ``afternoon`` 12–17 Uhr,
  ``evening`` 18–21 Uhr, ``night`` 22–04 Uhr), verwendet vor den
  einfachen Begrüßungen; ein Band ohne Zeilen fällt auf diese
  zurück.
* **Hit-area responses** — Zeilen-Buckets pro ``HitArea.id``.
* **Motion lines** — Zeilen-Buckets pro Bewegungsname,
  gesprochen, wenn ein Klick auf einen Trefferbereich diese
  Bewegung abspielt (nicht, wenn eine Bewegung aus dem
  Kontextmenü gestartet wird).
* **Scheduled chimes** — timergesteuerte Zeilen, die alle
  ``every_seconds`` monotoner Wanduhrzeit ausgelöst werden.

Schema (versioniert — zukünftige Felder sind
vorwärtskompatibel):

.. code-block:: json

   {
     "version": 1,
     "name": "Imeru — cheerful voice",
     "greetings": [
       "Hi!", "Hello hello!", "Need a break?"
     ],
     "time_of_day_greetings": {
       "morning": ["Good morning!"],
       "night": ["Still up?"]
     },
     "hit_responses": {
       "HitAreaHead": ["Hey, my head!", "Stop poking!"],
       "HitAreaBody": ["Hehe~", "Pat pat?"]
     },
     "motion_lines": {
       "wave": ["Hi!", "Hello!"],
       "curtsy": ["Cheers!"]
     },
     "scheduled": [
       {"every_seconds": 1800, "messages": ["Stretch break!"]}
     ]
   }

Laderegeln:

* Listen werden pro Bucket im Round-Robin-Verfahren abgetastet,
  damit der Benutzer nicht zweimal hintereinander dieselbe
  Zeile sieht.
* Unbekannte Top-Level-Schlüssel werden ignoriert
  (Vorwärtskompatibilität — eine zukünftige v2-Datei lädt
  weiterhin auf einer v1-Laufzeit).
* Müllige Listeneinträge (falscher Typ, fehlerhafte geplante
  Einträge, null / negative ``every_seconds``) werden
  übersprungen — eine fehlerhafte Zeile lässt nicht das
  gesamte Laden scheitern. Nur völlig nicht parsbares JSON
  löst einen Fehler aus und zeigt den Pfad im Statuslabel.
* Die Kaskade Trefferbereich / Bewegung / Begrüßung ist
  geschichtet: Ein Linksklick konsultiert zuerst
  ``hit_responses[area.id]``, dann ``motion_lines[area.motion]``,
  dann ``time_of_day_greetings``, dann ``greetings``, dann den
  eingebauten Standard-Begrüßungssatz als Untergrenze.
* Die Zeitverfolgung verwendet ``time.monotonic``, damit das
  Aufwachen eines Laptops aus dem Standby oder ein Sprung der
  Systemuhr nicht zu einer Salve aufgestauter Ereignisse
  führen kann.

**Reset to default** verwirft das Benutzerskript und kehrt zum
eingebauten Begrüßungssatz zurück; der gespeicherte Skriptpfad
wird gelöscht, damit der nächste Start ihn nicht erneut lädt.

Ein funktionierendes Beispiel liegt unter
``../Rigora/examples/desktop_pet/imeru.petscript.json`` — sechs
Begrüßungen, eine Zeile für jede Tageszeit, zwei
Trefferbereichs-Buckets (``Head`` / ``Body``), Zeilen für fünf
Motions (wave / greet / surprised / sleepy / shy) und eine
30-minütige Stretch-Erinnerung. Die Bucket-Namen sind Imerus
Trefferbereiche, sodass ihr Kopf und Körper auf Klicks antworten;
ein Rig, dessen Trefferbereiche die Cubism-Namen verwenden
(``HitAreaHead`` / ``HitAreaBody``), braucht Buckets unter diesen
Namen.

Persistenz
^^^^^^^^^^

Der gesamte Desktop-Pet-Zustand wird über
``user_setting_dict["desktop_pet"]`` (ein Slot in der
Standard-Imervue-Benutzereinstellungsdatei) hin und her
gespeichert. Jedes Feld hat beim Laden einen Standardwert +
Bereichs-Klemmung, sodass eine beschädigte Einstellungsdatei
den Start nicht zum Absturz bringen kann.

.. list-table:: Persistierte Felder
   :header-rows: 1
   :widths: 28 18 54

   * - Feld
     - Standard
     - Hinweise
   * - ``last_rig_path``
     - ``""``
     - Beim Start automatisch wiederhergestellt, wenn die
       Datei noch existiert.
   * - ``script_path``
     - ``""``
     - Beim Start automatisch wiederhergestellt, wenn das
       Skript noch parst; ein unlesbares Skript fällt
       stillschweigend auf Standardwerte zurück.
   * - ``position``
     - ``[-1, -1]``
     - Bildschirmkoordinate ``(x, y)`` vom letzten
       Ziehen-Loslassen. ``-1, -1`` (nie gespeichert) bedeutet
       "rechte untere Ecke verwenden". Fehlt der gespeicherte
       Monitor, wird die Position in den ersten Bildschirm
       geklemmt.
   * - ``size_preset``
     - ``"medium"``
     - Einer von ``small`` / ``medium`` / ``large``.
   * - ``opacity``
     - ``1.0``
     - Werte außerhalb des Bereichs werden auf ``[0.1, 1.0]``
       geklemmt; nur ein nicht numerischer Wert fällt auf den
       Standard zurück.
   * - ``click_through``
     - ``false``
     -
   * - ``anchor_locked``
     - ``false``
     -
   * - ``always_on_bottom``
     - ``false``
     - Gegenseitig ausschließend mit immer-im-Vordergrund.
   * - ``hide_on_fullscreen``
     - ``true``
     - Setzen Sie auf ``false``, um das Pet während des
       Vollbildmodus sichtbar zu halten.
   * - ``snap_threshold``
     - ``24``
     - Geklemmt auf ``[0, 200]`` px.
   * - ``drivers``
     - ``auto_idle``, ``idle_motion``, ``auto_blink``
       ``true``; die übrigen ``false``
     - Unter-Dict, indiziert nach Treiber-ID (``auto_idle``,
       ``idle_motion``, ``auto_blink``, ``drag_track``,
       ``mouse_gaze``, ``mic_lipsync``, ``webcam_tracking``).
       Unbekannte Schlüssel werden für die
       Vorwärtskompatibilität unverändert hin und her
       gespeichert.
   * - ``show_on_launch``
     - ``false``
     - Gesetzt über **Show the pet when Imervue starts** in der
       Window-Gruppe des Tabs. Rig und Treiber werden beim Start
       in jedem Fall wiederhergestellt; das Overlay erscheint
       nur, wenn dies aktiviert ist.
   * - ``speech_enabled``
     - ``true``
     - Wenn false, erscheint die Sprechblase nie.
   * - ``hotkeys_enabled``
     - ``false``
     - Gesetzt über **Enable global hotkeys (needs pynput)** in der
       Gruppe Global hotkeys des Tabs.
   * - ``hotkeys``
     - ``{}``
     - ``{action: key}``-Überschreibungen der Standardwerte
       ``ctrl+shift+p`` (anzeigen / verstecken), ``ctrl+shift+l``
       (sperren), ``ctrl+shift+t`` (Click-Through) und
       ``ctrl+shift+space`` (jetzt sprechen), gesetzt über die
       Tastenfelder der Gruppe Global hotkeys. Eine Taste, die
       bereits eine andere Aktion nutzt, wird dort abgelehnt;
       gespeicherte Tasten, die sich zwei Aktionen teilen, werden
       beim Öffnen des Tabs in der Statuszeile genannt.

Das Merge-Verhalten des Einstellungs-Dicts ist eine Ebene tief:
Ältere Einstellungsdateien, denen neuere Schlüssel fehlen,
erzeugen beim Laden weiterhin ein vollständiges Zustands-Dict
(Standardwerte füllen die Lücken); neuere Schlüssel, die Sie
gespeichert haben, überleben ein Downgrade auf eine ältere
Laufzeit, die nichts davon weiß.

Ein neues Pet erstellen
^^^^^^^^^^^^^^^^^^^^^^^

Jede ``.puppet``-Datei funktioniert als Desktop-Pet-Figur — der
Desktop-Pet-Tab ist rein eine Renderer- + Interaktionshülle;
das Authoring des Rigs erfolgt im Puppet-Tab (siehe
*Puppet-Arbeitsbereich (Puppet-Tab)*).

So erstellen Sie Ihr eigenes Pet-Rig:

#. Wechseln Sie zum Puppet-Tab und importieren Sie eine
   Grafik über **File > Import PNG…** oder **File > Import PSD…**,
   oder ziehen Sie ein Cubism-Modell über
   **File > Import Cubism…** hinein.
#. Erstellen Sie Rotations- / Warp-Deformer, Parameter,
   Bewegungen, Ausdrücke und (optional) Trefferbereiche, die
   an Körperteile gebunden sind, damit der Linksklick-Handler
   des Desktop-Pets Bewegungen auslösen kann.
#. Speichern Sie das Rig über **File > Save As…** in ein
   ``.puppet``-Zip.
#. Wechseln Sie zurück zum Desktop-Pet-Tab und laden Sie die
   neue Datei über **Open Puppet…**.

Wenn Ihr Rig ``HitArea``-Einträge definiert, können Sie
Sprechblasen-Zeilen pro Trefferbereich in einer
``.petscript.json`` verfassen, deren ``hit_responses``-Schlüssel
mit den Bereichs-IDs übereinstimmen.

Integrations-Plugin
^^^^^^^^^^^^^^^^^^^

Das Plugin **Desktop Pet Integrations** (``Plugins`` > ``Download Plugins``, Kategorie
``plugins``, Name ``pet_integrations``) lässt das Pet auf die Außenwelt reagieren. Es fügt
``Plugins`` > ``Desktop Pet Integrations`` hinzu, mit einem Eintrag pro Integration und einem
Eintrag ``Settings…`` für deren Optionen; ein Eintrag lässt sich einschalten, sobald das Pet
angezeigt wurde, installiert zuerst das optionale Paket, das er braucht, und bleibt über
Neustarts hinweg aktiv. Es ist zugleich das ausgearbeitete Beispiel für ein Plugin, das das Pet
erweitert — siehe *Plugins schreiben* und ``on_pet_created``.

.. list-table::
   :header-rows: 1
   :widths: 22 56 22

   * - Integration
     - Was das Pet tut
     - Benötigt
   * - Auf OBS-Ereignisse reagieren
     - Spielt eine Bewegung aus der Gruppe ``Stream``, ``Record`` oder ``Scene`` ab, wenn Streaming
       oder Aufnahme startet oder stoppt oder die Szene wechselt. Host, Port und Passwort des
       WebSocket-Servers von OBS stellen Sie in ``Settings…`` ein
     - ``obs-websocket-py`` (wird bei der ersten Verwendung installiert); OBS mit
       eingeschaltetem WebSocket-Server
   * - Auf den Twitch-Chat reagieren
     - Tritt dem Chat eines Kanals bei und spielt die einem Schlüsselwort zugeordnete
       Bewegungsgruppe ab, sobald eine Nachricht es enthält (ohne Beachtung der
       Groß-/Kleinschreibung; Zeilen ``keyword = Group`` in ``Settings…``). ``=hi`` trifft nur
       eine Nachricht, die genau "hi" lautet, ``!dance*`` eine, die mit "!dance" beginnt,
       ``/go+al/`` einen regulären Ausdruck; die erste passende Zeile gewinnt
     - Ein Kanalname und ein ``oauth:``-Token
   * - Lokaler Webhook (127.0.0.1)
     - Lauscht auf ``http://127.0.0.1:9876/trigger`` (Port in ``Settings…``) auf einen JSON-POST
       ``{"group": "Wave", "speech": "Hi!"}`` — jedes der beiden Felder darf fehlen — von
       Skripten, Stream Deck oder Automatisierungswerkzeugen. Ist ein Token gesetzt, müssen
       Anfragen ``Authorization: Bearer <token>`` senden; Anfragen von einer entfernten Webseite werden
       abgelehnt
     - Nichts weiter
   * - Auf Windows-Benachrichtigungen reagieren
     - Spielt die Gruppe ``Notify`` ab und spricht den Titel der Benachrichtigung aus, wenn eine
       andere App eine Windows-Benachrichtigung anzeigt; Apps, die unter den ignorierten App-IDs
       stehen, werden übersprungen. Windows fragt beim ersten Mal nach dem Zugriff auf
       Benachrichtigungen
     - Windows; die ``winrt``-Benachrichtigungspakete (werden bei der ersten Verwendung
       installiert)

Der lokale Webhook und die VTube Studio API lehnen ``Origin: null`` auch mit gültigem Token ab, da Webseiten in einer Sandbox diesen Wert senden können. Native Clients ohne ``Origin``-Header und über localhost bereitgestellte Seiten bleiben unter den konfigurierten Authentifizierungsbedingungen unterstützt. Ein Browser kann auch bei direkt von der Festplatte geöffneten Seiten ``null`` senden; stellen Sie solche Seiten über localhost bereit.

Ein Rig reagiert nur auf die Bewegungsgruppen, die es hat; eine fehlende Gruppe spielt nichts ab.

Fehlerbehebung
^^^^^^^^^^^^^^

**Das Pet erscheint in einem grauen Rechteck statt vollständig
transparent zu sein.** Das OS-Level-Attribut für durchscheinende
Hintergründe erfordert eine alpha-fähige GL-Oberfläche plus
passende Attribute auf dem eingebetteten GL-Widget. Stellen Sie
sicher, dass kein Fenstermanagement-Tool eines Drittanbieters
das Attribut ``WA_TranslucentBackground`` auf dem Overlay-Fenster
überschreibt (einige benutzerdefinierte Fenstermanager unter
Linux tun dies). Unter Windows / macOS sollte es einfach
funktionieren.

**"Load bundled Imeru" meldet, dass die Datei nicht gefunden wurde.** Im installierten Rigora fehlt die
Datei der Figur. Installieren Sie Rigora erneut.

**Das Pet spricht nicht, wenn es angeklickt wird.** Drei
Prüfungen:

#. Stellen Sie sicher, dass der Umschalter **Speech bubble on
   click** aktiviert ist (im Tab oder im Rechtsklick-Menü).
#. Wenn Sie ein benutzerdefiniertes Skript geladen haben,
   überprüfen Sie, ob das JSON parst — das Statuslabel des
   Tabs zeigt den Ladefehler.
#. Wenn **Click-through** aktiviert ist, geht der Klick an das
   Fenster hinter dem Pet; schalten Sie es im Tab oder im
   Tray-Menü aus. (Bei aktivierter Sprechblase erhält jeder
   Klick eine Zeile: Ein Rig ohne Trefferbereiche spielt keine
   Bewegung ab, aber der Klick begrüßt Sie trotzdem.)

**Das Kontrollkästchen Webcam-Tracking springt zurück.**
Webcam-Tracking benötigt ``opencv-python`` und ``mediapipe``,
installiert in derselben Python-Umgebung, in der Imervue läuft.
Installieren Sie mit ``pip install opencv-python mediapipe``.
Kreuzen Sie das Kontrollkästchen nach der Installation erneut an.
Das Pet öffnet kein Vorschaufenster; um zu sehen, was die Kamera
erkennt, schalten Sie **Webcam tracking** im Puppet-Tab ein, der
die Gesichtsmerkmale anzeigt.

**Das Pet blendet sich nicht automatisch während
Vollbild-Apps aus.** Der Vollbild-Detektor fragt das
Vordergrundfenster mit 1 Hz ab. Unter Windows verwendet er die
Win32-API ``GetWindowRect``; unter macOS / Linux gibt es kein
zuverlässiges plattformübergreifendes Äquivalent, und er ist
ein Leerlauf (das Pet bleibt sichtbar). Für Windows: stellen
Sie sicher, dass **Hide when other app is fullscreen**
aktiviert ist, und überprüfen Sie, ob das Vollbildfenster
tatsächlich ≥ 99 % desselben Monitors wie das Pet abdeckt.

**Die Position des Pets driftet zwischen den Starts vom
Bildschirm ab.** Dies passiert, wenn der Bildschirm, auf dem
das Pet war, beim nächsten Start nicht mehr verbunden ist
(Laptop-Dock, zweiter Monitor abgesteckt). Das Pet wechselt in
diesem Fall auf den ersten Bildschirm, mit seiner gespeicherten
Position in ihn geklemmt — ziehen Sie es an die gewünschte Stelle und
der nächste Speichervorgang überschreibt die veraltete Position.

----

Fenster und System
------------------

Wie Imervue Ihre Bildschirme nutzt und wie es mit dem Betriebssystem zusammenarbeitet.

Mehrfenster
^^^^^^^^^^^

``File`` > ``New Window`` öffnet ein weiteres unabhängiges Imervue-Fenster. Jedes Fenster kann einen anderen Ordner durchsuchen.

Workspace-Layout-Presets
^^^^^^^^^^^^^^^^^^^^^^^^

``File`` > ``Window Layouts…`` erfasst die aktuelle Fenstergeometrie, Dock- / Toolbar-
Anordnung, die Aufteilung zwischen Baum und Betrachter und den aktiven Wurzelordner unter einem Namen — und
lässt Sie dann zwischen gespeicherten Layouts wechseln. Die Dock-Layouts der Tabs Imervue und Modify
werden ebenfalls gespeichert, der aktive Tab nicht. Der Dialog unterstützt Aktuelles speichern,
Laden, Umbenennen und Löschen. Workspaces bleiben in ``user_setting.json``
(unter dem Schlüssel ``workspaces``) erhalten und überstehen Sitzungen hinweg.

.. tip::
   Bauen Sie einen **Browse**-Workspace mit breitem Baum neben dem Betrachter,
   und einen separaten **Focus**-Workspace mit schmal gezogenem Baum und
   geschlossenen Docks, die Sie nicht brauchen. Ein Klick bringt Ihr ganzes
   Fenster für jede Aufgabe in die richtige Form.

Als Hintergrundbild festlegen
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Rechtsklick im Deep-Zoom-Modus > ``Set as Wallpaper``, um das aktuelle Bild als Desktop-Hintergrundbild zu setzen.

Unterstützt unter Windows, macOS und Linux (GNOME).

Windows färbt den Desktop schwarz und meldet trotzdem Erfolg, wenn es eine Datei nicht decodieren kann. Ein Bild, das kein JPEG, PNG oder BMP ist – Kamera-RAW, HEIC, PSD, TGA, WebP und die übrigen Formate, die Imervue öffnet –, und ein Foto, das erst aufgerichtet werden muss, werden deshalb als JPEG-Kopie dessen übergeben, was der Viewer zeigt. Die Kopie liegt in ``%LOCALAPPDATA%\Imervue\wallpaper`` (unter macOS und Linux ``~/.local/share/imervue/wallpaper``); nur die neueste wird behalten.

Dateizuordnung (Windows)
^^^^^^^^^^^^^^^^^^^^^^^^

Imervue als Bildbetrachter im Windows-Explorer registrieren:

1. ``File`` > ``File Association`` > ``Register 'Open with Imervue'``
2. Administrationsrechte sind nicht nötig: Die Registrierung schreibt in die Registry des aktuellen Benutzers.
3. Nach der Registrierung Rechtsklick auf ein beliebiges Bild im Explorer, um die ``Open with Imervue``-Option zu sehen.

Zum Entfernen: ``File`` > ``File Association`` > ``Remove file association``.

Sprache
^^^^^^^

Die Oberflächensprache lässt sich über ``View`` > ``Language`` umschalten:

- English
- Traditional Chinese (繁體中文)
- Simplified Chinese (简体中文)
- Korean (한국어)
- Japanese (日本語)

Die neue Sprache gilt sofort für alle offenen Fenster, Menüs und Dialoge; ein
Neustart ist nicht nötig. Jeder Eintrag ist in seiner eigenen Sprache benannt (in Klammern der Name in der aktuellen Sprache), und die verwendete Sprache ist abgehakt. Beim allerersten Start wird die Systemsprache verwendet, wenn sie zu den fünf integrierten gehört, sonst Englisch.

Plugins können eigene Sprachen hinzufügen. **Español** wird genau so bereitgestellt:
Installiere das Plugin ``spanish_translation`` über den Plugin-Downloader, und es erscheint im
``View`` > ``Language`` neben den fünf eingebauten Sprachen. Ein Plugin kann auch Übersetzungen zu
einer bestehenden Sprache beisteuern; bereits vorhandene Schlüssel werden nie überschrieben,
ein Plugin kann also keine mitgelieferte Zeichenkette kaputt machen.

----

Plugin-System
-------------

Imervue unterstützt Plugins für erweiterte Funktionalität.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Aktion
     - Menü
   * - Installierte Plugins anzeigen
     - ``Plugins`` > ``Manage Plugins``
   * - Neue Plugins herunterladen
     - ``Plugins`` > ``Download Plugins`` — Die Liste zeigt die Downloadgröße jedes Plugins und ``Update available``, wenn eine installierte Kopie vom Repository abweicht; nach einem Download werden die Plugins (nach Bestätigung) neu geladen, ein Neustart ist nicht nötig.
   * - Plugin-Ordner öffnen
     - ``Plugins`` > ``Open Plugin Folder``
   * - Plugins neu laden
     - ``Plugins`` > ``Reload Plugins``

``Manage Plugins`` zeigt auch, was einem Plugin noch fehlt, etwa ein Paket oder ein Modell, und warum
eines nicht geladen werden konnte. Entfernen Sie dort das Häkchen, wenn ein Plugin nicht mehr geladen,
aber auch nicht gelöscht werden soll, und wählen Sie dann ``Reload Plugins`` oder starten Sie Imervue
neu. Sind mehrere Fenster geöffnet, laden Sie die Plugins in jedem davon neu.

Plugins schreiben
^^^^^^^^^^^^^^^^^

Ein Plugin ist ein Python-Paket in ``plugins/<name>/`` — in einem Quellcode-Checkout neben dem
Paket ``Imervue``, in einem paketierten Build neben der ausführbaren Datei (``Plugins`` > ``Open
Plugin Folder`` öffnet den Ordner). Seine ``__init__.py`` setzt ``plugin_class`` auf eine
Unterklasse von ``Imervue.plugin.plugin_base.ImervuePlugin``; eine einzelne ``.py``-Datei in
``plugins/`` wird ebenfalls geladen (verwendet wird ihre erste ``ImervuePlugin``-Unterklasse),
der Plugin-Downloader verteilt aber nur Pakete. Die Klassenattribute ``plugin_name``,
``plugin_version``, ``plugin_description`` und ``plugin_author`` sind optional (standardmäßig
``"Unnamed Plugin"``, ``"0.0.1"`` und leere Zeichenketten). Jedes Hauptfenster erzeugt seine
eigene Instanz jedes Plugins und übergibt sich selbst, sodass ein Hook ``self.main_window`` und
``self.viewer`` (den ``GPUImageView``) verwenden kann. Überschreiben Sie nur die Hooks, die Sie
brauchen; jeder Aufruf ist abgesichert, sodass eine Ausnahme unter dem Namen des Plugins
protokolliert wird, statt Imervue anzuhalten. Die vollständige Anleitung mit Beispielen ist
`PLUGIN_DEV_GUIDE.md <https://github.com/Jeffrey-Tool-Projects/Imervue/blob/main/PLUGIN_DEV_GUIDE.md>`_.
Neben Hooks kann ein Plugin dem Stapelexport einen weiteren Renderer für Develop-Rezepte geben,
indem es in ``on_plugin_loaded()`` einen ``BackendProvider`` mit
``Imervue.image.develop_backends.register`` registriert; das Plugin GPU Develop ist das Beispiel.

Ein Dialog, der bei **OK** eine Bildtransformation ausführt, kann die Schaltflächenzeile, die
Installation optionaler Pakete, den Worker-Thread und den Toast mit dem Ergebnis von
``Imervue.plugin.tool_dialog.ToolDialogMixin`` übernehmen: Er setzt ``output_suffix`` und die
Toast-Schlüssel und gibt die Transformation aus ``_transform()`` zurück. Ein Plugin, das Code des
Hauptprogramms importiert, der erst nach älteren Versionen hinzugekommen ist, nennt die benötigte
Plugin-API-Version in einer Datei ``plugin.json`` neben seiner ``__init__.py``
(``{"min_api_version": 2}``). ``Plugins`` > ``Download Plugins`` lehnt ein solches Plugin auf einem
zu alten Imervue ab und behält eine bereits installierte Kopie, wobei die benötigte Version in der
Statuszeile steht; der Plugin-Loader überspringt es, ohne es zu importieren, und schreibt den Grund
ins Protokoll.

.. list-table::
   :header-rows: 1
   :widths: 28 40 32

   * - Hook
     - Aufgerufen, wenn
     - Argumente / Rückgabe
   * - ``register_languages()`` (Klassenmethode)
     - Auf der Plugin-Klasse, bevor jede Instanz erzeugt wird (bei jedem Laden und bei ``Reload
       Plugins``), sowie beim Start, bevor das Hauptfenster gebaut wird, wenn die gespeicherte
       Sprache keine eingebaute ist; dieser Startdurchlauf importiert jedes Plugin und führt sonst
       nichts aus
     - Keine Argumente. Rufen Sie hier ``language_wrapper.register_language(language_code,
       display_name, word_dict)`` auf; ein eingebauter Sprachcode wird abgelehnt. Eine
       Zeichenkette, die leer ist oder deren ``{placeholders}`` von denen der englischen
       abweichen, wird verworfen und protokolliert (der eingebaute Text erscheint), und fehlende
       Schlüssel werden protokolliert. Der Rückgabewert wird ignoriert; eine Ausnahme wird
       protokolliert, und das Plugin wird trotzdem geladen
   * - ``on_plugin_loaded()``
     - Direkt nachdem die Instanz erzeugt wurde: während das Hauptfenster gebaut wird und erneut
       nach ``Plugins`` > ``Reload Plugins``
     - Keine Argumente; Rückgabewert wird ignoriert
   * - ``get_translations()``
     - Direkt nach ``on_plugin_loaded()``, einmal pro Laden
     - Gibt ``{language_code: {key: text}}`` zurück (Standard ``{}``). Die Zeichenketten werden in
       die Sprachtabellen übernommen; bereits vorhandene Schlüssel werden nie überschrieben, und
       unbekannte Sprachcodes werden übersprungen. Eine leere Zeichenkette oder eine, deren
       ``{placeholders}`` von denen der englischen Zeichenkette desselben Schlüssels in den
       zurückgegebenen Daten abweichen, wird verworfen; die Probleme werden protokolliert
   * - ``on_build_main_tabs(tabs)``
     - Einmal, während das Hauptfenster gebaut wird, nach den vier eingebauten Tabs und vor
       ``on_build_menu_bar``; ``Reload Plugins`` führt ihn nicht erneut aus
     - ``tabs``: das oberste ``QTabWidget`` des Hauptfensters; einen Tab fügen Sie mit
       ``tabs.addTab(widget, label)`` hinzu. Rückgabewert wird ignoriert
   * - ``on_build_menu_bar(plugin_menu)``
     - Einmal, nachdem das gemeinsame ``Plugins``-Menü gebaut wurde, und erneut nach ``Reload
       Plugins``
     - ``plugin_menu``: das ``Plugins``-``QMenu`` (nicht die ``QMenuBar``). Einträge, die ein
       Plugin hier irgendwo in der Menüleiste hinzufügt, werden beim Neuladen entfernt.
       Rückgabewert wird ignoriert; mit ``menu_section = "develop"`` (oder einem anderen Abschnitt der Menüs Image, Library oder Tools) erhält es stattdessen dieses Untermenü
   * - ``on_build_context_menu(menu, viewer)``
     - Jedes Mal, wenn das Rechtsklickmenü des Viewers gebaut wird, nach den eingebauten Einträgen
       und kurz bevor es sich öffnet
     - ``menu``: das Kontext-``QMenu``; ``viewer``: der ``GPUImageView``. Rückgabewert wird
       ignoriert
   * - ``on_folder_opened(folder_path, image_paths, viewer)``
     - Wenn der Scan eines geöffneten Ordners abgeschlossen ist
     - ``folder_path``: der Ordner; ``image_paths``: jedes Bild, das der Scan gefunden hat.
       Rückgabewert wird ignoriert
   * - ``on_image_loaded(image_path, viewer)``
     - Jedes Mal, wenn ein Bild im Deep Zoom in voller Größe angezeigt wird, egal wie es geöffnet
       wurde, und erneut, wenn es nach einer Bearbeitung neu geladen wird; nicht für die
       niedrig aufgelöste Vorschau, die angezeigt wird, während ein großes Bild dekodiert
     - ``image_path``: der Pfad des Bildes. Rückgabewert wird ignoriert
   * - ``on_image_switched(image_path, viewer)``
     - Wenn Weiter / Zurück (einschließlich des Umlaufs an beiden Enden der Liste) zu einem anderen
       Bild wechselt, sobald dessen Laden beginnt; ``on_image_loaded`` folgt, sobald es angezeigt
       wird. Das Öffnen eines Bildes aus dem Raster oder dem Filmstreifen ruft ihn nicht auf
     - ``image_path``: das neue aktuelle Bild. Rückgabewert wird ignoriert
   * - ``on_image_deleted(deleted_paths, viewer)``
     - Nachdem Bilder im Viewer — das aktuelle Bild oder die ausgewählten Miniaturansichten — oder
       im Ordnerbaum weich gelöscht (auf den Rückgängig-Stapel gelegt) wurden; nicht für eine
       Datei, die der Baum direkt in den Papierkorb schickt, weil sie nicht in der Bildliste steht
     - ``deleted_paths``: Liste der gelöschten Pfade. Rückgabewert wird ignoriert
   * - ``on_key_press(key, modifiers, viewer)``
     - Bei jedem Tastendruck, den der Viewer empfängt, vor seinen eingebauten Tasten und den
       Belegungen aus den Tastenkürzel-Einstellungen; die Plugins werden in Ladereihenfolge
       gefragt. Eine Taste, die ein Menü- oder Fenster-Tastenkürzel zuerst abfängt, erreicht den
       Viewer nie
     - ``key``: ein ``Qt.Key``-Code (int); ``modifiers``: ``Qt.KeyboardModifier``-Flags. Geben
       Sie ``True`` zurück, um die Taste zu konsumieren — spätere Plugins und die
       Standardbehandlung werden übersprungen; geben Sie ``False`` (Standard) zurück, um sie
       weiterzureichen. Eine Ausnahme zählt als ``False``
   * - ``on_pet_created(pet)``
     - Wenn der Desktop-Pet-Tab das Pet-Fenster erstellt, und direkt nachdem das Plugin geladen
       wurde (oder ``Reload Plugins`` läuft), falls das Pet bereits existiert
     - ``pet``: das Pet-Fenster. Plugins verwenden ``play_group(group)``, ``speak(line)``,
       ``speak_notification(line)``, ``speech_on``, ``setting(key, default)``,
       ``persist(**fields)``, ``add_integration(key, controller)`` /
       ``remove_integration(key)`` / ``integration(key)`` und die Signale ``hit_triggered``,
       ``moved`` und ``visibility_changed``. Rückgabewert wird ignoriert
   * - ``on_app_closing(main_window)``
     - Wenn das letzte Hauptfenster geschlossen wird, nachdem die Abfrage zu ungespeicherten
       Paint-Tabs bestätigt und die Einstellungen gespeichert wurden, kurz bevor die Plugins
       entladen werden; das Schließen eines anderen Fensters ruft ihn nicht auf
     - ``main_window``: das sich schließende ``ImervueMainWindow``. Rückgabewert wird ignoriert
   * - ``on_plugin_unloaded()``
     - Wenn das Fenster des Plugins geschlossen wird (nach ``on_app_closing`` beim letzten
       Fenster) und bevor ``Reload Plugins`` die Plugins erneut lädt; Plugins werden in
       umgekehrter Ladereihenfolge entladen
     - Keine Argumente; Rückgabewert wird ignoriert

----

Tastenkürzel-Referenz
----------------------

``Help`` > ``Keyboard & Mouse Shortcuts`` zeigt die Tasten so, wie sie gerade belegt sind. Unter
``File`` > ``Keyboard Shortcuts`` ändern Sie sie: Suchen Sie eine Aktion oder eine Taste, drücken Sie
die neue Kombination, oder wählen Sie **Clear**, um eine Aktion ohne Taste zu lassen. Bevor eine andere
Aktion ihre Taste verliert, fragt Imervue nach. ``Esc``, ``Enter`` und die Pfeiltasten lassen sich nicht
allein belegen.

Durchsuchen
^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Taste
     - Aktion
   * - ``Left`` / ``Right``
     - Vorheriges / nächstes Bild
   * - Pfeiltasten
     - Fokusrahmen über die Miniaturansichten bewegen
   * - ``Ctrl + Shift + Left`` / ``Right``
     - Zum vorherigen / nächsten Geschwisterordner mit Bildern springen
   * - ``Alt + Left`` / ``Alt + Right``
     - Verlauf vor / zurück (browserähnlich)
   * - ``Ctrl + G``
     - Zu Bildnummer springen
   * - ``X``
     - Zu einem zufälligen Bild springen
   * - Mausrad / Pinch
     - Heran-/Herauszoomen
   * - Horizontales Wischen
     - Vorheriges / nächstes Bild
   * - Mittelklick-Ziehen
     - Schwenken
   * - ``F``
     - Vollbild
   * - ``Shift + Tab``
     - Theatermodus (alles Chrome ausblenden)
   * - ``Ctrl + L``
     - Raster ↔ Liste (Detail) Anzeigemodus umschalten
   * - ``Shift + S``
     - Geteilte Ansicht (zwei Bilder nebeneinander)
   * - ``Shift + D`` / ``Ctrl + Shift + D``
     - Doppelseitenlesen / RTL (Manga)
   * - ``Ctrl + Shift + M``
     - Aktuelles Bild auf einem zweiten Monitor spiegeln
   * - ``Esc``
     - Zurück zu Miniaturansichten / Vollbild verlassen / Doppel- oder Listenmodus schließen
   * - ``W``
     - An Breite anpassen
   * - ``Shift + W``
     - An Höhe anpassen
   * - ``Shift + F``
     - An Fenster anpassen
   * - ``-`` / ``=``
     - Herauszoomen / hineinzoomen
   * - ``V``
     - Lesemodus: an Breite anpassen, zum Lesen scrollen, am Ende weiter zum nächsten Bild
   * - ``Home``
     - Ganzes Bild in das Fenster einpassen (im Grid: zurück nach oben)

Bearbeiten
^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Taste
     - Aktion
   * - ``E``
     - Das aktuelle Bild im Modify-Tab annotieren
   * - ``R``
     - Im Uhrzeigersinn drehen
   * - ``Shift + R``
     - Gegen Uhrzeigersinn drehen
   * - ``Ctrl + Z``
     - Rückgängig
   * - ``Ctrl + Shift + Z`` / ``Ctrl + Y``
     - Wiederherstellen
   * - ``Delete``
     - Bild löschen

Organisieren
^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Taste
     - Aktion
   * - ``0``
     - Favorit umschalten
   * - ``1`` -- ``5``
     - Bewerten (erneut drücken zum Löschen)
   * - ``F1`` -- ``F5``
     - Farbetikett: rot / gelb / grün / blau / lila (gleiche Taste zum Löschen)
   * - ``P``
     - Cull: Pick (Behaltflag)
   * - ``Shift + X``
     - Cull: Reject
   * - ``U``
     - Cull: Flag entfernen
   * - ``B``
     - Lesezeichen umschalten
   * - ``T``
     - Tags & Alben-Manager

Werkzeuge und Overlays
^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Taste
     - Aktion
   * - ``Ctrl + F`` / ``/``
     - Fuzzy-Suche mit Teilstring-Hervorhebung
   * - ``Ctrl + C``
     - Bild in Zwischenablage kopieren
   * - ``Ctrl + V``
     - Aus Zwischenablage einfügen
   * - ``H``
     - RGB-Histogramm
   * - ``F8`` / ``Ctrl + F8``
     - OSD-Info-Overlay / Debug-HUD (VRAM, Cache, Threads)
   * - ``Shift + P``
     - Pixel-Ansicht (ab 400 % zeigt RGB / HEX unter dem Cursor; das Raster, sobald ≤ 40.000 Bildpixel auf dem Bildschirm sind)
   * - ``Shift + M``
     - Farbmodi durchschalten (Normal / Graustufen / Invertieren / Sepia)
   * - ``L``
     - Lupe: ein Vergrößerungsglas, das dem Cursor folgt (auch über den Miniaturansichten)
   * - ``S``
     - Diashow
   * - ``Ctrl + Shift + P``
     - Command Palette — alle Menüaktionen und die reinen Tastaturbefehle (**Keyboard > …**), jeweils mit Taste; ein englischer Name findet einen Befehl in jeder Sprache; auf allen Tabs außer Paint
   * - ``Alt + M``
     - Letztes Macro auf der Auswahl wiederholen

Animierte Bilder
^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Taste
     - Aktion
   * - ``Space``
     - Abspielen / Pause
   * - ``,``
     - Vorheriger Frame
   * - ``.``
     - Nächster Frame
   * - ``[``
     - Verlangsamen
   * - ``]``
     - Beschleunigen

Paint
^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Taste
     - Aktion
   * - ``[`` / ``]``
     - Pinselgröße um etwa 15 % verkleinern / vergrößern, mit Größenanzeige auf der Leinwand
   * - ``Shift + [`` / ``Shift + ]``
     - Pinselgröße um 5 px verkleinern / vergrößern
   * - ``Ctrl + Z``
     - Rückgängig
   * - ``Ctrl + Shift + Z`` / ``Ctrl + Y``
     - Wiederholen
   * - ``Ctrl + X`` / ``Ctrl + C`` / ``Ctrl + V``
     - Ausgewählte Pixel der aktiven Ebene ausschneiden / kopieren (ohne Auswahl die ganze Ebene); die Zwischenablage als neue, ausgewählte Ebene an der Stelle einfügen, von der sie kopiert wurde
   * - ``Ctrl + A`` / ``Ctrl + D``
     - Alles auswählen / Auswahl aufheben
   * - ``Ctrl + 0`` / ``Ctrl + 1``
     - An Fenster anpassen / Originalgröße (100 %)
   * - ``X``
     - Vorder- / Hintergrundfarbe tauschen
   * - ``D``
     - Farben auf Schwarz / Weiß zurücksetzen
   * - ``Ctrl + Tab`` / ``Ctrl + Shift + Tab``
     - Nächster / vorheriger Paint-Tab

Die Werkzeugtasten stehen unter *Werkzeugpalette (linke Leiste)*; eine gehaltene Taste (etwa ``E`` beim Malen) leiht das Werkzeug bis zum Loslassen aus, ein kurzes Antippen wechselt wie gewohnt. Pinsel, Radierer, Weichzeichner, Wischfinger, Abwedler, Nachbelichter, Schwamm und Kopierstempel behalten jeweils ihre eigene Größe und Deckkraft. ``Settings`` > ``Shortcuts…`` im
Paint-Tab belegt die Tasten für Werkzeuge, Pinselgröße, Layer, Rückgängig / Wiederholen, Zwischenablage,
Alles auswählen, Auswahl aufheben, Ansicht und Farben neu (``Ctrl + Y`` bleibt eine zweite Taste für Wiederholen).

Video Edit
^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Taste
     - Aktion
   * - ``Space``
     - Play / Pause
   * - ``I`` / ``O``
     - Mark In / Mark Out am Abspielkopf
   * - ``A``
     - Den In–Out-Bereich als Segment hinzufügen
   * - ``S``
     - Das Segment unter dem Abspielkopf teilen
   * - ``T``
     - Das ausgewählte Segment kürzen
   * - ``D``
     - Das ausgewählte Segment duplizieren
   * - ``P``
     - Schnitt in Ausgabereihenfolge abspielen
   * - ``Delete``
     - Das ausgewählte Segment entfernen; ``Ctrl + Z`` / ``Ctrl + Y`` machen jede Änderung der Schnittliste rückgängig bzw. wiederholen sie, und ein anderes Video zu öffnen fragt, bevor die erstellten Segmente verworfen werden
   * - ``Left`` / ``Right``
     - Vorheriger / nächster Frame
   * - ``Shift + Left`` / ``Shift + Right``
     - 5 Sekunden zurück / vor
   * - ``Ctrl + G``
     - Zu einer Zeit im Quellvideo oder in der Schnittvorschau springen

Alternativ wählen Sie per Rechtsklick auf die Zeitleiste ``Go to Time…``. Geben Sie Sekunden wie ``62.35`` oder einen Zeitcode wie ``1:02.350`` ein. In der Vorschau zählt die Zeit nach Schnitten und Geschwindigkeitsänderungen. Sie können auch außerhalb des aktuellen Vorschaubereichs springen. Die Endzeit führt zur letzten abspielbaren Millisekunde der Vorschau.

Halten Sie die linke oder rechte Pfeiltaste für fortlaufende Einzelschritte gedrückt. Mit ``Shift`` springen Sie jeweils fünf Sekunden. Bearbeiten, Rückgängig, Wiederholen und Wiedergabe/Pause reagieren einmal pro Tastendruck. Das gilt auch für die Leertaste in der Vorschau.

----

Referenz der Menüs Image, Library und Tools
--------------------------------------------

Fährt man im Menü über einen Eintrag, zeigt er, was er tut — den ersten Satz seiner Zeile unten.

Jeder Eintrag der Menüs ``Image``, ``Library`` und ``Tools``, Untermenü für Untermenü, in Menüreihenfolge. Viele haben
weiter oben einen ausführlicheren Abschnitt; diese Liste ist das vollständige Verzeichnis.
Einträge, die eine neue Datei speichern, schreiben sie neben die Quelle und hängen ``_1``,
``_2`` … an, wenn der Name schon vergeben ist; mit "im Rezept gespeichert" markierte Einträge
sind nicht-destruktive Bearbeitungen der Entwicklungseinstellungen des Bildes. Plugins können
diesen Untermenüs eigene Einträge hinzufügen.

Develop (Non-Destructive) — nicht-destruktives Entwickeln
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Eintrag
     - Funktion
   * - ``Before / After Compare``
     - Zeigt das aktuelle Bild ohne und mit seinem Entwicklungsrezept in einer Ansicht, geteilt
       durch eine verschiebbare Trennlinie.
   * - ``Develop Presets…``
     - Speichere die Einstellungen des aktuellen Fotos als Vorgabe. Wenn du einen vorhandenen
       Namen beim Speichern eingibst, fragt Imervue nach. Mit Nein behältst du die bisherigen
       Einstellungen. Wähle zum Umbenennen einen freien Namen. Nach dem Speichern oder Umbenennen
       bleibt die Vorgabe ausgewählt. Wende die ganze Vorgabe auf ein Foto oder die Auswahl an
       oder übernimm nur ihre aktiven Einstellungen. Übernimmst du etwa nur die Belichtung,
       bleibt der Bildausschnitt jedes Fotos erhalten. Imervue überspringt unlesbare Fotos und
       speichert die Änderungen in einem Schritt. Schlägt das Speichern fehl, bleiben
       Einstellungen und Auswahl für einen neuen Versuch erhalten. Die Kachelansicht und der
       Filmstreifen zeigen die Änderungen auch bei Kopien mit gemeinsamen Einstellungen. Beim
       Zusammenführen bleiben ungespeicherte Reglerwerte erhalten, die die Vorgabe nicht ändert.
       Beim Sprachwechsel bleiben Namen und Auswahl erhalten, auch wenn eine Vorgabe wie eine
       Schaltfläche oder ein Hinweis heißt.

       Erkennt Imervue während der Bestätigung eine Änderung am Foto oder an der Vorgabe oder
       kann es die Bearbeitungen des Fotos nicht lesen, bleibt die Vorgabe erhalten. Prüfe
       Foto und Vorgabe und versuche es erneut. Ist eine Vorgabe nicht lesbar, wähle eine
       andere aus.
   * - ``Tone Curve``
     - Bearbeitet eine RGB-Master-Kurve sowie getrennte Rot-, Grün- und Blaukurven über einem
       Histogramm (Klicken fügt einen Punkt hinzu, Ziehen verschiebt ihn, Rechtsklick entfernt
       ihn); im Rezept gespeichert.
   * - ``Apply .cube LUT``
     - Wendet eine 3D- oder 1D-LUT im Adobe-Format ``.cube`` mit einstellbarer Intensität an; im
       Rezept gespeichert, und ``Clear`` entfernt sie.
   * - ``Split Toning``
     - Tönt Schatten und Lichter mit getrenntem Farbton und getrennter Sättigung, dazu ein
       Balance-Regler; im Rezept gespeichert.
   * - ``Local Adjustment Masks``
     - Fügt Pinsel-, Radial- und lineare Verlaufsmasken hinzu, jede mit eigenen Reglern für
       Belichtung, Helligkeit, Kontrast, Sättigung, Temperatur, Tönung, Lichter, Schatten und
       Kantenweichheit; im Rezept gespeichert.
   * - ``Layers``
     - Stapelt bis zu acht Text-, Bild- oder LUT-Overlay-Layer mit Deckkraft und den Mischmodi
       Normal, Multiplizieren, Negativ multiplizieren oder Ineinanderkopieren; im Rezept
       gespeichert.
   * - ``Levels``
     - Setzt Schwarzpunkt, Weißpunkt und Gamma; im Rezept gespeichert.
   * - ``Channel Mixer``
     - Baut jeden Ausgabekanal aus gewichteten Rot-, Grün- und Blau-Eingängen plus einem Offset
       neu auf, mit einem Monochrom-Modus für die Schwarzweiß-Umwandlung; im Rezept gespeichert.
   * - ``Gradient Map``
     - Bildet die Luminanz über einen vordefinierten Verlauf (Mono, Sepia, Cyanotype, Fire,
       Ocean, Magenta–Teal) mit einstellbarer Intensität ab, optional im perzeptuellen OkLCH
       gemischt; im Rezept gespeichert.
   * - ``Film Grain``
     - Fügt prozedurales Filmkorn mit Reglern für Intensität, Korngröße, Monochrom und Seed hinzu;
       im Rezept gespeichert.
   * - ``Lens Flare``
     - Fügt an einer gewählten Position einen synthetischen Blendenfleck mit Reglern für
       Intensität, Halo-Größe und Farbe hinzu; im Rezept gespeichert.
   * - ``Threshold / Posterize``
     - Wendet einen Schwarzweiß-Schwellwert (0 bis 255) an und / oder posterisiert jeden Kanal auf
       2 bis 64 Stufen; im Rezept gespeichert.
   * - ``Soft Proof``
     - Zeigt eine Vorschau des aktuellen Bildes durch ein gewähltes ICC-Ausgabeprofil, färbt
       Pixel außerhalb des Farbumfangs magenta und zählt sie; es wird nichts gespeichert.

Effekte (als Kopie speichern)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Eintrag
     - Funktion
   * - ``Auto Color Balance``
     - Entfernt Farbstiche mit der Methode Gray World, White Patch, Auto-Levels (Perzentil) oder
       Retinex, gemischt über einen Intensitätsregler, und speichert ``<name>_balanced.png``.
   * - ``Clarity / Dehaze``
     - Wendet die Lokalkontrast-Regler Dehaze, Clarity und Texture an und speichert
       ``<name>_local.png``.
   * - ``HSL / Color Mixer``
     - Passt Farbton, Sättigung und Luminanz getrennt für acht Farbbereiche (Rot bis Magenta) an
       und speichert ``<name>_hsl.png``.
   * - ``CLAHE (Local Equalize)``
     - Verstärkt den lokalen Kontrast mit kontrastbegrenztem adaptivem Histogrammausgleich
       (Clip-Limit und Kachelanzahl) auf der Luminanz und speichert ``<name>_clahe.png``.
   * - ``Flatten Background``
     - Entfernt einen weichen Hintergrundverlauf wie Lichtverschmutzung oder ungleichmäßige
       Beleuchtung (Subtrahieren) oder Vignettierung (Dividieren) in einstellbarem Grad und
       speichert ``<name>_flat.png``.
   * - ``Frame & Caption``
     - Fügt einen farbigen Passepartout-Rand, einen optionalen unteren Streifen im Polaroid-Stil
       und eine Bildunterschrift hinzu und speichert ``<name>_framed.png``.
   * - ``Ordered Dither``
     - Reduziert jeden Kanal mit einem geordneten Bayer-Dithermuster auf 2 bis 8 Stufen für einen
       Retro-Druck-Look und speichert ``<name>_dither.png``.
   * - ``Color Map``
     - Färbt die Luminanz des Bildes über die Farbskala Viridis, Magma oder Jet um und speichert
       ``<name>_colormap.png``.
   * - ``Distort``
     - Verwirbelt das Bild, zieht es zusammen / wölbt es aus oder legt Wellen darüber, mit
       einstellbarer Stärke, und speichert ``<name>_distort.png``.
   * - ``Polar Coordinates``
     - Wickelt das Bild zu einer Scheibe auf oder rollt eine Scheibe zu einem Streifen ab,
       optional mit invertiertem Radius, und speichert ``<name>_polar.png``.
   * - ``Kaleidoscope``
     - Spiegelt einen Keil um die Mitte zu einem symmetrischen Muster mit gewählter
       Segmentanzahl und Drehung und speichert ``<name>_kaleidoscope.png``.
   * - ``Frosted Glass``
     - Streut jedes Pixel an eine zufällige nahe Position (Radius in Pixeln, reproduzierbarer
       Seed) für einen Milchglas-Look und speichert ``<name>_frosted.png``.
   * - ``Pixel Sort``
     - Sortiert Pixel nach Helligkeit entlang Zeilen oder Spalten innerhalb eines unteren / oberen
       Helligkeitsbands für einen Glitch-Look und speichert ``<name>_pixelsort.png``.
   * - ``Solarize``
     - Kehrt die Tonwerte oberhalb eines Schwellwerts für einen Solarisations-Look wie in der
       Dunkelkammer um, gemischt über einen Mix-Regler, und speichert ``<name>_solarize.png``.
   * - ``Diffuse Glow``
     - Fügt ein weiches Leuchten im Orton-Stil mit Reglern für Stärke, Radius und
       Lichter-Schwellwert hinzu und speichert ``<name>_glow.png``.
   * - ``Graduated Density``
     - Dunkelt eine Seite des Bildes entlang einer geraden Linie ab wie ein Grauverlaufsfilter
       (Winkel, Blendenstufen, Härte, Versatz, optionale Tönung) und speichert
       ``<name>_gradnd.png``.
   * - ``Velvia``
     - Verstärkt gedämpfte Farben am stärksten, wie Velvia-Diafilm, mit Reglern für Stärke und
       Schattenschutz, und speichert ``<name>_velvia.png``.
   * - ``Emboss``
     - Erzeugt ein Relief, beleuchtet aus gewähltem Azimut und gewählter Elevation, mit einem
       Tiefenregler und einer Graustufen-Option, und speichert ``<name>_emboss.png``.
   * - ``Defringe``
     - Entsättigt violette, grüne oder alle farbigen Säume entlang kontrastreicher Kanten, mit
       Reglern für Stärke und Kantenschwellwert, und speichert ``<name>_defringe.png``.
   * - ``Film Negative``
     - Kehrt ein gescanntes Farbnegativ in ein Positiv um und entfernt dabei die orange Filmbasis
       (automatisch geschätzt), mit einem Ausgabe-Gamma, und speichert ``<name>_positive.png``.
   * - ``Filmic Tone Map``
     - Rollt die Lichter mit einer filmischen Reinhard- oder Hable-Kurve ab, mit Reglern für
       Belichtung, Weißpunkt, Kontrast und Sättigung, und speichert ``<name>_filmic.png``.
   * - ``Tone Equalizer``
     - Setzt die Belichtung getrennt für Schwarz, Schatten, Mitteltöne, Lichter und Weiß, mit
       Glättung gegen Halos, und speichert ``<name>_toneeq.png``.
   * - ``Detail Equalizer``
     - Verstärkt oder senkt den Kontrast getrennt in den feinen, mittleren, groben und breiten
       Detailbändern und speichert ``<name>_detaileq.png``.
   * - ``Document Binarize``
     - Macht aus einem Foto oder Scan einer Seite sauberes Schwarz auf Weiß per adaptiver
       Sauvola-Schwellwertbildung (Regler für Fenstergröße und k) und speichert ``<name>_bw.png``
       neben der Quelle.
   * - ``Otsu Threshold``
     - Wandelt das aktuelle Bild an seinem automatisch gewählten globalen Otsu-Schwellwert in
       Schwarzweiß um, mit einer Option zum Invertieren, und speichert ``<name>_otsu.png``.
   * - ``Meme Caption``
     - Versieht das aktuelle Bild mit klassischen Meme-Beschriftungen oben und unten (weißer Text
       in Großbuchstaben mit schwarzer Kontur, mit Zeilenumbruch) und speichert
       ``<name>_meme.png``.

Retouch & Transform — Retusche und Transformation
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Eintrag
     - Funktion
   * - ``AI Image Upscale``
     - Skaliert einen Ordner mit Bildern per Real-ESRGAN (allgemein x4, Anime x4 oder x2) oder
       per Lanczos-, Bicubic- oder Nearest-Resampling hoch; die KI-Modelle installieren
       ``onnxruntime`` bei Bedarf und werden bei der ersten Nutzung automatisch heruntergeladen
       (~65 MB).
   * - ``Noise Reduction / Sharpening``
     - Wendet kantenerhaltende Rauschreduktion (optional nur auf die Luminanz) und
       Unscharf-Maskieren-Schärfung mit Stärke und Radius an und speichert in eine gewählte Datei;
       erfordert OpenCV (``opencv-python``).
   * - ``Healing Brush``
     - Entfernt die Flecken, die Sie in einer Vorschau anklicken (Rechtsklick löscht einen Fleck),
       per Inpainting mit der Telea- oder Navier-Stokes-Methode und speichert in eine gewählte
       Datei; erfordert OpenCV.
   * - ``Clone Stamp``
     - Kopiert ein Feld mit weicher Kante von einem per Shift-Klick gesetzten Quellpunkt an jeden
       Punkt, den Sie in einer Vorschau anklicken (Rechtsklick macht rückgängig), und speichert das
       Ergebnis in eine gewählte Datei.
   * - ``Frequency Separation``
     - Teilt das aktuelle Bild bei einem gewählten Weichzeichnungsradius in ``<name>_low.png``
       (Farbe und Ton) und ``<name>_high.png`` (Textur) zur Retusche in einem anderen Programm auf;
       zusammensetzen als low + (high - 128).
   * - ``Smart Crop``
     - Schlägt Saliency-basierte Zuschnitte vor (frei, 1:1, 4:5, 3:2, 16:9), die das Motiv auf
       einen Drittelpunkt setzen, und schreibt den gewählten als nicht-destruktiven Zuschnitt ins
       Rezept.
   * - ``Portrait Auto-Retouch``
     - Glättet Hauttonbereiche, entfernt rote Augen und fügt einen abschließenden
       Schärfedurchgang hinzu, jeweils mit eigenem Regler, und speichert ``<name>_retouched.png``.
   * - ``Face Detection``
     - Erkennt Gesichter im aktuellen Bild mit der Haar-Kaskade von OpenCV und lässt Sie jedes
       benennen; die Namen werden mit dem Rezept gespeichert. Erfordert OpenCV 4
       (``opencv-python<5``).
   * - ``Sky / Background``
     - Ersetzt den Himmel durch einen Verlauf oder entfernt den Hintergrund (transparent oder
       weiß) und speichert in eine gewählte Datei; benötigt OpenCV und verwendet ``rembg`` zum
       Freistellen des Hintergrunds, wenn installiert.
   * - ``Crop / Straighten``
     - Dreht um bis zu ±15° (die leeren Ecken werden abgeschnitten) und schneidet nach normierten
       Koordinaten oder einer Seitenverhältnis-Vorgabe zu, gespeichert in eine gewählte Datei; das
       Begradigen erfordert OpenCV.
   * - ``Auto-Straighten``
     - Misst die Neigung des Horizonts oder vertikaler Linien, lässt Sie die Drehung anpassen und
       speichert das begradigte Bild in eine gewählte Datei; erfordert OpenCV.
   * - ``Lens Correction``
     - Korrigiert Tonnen- / Kissenverzeichnung, Vignettierung und rote / blaue chromatische
       Aberration mit Reglern und speichert in eine gewählte Datei.
   * - ``Scale Bar``
     - Brennt aus einem Wert in Pixeln pro Einheit und einer Einheitenbezeichnung einen
       kalibrierten Maßstabsbalken in das aktuelle Bild ein und speichert
       ``<name>_scalebar.png``.

Multi-Image — Mehrbildverarbeitung
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Eintrag
     - Funktion
   * - ``HDR Merge``
     - Verschmilzt zwei oder mehr unterschiedlich belichtete Aufnahmen per Mertens-Exposure-Fusion
       (keine Belichtungsdaten nötig), optional nach vorheriger Ausrichtung; erfordert OpenCV.
   * - ``Panorama Stitch``
     - Fügt zwei oder mehr überlappende Aufnahmen, der Reihe nach mit 20 bis 40 % Überlappung
       aufgenommen, im Panorama- oder Flachscan-Modus zusammen, optional mit Beschnitt der
       schwarzen Ränder; erfordert OpenCV.
   * - ``Focus Stacking``
     - Verrechnet eine Fokusreihe zu einem durchgehend scharfen Bild, indem aus jedem Frame die
       schärfsten Pixel übernommen werden, optional nach vorheriger Ausrichtung; erfordert OpenCV.
   * - ``Image Stack``
     - Kombiniert eine bereits ausgerichtete Serie pixelweise per Mittelwert, Median, Maximum,
       Minimum oder Sigma-Clipping-Mittelwert, für Langzeitbelichtungen, das Entfernen von
       Menschenmengen oder Sternspuren; kein OpenCV nötig.
   * - ``Anaglyph 3D``
     - Kombiniert das aktuelle Bild (linkes Auge) mit einem gewählten Bild für das rechte Auge zu
       einem Rot-Cyan-Anaglyphen (Methode Dubois, Farbe, Grau oder echt) und speichert
       ``<name>_anaglyph.png``.
   * - ``Deflicker (Time-lapse)``
     - Gleicht die Helligkeit von Frame zu Frame über die Zeitraffer-Frames des aktuellen Ordners
       aus (Ziel: gleitender oder globaler Mittelwert) und schreibt die korrigierten Kopien in
       einen Unterordner ``deflickered/``; die Originale bleiben unberührt.
   * - ``Edit Animation``
     - Kehrt das aktuelle GIF, APNG oder animierte WebP um, macht daraus einen Boomerang, ändert
       sein Tempo (0,25x bis 4x) oder optimiert es (fasst wiederholte Frames zusammen) und
       speichert ``<name>_edited.gif``.

Library & Metadata — Bibliothek und Metadaten
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Eintrag
     - Funktion
   * - ``Library Search``
     - Verwaltet die Stammordner der Bibliothek, scannt sie in den Index (optional mit
       Perceptual Hashes) und durchsucht ihn nach Dateiname, Mindestbreite / -höhe und Dateigröße
       in KB; ein Doppelklick auf ein Ergebnis öffnet es.
   * - ``Smart Albums``
     - Speichert regelbasierte Alben (Endungen, Name, Tags, Ort, Mindestgröße und
       Mindestbewertung, Farbetikett, Cull-Zustand, Favoriten) und zeigt ihre Treffer; kann aus
       GPS-Daten ein Album pro Stadt anlegen sowie Alben importieren oder exportieren.
   * - ``Find Similar Images``
     - Findet Bibliotheksbilder, die dem aktuellen (oder ersten ausgewählten) Bild ähneln, per
       Perceptual Hash innerhalb eines gewählten Hamming-Abstands; scannen Sie Ihre Stammordner
       zuvor in ``Library Search`` mit pHash.
   * - ``Semantic Search``
     - Findet Bilder im aktuellen Ordner, die zu einer Textbeschreibung wie "Strand bei
       Sonnenuntergang" passen, mit CLIP auf ``onnxruntime`` (wird bei der ersten Nutzung zur
       Installation angeboten); das ~150 MB große Modell wird einmalig heruntergeladen.
   * - ``Find Duplicate Images``
     - Durchsucht einen Ordner (optional mit Unterordnern) nach exakten Duplikaten per Datei-Hash
       oder nach ähnlich aussehenden Bildern per Perceptual Hash; kann in jeder Gruppe alle außer
       der besten Kopie vorauswählen und die Auswahl in den Papierkorb verschieben.
   * - ``Auto-Tag Images``
     - Versieht die ausgewählten Bilder oder den ganzen Ordner mit heuristischen Inhalts-Tags
       (photo, document, screenshot, graphic, landscape, portrait) unter ``auto/`` im
       hierarchischen Tag-Baum oder mit CLIP-Labels, sobald die semantische Suche ihr Modell
       heruntergeladen hat.
   * - ``Hierarchical Tags``
     - Legt baumstrukturierte Tags wie ``animal/cat/british`` an und löscht sie, listet die Bilder
       unter einem Tag auf und versieht die ausgewählten Kacheln mit einem Tag oder entfernt ihn.
   * - ``Export Metadata (CSV / JSON)``
     - Schreibt pro Bild der aktuellen Ansicht einen Datensatz (Dateidetails, wichtige EXIF-Felder
       wie Kamera, Objektiv, Belichtung und ISO, Bewertung, Farbetikett, Tags und Notiz) in eine
       CSV- oder JSON-Datei.
   * - ``XMP Sidecars``
     - Exportiert oder importiert ``.xmp``-Sidecar-Dateien für jedes Bild der aktuellen Ansicht,
       sodass Bewertung, Titel, Beschreibung, Stichwörter und Farbetikett verlustfrei mit Adobe
       Bridge, Lightroom und anderen XMP-fähigen Werkzeugen ausgetauscht werden.
   * - ``GPS Geotag``
     - Schreibt Breiten- und Längengrad (Dezimalgrad) in die EXIF-GPS-Tags des aktuellen Bildes
       und ersetzt dabei vorhandene; nur JPEG- und WebP-Dateien.
   * - ``Geotag from GPX Track``
     - Gleicht die ausgewählten Bilder (oder die ganze Ansicht) anhand ihrer EXIF-Aufnahmezeit mit
       einem ``.gpx``-Track ab: Legen Sie fest, wie weit die Kamerauhr von UTC abwich und wie weit
       ein Foto von einem Trackpunkt entfernt sein darf (und ob zwischen Punkten interpoliert
       wird), sehen Sie, wie viele auf den Track fallen, und schreiben Sie dann ihre Positionen in
       die EXIF-GPS-Tags; nur JPEG- und WebP-Dateien.
   * - ``Edit Capture Time``
     - Verschiebt die EXIF-Aufnahmezeit der ausgewählten Bilder (oder der ganzen Ansicht) um Tage,
       Stunden, Minuten und Sekunden oder anhand des Zeitpunkts, zu dem das erste Foto tatsächlich
       aufgenommen wurde, und schreibt dabei DateTimeOriginal, DateTimeDigitized und DateTime neu;
       Fotos ohne EXIF-Aufnahmezeit bleiben unverändert, und nur JPEG und WebP lassen sich neu
       schreiben.
   * - ``Metadata Template``
     - Stempelt einen Titel, eine Beschreibung und kommagetrennte Stichwörter auf die ausgewählten
       Bilder (oder die ganze Ansicht). ``{filename}``, ``{name}``, ``{folder}``, ``{date}`` und
       ``{year}`` werden pro Foto ausgefüllt; mit aktiviertem **Only fill empty fields** behält ein
       Foto seinen eigenen Titel und seine Beschreibung und erhält die Stichwörter dazu, ohne diese
       Option ersetzt die Vorlage beides, und ihre Stichwörter ersetzen die Tags des Fotos. Vor dem
       Anwenden wird nachgefragt, und die Vorlage bleibt gespeichert; ``XMP Sidecars`` und
       ``Export Metadata`` schreiben das Ergebnis heraus.
   * - ``Thumbnail Cache``
     - Zeigt, wie viel Speicherplatz der Miniaturansicht-Cache belegt, und leert ihn.
   * - ``Steganography``
     - Versteckt eine Textnachricht in den niederwertigsten Bits des aktuellen Bildes, gespeichert
       als verlustfreies ``<name>_stego.png``, oder deckt eine so versteckte Nachricht auf.

Workflow — Arbeitsablauf
^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Eintrag
     - Funktion
   * - ``Background Jobs``
     - Listet laufende und beendete Jobs mit ihren Dateien und Fehlern auf (siehe *Hintergrundjobs*).
   * - ``Photo Workflow``
     - Führt Fotos von der Suche über Auswahl und Entwicklung bis zum Export (siehe *Foto-Workflow*).
   * - ``Culling``
     - Filtert den aktuellen Ordner auf Picks, Rejects oder unmarkierte Bilder, sortiert
       automatisch aus, indem es in jeder Gruppe ähnlicher Bilder das schärfste auswählt und die
       übrigen verwirft, und kann jedes Reject endgültig löschen. Auto-Cull ändert nie ein von Hand gesetztes Pick oder Reject, und das endgültige Löschen listet vorher jedes Reject auf.
   * - ``Staging Tray``
     - Ein dauerhafter, ordnerübergreifender Korb: Fügen Sie die ausgewählten Kacheln oder das
       aktuelle Bild aus beliebigen Ordnern hinzu und verschieben oder kopieren Sie dann alle in
       einen Ordner, oder zeigen Sie die Ablage als Album an.
   * - ``Reference Panel``
     - Heftet Referenzbilder an (aus Dateien, per Drag-and-drop oder aus dem aktuellen Bild
       hinzugefügt), mit großer Vorschau für den direkten Vergleich; die Liste bleibt über
       Neustarts hinweg erhalten.
   * - ``Virtual Copies``
     - Speichert benannte Schnappschüsse des Entwicklungsrezepts des aktuellen Bildes und wechselt
       zwischen ihnen, ohne die Datei zu duplizieren.
   * - ``Dual-Pane File Manager``
     - Zwei Ordnerbäume nebeneinander, um die Auswahl vom einen in den anderen zu kopieren oder zu
       verschieben oder eine Datei im Viewer zu öffnen.
   * - ``Macros``
     - Zeichnet Macros aus Bewertungs-, Favoriten-, Farbetikett- und Tag-Aktionen auf den
       ausgewählten Bildern auf, bearbeitet, bereinigt und spielt sie ab.
   * - ``Watched Folder``
     - Wähle einen Ordner und eine Vorgabe. Wenn die Liste leer ist, speichere zuerst eine
       Vorgabe. Ist die gewählte Vorgabe während der Überwachung nicht mehr verfügbar, wähle eine
       andere aus und klicke auf Erneut versuchen, um die wartenden Fotos zu bearbeiten. Wenn du
       auch Unterordner überwachen möchtest, aktiviere diese Option vor dem Start. Bereits
       vorhandene Fotos bleiben außen vor. Imervue speichert die Einstellungen für jede Gruppe
       neuer Fotos in einem Schritt und zeigt an, wie viele Fotos die Vorgabe erhalten haben.
       Schlägt das Speichern fehl, behebe das Problem und versuche es erneut. Imervue behält die
       Vorgabe bei und berücksichtigt auch später hinzugekommene Fotos, die noch im Ordner
       liegen. Sobald der Ordner wieder erreichbar ist, kannst du den Scan erneut starten. Leere
       oder unlesbare Dateien bleiben auf der Warteliste. Bereits bearbeitete Fotos bleiben beim
       erneuten Versuch unverändert. Wenn du die Überwachung beendest oder den Dialog schließt,
       wird die Warteliste geleert. Erkennt Imervue unter Windows, dass eine Datei noch
       geschrieben wird, wartet es. Verwende bei einer Übertragung in mehreren Schritten eine
       vorläufige Endung wie ``.part`` und benenne die Datei erst nach Abschluss um.

Workspaces — Arbeitsbereiche
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Eintrag
     - Funktion
   * - ``Puppet``
     - Öffnet den Puppet-Arbeitsbereich als Tab (siehe *Puppet-Arbeitsbereich (Puppet-Tab)*).
       Seine Schließen-Schaltfläche nimmt den Tab weg und behält den Arbeitsbereich; dieser
       Eintrag holt ihn zurück.
   * - ``Desktop Pet``
     - Öffnet den Desktop-Pet-Arbeitsbereich als Tab (siehe *Desktop-Pet-Arbeitsbereich
       (Desktop-Pet-Tab)*). Schließen des Tabs lässt ein angezeigtes Pet auf dem Desktop.

Batch — Stapelverarbeitung
^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Eintrag
     - Funktion
   * - ``Batch Format Conversion``
     - Konvertiert die Bilder eines Ordners (standardmäßig des aktuellen Ordners) nach PNG, JPEG,
       WebP, BMP oder TIFF oder, wenn ihre Encoder installiert sind, nach HEIC / AVIF / JXL, mit
       Optionen für Qualität, Überspringen gleicher Formate und Verschieben der Originale in den
       Papierkorb.
   * - ``Batch EXIF Strip``
     - Entfernt aus Datenschutzgründen EXIF-, GPS- und andere Metadaten aus jedem Bild eines
       Ordners und überschreibt dabei entweder die Originale oder schreibt bereinigte Kopien in
       einen Ausgabeordner. Standard sind bereinigte Kopien (neben den Originalen, wenn kein Ausgabeordner gesetzt ist); vor dem Überschreiben fragt der Dialog mit der Anzahl der Dateien nach, und JPEGs behalten ihre Kompression.
   * - ``Image Sanitizer``
     - Rendert die Bilder eines Ordners aus den reinen Pixeln neu, entfernt dabei alle versteckten
       Daten (Metadaten, Steganografie, angehängte Bytes) und benennt jedes nach Datum +
       Zufallszeichenkette um; kann kleine Bilder außerdem auf eine Zielauflösung hochskalieren,
       wie in ``AI Image Upscale``.
   * - ``Image Organizer``
     - Sortiert die Bilder eines Ordners in Unterordner nach Datum (Jahr-Monat oder Jahr),
       Auflösung, Dateityp, Dateigröße oder einer festen Anzahl pro Ordner und kopiert oder
       verschiebt sie dabei, mit Vorschau.
   * - ``Token Batch Rename``
     - Benennt die ausgewählten Bilder (oder den ganzen Ordner) nach einer Token-Vorlage wie
       ``{name}_{counter:04}`` oder ``{date}_{camera}`` um, mit einer Live-Vorschau, die Konflikte
       markiert; Sidecars, Bewertungen und Tags wandern mit den Dateien.

Views — Ansichten
^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Eintrag
     - Funktion
   * - ``By day``
     - Unter ``Timeline View``: ersetzt die Hauptansicht durch die Bilder des aktuellen Ordners,
       gruppiert unter einer Überschrift pro Aufnahmetag (EXIF-Datum, sonst Dateidatum); ein
       Doppelklick auf ein Bild öffnet es.
   * - ``By month``
     - Unter ``Timeline View``: dieselbe Zeitleiste, gruppiert nach Aufnahmemonat.
   * - ``By year``
     - Unter ``Timeline View``: dieselbe Zeitleiste, gruppiert nach Aufnahmejahr.
   * - ``Calendar View``
     - Zeigt einen Kalender, der die Tage mit Fotos im aktuellen Ordner hervorhebt (nach
       Aufnahmedatum); ein Klick auf einen Tag listet seine Bilder auf, ein Doppelklick auf eines
       öffnet es.
   * - ``Map View``
     - Zeigt die geotaggten Bilder des aktuellen Ordners auf einer OpenStreetMap-Karte, eine
       Markierung pro nächstgelegener Stadt mit Anzahl; die Karte wird online geladen, ohne
       QtWebEngine erscheint stattdessen eine Koordinatenliste.
   * - ``Scopes & Inspector``
     - Analysiert das aktuelle Bild in Tabs: Luminanz-Waveform, RGB-Parade,
       Falschfarben-Belichtung, Fokus-Peaking, Error Level Analysis und Klon-Erkennung
       (Copy-Move).
   * - ``Tiny Planet (360°)``
     - Projiziert ein equirektangulares 360°-Panorama im Format 2:1 in einen quadratischen
       "kleinen Planeten" gewählter Größe um und speichert ``<name>_planet.png``; warnt, wenn das
       Bild nicht 2:1 ist.
   * - ``Image Statistics``
     - Zeigt Mittelwert, Minimum, Maximum, Standardabweichung und Median der R-, G-, B- und
       Luminanzkanäle des aktuellen Bildes und exportiert sein Histogramm mit 256 Stufen als CSV.
   * - ``Quality Report``
     - Listet referenzfreie Qualitätsmetriken des aktuellen Bildes auf: Farbigkeit, tonale
       Entropie, RMS-Kontrast, Kantendichte und geschätztes Rauschen.
   * - ``Test Chart``
     - Erzeugt ein Kalibriermuster (SMPTE-Farbbalken, Graustufenkeil, Verlaufsrampe, Schachbrett
       oder Vollfarbe) in gewählter Breite und Höhe und speichert es in einer Datei.
   * - ``Off``
     - Unter ``Color blindness preview``: schaltet die Vorschau der Farbsehschwäche aus.
   * - ``Protanopia (red-blind)``
     - Unter ``Color blindness preview``: zeigt das Bild im Viewer so, wie eine Person mit
       Protanopie es sieht; nur Anzeige, die Datei und ihr Rezept bleiben unberührt.
   * - ``Deuteranopia (green-blind)``
     - Unter ``Color blindness preview``: simuliert Deuteranopie, die häufigste
       Rot-Grün-Schwäche; nur Anzeige.
   * - ``Tritanopia (blue-blind)``
     - Unter ``Color blindness preview``: simuliert Tritanopie (Blau-Gelb-Schwäche); nur Anzeige.
   * - ``Achromatopsia (greyscale)``
     - Unter ``Color blindness preview``: zeigt das Bild vollständig in Graustufen, wie bei
       Achromatopsie; nur Anzeige.

Export
^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Eintrag
     - Funktion
   * - ``Contact Sheet PDF``
     - Ordnet Miniaturansichten der ausgewählten Bilder (oder des ganzen Ordners) in einem Raster
       aus Zeilen x Spalten auf A4-, A3-, Letter- oder Legal-Seiten an, mit Rändern, optionalem
       Titel und optionalen Dateinamen-Beschriftungen. Das Feld **Layout** trägt ein Preset ein —
       Default (4 × 5, 10 mm, mit Beschriftungen), Compact (6 × 8, 5 mm, ohne), Proof (5 × 6,
       8 mm, mit Beschriftungen), Editorial (2 × 3, 18 mm, mit Beschriftungen) oder Index (8 × 10,
       4 mm, ohne), jeweils Spalten × Zeilen — und wer einen dieser Werte von Hand ändert, stellt
       es auf Custom.
   * - ``Web Gallery``
     - Exportiert die ausgewählten Bilder (oder den ganzen Ordner) als eigenständige HTML-Galerie
       mit Miniaturansichten und Lightbox; kann die Originale kopieren und Kommentarfelder für das
       Kunden-Review hinzufügen, die sich als JSON exportieren lassen.
   * - ``Slideshow Video``
     - Rendert die ausgewählten Bilder (oder den ganzen Ordner) zu einer MP4 mit gewählter Größe,
       Bildrate, Standzeit, Qualität und Übergang (Überblenden, Auflösen, Schieben oder Wischen).
   * - ``Print Layout``
     - Kachelt Bilder auf ein mehrseitiges PDF-Raster mit Seitengröße, Ausrichtung, Zeilen,
       Spalten, Rand, Rinne und Schnittmarken; erfordert das optionale Paket ``reportlab``.
   * - ``Collage``
     - Setzt die ausgewählten Bilder (oder den ganzen Ordner) zu einer Rastermontage mit 1 bis 12
       Spalten zusammen und speichert ``collage.png`` neben dem ersten Bild.
   * - ``ID Photo Sheet``
     - Kachelt das aktuelle Porträt in einer Passbildgröße (35 x 45 mm, 2 x 2 in, 33 x 48 mm oder
       50 x 70 mm) auf 4x6-, 5x7-, A4- oder Letter-Papier bei 300 DPI und speichert
       ``<name>_idsheet.png``.
   * - ``Optimize to Target Size``
     - Kodiert das aktuelle Bild als JPEG oder WebP mit der höchsten Qualität neu, die in ein
       Größenbudget in KB passt, und speichert ``<name>_opt.jpg`` oder ``<name>_opt.webp``.

----

Kommandozeilen-Verwendung
-------------------------

::

   python -m Imervue                      # Normal starten
   python -m Imervue /path/to/image       # Bestimmtes Bild öffnen
   python -m Imervue /path/to/folder      # Bestimmten Ordner öffnen
   python -m Imervue --debug              # Starttest: Das Fenster schließt sich nach 10 Sekunden selbst
   python -m Imervue --software_opengl    # Software-Rendering verwenden (wenn GPU nicht unterstützt)
   python -m Imervue a.jpg b.jpg c.jpg    # Mehrere Dateien öffnen, jede in einem Tab
   python -m Imervue --new-window         # Ein eigenes Fenster starten

Headless-Batch-CLI
^^^^^^^^^^^^^^^^^^

``Imervue.cli`` führt die reinen Bildoperationen in der Shell aus, **ohne Qt zu
starten**. Damit ist es aus Skripten, CI-Schritten und von Servern ohne Display nutzbar::

   python -m Imervue.cli resize photos/ --max 1600 --out web/
   python -m Imervue.cli watermark a.jpg --text "(c) Me" --corner bottom-right
   python -m Imervue.cli info *.png --json
   python -m Imervue.cli list-ops          # alle verfügbaren Unterbefehle ausgeben

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Unterbefehl
     - Zweck
   * - ``info`` / ``stats``
     - Maße und Format; referenzfreie Qualitätsmetriken (``--json`` für maschinenlesbare Ausgabe)
   * - ``convert`` / ``resize`` / ``thumbnail``
     - Formatkonvertierung (``--format`` JPEG / PNG / WEBP / TIFF / BMP / AVIF / HEIC / JXL,
       ``--quality``); Skalierung auf eine lange Kante (``--max``) oder exakt auf ``--width`` /
       ``--height``; Thumbnail-Box
   * - ``watermark`` / ``optimize``
     - Text-Wasserzeichen (``--text``, ``--corner``, ``--opacity``, ``--font-fraction``,
       ``--color R G B``, ``--no-shadow``); Kodierung unter einem ``--max-kb``-Budget
   * - ``dehaze`` / ``clahe`` / ``dither`` / ``distort`` / ``painterly``
     - Dunkelkanal-Dunstentfernung, adaptive Entzerrung, geordnetes Bayer-Dithering, swirl / pinch / ripple, Ölmalerei-Pinselstriche (``--seed``)
   * - ``auto-orient`` / ``strip``
     - EXIF-Ausrichtung in die Pixel einbrennen; ohne EXIF / XMP / ICC neu speichern
   * - ``collage`` / ``anaglyph``
     - Raster-Montage (``--columns``, ``--cell-width`` / ``--cell-height``, ``--gap``,
       ``--margin``, ``--background R G B``); Rot-Cyan-3D aus einem Stereopaar (``--method``)
   * - ``preset`` / ``pipeline``
     - Gespeichertes Entwicklungs-Preset per Name anwenden; geordnete JSON-Pipeline ausführen
   * - ``list-ops``
     - Alle Unterbefehle auflisten (``--json`` für maschinenlesbare Ausgabe)

Dateien werden wie im Viewer gelesen (siehe *So werden Dateien gelesen*): aufrecht, in sRGB und
Kamera-RAW vollständig entwickelt. ``resize`` und ``strip`` behalten die Bittiefe der Quelle und
schreiben ein RAW als PNG. Eine unlesbare Datei wird gemeldet, die übrigen werden trotzdem verarbeitet.

Die Unterbefehle, die Dateien oder Ordner entgegennehmen (alle außer ``collage``, ``anaglyph`` und ``list-ops``), teilen sich ``--out`` (Ausgabeverzeichnis), ``--recursive``, ``--dry-run`` (Aktionen nur auflisten, nichts schreiben), ``--overwrite`` und ``-j`` / ``--jobs`` (parallele Worker; ``0`` nutzt alle Kerne). ``collage`` und ``anaglyph`` schreiben die eine Datei, die ``--out`` angibt. ``--version`` gibt die CLI-Version aus.

Standardmäßig bleibt eine schon vorhandene Datei erhalten, und ihre Eingabe wird übersprungen.
``--output-conflict`` stellt das auf ``rename`` oder ``replace`` um. ``--export-metadata`` legt fest,
was die Ausgabe behält (``all``, ``no_location`` oder ``none``), und ``--result-report`` schreibt die
Ergebnisse in eine JSON-Datei.

Jedes Tool des MCP-Servers (siehe `MCP-Server`_) ist ebenfalls ein Unterbefehl. Zehn davon sind die
obigen Unterbefehle (``convert_format`` ist ``convert``, ``quality_metrics`` ist ``stats``,
``build_collage`` ist ``collage`` usw.); die übrigen 48 führen den Code des MCP-Tools selbst aus:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Art
     - Unterbefehle
   * - Bearbeitungen: schreiben ``<stem>_<name>.png`` neben jede Quelle oder ``<stem>.png`` in ``--out``
     - ``frame``, ``crop``, ``rotate``, ``solarize``, ``glow``, ``velvia``, ``emboss``, ``film-negative``, ``defringe``, ``graduated-density``, ``filmic-tonemap``, ``tone-equalizer``, ``detail-equalizer``, ``colormap``, ``false-color``, ``split-toning``, ``pixel-sort``, ``polar``, ``kaleidoscope``, ``frosted-glass``, ``local-contrast``, ``posterize``, ``gradient-map``, ``film-grain``, ``levels``, ``auto-color-balance``, ``channel-mixer``, ``curve``, ``lens-correction``
   * - Andere Ausgaben
     - ``ela`` (Error-Level-Analysis-Karte als PNG), ``video-frame`` (ein Einzelbild eines Videos,
       ``--frame-index``), ``puppet-from-png`` (ein ``.puppet``-Rig, ``--cell-size``)
   * - Berichte: ein Ergebnis pro Bild, ``--json`` für maschinenlesbare Ausgabe
     - ``metadata``, ``xmp``, ``gps``, ``dominant-colors``, ``sharpness``, ``statistics``, ``histogram``, ``ocr``, ``puppet-inspect``, ``puppet-validate``
   * - Einmal ausführen und JSON ausgeben
     - ``list-images FOLDER``, ``search FOLDER --query "..."``, ``similar FOLDER``,
       ``collection-stats FOLDER``, ``reverse-geocode --latitude .. --longitude ..``,
       ``puppet-schema --name ..``

Jeder MCP-Parameter wird zu einer Option mit demselben Standardwert und denselben erlaubten Werten:
``zone_gains`` wird zu ``--zone-gains``, ein Ja/Nein-Parameter zu ``--grayscale`` / ``--no-grayscale``,
und eine Farbe oder eine Matrixzeile nimmt ihre Werte der Reihe nach entgegen (``--red 1 0 0``).
``python -m Imervue.cli <subcommand> --help`` listet sie auf::

   python -m Imervue.cli film-grain photos/ --intensity 0.4 --seed 7 --out grain/
   python -m Imervue.cli crop a.jpg --x 0 --y 0 --width 800 --height 600
   python -m Imervue.cli histogram a.jpg --json
   python -m Imervue.cli search photos/ --query "ext:jpg width:>1920"

``pipeline FILE INPUTS…`` führt auf jeder Eingabe eine geordnete Kette von Operationen aus und
schreibt pro Eingabe ein PNG: ``<stem>_pipeline.png`` neben die Quelle oder ``<stem>.png`` in
``--out``. ``FILE`` ist UTF-8-JSON (eine Byte-Order-Mark ist erlaubt) und enthält entweder eine
Liste von Schritten oder ein Objekt ``{"pipeline": [...]}``. Jeder Schritt ist ein Objekt mit
einem ``"op"``, das die Operation benennt, plus deren Parametern; ein weggelassener Parameter
nimmt seinen Standardwert an, und Schlüssel, die eine Operation nicht kennt, werden ignoriert.
Eine Pipeline hat höchstens 50 Schritte; eine leere schreibt jede Eingabe so, wie sie dekodiert
wurde. Die Datei wird geprüft, bevor ein Bild gelesen wird: Eine Datei, die sich nicht lesen oder
parsen lässt, gibt ``error: …`` aus, und mehr als 50 Schritte, ein Schritt ohne ``"op"``-Namen
oder eine unbekannte Operation geben pro Problem eine Zeile ``pipeline error: step N: …`` aus; in
beiden Fällen endet der Befehl mit Exit-Code 2 und schreibt nichts. Ein Parameter vom falschen
Typ (``null``, Text, wo eine Zahl hingehört) lässt dieses Bild scheitern, was gemeldet wird, und
der Exit-Code ist 1.

.. list-table::
   :header-rows: 1
   :widths: 14 44 42

   * - Op
     - Parameter (Standardwerte)
     - Wirkung
   * - ``dehaze``
     - ``strength`` (``1.0``; auf 0 – 1 begrenzt)
     - Dunstentfernung per Dark-Channel-Prior; ``0`` lässt das Bild unverändert
   * - ``clahe``
     - ``clip`` (``2.0``; mindestens 1), ``tiles`` (``8``; mindestens 1)
     - Kontrastbegrenzter adaptiver Ausgleich der Luminanz auf einem Raster aus ``tiles`` ×
       ``tiles``
   * - ``dither``
     - ``levels`` (``2``; auf 2 – 8 begrenzt)
     - Geordnetes 4×4-Bayer-Dithering auf ``levels`` Werte pro Kanal; Alpha bleibt erhalten
   * - ``distort``
     - ``mode`` (``"swirl"``: ``swirl`` / ``pinch`` / ``ripple``), ``strength`` (``0.5``;
       auf -1 – 1 begrenzt)
     - Geometrische Verzerrung um die Mitte; bei ``pinch`` wölbt eine positive Stärke aus und eine
       negative zieht zusammen
   * - ``clarity``
     - ``amount`` (``0.5``; -1 – 1, negativ macht weicher)
     - Mitteltongewichteter lokaler Kontrast mit großem Radius
   * - ``texture``
     - ``amount`` (``0.5``; -1 – 1, negativ macht weicher)
     - Lokaler Kontrast feiner Details mit kleinem Radius
   * - ``grayscale``
     - keine
     - Luma (0.299 R + 0.587 G + 0.114 B) in alle drei Kanäle; Alpha bleibt erhalten
   * - ``invert``
     - keine
     - Invertiert R, G und B; Alpha bleibt erhalten
   * - ``watermark``
     - ``text`` (``""``: kein Wasserzeichen), ``corner`` (``"bottom-right"``: ``top-left`` /
       ``top-right`` / ``bottom-left`` / ``bottom-right`` / ``center``; jeder andere Wert zählt als
       ``bottom-right``), ``opacity`` (``0.6``; auf 0 – 1 begrenzt)
     - Weißer Text mit Schlagschatten, 3,5 % der langen Kante groß; ``--font-fraction``,
       ``--color`` und ``--no-shadow`` des Unterbefehls ``watermark`` haben keinen
       Schrittparameter

Zum Beispiel ``look.json``::

   {
     "pipeline": [
       {"op": "dehaze", "strength": 0.4},
       {"op": "clahe", "clip": 2.5, "tiles": 8},
       {"op": "clarity", "amount": 0.3},
       {"op": "watermark", "text": "(c) Me", "corner": "bottom-right", "opacity": 0.5}
     ]
   }

   python -m Imervue.cli pipeline look.json photos/ --out graded/

----

MCP-Server
----------

Imervue bringt einen eingebauten `Model Context Protocol <https://modelcontextprotocol.io>`_-Server
mit, sodass ein KI-Assistent die Bildwerkzeuge ohne Fenster nutzen kann. Starten Sie ihn mit::

   python -m Imervue.mcp_server

Verfügbare Werkzeuge
^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Werkzeug
     - Zweck
   * - ``list_images``
     - Bilddateien in einem Ordner auflisten (Pfad, Größe, mtime). Mit
       ``recursive=true`` werden Unterordner durchlaufen.
   * - ``read_image_metadata``
     - Abmessungen, Format, EXIF-Tags und XMP-Felder (Sidecar, sonst eingebettet) für ein Bild.
       Fehlende Daten werden als entsprechender leerer Wert gemeldet, statt
       eine Ausnahme auszulösen.
   * - ``read_xmp_tags``
     - Schneller Pfad, der nur das XMP liest (Sidecar, sonst eingebettet) — Bewertung, Farbetikett,
       Stichwörter, Titel, Beschreibung.
   * - ``convert_format``
     - Ein Bild in ein anderes Format konvertieren. Das Zielformat wird vom
       Zielsuffix abgeleitet (``png`` / ``jpg`` / ``jpeg`` / ``webp`` / ``tiff``
       / ``bmp`` / ``avif``, dazu ``heic`` / ``jxl``, wenn das optionale Backend
       installiert ist). Das optionale ``quality`` (1–100) gilt für JPEG / WebP / AVIF / HEIC / JXL.
   * - ``puppet_from_png``
     - Ein ``.puppet``-Rig aus einer PNG mit dem Auto-Mesh des Puppet-Plugins
       erstellen. Sät den Cubism-Standard-Parameterkatalog ein, sodass das Rig
       sofort steuerbar ist.
   * - ``puppet_inspect``
     - Ein ``.puppet``-Archiv öffnen und ein strukturiertes Inventar zurückgeben:
       Drawables, Deformer, Parameter, Motions, Ausdrücke, Hit-Areas, Parts,
       Parameter-Blends und Physik-Rigs.
   * - ``puppet_validate`` / ``puppet_schema``
     - Ein ``.puppet`` gegen das v1-Format prüfen (JSON Schemas, Loader-Regeln,
       Rig-Prüfungen); eines seiner vier veröffentlichten JSON Schemas zurückgeben.
   * - ``image_statistics`` / ``quality_metrics`` / ``read_histogram``
     - Per-Kanal-Mittelwert/Min/Max/Std/Median, No-Reference-Qualitätsmetriken
       (Colourfulness, Entropie, Kontrast, Kantendichte, Rauschen) und das
       256-Bin-Histogramm mit Over-/Under-Clipping-Anteilen.
   * - ``sharpness_score`` / ``ocr_text`` / ``image_thumbnail``
     - Laplacian-Varianz-Blur-Score, Tesseract-OCR-Text (graceful, wenn nicht
       vorhanden) und eine begrenzte Base64-PNG-Vorschau.
   * - ``find_similar``
     - Near-Duplicate-Bilder per Perceptual-Hash (Hamming-Schwellwert) gruppieren.
       Meldet Per-Datei-Fortschritt, wenn ein Progress-Token übergeben wird.
   * - ``apply_watermark`` / ``apply_frame``
     - Ein Text-Wasserzeichen einbrennen oder das Bild in einen Passepartout- /
       Polaroid-Rahmen mit optionaler Caption fassen.
   * - ``build_collage``
     - Mehrere Bilder zu einer Grid-Montage komponieren (konfigurierbare Spalten,
       Zellengröße, Abstand, Rand, Hintergrund). Meldet Fortschritt.
   * - ``crop_image`` / ``resize_image`` / ``rotate_image``
     - Pixel-Box-Crop, Resize (bei einer Kante bleibt das Seitenverhältnis erhalten,
       bei beiden entsteht genau diese Größe) und verlustfreies
       90/180/270-Rotate oder Horizontal-/Vertikal-Flip.
       Größen und Koordinaten beziehen sich auf das nach EXIF aufgerichtete Bild.
   * - ``collection_stats``
     - Ratings, Favoriten, Farbetiketten und Cull-Zustände eines Ordners
       zusammenfassen (Counts, 0–5-Sterne-Verteilung und Durchschnitt).
   * - ``reverse_geocode`` / ``extract_video_frame``
     - GPS-Koordinaten offline zur nächsten Stadt auflösen und einen Frame eines
       Videos zu einem Standbild dekodieren.
   * - ``extract_gps`` / ``dominant_colors``
     - EXIF-GPS-Breite/-Länge lesen (lässt sich mit ``reverse_geocode`` verketten);
       eine Median-Cut-Farbpalette extrahieren (RGB / Hex / Pixelanzahl).
   * - ``error_level_analysis``
     - Error-Level-Analysis-Manipulationskarte per JPEG-Neukomprimierung als PNG-Data-URI
       (bearbeitete Bereiche leuchten vor dem Hintergrund auf).
   * - ``search_images``
     - Einen Ordner mit der Abfrage-DSL der Smart Albums filtern (Endung / Name /
       Größe / Abmessungen / Seitenverhältnis / EXIF-Kamera / Objektiv / Ort).
   * - ``solarize_image`` / ``glow_image``
     - Eine Solarisations-Tonumkehr oder ein diffuses Glühen / Orton-Bloom anwenden und
       das Ergebnis speichern.
   * - ``velvia_image`` / ``emboss_image`` / ``defringe_image``
     - Luminanzgewichtete Velvia-Sättigungsverstärkung, Prägerelief mit gerichtetem
       Licht und Entsättigung violetter/grüner Farbsäume an Kanten.
   * - ``film_negative_image`` / ``graduated_density_image``
     - Ein gescanntes Farbnegativ umkehren (automatische Filmbasis) und einen linearen
       Grauverlaufsfilter anwenden.
   * - ``filmic_tonemap_image`` / ``tone_equalizer_image`` / ``detail_equalizer_image``
     - Filmisches Reinhard/Hable-Highlight-Rolloff, Belichtung pro Luminanzzone
       und Kontrast pro Frequenzband.
   * - ``colormap_image`` / ``false_color_image``
     - Die Luminanz über eine perzeptuelle Viridis-/Magma-/Jet-Farbskala umfärben oder
       auf eine Falschfarben-Belichtungsskala abbilden.
   * - ``dither_image`` / ``split_toning_image`` / ``pixel_sort_image``
     - Geordnetes (Bayer-)Dithering auf wenige Tonstufen pro Kanal, Split-Toning für
       Schatten/Lichter und Pixel-Sortierung nach Helligkeitsbändern.
   * - ``polar_image`` / ``kaleidoscope_image``
     - Zwischen rechtwinkligen und Polarkoordinaten umrechnen (Tiny Planet) oder
       das Bild in eine Anzahl von Kaleidoskop-Segmenten spiegeln.
   * - ``frosted_glass_image`` / ``clahe_image`` / ``local_contrast_image``
     - Milchglas-Streuung über zufällige Nachbarpixel, kontrastbegrenzter adaptiver
       Histogrammausgleich und Mitteltonklarheit + Feindetail-Textur.
   * - ``posterize_image`` / ``gradient_map_image``
     - Jeden Kanal auf wenige flache Stufen quantisieren oder die Luminanz über einen
       nach Intensität gemischten Schwarz-Weiß-Verlauf neu abbilden.
   * - ``film_grain_image`` / ``dehaze_image`` / ``distort_image``
     - Einstellbares Gaußsches Filmkorn, Dunstentfernung per Dark-Channel-Prior und
       geometrische Verzerrung durch Strudel / Zusammenziehen / Wellen.
   * - ``levels_image`` / ``curve_image``
     - Tonwertkorrektur mit Schwarz-/Weißpunkt und Gamma sowie ein Preset für die
       Master-Gradationskurve (S-Kurve, Schatten anheben, Lichter komprimieren).
   * - ``auto_color_balance_image`` / ``channel_mixer_image``
     - Automatischer Weißabgleich (Gray World, White Patch, Perzentil-Streckung,
       Retinex) und ein 3x3-Kanalmixer mit Monochrom-Umwandlung.
   * - ``lens_correction_image``
     - Tonnen-/Kissenverzeichnung korrigieren (k1), die Eckvignettierung aufhellen
       oder vertiefen und rote/blaue chromatische Aberration aufheben.

Jedes Werkzeug bewirbt ein JSON-``outputSchema`` und Read-only- /
Destructive-``annotations`` und gibt sein Ergebnis als ``structuredContent``
neben dem Text-Umschlag zurück (Felder aus späteren MCP-Revisionen; der Handshake meldet
``2025-03-26``), sodass Clients typisierte
Payloads ohne erneutes Parsen konsumieren. Langlaufende Werkzeuge streamen
``notifications/progress``, wenn der Aufrufer ein Progress-Token übergibt.

Prompts
^^^^^^^

Der Server stellt vier Prompts über ``prompts/list`` / ``prompts/get`` bereit:
``caption_image``, ``suggest_edits``, ``analyze_composition`` (eine
saliency-getriebene Kompositionskritik) und ``flag_issues`` (eine Schärfe- +
Qualitäts- + Clipping-Triage). ``completion/complete`` schlägt Werte für das
Argument ``style`` von ``suggest_edits`` und ``focus`` von ``analyze_composition`` vor.

Einen Client verbinden
^^^^^^^^^^^^^^^^^^^^^^

Die ``.mcp.json`` des Repositorys richtet den Server für Clients ein, die beim Öffnen des Ordners die
Projekteinstellungen lesen. Bei jedem anderen Client fügen Sie denselben Eintrag in die
MCP-Konfiguration ein:

.. code-block:: json

   {
     "mcpServers": {
       "imervue": {
         "type": "stdio",
         "command": "python",
         "args": ["-m", "Imervue.mcp_server"]
       }
     }
   }

``python`` muss der Interpreter der Umgebung sein, in der Imervue installiert ist; geben Sie den
vollständigen Pfad an, wenn der Client ihn nicht findet.

Protokoll-Surface
^^^^^^^^^^^^^^^^^

Der Server liest zeilenweise getrennte JSON-RPC-2.0-Nachrichten von stdin und schreibt Antworten
und Benachrichtigungen nach stdout, jeweils eine UTF-8-Zeile. Er beantwortet ``initialize`` mit
der Protokollversion ``2025-03-26``, egal welche Version der Client anfragt. Anfragen werden
nacheinander bearbeitet; ein Batch (ein JSON-Array) wird mit ``-32600`` abgelehnt.

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - Methode
     - Funktion
   * - ``initialize``
     - Handshake. Gibt ``protocolVersion`` ``2025-03-26``, ``serverInfo`` (``imervue``
       ``1.0.0``) und die Capabilities ``tools`` und ``prompts`` (``listChanged: false``),
       ``resources`` (``subscribe: true``, ``listChanged: true``), ``completions`` und ``logging``
       zurück.
   * - ``ping``
     - Gibt ein leeres Ergebnis zurück.
   * - ``tools/list``
     - Alle 58 Werkzeuge auf einer Seite, jedes mit ``inputSchema``, ``outputSchema`` und
       ``annotations`` (``readOnlyHint`` / ``destructiveHint`` / ``idempotentHint`` /
       ``openWorldHint``).
   * - ``tools/call``
     - Führt ``{"name", "arguments"}`` aus. Das Ergebnis ist ein ``text``-Inhaltsblock mit dem
       JSON-kodierten Rückgabewert, plus ``structuredContent``, wenn dieser ein Objekt ist. Ein
       Werkzeug, das eine Ausnahme auslöst, oder Argumente, die nicht zu seinen Parametern passen,
       ergeben ``isError: true`` und einen Text ``Error: …`` statt eines Protokollfehlers; ein
       unbekannter Werkzeugname ergibt ``-32602``.
   * - ``prompts/list``
     - Die vier Prompts mit ihren Argumenten.
   * - ``prompts/get``
     - Baut die Nachrichten von ``{"name", "arguments"}``; ``caption_image`` und
       ``analyze_composition`` betten eine PNG-Miniaturansicht als Bildnachricht ein. Ein
       unbekannter Prompt oder ein fehlender ``path`` ergibt ``-32602``.
   * - ``completion/complete``
     - Per Präfix passende Werte für ein Argument von ``ref/prompt``: ``style`` von
       ``suggest_edits`` (general, portrait, landscape, product, street, food, macro) und
       ``focus`` von ``analyze_composition`` (all, framing, balance, subject, leading_lines). Jedes
       andere Argument erhält eine leere Liste.
   * - ``resources/list``
     - Die Bilder direkt in dem Ordner, den ``IMERVUE_MCP_ROOT`` angibt (ohne versteckte Dateien
       und SVG), 100 pro Seite mit einem ``nextCursor``; leer, wenn die Variable nicht gesetzt ist.
   * - ``resources/templates/list``
     - Die zwei URI-Vorlagen aus der Tabelle unten.
   * - ``resources/read``
     - Liest eine ``imervue://image/…``-URI (siehe unten).
   * - ``resources/subscribe`` / ``resources/unsubscribe``
     - Fügt eine URI der Menge hinzu, die ``notifications/resources/updated`` erhält, oder
       entfernt sie daraus.
   * - ``logging/setLevel``
     - Setzt die niedrigste Stufe (``debug``, ``info``, ``notice``, ``warning``, ``error``,
       ``critical``, ``alert``, ``emergency``; ``info`` beim Start), die als
       ``notifications/message`` gesendet wird; jeder andere Wert ergibt ``-32602``.
   * - ``notifications/*`` vom Client
     - Werden ohne Antwort angenommen (``notifications/initialized``,
       ``notifications/cancelled``, …); ein Abbruch stoppt ein laufendes Werkzeug nicht.
   * - ``notifications/progress`` (gesendet)
     - ``{progressToken, progress, total, message}``, während ``find_similar`` oder
       ``build_collage`` läuft, wenn die ``tools/call``-Anfrage ``params._meta.progressToken``
       (eine Zeichenkette oder eine Ganzzahl) mitgeschickt hat; ``progress`` steigt nur.
   * - ``notifications/resources/updated`` (gesendet)
     - ``{uri}``, wenn sich eine Datei in ``IMERVUE_MCP_ROOT`` ändert und ihre Miniaturansicht-URI
       abonniert ist.
   * - ``notifications/resources/list_changed`` (gesendet)
     - Bei jeder Änderung in ``IMERVUE_MCP_ROOT`` (mit watchdog überwacht, nicht rekursiv), ob
       abonniert oder nicht.
   * - ``notifications/message`` (gesendet)
     - Log-Einträge ab der Stufe von ``logging/setLevel``, gesendet über ``MCPServer.emit_log``.
       Die eingebauten Werkzeuge rufen es nicht auf, der Standard-Server sendet also keine.

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - URI
     - Liefert
   * - ``imervue://image/{path}``
     - Eine PNG-Miniaturansicht des Bildes — aufgerichtet, in 256 px eingepasst — als
       Base64-``blob`` mit ``mimeType`` ``image/png``. ``resources/list`` gibt URIs dieser Form
       zurück.
   * - ``imervue://image/{path}/metadata``
     - Das Ergebnis von ``read_image_metadata`` (Abmessungen, Format, EXIF, XMP) als JSON-``text``
       mit ``mimeType`` ``application/json``.

``{path}`` ist der vollständig prozentkodierte Dateipfad des Bildes, einschließlich Trennzeichen und
Laufwerks-Doppelpunkt (``C:\photos\a.jpg`` wird zu ``imervue://image/C%3A%5Cphotos%5Ca.jpg``).
Ein Lesezugriff löst den Pfad direkt auf und funktioniert daher für jede Datei, nicht nur für
solche unter ``IMERVUE_MCP_ROOT``; ein Pfad mit einem ``..``-Segment ergibt ``-32602``, eine
fehlende Datei ``-32002`` und eine URI mit einem anderen Schema ``-32602``.

Fehler verwenden die JSON-RPC-Codes ``-32700`` (eine Zeile, die kein JSON ist), ``-32600`` (kein
Anfrageobjekt oder keine ``method``), ``-32601`` (unbekannte Methode), ``-32602`` (ungültige
Parameter, unbekanntes Werkzeug oder unbekannter Prompt, ungültige Log-Stufe oder ungültiger
Cursor, nicht unterstützte Ressourcen-URI), ``-32002`` (Ressourcendatei nicht gefunden) und
``-32603`` (interner Fehler).

Eigene Werkzeuge können registriert werden, indem :class:`MCPServer` konstruiert,
:meth:`MCPServer.register` aufgerufen (Name, Beschreibung, Eingabeschema, Handler, optionales
Ausgabeschema und Annotations; ein doppelter Name löst ``ValueError`` aus; ein Handler mit einem
Parameter ``progress`` erhält einen Fortschrittsmelder) und jede Nachricht an
:meth:`MCPServer.handle_message` übergeben wird, das die Antwort oder bei einer Benachrichtigung
``None`` zurückgibt. :func:`run` baut immer einen eigenen Server mit den Standard-Werkzeugen, ein
eigener Satz braucht also eine eigene Schleife; setzen Sie ``server.notifier`` auf einen
``Notifier`` für den Ausgabestrom, damit Benachrichtigungen gesendet werden.
