<p align="center">
  <img src="https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/main/Imervue.ico" alt="Logo d'Imervue" width="112" height="112">
</p>

<h1 align="center">Imervue</h1>

<p align="center">
  Parcourir, trier, développer, peindre, monter des vidéos : une seule application de bureau pour un dossier plein d'images.
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README_zh-TW.md">繁體中文</a> ·
  <a href="README_zh-CN.md">简体中文</a> ·
  <a href="README_ja.md">日本語</a> ·
  <a href="README_ko.md">한국어</a> ·
  <a href="README_es.md">Español</a> ·
  <strong>Français</strong> ·
  <a href="README_de.md">Deutsch</a> ·
  <a href="README_pt-BR.md">Português (BR)</a> ·
  <a href="README_ru.md">Русский</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/Imervue/"><img src="https://img.shields.io/pypi/v/Imervue" alt="Version sur PyPI"></a>
  <a href="https://imervue.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/imervue/badge/?version=latest" alt="État de la documentation"></a>
  <img src="https://img.shields.io/badge/python-%3E%3D3.11-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey" alt="Windows, macOS et Linux">
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="Licence MIT"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_en.mp4"><img src="../Description/Images/intro_en.webp" alt="Le film de présentation : parcourir, noter, développer, peindre et couper une vidéo dans Imervue" width="800"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_en.mp4"><strong>Voir le film de présentation</strong></a> (un peu plus d'une minute, sans son, en anglais)<br>
  Aussi en: <a href="../Description/Video/intro_zh-tw.mp4">繁體中文</a>, <a href="../Description/Video/intro_zh-cn.mp4">简体中文</a>, <a href="../Description/Video/intro_ja.mp4">日本語</a>, <a href="../Description/Video/intro_ko.mp4">한국어</a>
</p>

Imervue ouvre rapidement les gros dossiers de photos en les affichant grâce à la carte graphique, et garde tout le reste du travail dans la même fenêtre : notation et tri, tags et recherche, développement non destructif, peinture et montage vidéo. L'application fonctionne sur votre propre ordinateur, ne demande aucun compte et ne touche pas à vos fichiers originaux tant que vous ne lui demandez pas d'y écrire.

Le projet est en développement actif et marqué Pre-Alpha sur PyPI.

## Cinq exercices en GIF

[Téléchargez les 18 paysages (ZIP, 10.4 MiB)](../Description/Examples/landscapes.zip). Décompressez l’archive et faites glisser le dossier dans Imervue. Pour le montage, enregistrez le [film de présentation (MP4)](../Description/Video/intro_en.mp4).

| GIF avec interface en anglais | À vous de jouer |
|---|---|
| [Noter des photos](../Description/Images/en/rate.gif) | Sélectionnez `DSC_2101.jpg` et appuyez sur `5` pour lui donner cinq étoiles. Faites de même pour `DSC_2106.jpg`. Appuyez sur `P` pour marquer la photo à garder. |
| [Retrouver les photos cinq étoiles](../Description/Images/en/filter.gif) | Appuyez sur `Ctrl+Shift+P` et recherchez `By Rating`. Choisissez ★★★★★ et appuyez sur `Enter`. Seules les deux photos notées cinq étoiles restent visibles. |
| [Comparer avant et après](../Description/Images/en/develop.gif) | Ouvrez `DSC_2106.jpg` dans **Modify** et augmentez le contraste. Maintenez la touche `\` enfoncée pour voir les tons d’origine. Relâchez-la pour voir le résultat. |
| [Peindre des fleurs](../Description/Images/en/paint.gif) | Ouvrez `DSC_2101.jpg` dans **Paint**. Sur un nouveau calque, tracez une branche sombre et ajoutez des fleurs par touches de rose. Masquez le calque pour retrouver le lac d’origine. |
| [Découper une vidéo](../Description/Images/en/cut.gif) | Ouvrez le MP4 dans **Video Edit**. Appuyez sur `I` à `00:43` et sur `O` à `00:49`. Appuyez sur `A` pour ajouter le segment et sur `P` pour le prévisualiser. Exportez ces six secondes de dessin au format GIF. |

## Ce que contient la fenêtre

| Onglet | Ce que vous y faites |
|---|---|
| **Imervue** | Parcourir des dossiers, regarder images et vidéos, noter, trier, étiqueter, rechercher et lancer des traitements par lots |
| **Modify** | Développer une photo avec des curseurs, des courbes, des LUT et des masques ; la recadrer, la retoucher et l'annoter |
| **Paint** | Peindre avec des pinceaux et des calques, dessiner des bandes dessinées, animer image par image, ouvrir et enregistrer des PSD |
| **Video Edit** | Monter une vidéo, prévisualiser même des passages éloignés et exporter en MP4, WebM, GIF ou audio |
| **Puppet** | Créer le rig d'un personnage 2D et l'animer ; s'ouvre depuis **Tools > Workspaces** |
| **Desktop Pet** | Installer ce personnage sur votre bureau ; s'ouvre depuis **Tools > Workspaces** |

## Installation

Il vous faut Python 3.11 ou une version ultérieure et un pilote graphique avec OpenGL. Sans OpenGL, lancez Imervue avec `--software_opengl`.

```bash
pip install Imervue
python -m Imervue
```

Sous Windows, vous pouvez utiliser à la place le programme prêt à l'emploi : téléchargez `Imervue-windows-x64-<version>.zip` depuis la [page des versions](https://github.com/Jeffrey-Tool-Projects/Imervue/releases), décompressez-le et lancez `Imervue.exe`.

Pour l'exécuter depuis les sources :

```bash
git clone https://github.com/Jeffrey-Tool-Projects/Imervue.git
cd Imervue
pip install -r requirements.txt
python -m Imervue
```

Certaines fonctionnalités ont besoin d'un paquet qui n'est pas installé par défaut. Imervue vous prévient quand il en manque un, et propose souvent de l'installer pour vous.

| Paquet | Ce qu'il apporte |
|---|---|
| `pillow-heif`, `pillow-jxl-plugin` | Fichiers HEIC / HEIF et JPEG XL |
| `opencv-python<5` | Fusion HDR, panorama, empilement de focus, pinceau de correction, détection de visages |
| `onnxruntime`, `huggingface_hub` | Recherche par description, tags automatiques, agrandissement par IA |
| `reportlab` | Mise en page d'impression (Print Layout) |
| `sounddevice`, `mediapipe` | Synchronisation labiale et suivi par webcam pour les puppets |
| [Rigora](https://github.com/Jeffrey-Tool-Projects/Rigora) | Les espaces de travail Puppet et Desktop Pet ; leurs onglets ont un bouton **Install Rigora** |

Les wheels PyPI et le programme Windows contiennent des noyaux compilés qui accélèrent le développement et Paint. Le [guide de l'utilisateur](https://imervue.readthedocs.io/en/latest/fr/index.html) explique comment les compiler depuis les sources.

## Premiers pas

1. **Ouvrez un dossier** avec **File > Open Folder**, ou déposez-en un sur la fenêtre.
2. **Cliquez sur une vignette** pour voir la photo sur tout le canevas. La molette zoome, un glissement déplace l'image, les touches fléchées passent à la photo suivante et `Esc` revient à la grille.
3. **Triez vos prises de vue** au clavier : `1`–`5` donnent une note, `P` retient, `Shift+X` rejette, `F1`–`F5` attribuent une couleur. **More Filters** n'affiche ensuite que ce que vous voulez. Maintenir une touche de marquage ou `Delete` n’exécute l’action qu’une fois.
4. **Développez une photo** dans l'onglet **Modify** ; les curseurs ne touchent jamais au fichier. `E` ouvre l'onglet directement sur les outils de dessin.
5. **Enregistrez** avec **Save copy…**, ou sélectionnez plusieurs photos, puis clic droit > **Batch Operations** > **Batch Export**.

Vous ne trouvez pas une commande ? `Ctrl+Shift+P` ouvre la palette de commandes, qui liste toutes les entrées de menu avec leur touche.

![La Command Palette avec les filtres par note](../Description/Images/en/palette.webp)

## Plus en détail

### Parcourir et organiser

![Un dossier ouvert dans la grille de vignettes, avec notes, étiquettes de couleur et marqueurs de tri](../Description/Images/en/browse.webp)

- Ouvre les JPEG, PNG, TIFF, WebP, AVIF, GIF, SVG, PSD, JPEG 2000 et bien d'autres, les RAW de tous les grands fabricants d'appareils photo, et les vidéos avec le son
- Grille de vignettes, liste triable, deux images côte à côte, doubles pages de droite à gauche pour les mangas, et miroir sur un second écran
- Menu de la photo accessible par clic droit ou avec Maj + F10
- Copiez les chemins dans l’ordre de la liste. Relancez l’ouverture d’une photo même si la vignette est visible.
- Conservez les notes et commentaires des photos que vous retrouvez ou retirez de la vue
- La liste garde en mémoire les dernières vignettes affichées et ne charge que les vignettes visibles
- Conservez la sélection après un filtrage ou un changement de nom et actualisez les vignettes des fichiers remplacés
- Si une autre application remplace une photo préchargée, ouvrez la nouvelle photo avec ses propres retouches
- Conservez votre sélection en triant par résolution, taille ou date de modification, même si certaines dates sont indisponibles
- Vérifiez les notes et les couleurs au fil de la liste. Les photos changent de place quand vous modifiez le classement.
- La liste conserve la sélection et le tri quand vous annulez une suppression
- Appuyez sur Échap pour retrouver la dernière photo consultée et la garder à l’écran à la fin du tri
- Triez la plupart des PNG par résolution sans décoder les pixels
- Étoiles, favoris, étiquettes de couleur, marqueurs de tri (retenue / rejetée), tags imbriqués, albums, signets et notes
- Filtrez par nom, date de modification, note ou favoris pendant qu’Imervue vérifie en arrière-plan si des photos manquent
- Passage facultatif à la photo suivante après une note, une sélection ou un rejet au clavier
- Le tri ignore les photos en attente de suppression. Supprimer d’autres photos dans l’arborescence laisse la photo actuelle ouverte. Dans les grands dossiers, vous pouvez supprimer les photos une à une sans reconstruire tout l’index des vignettes à chaque fois.
- Annulez la suppression depuis l’arborescence, même pour une photo masquée par un filtre
- L’arborescence conserve les dossiers où des suppressions sont en attente
- Albums intelligents, recherche d'images similaires, recherche par description, et vues chronologique, calendrier et carte
- Renommez, convertissez, exportez, géolocalisez vos photos ou supprimez leurs métadonnées par lots. Les notes et les tags sont conservés lors d’un déplacement dans Imervue ou d’un changement de nom détecté.
- Les notes, titres, mots-clés et étiquettes de couleur s'échangent avec Lightroom, Bridge, darktable et digiKam par XMP
- La suppression d’un JPEG conserve le fichier XMP partagé avec le RAW
- Les photos et fichiers associés modifiés ou impossibles à vérifier sont conservés lors de la suppression des éléments en attente. Dans la liste, la touche Suppr déclenche aussi une vérification du fichier par rapport à sa vignette.

### Développer sans perdre l'original

![L'onglet Modify avec l'exposition, le contraste et la saturation réglés](../Description/Images/en/modify.webp)

- L'exposition, la balance des blancs, les plages tonales, la courbe tonale, les LUT `.cube`, le virage partiel, les masques locaux et les calques sont conservés sous forme de recette pour la photo : vous pouvez les modifier ou les réinitialiser à tout moment
- Appliquez un préréglage à la sélection ou fusionnez ses réglages actifs. Les vignettes et le film fixe reflètent vos modifications
- Enregistrez et renommez vos préréglages. Imervue demande confirmation avant de remplacer un préréglage du même nom
- Surveillez un dossier pour appliquer un préréglage aux nouvelles photos par lots. Vous pouvez inclure les sous-dossiers
- La correction, le tampon de duplication, la correction d'objectif, la réduction du bruit, la fusion HDR, le panorama et l'empilement de focus enregistrent un nouveau fichier
- **Overwrite original** demande d'abord confirmation, et **File > Restore Overwritten Files…** ramène la version antérieure
- Si Imervue détecte qu’une autre photo a remplacé l’original, il interrompt l’écrasement

### Peindre et animer

![L'onglet Paint avec sa palette d'outils et son panneau de couleur](../Description/Images/en/paint.webp)

- **Paint** offre 27 outils, des pinceaux sensibles à la pression, des masques, l'écrêtage et les modes de fusion, des cases, trames et lignes de vitesse pour la bande dessinée, une bande d'images avec pelure d'oignon, l'enregistrement en accéléré avec pause et reprise, un aperçu et une estimation de la taille du fichier, et l'enregistrement automatique
- **Puppet** construit des rigs à partir d'un PNG ou d'un PSD, ou d'un modèle Live2D Cubism avec le SDK de Live2D, enregistre des mouvements et diffuse vers OBS ; **Desktop Pet** fait vivre les mêmes rigs sur votre bureau

### Montage vidéo

![L'onglet Video Edit avec deux segments sur la chronologie](../Description/Images/en/video.webp)

- Raccourcissez, coupez, dupliquez ou déplacez les segments. Modifiez la vitesse, la taille, la rotation et le volume sans toucher au fichier source. Rouvrez la vidéo d’origine sans la modifier pour retrouver la liste de coupes.
- Appuyez sur `P` pour voir le montage et sur `Ctrl+G` pour atteindre un instant de la source ou de l’aperçu. Maintenir `Delete` enfoncée ne retire qu’un segment.
- Dans une longue liste, choisissez une coupe par son numéro. Les coupures de son restent silencieuses dans l’aperçu et à l’export.
- Le volume du M4A reste réglable même si vous avez coupé le son de la vidéo. Vous pouvez annuler l’exportation avant même que la progression ne s’affiche.
- Sous Windows, prévisualisez et exportez des centaines de coupes. Les passages courts gardent leur durée, même sur une image fixe.
- En cas de piste vide ou d’images manquantes, l’éditeur vidéo préserve le fichier existant. Les exports vidéo et accéléré s’arrêtent si le fichier de destination change en cours d’export.
- Enregistrez l’image en PNG à côté de la vidéo tout en poursuivant le montage. Les copies suivantes sont numérotées. Dans l’éditeur vidéo, survolez la confirmation d’enregistrement pour voir le chemin complet.

## Les touches à connaître

| Touche | Action |
|---|---|
| `Left` / `Right` | Image précédente / suivante |
| `Esc` | Retour aux vignettes |
| `F` / `Shift+Tab` | Plein écran / tout masquer sauf l'image |
| `W` / `Shift+W` / `Home` | Ajuster à la largeur / à la hauteur / afficher l'image entière |
| `1`–`5` / `0` | Étoiles / favori |
| `P` / `Shift+X` / `U` | Retenir / rejeter / retirer le marqueur |
| `F1`–`F5` | Étiquette de couleur |
| `E` / `R` | Annoter dans Modify / rotation horaire |
| `Ctrl+F` / `Ctrl+G` | Rechercher par nom / aller à un numéro |
| `Ctrl+L` | Basculer entre grille et liste |
| `Delete` / `Ctrl+Z` | Supprimer / annuler la dernière action disponible. Restaurez dans `File` > `Recycle Bin`. Vérifiez les chemins. Les photos conservées retrouvent leur place |
| `Ctrl+Shift+P` | Palette de commandes |

**Help > Keyboard & Mouse Shortcuts** liste toutes les touches, et **File > Keyboard Shortcuts** permet de les changer.

## Ligne de commande

```bash
python -m Imervue photo.jpg          # ouvrir une image ; plusieurs fichiers s'ouvrent dans des onglets
python -m Imervue path/to/folder     # ouvrir un dossier
python -m Imervue --new-window       # lancer une seconde fenêtre au lieu d'utiliser celle déjà ouverte
python -m Imervue --software_opengl  # fonctionner sans carte graphique
```

`Imervue.cli` exécute les outils d'image sans ouvrir de fenêtre, pour les scripts et les serveurs :

```bash
python -m Imervue.cli resize photos/ --max 1600 --out web/
python -m Imervue.cli watermark a.jpg --text "(c) Me" --corner bottom-right
python -m Imervue.cli crop a.jpg --x 0 --y 0 --width 800 --height 600
```

| Groupe | Sous-commandes |
|---|---|
| Conversion et taille | `convert`, `resize`, `thumbnail`, `optimize`, `auto-orient`, `strip` |
| Assemblage et marquage | `watermark`, `collage`, `anaglyph`, `frame` |
| Réglages | `crop`, `rotate`, `levels`, `curve`, `auto-color-balance`, `channel-mixer`, `local-contrast`, `clahe`, `dehaze`, `split-toning`, `tone-equalizer`, `detail-equalizer`, `filmic-tonemap`, `graduated-density`, `lens-correction`, `defringe`, `film-negative` |
| Effets | `dither`, `distort`, `painterly`, `solarize`, `glow`, `velvia`, `emboss`, `colormap`, `false-color`, `gradient-map`, `posterize`, `film-grain`, `pixel-sort`, `polar`, `kaleidoscope`, `frosted-glass` |
| Rapports | `info`, `stats`, `metadata`, `xmp`, `gps`, `dominant-colors`, `sharpness`, `statistics`, `histogram`, `ocr`, `ela` |
| Dossiers et lieux | `list-images`, `search`, `similar`, `collection-stats`, `reverse-geocode` |
| Vidéo et puppets | `video-frame`, `puppet-from-png`, `puppet-inspect`, `puppet-validate`, `puppet-schema` |
| Enchaînements | `preset`, `pipeline`, `list-ops` |

`python -m Imervue.cli <subcommand> --help` liste les options. Les fichiers sont écrits à côté de la source ou dans `--out`, et un fichier existant est conservé sauf si vous ajoutez `--overwrite`.

## Serveur MCP

Imervue intègre un serveur [Model Context Protocol](https://modelcontextprotocol.io), afin qu'un assistant IA puisse utiliser ses outils d'image sans fenêtre. Le fichier `.mcp.json` du dépôt le configure pour les clients qui lisent les réglages du projet ; pour les autres, ajoutez ceci à la configuration MCP du client :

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

| Groupe | Outils |
|---|---|
| Lecture | `list_images`, `read_image_metadata`, `read_xmp_tags`, `image_thumbnail`, `extract_gps`, `reverse_geocode`, `ocr_text`, `extract_video_frame` |
| Analyse | `image_statistics`, `quality_metrics`, `read_histogram`, `sharpness_score`, `dominant_colors`, `error_level_analysis` |
| Recherche | `search_images`, `find_similar`, `collection_stats` |
| Conversion et assemblage | `convert_format`, `resize_image`, `crop_image`, `rotate_image`, `apply_watermark`, `apply_frame`, `build_collage` |
| Réglages | `levels_image`, `curve_image`, `auto_color_balance_image`, `channel_mixer_image`, `local_contrast_image`, `clahe_image`, `dehaze_image`, `split_toning_image`, `tone_equalizer_image`, `detail_equalizer_image`, `filmic_tonemap_image`, `graduated_density_image`, `lens_correction_image`, `defringe_image`, `film_negative_image` |
| Effets | `solarize_image`, `glow_image`, `velvia_image`, `emboss_image`, `colormap_image`, `false_color_image`, `gradient_map_image`, `posterize_image`, `dither_image`, `pixel_sort_image`, `polar_image`, `kaleidoscope_image`, `frosted_glass_image`, `film_grain_image`, `distort_image` |
| Puppets | `puppet_from_png`, `puppet_inspect`, `puppet_validate`, `puppet_schema` |

Il propose aussi quatre prompts : `caption_image`, `suggest_edits`, `analyze_composition` et `flag_issues`.

## Plugins

**Plugins > Download Plugins** installe des compléments comme la suppression d'arrière-plan par IA, le débruitage, la suppression d'objets, l'export par lots sur GPU, le partage dans le cloud et une interface en espagnol. Ils proviennent de [Imervue_Plugins](https://github.com/Jeffrey-Plugin-Repos/Imervue_Plugins), et la liste signale ceux pour lesquels une mise à jour est disponible.

Pour en écrire un, placez dans `plugins/` un paquet dont le `__init__.py` affecte à `plugin_class` une sous-classe d'`ImervuePlugin`, et redéfinissez les hooks dont vous avez besoin :

| Hook | Appelé |
|---|---|
| `on_plugin_loaded`, `on_plugin_unloaded` | Après le démarrage du plugin, et avant son rechargement ou la fermeture de sa fenêtre |
| `on_build_main_tabs`, `on_build_menu_bar`, `on_build_context_menu` | Pendant la construction des onglets, du menu Plugins et du menu contextuel |
| `on_folder_opened`, `on_image_loaded`, `on_image_switched`, `on_image_deleted` | Quand la visionneuse ouvre des dossiers et passe d'une image à l'autre |
| `on_key_press` | À chaque appui sur une touche ; renvoyez `True` pour l'intercepter |
| `on_pet_created` | Quand la fenêtre du pet de bureau existe |
| `on_app_closing` | À la fermeture de la dernière fenêtre |
| `register_languages`, `get_translations` | Pour ajouter une langue, ou des textes à une langue existante |

[PLUGIN_DEV_GUIDE.md](../PLUGIN_DEV_GUIDE.md) contient la référence complète, avec des exemples.

## Langues, réglages et journaux

L'interface existe en anglais, chinois traditionnel, chinois simplifié, japonais et coréen, ainsi qu'en espagnol sous forme de plugin ; **View > Language** change la langue immédiatement. Sept thèmes se trouvent sous **File > Preferences**, Modern Dark étant celui par défaut.

Les réglages sont enregistrés dans `user_setting.json`, à côté du programme, et **File > Profiles** en conserve plusieurs jeux côte à côte. En cas de problème, **Help > Generate Support Bundle…** enregistre les journaux et les réglages dans un zip, sans chemins personnels ni identifiants ; joignez-le à votre [ticket](https://github.com/Jeffrey-Tool-Projects/Imervue/issues).

## Documentation

| À lire | Pour |
|---|---|
| [Guide de l'utilisateur](https://imervue.readthedocs.io/en/latest/fr/index.html) | Toutes les fonctionnalités, entrées de menu, touches et options, en dix langues |
| [Guide Puppet](../puppet_guide.md) | Un parcours guidé, du premier rig à une diffusion en direct dans OBS |
| [Guide des plugins](../PLUGIN_DEV_GUIDE.md) | Écrire et publier des plugins |
| [Architecture](../architecture.md) | L'organisation du code, pour les contributeurs |
| [Politique de sécurité](../SECURITY.md) | Signaler une vulnérabilité en privé |

## Licence

[MIT](../LICENSE). Copyright (c) 2026 JE-Chen. Les composants tiers fournis avec Imervue sont listés dans [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md).
