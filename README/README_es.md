<p align="center">
  <img src="https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/main/Imervue.ico" alt="Logotipo de Imervue" width="112" height="112">
</p>

<h1 align="center">Imervue</h1>

<p align="center">
  Explora, clasifica, revela, pinta y corta: una sola aplicación de escritorio para una carpeta llena de imágenes.
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README_zh-TW.md">繁體中文</a> ·
  <a href="README_zh-CN.md">简体中文</a> ·
  <a href="README_ja.md">日本語</a> ·
  <a href="README_ko.md">한국어</a> ·
  <strong>Español</strong> ·
  <a href="README_fr.md">Français</a> ·
  <a href="README_de.md">Deutsch</a> ·
  <a href="README_pt-BR.md">Português (BR)</a> ·
  <a href="README_ru.md">Русский</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/Imervue/"><img src="https://img.shields.io/pypi/v/Imervue" alt="Versión en PyPI"></a>
  <a href="https://imervue.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/imervue/badge/?version=latest" alt="Estado de la documentación"></a>
  <img src="https://img.shields.io/badge/python-%3E%3D3.11-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey" alt="Windows, macOS y Linux">
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="Licencia MIT"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_en.mp4"><img src="../Description/Images/intro_en.webp" alt="La película de presentación: ver, valorar, revelar, pintar y cortar vídeo en Imervue" width="800"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_en.mp4"><strong>Ver la película de presentación</strong></a> (algo más de un minuto, sin sonido, en inglés)<br>
  También en: <a href="../Description/Video/intro_zh-tw.mp4">繁體中文</a>, <a href="../Description/Video/intro_zh-cn.mp4">简体中文</a>, <a href="../Description/Video/intro_ja.mp4">日本語</a>, <a href="../Description/Video/intro_ko.mp4">한국어</a>
</p>

Imervue abre con rapidez carpetas con muchas fotos porque las dibuja con la tarjeta gráfica, y reúne el resto del trabajo en la misma ventana: valoración y descarte, etiquetas y búsqueda, revelado no destructivo, pintura y corte de vídeo. Funciona en tu propio equipo, no necesita ninguna cuenta y no toca los archivos originales hasta que le pides que escriba en ellos.

El proyecto está en desarrollo activo y figura como Pre-Alpha en PyPI.

## Cinco ejercicios con GIF

[Descarga las 18 imágenes de paisajes (ZIP, 10.4 MiB)](../Description/Examples/landscapes.zip). Descomprime el archivo y arrastra la carpeta a Imervue. Para editar vídeo, guarda el [vídeo de presentación (MP4)](../Description/Video/intro_en.mp4).

