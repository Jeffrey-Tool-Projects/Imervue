<p align="center">
  <img src="https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/main/Imervue.ico" alt="Логотип Imervue" width="112" height="112">
</p>

<h1 align="center">Imervue</h1>

<p align="center">
  Просмотр, сортировка, проявка, рисование и монтаж: одно настольное приложение для папки, полной изображений.
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README_zh-TW.md">繁體中文</a> ·
  <a href="README_zh-CN.md">简体中文</a> ·
  <a href="README_ja.md">日本語</a> ·
  <a href="README_ko.md">한국어</a> ·
  <a href="README_es.md">Español</a> ·
  <a href="README_fr.md">Français</a> ·
  <a href="README_de.md">Deutsch</a> ·
  <a href="README_pt-BR.md">Português (BR)</a> ·
  <strong>Русский</strong>
</p>

<p align="center">
  <a href="https://pypi.org/project/Imervue/"><img src="https://img.shields.io/pypi/v/Imervue" alt="Версия на PyPI"></a>
  <a href="https://imervue.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/imervue/badge/?version=latest" alt="Состояние документации"></a>
  <img src="https://img.shields.io/badge/python-%3E%3D3.11-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey" alt="Windows, macOS и Linux">
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="Лицензия MIT"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_en.mp4"><img src="../Description/Images/intro_en.webp" alt="Вступительный фильм: просмотр, оценка, проявка, рисование и нарезка видео в Imervue" width="800"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_en.mp4"><strong>Посмотреть вступительный фильм</strong></a> (чуть больше минуты, без звука, на английском)<br>
  Также на: <a href="../Description/Video/intro_zh-tw.mp4">繁體中文</a>, <a href="../Description/Video/intro_zh-cn.mp4">简体中文</a>, <a href="../Description/Video/intro_ja.mp4">日本語</a>, <a href="../Description/Video/intro_ko.mp4">한국어</a>
</p>

Imervue быстро открывает большие папки с фотографиями, потому что рисует их на видеокарте, а вся остальная работа идёт в том же окне: рейтинг и отбор, теги и поиск, неразрушающая проявка, рисование и монтаж видео. Программа работает на вашем компьютере, не требует учётной записи и не трогает исходные файлы, пока вы сами не попросите в них записать.

Проект активно развивается и помечен на PyPI как Pre-Alpha.

## Что есть в окне

| Вкладка | Что в ней делают |
|---|---|
| **Imervue** | Просматривают папки, изображения и видео, ставят рейтинг, отбирают, расставляют теги, ищут и запускают пакетные задания |
| **Modify** | Проявляют фотографию с помощью слайдеров, кривых, LUT и масок, обрезают, ретушируют и добавляют аннотации |
| **Paint** | Рисуют кистями на слоях, создают комиксы и покадровую анимацию, открывают и сохраняют PSD |
| **Video Edit** | Монтаж видео, просмотр даже удалённых друг от друга фрагментов и экспорт в MP4, WebM, GIF или только звук |
| **Puppet** | Делают риг 2D-персонажа и анимируют его; открывается через **Tools > Workspaces** |
| **Desktop Pet** | Выпускают этого персонажа на рабочий стол; открывается через **Tools > Workspaces** |

## Установка

Нужны Python 3.11 или новее и графический драйвер с поддержкой OpenGL. Без OpenGL запускайте программу с параметром `--software_opengl`.

```bash
pip install Imervue
python -m Imervue
```