| GIF con interfaz en inglés | Cómo probarlo |
|---|---|
| [Puntuar fotos](../Description/Images/en/rate.gif) | Selecciona `DSC_2101.jpg` y pulsa `5` para darle cinco estrellas. Haz lo mismo con `DSC_2106.jpg`. Pulsa `P` para marcar la foto que quieres conservar. |
| [Ver solo las de cinco estrellas](../Description/Images/en/filter.gif) | Pulsa `Ctrl+Shift+P` y busca `Por puntuación` (en inglés, `By Rating`). Elige ★★★★★ y pulsa `Enter`. Solo verás las dos fotos que acabas de puntuar. |
| [Comparar el antes y el después](../Description/Images/en/develop.gif) | Abre `DSC_2106.jpg` en **Modify** y sube el contraste. Mantén pulsada la tecla `\` para ver los tonos originales y suéltala para ver el resultado. |
| [Pintar flores](../Description/Images/en/paint.gif) | Abre `DSC_2101.jpg` en **Paint**. En una capa nueva, dibuja una rama oscura y añade flores con toques de rosa. Oculta la capa para volver a ver el lago original. |
| [Recortar un vídeo](../Description/Images/en/cut.gif) | Abre el MP4 en **Video Edit**. Pulsa `I` en `00:43` y `O` en `00:49`. Pulsa `A` para añadir el segmento y `P` para previsualizarlo. Exporta como GIF los seis segundos en los que se pintan las flores. |

## Qué hay en la ventana

| Pestaña | Qué haces ahí |
|---|---|
| **Imervue** | Explorar carpetas, ver imágenes y vídeos, valorar, descartar, etiquetar, buscar y ejecutar trabajos por lotes |
| **Modify** | Revelar una foto con deslizadores, curvas, LUT y máscaras; recortarla, retocarla y anotarla |
| **Paint** | Pintar con pinceles y capas, dibujar cómics, animar fotogramas, abrir y guardar PSD |
| **Video Edit** | Editar vídeo, previsualizar incluso fragmentos distantes y exportar como MP4, WebM, GIF o audio |
| **Puppet** | Preparar el rig de un personaje 2D y animarlo; se abre desde **Tools > Workspaces** |
| **Desktop Pet** | Poner ese personaje en tu escritorio; se abre desde **Tools > Workspaces** |

## Instalación

Necesitas Python 3.11 o posterior y un controlador gráfico con OpenGL. Sin OpenGL, inicia Imervue con `--software_opengl`.

```bash
pip install Imervue
python -m Imervue
```

En Windows también puedes usar el programa ya preparado: descarga `Imervue-windows-x64-<version>.zip` de la [página de versiones](https://github.com/Jeffrey-Tool-Projects/Imervue/releases), descomprímelo y ejecuta `Imervue.exe`.

Para ejecutarlo desde el código fuente:

```bash
git clone https://github.com/Jeffrey-Tool-Projects/Imervue.git
cd Imervue
pip install -r requirements.txt
python -m Imervue
```

Algunas funciones necesitan un paquete que no se instala de forma predeterminada. Imervue te avisa cuando falta uno y, a menudo, ofrece instalarlo por ti.

| Paquete | Qué añade |
|---|---|
| `pillow-heif`, `pillow-jxl-plugin` | Archivos HEIC / HEIF y JPEG XL |
| `opencv-python<5` | Fusión HDR, panorámicas, apilado de foco, pincel corrector, detección de rostros |
| `onnxruntime`, `huggingface_hub` | Búsqueda por descripción, etiquetas automáticas, escalado por IA |
| `reportlab` | Diseño de impresión (Print Layout) |
| `sounddevice`, `mediapipe` | Sincronización labial y seguimiento por cámara web para las marionetas |
| [Rigora](https://github.com/Jeffrey-Tool-Projects/Rigora) | Los espacios de trabajo Puppet y Desktop Pet; sus pestañas tienen un botón **Install Rigora** |

Los wheels de PyPI y el programa para Windows incluyen núcleos compilados que aceleran el revelado y Paint. La [guía del usuario](https://imervue.readthedocs.io/en/latest/es/index.html) explica cómo compilarlos desde el código fuente.

## Primeros pasos

1. **Abre una carpeta** con **File > Open Folder**, o suelta una sobre la ventana.
2. **Haz clic en una miniatura** para ver la foto en todo el lienzo. La rueda acerca y aleja, arrastrar desplaza la vista, las teclas de flecha pasan a la foto siguiente y `Esc` vuelve al muro.
3. **Clasifica la sesión** con el teclado: `1`–`5` valoran, `P` elige, `Shift+X` rechaza, `F1`–`F5` asignan un color. Después, **More Filters** muestra solo lo que quieres ver. Mantener pulsada una tecla de marcado o `Delete` solo ejecuta la acción una vez.
4. **Revela una foto** en la pestaña **Modify**; los deslizadores nunca tocan el archivo. `E` abre la pestaña directamente en las herramientas de dibujo.
5. **Guarda** con **Save copy…**, o selecciona varias fotos y haz clic derecho > **Batch Operations** > **Batch Export**.

¿No encuentras un comando? `Ctrl+Shift+P` abre la paleta de comandos, que enumera todas las entradas de menú con su tecla.

![La Command Palette con los filtros por valoración](../Description/Images/en/palette.webp)

## Una mirada más de cerca

### Explorar y organizar

![Una carpeta abierta en el muro de miniaturas, con valoraciones, etiquetas de color y marcas de descarte](../Description/Images/en/browse.webp)

- Abre JPEG, PNG, TIFF, WebP, AVIF, GIF, SVG, PSD, JPEG 2000 y más, RAW de cámara de todos los fabricantes principales y vídeo con sonido
- Muro de miniaturas, lista ordenable, dos imágenes lado a lado, doble página de derecha a izquierda para manga y una ventana espejo para el segundo monitor
- Abre el menú de la foto con el botón derecho o con Mayús + F10
- Copia las rutas en el orden de la lista. Vuelve a abrir una foto aunque ya veas su miniatura.
- Conserva las valoraciones y notas al volver a vincular fotos o quitarlas de la vista
- La lista conserva las miniaturas recientes y solo carga las que están a la vista
- Conserva la selección al filtrar o cambiar nombres y actualiza las miniaturas al sustituir archivos
- Si otra aplicación sustituye una foto precargada, abre la nueva con sus propios ajustes guardados
- Conserva la selección al ordenar por resolución, tamaño o fecha de modificación aunque falten algunas fechas
- Consulta las puntuaciones y las etiquetas de color al desplazarte. Las fotos cambian de posición al modificar las marcas.
- La lista conserva la selección y el orden al deshacer una eliminación
- Pulsa Esc para volver a la última foto y conservarla en pantalla cuando termine la ordenación
- Ordena la mayoría de los PNG por resolución sin decodificar los píxeles
- Estrellas, favoritos, etiquetas de color, marcas de elegida / rechazada, etiquetas jerárquicas, álbumes, marcadores y notas
- Filtra por nombre, fecha de modificación, valoración o favoritos mientras Imervue comprueba en segundo plano si faltan fotos
- Opción de pasar a la siguiente foto al valorar, elegir o rechazar con el teclado
- La selección omite las fotos pendientes de eliminación. Si eliminas otras fotos del árbol de archivos, la foto actual sigue abierta. Al eliminar fotos de una en una en carpetas grandes, se evita reconstruir el índice completo de miniaturas en cada paso.
- Deshaz la eliminación de fotos desde el árbol de archivos incluso si un filtro las oculta
- El árbol de archivos conserva las carpetas con eliminaciones pendientes
- Álbumes inteligentes, búsqueda de imágenes similares, búsqueda por descripción y vistas de línea de tiempo, calendario y mapa
- Renombra, convierte, exporta, añade datos de ubicación o elimina metadatos por lotes. Las fotos conservan sus valoraciones y etiquetas cuando las mueves en Imervue o se detecta un cambio de nombre.
- Las valoraciones, los títulos, las palabras clave y las etiquetas de color se intercambian con Lightroom, Bridge, darktable y digiKam mediante XMP
- Al eliminar un JPEG se conserva el archivo XMP que comparte con el RAW
- Las fotos y los archivos asociados que hayan cambiado o no se puedan verificar se conservan al vaciar la lista de eliminaciones pendientes. Al pulsar Supr en la lista, Imervue también compara el archivo con su miniatura.

### Revelar sin perder el original

![La pestaña Modify con la exposición, el contraste y la saturación ajustados](../Description/Images/en/modify.webp)

- La exposición, el balance de blancos, las regiones tonales, la curva tonal, las LUT `.cube`, el tono dividido, las máscaras locales y las capas se guardan como una receta de la foto, así que puedes cambiarlos o restablecerlos en cualquier momento
- Aplica un ajuste preestablecido a la selección o combina solo sus ajustes activos. Los cambios se ven en el mosaico y en la tira de imágenes
- Guarda tus ajustes preestablecidos y cámbiales el nombre. Imervue pide confirmación antes de sustituir uno del mismo nombre
- Aplica un ajuste preestablecido a cada lote de fotos nuevas de una carpeta. Puedes incluir las subcarpetas
- El pincel corrector, el sello de clonar, la corrección de lente, la reducción de ruido, la fusión HDR, las panorámicas y el apilado de foco guardan un archivo nuevo
- **Overwrite original** pregunta antes, y **File > Restore Overwritten Files…** recupera la versión anterior
- Si Imervue detecta que otra foto ha sustituido a la original, cancela la sobrescritura

### Pintar y animar

![La pestaña Paint con su paleta de herramientas y el panel de color](../Description/Images/en/paint.webp)

- **Paint** tiene 27 herramientas, pinceles sensibles a la presión, máscaras, recorte y modos de fusión, viñetas, tramas y líneas cinéticas para cómic, una tira de fotogramas con papel cebolla, grabación en time-lapse con pausa, reanudación, vista previa y estimación del tamaño de exportación y autoguardado
- **Puppet** crea rigs a partir de un PNG o PSD, o de un modelo de Live2D Cubism con el SDK de la propia Live2D, graba movimientos y transmite a OBS; **Desktop Pet** muestra esos mismos rigs en tu escritorio

### Edición de vídeo

![La pestaña Video Edit con dos segmentos en la línea de tiempo](../Description/Images/en/video.webp)

- Recorta, divide, duplica y reordena los segmentos. Ajusta la velocidad, el tamaño, la rotación y el volumen sin modificar el archivo de origen. Al abrir de nuevo el vídeo original sin cambios, se recupera la lista de cortes.
- Pulsa `P` para ver la edición y `Ctrl+G` para ir a un instante del original o de la vista previa. Mantener pulsada `Delete` solo quita un segmento.
- En listas largas puedes elegir un corte por número. Los huecos de audio se conservan como silencios en la vista previa y al exportar.
- Puedes ajustar el volumen de M4A aunque hayas silenciado el vídeo. Puedes cancelar la exportación antes de que se muestre el progreso.
- En Windows puedes previsualizar y exportar cientos de cortes. Los fragmentos breves mantienen el ritmo incluso si la imagen está fija.
- Si detecta una pista vacía o faltan fotogramas, el editor de vídeo conserva el archivo de destino. Tanto la exportación de vídeo como la de cámara rápida se detienen si el destino cambia durante el proceso.
- Guarda el fotograma en PNG junto al vídeo y sigue editando mientras se guarda. Las copias se numeran automáticamente. En el editor de vídeo, pasa el puntero por la confirmación de guardado para ver la ruta completa.

## Teclas que conviene conocer

| Tecla | Acción |
|---|---|
| `Left` / `Right` | Imagen anterior / siguiente |
| `Esc` | Volver a las miniaturas |
| `F` / `Shift+Tab` | Pantalla completa / ocultar todo salvo la imagen |
| `W` / `Shift+W` / `Home` | Ajustar al ancho / al alto / la imagen completa |
| `1`–`5` / `0` | Estrellas / favorito |
| `P` / `Shift+X` / `U` | Elegir / rechazar / quitar la marca |
| `F1`–`F5` | Etiqueta de color |
| `E` / `R` | Anotar en Modify / girar en sentido horario |
| `Ctrl+F` / `Ctrl+G` | Buscar por nombre / ir a un número |
| `Ctrl+L` | Alternar entre cuadrícula y lista |
| `Delete` / `Ctrl+Z` | Eliminar / deshacer la última acción disponible. Restaura en `Archivo` > `Papelera de reciclaje`. Revisa las rutas. Las fotos conservadas vuelven a su lugar |
| `Ctrl+Shift+P` | Paleta de comandos |

**Help > Keyboard & Mouse Shortcuts** muestra todas las teclas, y **File > Keyboard Shortcuts** las cambia.

## Línea de comandos

```bash
python -m Imervue photo.jpg          # abrir una imagen; varios archivos se abren en pestañas
python -m Imervue path/to/folder     # abrir una carpeta
python -m Imervue --new-window       # iniciar una segunda ventana en vez de usar la que está abierta
python -m Imervue --software_opengl  # ejecutar sin tarjeta gráfica
```

`Imervue.cli` ejecuta las herramientas de imagen sin abrir ninguna ventana, para scripts y servidores:

```bash
python -m Imervue.cli resize photos/ --max 1600 --out web/
python -m Imervue.cli watermark a.jpg --text "(c) Me" --corner bottom-right
python -m Imervue.cli crop a.jpg --x 0 --y 0 --width 800 --height 600
```

| Grupo | Subcomandos |
|---|---|
| Convertir y redimensionar | `convert`, `resize`, `thumbnail`, `optimize`, `auto-orient`, `strip` |
| Combinar y marcar | `watermark`, `collage`, `anaglyph`, `frame` |
| Ajustar | `crop`, `rotate`, `levels`, `curve`, `auto-color-balance`, `channel-mixer`, `local-contrast`, `clahe`, `dehaze`, `split-toning`, `tone-equalizer`, `detail-equalizer`, `filmic-tonemap`, `graduated-density`, `lens-correction`, `defringe`, `film-negative` |
| Efectos | `dither`, `distort`, `painterly`, `solarize`, `glow`, `velvia`, `emboss`, `colormap`, `false-color`, `gradient-map`, `posterize`, `film-grain`, `pixel-sort`, `polar`, `kaleidoscope`, `frosted-glass` |
| Informes | `info`, `stats`, `metadata`, `xmp`, `gps`, `dominant-colors`, `sharpness`, `statistics`, `histogram`, `ocr`, `ela` |
| Carpetas y lugares | `list-images`, `search`, `similar`, `collection-stats`, `reverse-geocode` |
| Vídeo y marionetas | `video-frame`, `puppet-from-png`, `puppet-inspect`, `puppet-validate`, `puppet-schema` |
| Cadenas de operaciones | `preset`, `pipeline`, `list-ops` |

`python -m Imervue.cli <subcommand> --help` muestra las opciones. Los archivos se escriben junto al original o en `--out`, y un archivo que ya existe se conserva salvo que indiques `--overwrite`.

## Servidor MCP

Imervue incluye un servidor [Model Context Protocol](https://modelcontextprotocol.io), para que un asistente de IA pueda usar sus herramientas de imagen sin una ventana. El archivo `.mcp.json` del repositorio lo configura en los clientes que leen los ajustes del proyecto; en los demás, añade esto a la configuración MCP del cliente:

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

| Grupo | Herramientas |
|---|---|
| Leer | `list_images`, `read_image_metadata`, `read_xmp_tags`, `image_thumbnail`, `extract_gps`, `reverse_geocode`, `ocr_text`, `extract_video_frame` |
| Analizar | `image_statistics`, `quality_metrics`, `read_histogram`, `sharpness_score`, `dominant_colors`, `error_level_analysis` |
| Buscar | `search_images`, `find_similar`, `collection_stats` |
| Convertir y combinar | `convert_format`, `resize_image`, `crop_image`, `rotate_image`, `apply_watermark`, `apply_frame`, `build_collage` |
| Ajustar | `levels_image`, `curve_image`, `auto_color_balance_image`, `channel_mixer_image`, `local_contrast_image`, `clahe_image`, `dehaze_image`, `split_toning_image`, `tone_equalizer_image`, `detail_equalizer_image`, `filmic_tonemap_image`, `graduated_density_image`, `lens_correction_image`, `defringe_image`, `film_negative_image` |
| Efectos | `solarize_image`, `glow_image`, `velvia_image`, `emboss_image`, `colormap_image`, `false_color_image`, `gradient_map_image`, `posterize_image`, `dither_image`, `pixel_sort_image`, `polar_image`, `kaleidoscope_image`, `frosted_glass_image`, `film_grain_image`, `distort_image` |
| Marionetas | `puppet_from_png`, `puppet_inspect`, `puppet_validate`, `puppet_schema` |

También ofrece cuatro prompts: `caption_image`, `suggest_edits`, `analyze_composition` y `flag_issues`.

## Plugins

**Plugins > Download Plugins** instala extras como la eliminación de fondos por IA, la reducción de ruido, la eliminación de objetos, la exportación por lotes en GPU, el uso compartido en la nube y una interfaz en español. Proceden de [Imervue_Plugins](https://github.com/Jeffrey-Plugin-Repos/Imervue_Plugins), y la lista señala los que tienen una actualización.

Para escribir uno, coloca en `plugins/` un paquete cuyo `__init__.py` asigne a `plugin_class` una subclase de `ImervuePlugin`, y redefine los hooks que necesites:

| Hook | Cuándo se llama |
|---|---|
| `on_plugin_loaded`, `on_plugin_unloaded` | Después de iniciarse el plugin, y antes de que se recargue o se cierre su ventana |
| `on_build_main_tabs`, `on_build_menu_bar`, `on_build_context_menu` | Mientras se construyen las pestañas, el menú Plugins y el menú del clic derecho |
| `on_folder_opened`, `on_image_loaded`, `on_image_switched`, `on_image_deleted` | A medida que el visor abre carpetas y recorre imágenes |
| `on_key_press` | Con cada pulsación de tecla; devuelve `True` para consumirla |
| `on_pet_created` | Cuando ya existe la ventana de la mascota de escritorio |
| `on_app_closing` | Cuando se cierra la última ventana |
| `register_languages`, `get_translations` | Para añadir un idioma, o textos a uno existente |

[PLUGIN_DEV_GUIDE.md](../PLUGIN_DEV_GUIDE.md) contiene la referencia completa con ejemplos.

## Idiomas, ajustes y registros

La interfaz está disponible en inglés, chino tradicional, chino simplificado, japonés y coreano, y en español mediante un plugin; **View > Language** cambia de idioma al instante. Hay siete temas en **File > Preferences**, con Modern Dark como predeterminado.

Los ajustes se guardan en `user_setting.json`, junto al programa, y **File > Profiles** mantiene varios conjuntos de ajustes independientes. Cuando algo va mal, **Help > Generate Support Bundle…** guarda los registros y los ajustes en un zip, sin rutas personales ni credenciales; adjúntalo al [informar del problema](https://github.com/Jeffrey-Tool-Projects/Imervue/issues).

## Documentación

| Documento | Para qué |
|---|---|
| [Guía del usuario](https://imervue.readthedocs.io/en/latest/es/index.html) | Todas las funciones, entradas de menú, teclas y opciones, en diez idiomas |
| [Guía de Puppet](../puppet_guide.md) | Un recorrido desde el primer rig hasta una transmisión en vivo con OBS |
| [Guía de plugins](../PLUGIN_DEV_GUIDE.md) | Escribir y publicar plugins |
| [Arquitectura](../architecture.md) | Cómo está organizado el código, para quienes quieran contribuir |
| [Política de seguridad](../SECURITY.md) | Informar de una vulnerabilidad en privado |

## Licencia

[MIT](../LICENSE). Copyright (c) 2026 JE-Chen. Los componentes de terceros incluidos se enumeran en [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md).