В Windows можно взять готовую программу: скачайте `Imervue-windows-x64-<version>.zip` со [страницы релизов](https://github.com/Jeffrey-Tool-Projects/Imervue/releases), распакуйте архив и запустите `Imervue.exe`.

Запуск из исходного кода:

```bash
git clone https://github.com/Jeffrey-Tool-Projects/Imervue.git
cd Imervue
pip install -r requirements.txt
python -m Imervue
```

Некоторым функциям нужен пакет, который по умолчанию не устанавливается. Если его нет, Imervue сообщит об этом и во многих случаях предложит установить его за вас.

| Пакет | Что добавляет |
|---|---|
| `pillow-heif`, `pillow-jxl-plugin` | Файлы HEIC / HEIF и JPEG XL |
| `opencv-python<5` | Слияние HDR, панорамы, фокус-стекинг, лечащая кисть, обнаружение лиц |
| `onnxruntime`, `huggingface_hub` | Поиск по описанию, автоматические теги, увеличение с помощью ИИ |
| `reportlab` | Раскладка для печати (Print Layout) |
| `sounddevice`, `mediapipe` | Синхронизация губ и управление через веб-камеру для марионеток |
| [Rigora](https://github.com/Jeffrey-Tool-Projects/Rigora) | Рабочие пространства Puppet и Desktop Pet; на их вкладках есть кнопка **Install Rigora** |

В пакеты для PyPI и в программу для Windows входят скомпилированные ядра, которые ускоряют проявку и Paint. Как собрать их из исходного кода, рассказано в [руководстве пользователя](https://imervue.readthedocs.io/en/latest/ru/index.html).

## Первые шаги

1. **Откройте папку** через **File > Open Folder** или перетащите её в окно.
2. **Щёлкните миниатюру**, чтобы увидеть фотографию на весь холст. Колесо мыши меняет масштаб, перетаскивание сдвигает изображение, клавиши со стрелками открывают соседние фотографии, а `Esc` возвращает к миниатюрам.
3. **Разберите съёмку** с клавиатуры: `1`–`5` ставят звёзды, `P` отбирает, `Shift+X` отклоняет, `F1`–`F5` задают цвет. После этого **More Filters** поможет показать только нужное. При удержании клавиши пометки или `Delete` действие выполняется один раз.
4. **Проявите фотографию** на вкладке **Modify**: слайдеры никогда не меняют сам файл. `E` открывает эту вкладку сразу с инструментами рисования.
5. **Сохраните** результат через **Save copy…** или выделите несколько фотографий и через правый клик откройте **Batch Operations** > **Batch Export**.

Не можете найти команду? `Ctrl+Shift+P` открывает палитру команд (Command Palette), где есть каждый пункт меню с его клавишей.

![Command Palette с командами фильтра по рейтингу](../Description/Images/en/palette.webp)

## Подробнее о возможностях

### Просмотр и организация

![Папка, открытая в виде сетки миниатюр: видны рейтинги, цветные метки и отметки отбора](../Description/Images/en/browse.webp)

- Открывает JPEG, PNG, TIFF, WebP, AVIF, GIF, SVG, PSD, JPEG 2000 и другие форматы, RAW камер всех крупных производителей и видео со звуком
- Сетка миниатюр, сортируемый список, два изображения рядом, развороты справа налево для манги и зеркальное окно на втором мониторе
- Меню фотографии открывается правой кнопкой мыши или сочетанием Shift + F10
- Копируйте пути в порядке списка. Открытие фотографии можно повторить и после загрузки миниатюры.
- Сохраняйте оценки и заметки при поиске пропавших фотографий или исключении их из списка
- Список хранит в памяти недавние миниатюры и загружает только те, которые видны на экране
- Сохраняйте выделение при фильтрации и переименовании фотографий. При замене файла миниатюра обновляется.
- Сортировка по разрешению, размеру или дате изменения сохраняет выделение, даже если некоторые даты недоступны
- Проверяйте оценки и цветные метки при прокрутке. При изменении метки снимок займёт новое место в отсортированном списке.
- При отмене удаления в списке сохраняются выделение и сортировка
- По Esc возвращайтесь к последней просмотренной фотографии. Она останется в поле зрения после сортировки
- Большинство PNG можно сортировать по разрешению без декодирования пикселей
- Звёзды, избранное, цветные метки, отметки Pick / Reject, вложенные теги, альбомы, закладки и заметки
- Отбирайте фотографии по имени, дате изменения, оценке или отметке «Избранное», пока Imervue проверяет наличие файлов в фоновом режиме
- По желанию можно переходить к следующему снимку после оценки, отбора или отклонения с клавиатуры
- При отборе пропускаются фотографии, ожидающие удаления. Удаление других снимков в дереве файлов не меняет текущую фотографию. В больших папках можно удалять фотографии по одной без повторного построения всего индекса миниатюр после каждого нажатия.
- Отмена удаления из дерева файлов доступна и для фотографий, скрытых фильтром
- Папки с незавершёнными удалениями остаются в дереве файлов
- Умные альбомы, поиск похожих изображений, поиск по описанию, а также временная шкала, календарь и карта
- Пакетное переименование, конвертация, экспорт, геотегирование и удаление метаданных. При перемещении в Imervue или обнаружении смены имени фотографии сохраняют рейтинг и теги.
- Обмен рейтингом, заголовками, ключевыми словами и цветными метками с Lightroom, Bridge, darktable и digiKam через XMP
- При удалении JPEG сохраняется общий с RAW файл XMP
- При обработке отложенных удалений изменённые и непроверенные фотографии и сопутствующие файлы остаются на диске

### Проявка без потери оригинала

![Вкладка Modify с изменёнными экспозицией, контрастом и насыщенностью](../Description/Images/en/modify.webp)

- Экспозиция, баланс белого, тональные диапазоны, тоновая кривая, LUT `.cube`, раздельное тонирование, локальные маски и слои хранятся как рецепт фотографии, поэтому их можно изменить или сбросить в любой момент
- Лечащая кисть, штамп клонирования, коррекция объектива, шумоподавление, слияние HDR, панорама и фокус-стекинг сохраняют новый файл
- **Overwrite original** сначала спрашивает подтверждение, а **File > Restore Overwritten Files…** возвращает прежнюю версию

### Рисование и анимация

![Вкладка Paint с палитрой инструментов и панелью цвета](../Description/Images/en/paint.webp)

- В **Paint** есть 27 инструментов, чувствительные к нажиму кисти, маски, обтравка и режимы наложения, панели комикса, растровые тона и скоростные линии, полоса кадров с калькой, запись таймлапса с паузой и возобновлением, предпросмотр и оценка размера файла и автосохранение
- **Puppet** строит риги из PNG или PSD либо из модели Live2D Cubism с помощью собственного SDK Live2D, записывает движения и ведёт трансляцию в OBS; **Desktop Pet** запускает те же риги на рабочем столе

### Монтаж видео

![Вкладка Video Edit с двумя фрагментами на временной шкале](../Description/Images/en/video.webp)

- Обрезайте, разделяйте, дублируйте и переставляйте фрагменты. Меняйте скорость, размер, поворот и громкость, сохраняя исходный файл без изменений. При повторном открытии исходного видео без изменений список фрагментов восстанавливается.
- Нажмите `P` для просмотра монтажа или `Ctrl+G` для перехода к нужному времени в исходнике или предпросмотре. При удержании `Delete` удаляется только один сегмент.
- В длинных списках можно выбрать стык по номеру. Пропуски звука сохраняются как тишина при просмотре и экспорте.
- Громкость M4A можно изменить, даже если звук видео отключён. Экспорт можно отменить ещё до появления индикатора выполнения.
- В Windows можно просматривать и экспортировать сотни склеек. Даже если изображение неподвижно, короткие фрагменты сохраняют свой ритм.
- При обнаружении пустой дорожки или нехватке кадров видеоредактор сохраняет существующий файл. Если во время экспорта видео или таймлапса целевой файл изменится, экспорт остановится.
- Сохраните кадр в формате PNG рядом с видео, не прерывая монтаж. Повторные копии получают номер. Наведите указатель на сообщение о сохранении в видеоредакторе, чтобы увидеть полный путь.

## Полезные клавиши

| Клавиша | Действие |
|---|---|
| `Left` / `Right` | Предыдущее / следующее изображение |
| `Esc` | Вернуться к миниатюрам |
| `F` / `Shift+Tab` | Полный экран / скрыть всё, кроме изображения |
| `W` / `Shift+W` / `Home` | По ширине / по высоте / изображение целиком |
| `1`–`5` / `0` | Звёзды / избранное |
| `P` / `Shift+X` / `U` | Отобрать / отклонить / снять отметку |
| `F1`–`F5` | Цветная метка |
| `E` / `R` | Аннотации в Modify / поворот по часовой стрелке |
| `Ctrl+F` / `Ctrl+G` | Поиск по имени / переход по номеру |
| `Ctrl+L` | Переключение между сеткой и списком |
| `Delete` / `Ctrl+Z` | Удалить / отменить последнее доступное действие. Восстановление через `File` > `Recycle Bin`. Проверьте пути. Сохранённые фотографии возвращаются на свои места |
| `Ctrl+Shift+P` | Палитра команд |

**Help > Keyboard & Mouse Shortcuts** показывает все клавиши, а изменить их можно в **File > Keyboard Shortcuts**.

## Командная строка

```bash
python -m Imervue photo.jpg          # открыть изображение; несколько файлов откроются во вкладках
python -m Imervue path/to/folder     # открыть папку
python -m Imervue --new-window       # запустить второе окно, а не использовать уже открытое
python -m Imervue --software_opengl  # работать без видеокарты
```

`Imervue.cli` запускает инструменты для изображений, не открывая окна, — для скриптов и серверов:

```bash
python -m Imervue.cli resize photos/ --max 1600 --out web/
python -m Imervue.cli watermark a.jpg --text "(c) Me" --corner bottom-right
python -m Imervue.cli crop a.jpg --x 0 --y 0 --width 800 --height 600
```

| Группа | Подкоманды |
|---|---|
| Формат и размер | `convert`, `resize`, `thumbnail`, `optimize`, `auto-orient`, `strip` |
| Объединение и надписи | `watermark`, `collage`, `anaglyph`, `frame` |
| Коррекция | `crop`, `rotate`, `levels`, `curve`, `auto-color-balance`, `channel-mixer`, `local-contrast`, `clahe`, `dehaze`, `split-toning`, `tone-equalizer`, `detail-equalizer`, `filmic-tonemap`, `graduated-density`, `lens-correction`, `defringe`, `film-negative` |
| Эффекты | `dither`, `distort`, `painterly`, `solarize`, `glow`, `velvia`, `emboss`, `colormap`, `false-color`, `gradient-map`, `posterize`, `film-grain`, `pixel-sort`, `polar`, `kaleidoscope`, `frosted-glass` |
| Отчёты | `info`, `stats`, `metadata`, `xmp`, `gps`, `dominant-colors`, `sharpness`, `statistics`, `histogram`, `ocr`, `ela` |
| Папки и места | `list-images`, `search`, `similar`, `collection-stats`, `reverse-geocode` |
| Видео и марионетки | `video-frame`, `puppet-from-png`, `puppet-inspect`, `puppet-validate`, `puppet-schema` |
| Цепочки | `preset`, `pipeline`, `list-ops` |

Параметры выводит команда `python -m Imervue.cli <subcommand> --help`. Файлы записываются рядом с исходным или в папку из `--out`, а уже существующий файл сохраняется, если не указать `--overwrite`.

## MCP-сервер

В Imervue встроен сервер [Model Context Protocol](https://modelcontextprotocol.io), поэтому ИИ-ассистент может пользоваться его инструментами для изображений, не открывая окна. Файл `.mcp.json` в репозитории настраивает сервер для клиентов, которые читают параметры проекта; для остальных добавьте в конфигурацию MCP клиента следующее:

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

| Группа | Инструменты |
|---|---|
| Чтение | `list_images`, `read_image_metadata`, `read_xmp_tags`, `image_thumbnail`, `extract_gps`, `reverse_geocode`, `ocr_text`, `extract_video_frame` |
| Анализ | `image_statistics`, `quality_metrics`, `read_histogram`, `sharpness_score`, `dominant_colors`, `error_level_analysis` |
| Поиск | `search_images`, `find_similar`, `collection_stats` |
| Преобразование и объединение | `convert_format`, `resize_image`, `crop_image`, `rotate_image`, `apply_watermark`, `apply_frame`, `build_collage` |
| Коррекция | `levels_image`, `curve_image`, `auto_color_balance_image`, `channel_mixer_image`, `local_contrast_image`, `clahe_image`, `dehaze_image`, `split_toning_image`, `tone_equalizer_image`, `detail_equalizer_image`, `filmic_tonemap_image`, `graduated_density_image`, `lens_correction_image`, `defringe_image`, `film_negative_image` |
| Эффекты | `solarize_image`, `glow_image`, `velvia_image`, `emboss_image`, `colormap_image`, `false_color_image`, `gradient_map_image`, `posterize_image`, `dither_image`, `pixel_sort_image`, `polar_image`, `kaleidoscope_image`, `frosted_glass_image`, `film_grain_image`, `distort_image` |
| Марионетки | `puppet_from_png`, `puppet_inspect`, `puppet_validate`, `puppet_schema` |

Кроме того, сервер предлагает четыре подсказки: `caption_image`, `suggest_edits`, `analyze_composition` и `flag_issues`.

## Плагины

**Plugins > Download Plugins** устанавливает дополнения: удаление фона с помощью ИИ, шумоподавление, удаление объектов, пакетный экспорт на GPU, обмен через облако, испанский интерфейс и другие. Они загружаются из [Imervue_Plugins](https://github.com/Jeffrey-Plugin-Repos/Imervue_Plugins), а в списке отмечены те, для которых есть обновление.

Чтобы написать свой плагин, поместите в `plugins/` пакет, в котором `__init__.py` присваивает `plugin_class` подкласс `ImervuePlugin`, и переопределите нужные хуки:

| Хук | Когда вызывается |
|---|---|
| `on_plugin_loaded`, `on_plugin_unloaded` | Сразу после запуска плагина и перед его перезагрузкой или закрытием его окна |
| `on_build_main_tabs`, `on_build_menu_bar`, `on_build_context_menu` | При построении вкладок, меню Plugins и контекстного меню |
| `on_folder_opened`, `on_image_loaded`, `on_image_switched`, `on_image_deleted` | Когда просмотрщик открывает папки и переходит между изображениями |
| `on_key_press` | При каждом нажатии клавиши; верните `True`, чтобы дальше оно не передавалось |
| `on_pet_created` | Когда создано окно питомца на рабочем столе |
| `on_app_closing` | При закрытии последнего окна |
| `register_languages`, `get_translations` | Чтобы добавить язык или строки для уже имеющегося |

Полный справочник с примерами — в файле [PLUGIN_DEV_GUIDE.md](../PLUGIN_DEV_GUIDE.md).

## Языки, настройки и журналы

Интерфейс доступен на английском, традиционном китайском, упрощённом китайском, японском и корейском, а испанский добавляется плагином; **View > Language** переключает язык сразу. В **File > Preferences** есть семь тем, по умолчанию включена Modern Dark.

Настройки хранятся в файле `user_setting.json` рядом с программой, а **File > Profiles** позволяет держать несколько наборов. Если что-то пошло не так, **Help > Generate Support Bundle…** сохранит журналы и настройки в zip без личных путей и учётных данных; приложите этот архив к своему [сообщению о проблеме](https://github.com/Jeffrey-Tool-Projects/Imervue/issues).

## Документация

| Документ | О чём |
|---|---|
| [Руководство пользователя](https://imervue.readthedocs.io/en/latest/ru/index.html) | Все функции, пункты меню, клавиши и параметры, на десяти языках |
| [Руководство по Puppet](../puppet_guide.md) | Путь от первого рига до прямой трансляции в OBS |
| [Руководство по плагинам](../PLUGIN_DEV_GUIDE.md) | Как писать и публиковать плагины |
| [Архитектура](../architecture.md) | Как устроен код, для участников разработки |
| [Политика безопасности](../SECURITY.md) | Как конфиденциально сообщить об уязвимости |

## Лицензия

[MIT](../LICENSE). Copyright (c) 2026 JE-Chen. Сторонние компоненты в составе программы перечислены в [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md).
