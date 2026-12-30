Guide de l'utilisateur Imervue
==============================

Imervue est une application de bureau pour s'occuper d'un dossier plein d'images : les parcourir et
les trier, les développer sans toucher aux originaux, peindre, monter des vidéos et animer un
personnage 2D. Quatre onglets sont présents au démarrage, et deux autres espaces de travail s'ouvrent
depuis ``Tools`` > ``Workspaces``.

.. raw:: html

   <video controls preload="metadata" width="100%" src="../_static/intro_en.mp4#t=0.1"></video>

`Voir le film de présentation <https://github.com/Jeffrey-Tool-Projects/Imervue/blob/main/Description/Video/intro_en.mp4>`__ (un peu plus d'une minute, sans son, en anglais)

.. list-table::
   :header-rows: 1
   :widths: 18 82

   * - Onglet
     - À quoi il sert
   * - **Imervue**
     - Parcourir, afficher, organiser et rechercher des images, et lancer des traitements par lots.
       Voir *Ouvrir des images*, *Parcourir les images* et *Organiser les images*.
   * - **Modify**
     - Développer une photo avec des curseurs, des courbes, des LUT et des masques, et y dessiner des
       annotations. Voir *Édition d'images (onglet Modify)*.
   * - **Paint**
     - Peindre avec des pinceaux et des calques, dessiner des bandes dessinées et animer image par
       image. Voir *Espace de travail Paint (onglet Paint)*.
   * - **Video Edit**
     - Découper une vidéo en segments et l'exporter. Voir
       *Espace de travail Video Edit (onglet Video Edit)*.
   * - **Puppet**
     - Créer le rig d'un personnage 2D et l'animer. Voir *Espace de travail Puppet (onglet Puppet)*.
   * - **Desktop Pet**
     - Afficher ce personnage sur votre bureau. Voir
       *Espace de travail Desktop Pet (onglet Desktop Pet)*.

Vous découvrez Imervue ? Lisez *Pour démarrer*, puis revenez au reste quand vous en aurez besoin. Les
chapitres de référence, à la fin, recensent l'ensemble des touches, des entrées de menu, des options de
ligne de commande et des outils MCP.

.. contents:: Table des matières
   :depth: 2
   :local:

----

Installer Imervue
-----------------

Imervue nécessite Python 3.11 ou une version ultérieure et un pilote graphique avec OpenGL. Sur un
ordinateur qui n'en a pas, lancez-le avec ``--software_opengl``. Installez-le depuis PyPI ::

   pip install Imervue
   python -m Imervue

Sous Windows, il existe aussi un programme prêt à l'emploi qui se passe de Python : téléchargez
``Imervue-windows-x64-<version>.zip`` depuis la
`page des versions <https://github.com/Jeffrey-Tool-Projects/Imervue/releases>`_, décompressez-le et
lancez ``Imervue.exe``.

Paquets optionnels
^^^^^^^^^^^^^^^^^^

Les paquets installés avec Imervue suffisent pour parcourir et développer vos photos au quotidien.
Ceux-ci ajoutent le reste ; quand il en manque un, l'outil qui en a besoin vous le signale et propose
souvent de l'installer pour vous.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Paquet
     - Ce qu'il apporte
   * - ``pillow-heif``, ``pillow-jxl-plugin``
     - Fichiers HEIC / HEIF et JPEG XL
   * - ``opencv-python<5``
     - Fusion HDR, assemblage panoramique, empilement de focus, pinceau de correction, réduction du
       bruit, redressement et détection de visages
   * - ``onnxruntime``, ``huggingface_hub``
     - Recherche sémantique, étiquettes CLIP du tag automatique et modèles d'IA de l'outil AI Image
       Upscale
   * - ``reportlab``
     - Mise en page d'impression (Print Layout)
   * - ``sounddevice``
     - Synchronisation labiale des puppets à partir du micro
   * - ``mediapipe``
     - Suivi par webcam pour les puppets, avec ``opencv-python``

Noyaux compilés
^^^^^^^^^^^^^^^^

Le développement, Paint et plusieurs outils disposent d'une version C++ facultative de leurs calculs
par pixel, de 3 à 300 fois plus rapide sur les grandes images. Les paquets PyPI pour Windows x64,
Linux x86_64 et macOS, avec Python 3.11 à 3.14, l'incluent, tout comme le programme Windows. Depuis
les sources, compilez-la avec un compilateur C++17 (Visual Studio Build Tools sous Windows) ::

   IMERVUE_BUILD_NATIVE=1 python setup.py build_ext --inplace

Sans elle, Imervue effectue les mêmes étapes en Python, avec un résultat identique ;
``IMERVUE_NATIVE=0`` impose ce mode.

Puppet et Desktop Pet (Rigora)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Puppet et Desktop Pet reposent sur `Rigora <https://github.com/Jeffrey-Tool-Projects/Rigora>`_, un
paquet distinct qui n'est pas sur PyPI. S'il manque, les deux onglets affichent un bouton
**Install Rigora** qui télécharge une version déterminée, l'installe et ouvre l'espace de travail.
Cela fonctionne aussi avec le programme Windows, où Rigora est placé dans ``lib/site-packages`` à côté
de celui-ci. Depuis les sources, vous pouvez aussi exécuter
``python -m pip install "../Rigora[gui]"`` et redémarrer Imervue. Le reste d'Imervue fonctionne sans
Rigora.

----

Pour démarrer
--------------

1. Ouvrez un dossier avec ``File`` > ``Open Folder``, ou déposez-en un sur la fenêtre. Ses images
   apparaissent dans une grille de vignettes.
2. Cliquez sur une vignette pour voir l'image sur tout le canevas. Tournez la molette pour zoomer,
   faites glisser pour vous déplacer, appuyez sur les touches fléchées pour passer à l'image suivante
   et sur ``Esc`` pour revenir à la grille.
3. Triez les images au fur et à mesure : ``1`` à ``5`` donnent des étoiles, ``P`` retient,
   ``Shift + X`` rejette et ``F1`` à ``F5`` attribuent une couleur. **More Filters**, au-dessus de la
   grille, n'affiche que celles que vous voulez.
4. Appuyez sur ``E`` ou ouvrez l'onglet **Modify** pour développer ou annoter une image. Le fichier ne
   change que si vous choisissez **Overwrite original** ; **Save copy…** le laisse intact.
5. Pour en exporter plusieurs à la fois, sélectionnez-les dans la grille, puis clic droit >
   ``Batch Operations`` > ``Batch Export``.

Cinq exercices en GIF
^^^^^^^^^^^^^^^^^^^^^

:download:`Téléchargez les 18 paysages (ZIP, 10.4 MiB) <../../Description/Examples/landscapes.zip>`. Décompressez l’archive et faites glisser le dossier dans Imervue. Pour le montage, enregistrez le `film de présentation (MP4) <../_static/intro_en.mp4>`__.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - GIF avec interface en anglais
     - À vous de jouer
   * - :download:`Noter des photos <../../Description/Images/en/rate.gif>`
     - Sélectionnez ``DSC_2101.jpg`` et appuyez sur ``5`` pour lui donner cinq étoiles. Faites de même pour ``DSC_2106.jpg``. Appuyez sur ``P`` pour marquer la photo à garder.
   * - :download:`Retrouver les photos cinq étoiles <../../Description/Images/en/filter.gif>`
     - Appuyez sur ``Ctrl+Shift+P`` et recherchez ``By Rating``. Choisissez ★★★★★ et appuyez sur ``Enter``. Seules les deux photos notées cinq étoiles restent visibles.
   * - :download:`Comparer avant et après <../../Description/Images/en/develop.gif>`
     - Ouvrez ``DSC_2106.jpg`` dans **Modify** et augmentez le contraste. Maintenez la touche ``\`` enfoncée pour voir les tons d’origine. Relâchez-la pour voir le résultat.
   * - :download:`Peindre des fleurs <../../Description/Images/en/paint.gif>`
     - Ouvrez ``DSC_2101.jpg`` dans **Paint**. Sur un nouveau calque, tracez une branche sombre et ajoutez des fleurs par touches de rose. Masquez le calque pour retrouver le lac d’origine.
   * - :download:`Découper une vidéo <../../Description/Images/en/cut.gif>`
     - Ouvrez le MP4 dans **Video Edit**. Appuyez sur ``I`` à ``00:43`` et sur ``O`` à ``00:49``. Appuyez sur ``A`` pour ajouter le segment et sur ``P`` pour le prévisualiser. Exportez ces six secondes de dessin au format GIF.

La fenêtre principale
^^^^^^^^^^^^^^^^^^^^^^

- **Folders** (à gauche) : l'arborescence des dossiers. Cliquez sur un dossier pour parcourir ses
  images.
- **Centre** : la grille de vignettes ou l'image ouverte. La ligne au-dessus contient le chemin du
  dossier, un curseur pour la taille des vignettes et le sélecteur Grid / List (grille / liste).
- **Image Info** (à droite) : les données de prise de vue de l'image ouverte, ses étoiles, ses notes
  et les boutons qui modifient ses métadonnées.
- **Barre d'état** (en bas) : la position dans le dossier, le zoom, les dimensions et la taille de
  fichier de l'image ouverte, ainsi que le bouton **Background Jobs**.
- **Barre de menus** : ``File``, ``Edit``, ``View``, ``Image``, ``Library``, ``Tools``, ``Plugins`` et
  ``Help``. ``Alt`` et la lettre soulignée d'un menu l'ouvrent. Dans Paint, qui a ses propres menus,
  la barre de menus principale est masquée ; ``View`` > ``Show Imervue Menu Bar`` l'y fait revenir.

Laissez le pointeur sur un bouton, une entrée de menu ou un élément de liste pour voir à quoi il sert
et quelle est sa touche.

Panneaux, thèmes et préférences
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Les panneaux Folders et Image Info, ainsi que les panneaux Tools et Adjustments de l'onglet Modify,
peuvent être déplacés : faites-en glisser un par sa barre de titre vers un autre bord, sur un autre
panneau ou hors de la fenêtre. ``View`` > ``Panels`` les affiche et les masque, et
``Reset Panel Layout``, au même endroit, remet tout en place.

``File`` > ``Preferences`` regroupe le thème, l'échelle de l'interface, la limite de mémoire de la
carte graphique et les aides à la navigation, avec un champ de recherche en haut. Il y a sept thèmes :
**Modern Dark** est celui par défaut, **Modern Light** son équivalent clair, et un thème s'applique dès
que vous le choisissez. **Confirmations** y rétablit les questions que vous avez désactivées avec
**Don't ask again**.

Dans **Preferences** > **Browsing**, activez le passage à la photo suivante après une note, une sélection ou un rejet. Cette option est désactivée par défaut. Le raccourci agit sur la photo affichée dans Deep Zoom, la vignette encadrée ou l’unique ligne sélectionnée, puis avance dans l’ordre affiché. La suppression d’une note et le marquage d’un groupe ne font pas avancer. La navigation s’arrête à la dernière photo. Dans une petite fenêtre, la recherche et les boutons restent visibles pendant le défilement des réglages. Dans les préférences, appuyez sur ``Ctrl + F`` pour revenir au champ de recherche.

``File`` > ``Profiles`` conserve plusieurs jeux de réglages côte à côte, par exemple un pour le travail
et un pour la maison.

Trouver une commande
^^^^^^^^^^^^^^^^^^^^

.. image:: ../../Description/Images/en/palette.webp
   :alt: La Command Palette avec les filtres par note

``Ctrl + Shift + P``, ou le bouton de recherche à côté des onglets, ouvre la **palette de commandes**
(Command Palette). Tapez une partie du nom d'une commande pour l'exécuter ; toutes les entrées de menu
y figurent avec leur touche, et un nom anglais les trouve quelle que soit la langue de l'interface. Une
commande qui ne peut pas s'exécuter pour le moment explique pourquoi. Les commandes que vous utilisez
le plus viennent en premier.

Tâches en arrière-plan
^^^^^^^^^^^^^^^^^^^^^^^

Les exports par lots, les analyses de la bibliothèque, l'agrandissement par IA, les exports vidéo et
les téléchargements de plugins s'exécutent en arrière-plan pendant que vous continuez à travailler. La
barre d'état indique combien sont en cours ou ont échoué ; cliquez dessus, ou ouvrez ``Library`` >
``Workflow`` > ``Background Jobs``, pour voir les détails :

- les fichiers écrits par chaque tâche, et la raison de chaque échec
- **Cancel**, qui laisse d'abord se terminer l'étape en cours
- **Retry failed items**, qui ne relance que les éléments en échec
- **Save full report**, qui écrit tous les résultats dans un fichier JSON

Imervue demande confirmation avant de se fermer si une tâche est en cours ou si une annotation n'est
pas enregistrée.

Journaux et assistance
^^^^^^^^^^^^^^^^^^^^^^

Imervue écrit le journal de chaque session dans ``imervue.log`` à côté du programme, ou dans
``%LOCALAPPDATA%\Imervue`` (``~/.cache/imervue`` hors de Windows) lorsque ce dossier est en lecture
seule. Le journal de la session précédente est conservé sous le nom ``imervue.previous.log`` : il est
donc toujours là après un plantage. ``Help`` > ``Generate Support Bundle…`` enregistre les deux
journaux, les détails du système et vos réglages dans un zip, sans chemins personnels ni identifiants.
Joignez-le lorsque vous signalez un problème.

----

Ouvrir des images
-----------------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Méthode
     - Procédure
   * - Ouvrir un dossier
     - ``File`` > ``Open Folder``, puis choisissez un répertoire
   * - Ouvrir une image
     - ``File`` > ``Open File``, puis choisissez un fichier
   * - Glisser-déposer
     - Faites glisser une image ou un dossier directement dans la fenêtre
   * - Ouvrir depuis l'Explorateur
     - Clic droit sur une image > ``Open with Imervue`` (association de fichiers requise)
   * - Fichiers récents
     - ``File`` > ``Recent`` > Dossiers récents / Images récentes, pour rouvrir un dossier ou une image

Formats pris en charge
^^^^^^^^^^^^^^^^^^^^^^

- **Standards** : PNG, JPEG (.jpg, .jpeg, .jpe, .jfif, .jif), BMP, TIFF, WebP, GIF, APNG, SVG
- **RAW** : CR2 / CR3 / CRW (Canon), NEF / NRW (Nikon), ARW / SRF / SR2 (Sony), DNG (Adobe), RAF (Fujifilm), ORF (Olympus / OM System), RW2 (Panasonic), RWL (Leica), PEF (Pentax), SRW (Samsung), 3FR (Hasselblad), IIQ (Phase One), MEF (Mamiya), MOS (Leaf), ERF (Epson), MRW (Minolta), KDC / DCR (Kodak)
- **Modernes** : AVIF (intégré) ; HEIC / HEIF avec le paquet optionnel ``pillow-heif`` ; JPEG XL avec le paquet optionnel ``pillow-jxl-plugin``
- **Autres** : ICO, TGA, DDS, QOI, JPEG 2000 (.jp2 / .j2k / .jpf / .jpx), Netpbm (PPM / PGM / PBM / PNM), PCX, PSD (l'image fusionnée) — en lecture ; les faire pivoter sur place et les autres réécritures sont refusés, une modification passe par Enregistrer sous / Exporter

Comment les fichiers sont lus
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- **Couleur** : une image avec un profil colorimétrique intégré (Display P3 des téléphones, Adobe RGB,
  CMJN ou un profil de gris) est convertie en sRGB pour l'affichage. Les images sans profil sont
  affichées telles quelles.
- **Orientation** : une photo que l'appareil a seulement marquée comme tournée s'affiche droite
  partout.
- **Niveaux de gris 16 bits et à virgule flottante** : les scans, cartes de profondeur et images
  scientifiques montrent leur vraie luminosité, au lieu d'être presque blancs ou noirs.
- **Très grandes images** : la taille maximale d'un panorama dépend de la mémoire de l'ordinateur,
  environ 1,4 gigapixel avec 16 Go.
- **Fichiers endommagés** : un JPEG, PNG, TIFF, GIF ou BMP qui s'arrête trop tôt s'ouvre avec la partie
  qui a pu être lue.
- **Fichiers modifiés ailleurs** : quand un autre programme enregistre par-dessus une image, Imervue
  affiche la nouvelle version en quelques secondes.
- **Fichiers cachés** : les fichiers que Windows marque cachés et les noms commençant par un point sont
  exclus des dossiers, des outils par lots et des analyses. Un fichier que vous ouvrez volontairement
  s'ouvre quand même.

----

Parcourir les images
--------------------

Mode grille de vignettes
^^^^^^^^^^^^^^^^^^^^^^^^

.. image:: ../../Description/Images/en/browse.webp
   :alt: Un dossier ouvert dans la grille de vignettes, avec notes, étiquettes de couleur et marqueurs de tri

Une fois un dossier ouvert, toutes les images s'affichent sous forme de vignettes. Le nom de
fichier est écrit juste sous chaque photo.

Faites un clic droit sur une vignette pour ouvrir le menu de cette photo. Au clavier, placez le focus sur la photo et appuyez sur Maj + F10. Si des photos sont déjà sélectionnées, le menu s’applique à la sélection dans les deux cas.

Vous pouvez parcourir les photos pendant l’analyse d’un grand dossier. Quand des photos sont ajoutées ou restaurées, la grille charge en priorité les vignettes visibles et poursuit les chargements en cours. Dans les grands dossiers, vous pouvez supprimer les photos une à une sans reconstruire tout l’index des vignettes à chaque fois.

Si vous supprimez d’autres photos dans l’arborescence, la photo affichée ou en cours de chargement et le focus clavier dans la grille sont conservés. Si vous supprimez la photo ouverte, la suivante s’ouvre, ou la précédente en fin de liste. La suppression de la dernière photo arrête la lecture et affiche la grille vide.

Lorsque vous supprimez dans l’arborescence une photo de la liste du dossier ouvert, elle passe d’abord par la corbeille d’Imervue, même si un filtre la masque. Vous pouvez annuler la suppression sans désactiver le filtre. Supprimer à nouveau un élément en attente ne l’envoie pas dans la corbeille du système. Les fichiers absents de la liste y vont toujours directement.

Avant de supprimer un dossier, restaurez les éléments en attente ou terminez leur suppression. Les fichiers envoyés directement à la corbeille du système sont aussi vérifiés avant le déplacement. Si l’un d’eux est remplacé pendant l’attente ou la confirmation, le nouveau fichier est conservé.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Action
     - Méthode
   * - Faire défiler
     - Molette de la souris
   * - Panoramique
     - Maintenir le bouton central enfoncé et faire glisser
   * - Passer en vue pleine taille
     - Clic gauche sur une vignette
   * - Modifier la taille des vignettes
     - Le curseur au-dessus des photos, ``Ctrl`` + molette de la souris, ou une taille dans le menu
       ``View``
   * - Densité des vignettes
     - ``View`` > ``Thumbnail Density`` > Compacte / Standard / Aérée
   * - Aperçu au survol
     - Laissez le curseur 500 ms sur une vignette pour voir un aperçu agrandi ; on la désactive ou on change le délai dans ``Preferences``
   * - Sélectionner plusieurs images
     - Tracez un rectangle autour d'elles, ``Ctrl``-clic pour en ajouter ou en retirer une,
       ``Shift``-clic pour sélectionner la série depuis la dernière cliquée, ``Ctrl + Space`` pour
       celle qui a le focus, ou ``Ctrl + A`` pour toutes
   * - Supprimer ou ouvrir le menu
     - ``Delete`` supprime la sélection ou, sans sélection, la vignette sous le pointeur ; un clic
       droit ouvre le menu de cette vignette
   * - Passer d'une vignette à l'autre au clavier
     - Les touches fléchées déplacent un cadre de focus et le font défiler dans la vue ; ``Enter`` ouvre l'image

Les repères d'une vignette rappellent ce que vous en avez fait :

- une bande colorée avec l'initiale de la couleur sur le bord gauche : son étiquette de couleur
- des étoiles en bas à gauche : sa note
- un cœur en haut à gauche : un favori ; une étoile en haut à droite : un signet
- un ✓ vert : retenue ; une ✕ rouge sur une image assombrie : rejetée

La ligne de filtres
^^^^^^^^^^^^^^^^^^^

.. image:: ../../Description/Images/en/filter.webp
   :alt: La grille filtrée sur cinq étoiles ; la condition figure en pastille sous le champ de recherche

Le champ au-dessus des vignettes filtre le dossier par nom de fichier. **More Filters** ajoute des
champs de tag, de note et de date ; chaque date a un bouton de calendrier. Chaque condition active
apparaît sous la forme d'une pastille que vous pouvez retirer, et **Clear filters** les retire toutes.
Les conditions définies sous ``Library`` > ``Filter`` figurent ici aussi et se combinent avec les
autres.

Imervue vérifie en arrière-plan si des photos manquent. Le bouton **Missing** indique le nombre d’entrées manquantes. Au-delà de 3 000 entrées, le bouton apparaît sans nombre. Les fichiers inaccessibles restent dans la liste.

Si vous renommez des photos dans une autre application pendant que le dossier est ouvert, Imervue compare les identifiants des fichiers lorsqu’ils sont disponibles. Les étoiles, les tags et les annotations restent ainsi associés à la bonne photo, même si plusieurs fichiers ont la même taille et la même date de modification. Si plusieurs correspondances restent possibles, les informations sont conservées sous l’ancien chemin. Si aucun des deux identifiants n’est disponible, une correspondance unique de taille, de date de modification et d’extension suffit. Imervue peut alors confondre un remplacement avec un changement de nom.

Pour affiner la recherche, combinez un nom de fichier et une plage de dates. Imervue ne vérifie la date que pour les photos qui répondent aux autres critères. Le filtre utilise la date de modification du fichier. Quand Imervue détecte qu’une photo a changé ou qu’elle est de nouveau accessible, la recherche suivante tient compte de la date à jour.

L'arborescence des dossiers
^^^^^^^^^^^^^^^^^^^^^^^^^^^

Les commandes au-dessus de l'arborescence la trient par nom, date, taille ou type de fichier, et la
flèche inverse l'ordre. Le menu à côté garde les dossiers en premier et permet de donner au dossier
actuel un ordre qui lui est propre, ou de le réinitialiser. ``Alt + Up`` remonte au dossier parent.

Saisissez du texte dans **Search file tree…** pour trouver des fichiers et des dossiers par leur nom ;
**Include subfolders** cherche aussi dans les dossiers que vous n'avez pas ouverts. ``Enter`` ou un
double-clic ouvre un résultat, et **Locate in tree** montre où il se trouve dans l'arborescence.

Mode liste (détails)
^^^^^^^^^^^^^^^^^^^^^

``Ctrl + L``, le sélecteur au-dessus des photos ou ``View`` > ``Browse Mode`` basculent entre la grille
et une liste dont les colonnes sont Preview · Label · Rating · Name · Resolution · Size · Type ·
Modified (aperçu, étiquette, note, nom, résolution, taille, type, date de modification). Cliquez sur un
en-tête pour trier selon cette colonne. Double-cliquez sur une ligne ou appuyez sur ``Enter`` pour
ouvrir l'image, et sur ``Esc`` pour revenir à la liste.
Vous pouvez consulter les notes et les étiquettes de couleur pendant le chargement des aperçus.

La liste affiche d’abord les noms des fichiers. Vous pouvez aller directement à la fin d’un grand dossier pendant qu’Imervue détecte les photos manquantes et charge les vignettes en arrière-plan. Quand vous faites défiler la liste ou changez de dossier, Imervue ignore les vignettes en attente qui ne sont plus visibles. Imervue garde en mémoire les dernières vignettes affichées. Si vous remontez loin dans la liste, certaines vignettes peuvent se recharger. Les informations sur les fichiers restent visibles.

Faites défiler la liste vers la droite jusqu’à masquer les vignettes. Vous pouvez alors consulter la taille des fichiers et leur date de modification sans créer de vignettes. Si la colonne de résolution est visible, Imervue lit aussi les dimensions des images. Revenez vers la gauche pour revoir les vignettes.

Pour la plupart des photos, Imervue lit les dimensions et crée la vignette en une seule passe. Le tri par résolution évite de décoder les pixels de la plupart des PNG non animés.

Quand vous restaurez une photo ou l’enregistrez à nouveau dans une autre application, Imervue actualise la grille et le bandeau dès qu’il détecte le changement. Les résultats tardifs d’un chargement précédent ne remplacent plus la nouvelle vignette.

Quand vous passez à la photo suivante, Imervue vérifie si le fichier a changé depuis son préchargement. Si c’est le cas, Imervue le recharge. L’application d’une retouche annule aussi le préchargement de l’ancienne version de cette photo. Si le fichier est remplacé pendant l’attente, Imervue recherche les retouches enregistrées pour la photo présente au début du chargement. Cette recherche est évitée pour les photos que vous passez avant que leur chargement ne commence.

Si le fichier de remplacement a le même nom, la même taille et la même date de modification, Imervue peut tout de même actualiser la photo ouverte et sa vignette si le système de fichiers fournit un identifiant différent. Si cet identifiant est absent ou inchangé, le remplacement peut passer inaperçu. Lorsque vous appuyez sur Suppr, Imervue compare le fichier à la photo ouverte ou à la vignette affichée dans la mosaïque ou la liste. Si Imervue détecte un remplacement, il conserve le nouveau fichier, même si la vignette n’a pas encore été actualisée.

Après un changement de filtre, les photos toujours visibles conservent leurs vignettes et leur sélection. Si Imervue reconnaît un changement de nom, le focus et la sélection suivent la photo tant qu’elle reste visible. Si une autre photo reprend un ancien nom, Imervue abandonne l’ancien aperçu et les chargements en cours pour ce nom.

Cliquez sur l’en-tête de la colonne de résolution, de taille ou de date de modification pour trier toute la liste. Le tri par résolution utilise le nombre total de pixels. Les points de suspension dans l’en-tête indiquent qu’Imervue lit les informations des fichiers en arrière-plan. Vous pouvez continuer à parcourir les photos ou choisir une autre colonne. Les photos sans valeur pour cette colonne restent en fin de liste quel que soit le sens du tri. À mesure que les photos apparaissent dans le dossier, Imervue les intègre au tri en cours sans reprendre la lecture depuis le début.

Un tiret (—) indique que le système ne peut pas afficher la date de modification du fichier. Imervue peut toujours trier les photos selon l’heure enregistrée et les filtrer par taille de fichier ou dimensions. Les filtres de date ignorent cette photo.

Pour comparer les mêmes photos dans un autre ordre, sélectionnez-les puis cliquez sur l’en-tête d’une autre colonne. La sélection et la cellule active suivent les photos, même lorsque plusieurs fichiers portent le même nom.

Dans la liste, faites un clic droit sur une photo pour l’ouvrir ou l’afficher dans son dossier. Si le fichier est introuvable, indiquez son nouvel emplacement. Au clavier, le menu s’applique à la ligne sélectionnée qui a le focus. La copie des chemins reprend toutes les lignes sélectionnées dans l’ordre affiché.

Si le nouveau fichier figure déjà dans la liste, il conserve sa ligne, sa note et ses commentaires. Imervue ignore les correspondances ambiguës et les originaux réapparus entre-temps. Si la mise à jour de la photothèque échoue, les chemins restent inchangés et vous pouvez réessayer. Pour actualiser les dimensions et les données de recherche par similarité, analysez le dossier avec le calcul du pHash activé.

Dans la grille de vignettes ou en vue agrandie, faites un clic droit sur la photo manquante et indiquez son nouvel emplacement. Le fichier s’ouvre même si le filtre actif le masque. En cas d’échec, appuyez sur ``Esc`` pour revenir en arrière et arrêter les tentatives automatiques. Vous pourrez réessayer depuis le panneau des problèmes de chargement.

Vous pouvez retirer les photos manquantes de la vue ou sélectionner des entrées à retirer dans le panneau des erreurs de chargement. Les fichiers, les notes et les commentaires restent intacts. Si vous retirez la photo affichée, Imervue ouvre une photo voisine parmi les résultats affichés. Si la vue est vide, vous revenez à la grille de vignettes. Quand le panneau affiche de nouvelles erreurs, les autres photos restent sélectionnées. Pour afficher le dossier d’une photo ou la retrouver, Imervue utilise la première ligne sélectionnée en partant du haut.

Si une photo ne s’ouvre pas, sélectionnez-la dans **Image load issues** et cliquez sur **Retry**. L’erreur reste visible même si la vignette s’affiche. Si vous sélectionnez plusieurs photos, Imervue ouvre la première du panneau encore présente dans les résultats et recharge séparément les autres vignettes en erreur sélectionnées. Les photos en attente de suppression sont ignorées.

``Delete`` retire les lignes sélectionnées et ``Ctrl + Z`` les rétablit, et les touches de note (``1`` – ``5``), de favori (``0``), de tri (``P`` / ``Shift + X`` / ``U``) et de couleur (``F1`` – ``F5``) les marquent, comme dans la grille. Vos raccourcis ont priorité sur les touches de couleur par défaut. Maintenir une touche de marquage ou ``Delete`` n’exécute l’action qu’une fois.

Si vous triez par note ou par couleur, la photo change de place dès que vous modifiez cette valeur. Un clic sur une étoile conserve la sélection de la photo. Si l’avance automatique est activée, une note donnée au clavier sélectionne la photo visible qui suivait avant la modification.

Quand vous annulez une suppression dans la liste, les photos reprennent leur place selon le tri en cours. Les lignes encore visibles restent sélectionnées et le curseur reste sur la même photo si elle est toujours visible.

Appuyez sur ``Échap`` pour retrouver la dernière photo consultée, même si la liste utilise un autre ordre de tri. Si un filtre ou une mise à jour du dossier retire cette photo, le curseur suit la photo ouverte à sa place. Si plusieurs lignes sont encore sélectionnées à votre retour, la sélection est conservée. Si vous revenez avec ``Esc`` ou utilisez les flèches pendant le tri, la photo active reste visible à la fin du tri. Si vous faites défiler la liste vous-même, elle conserve la position choisie.

Mode Deep Zoom
^^^^^^^^^^^^^^

Cliquez sur une vignette pour ouvrir l'image sur tout le canevas.

.. image:: ../../Description/Images/en/deepzoom.webp
   :alt: Une image ajustée à la fenêtre, avec la pellicule en dessous

Les panneaux **Folders** et **Image Info** et la ligne de filtres se replient dans les boutons-icônes à
côté du nom de fichier. Cliquez sur l'un d'eux pour rappeler son panneau ; tous reviennent quand vous
quittez le Deep Zoom. La pellicule, en bas, montre les images voisines, et une mini-carte apparaît dès
que vous zoomez au-delà de l'image entière.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Action
     - Méthode
   * - Zoomer / dézoomer
     - Molette de la souris ou pincement sur le pavé tactile
   * - Panoramique
     - Maintenir le bouton central de la souris, ou glisser avec le bouton gauche, ou faire défiler à deux doigts sur le pavé tactile ; ``Ctrl``-glisser encadre une zone à agrandir
   * - Alterner entre image ajustée et 100 %
     - Double-clic sur l'image
   * - Image précédente
     - ``Left Arrow`` (ou glisser vers la droite sur le pavé tactile)
   * - Image suivante
     - ``Right Arrow`` (ou glisser vers la gauche sur le pavé tactile)
   * - Saut entre dossiers
     - ``Ctrl + Shift + Left`` / ``Right`` pour aller au dossier frère précédent / suivant contenant des images
   * - Historique précédent / suivant
     - ``Alt + Left`` / ``Alt + Right`` (comme dans un navigateur)
   * - Dossier parent
     - ``Alt + Up``
   * - Menu contextuel au clavier
     - La touche ``Menu`` ou ``Shift + F10``
   * - Aller à l'image par numéro
     - ``Ctrl + G``
   * - Image aléatoire
     - ``X``
   * - Ajuster à la largeur
     - ``W``
   * - Ajuster à la hauteur
     - ``Shift + W``
   * - Réinitialiser le zoom
     - ``Home``
   * - Revenir aux vignettes
     - ``Esc``
   * - Plein écran
     - ``F`` (appuyer à nouveau pour quitter)
   * - Mode cinéma
     - ``Shift + Tab`` masque menu / statut / arbre / onglets pour une visualisation sans distraction
   * - Superposition d'informations OSD
     - ``F8`` affiche nom de fichier / taille / type ; ``Ctrl + F8`` affiche un HUD de débogage (VRAM / cache / threads)
   * - Vue pixel
     - ``Shift + P`` — à partir de 400 % de zoom, affiche les valeurs RGB / HEX sous le curseur, plus une grille de pixels dès que 40 000 pixels de l'image au plus sont à l'écran
   * - Modes de couleur
     - ``Shift + M`` fait défiler Normal / Niveaux de gris / Inversé / Sépia ; le fichier n'est pas
       modifié

Vue divisée et lecture double page
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Affichez deux images côte à côte directement dans la fenêtre principale sans ouvrir la boîte de dialogue Comparer :

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Action
     - Raccourci
   * - Vue divisée (deux images)
     - ``Shift + S``
   * - Double page (actuelle + suivante)
     - ``Shift + D``
   * - Double page, de droite à gauche (manga)
     - ``Ctrl + Shift + D``
   * - Revenir au mode précédent
     - ``Esc``

En mode double page, les flèches font avancer de deux images à la fois. La variante RTL échange les deux panneaux
afin que la page 1 apparaisse à droite.

Fenêtre multi-écrans
^^^^^^^^^^^^^^^^^^^^^

Appuyez sur ``Ctrl + Shift + M`` pour ouvrir une seconde fenêtre sans cadre sur votre affichage secondaire, qui reflète
l'image actuellement présentée dans la visionneuse principale. La fenêtre principale continue de naviguer indépendamment — utile
pour les expositions, les flux de travail d'édition à deux écrans ou les présentations clients. Appuyez à nouveau sur ``Ctrl + Shift + M``
pour la fermer, ou utilisez ``Esc`` dans la seconde fenêtre.

Comparaison d'images
^^^^^^^^^^^^^^^^^^^^

En mode vignettes, sélectionnez 2 ou 4 images, puis clic droit > ``Compare Images`` (ou
choisissez-les dans la liste de la boîte de dialogue).

La boîte de dialogue comprend quatre onglets :

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Onglet
     - Rôle
   * - **Side-by-side**
     - Afficher 2 ou 4 images simultanément ; chacune se met automatiquement à l'échelle dans son volet.
   * - **Overlay**
     - Mélanger deux images avec un curseur alpha (0 → A uniquement, 100 → B uniquement). Nécessite exactement 2 sélectionnées.
   * - **Difference**
     - Visualisation par pixel ``|A − B|`` avec un curseur de gain (0,10× – 20×) pour amplifier les variations subtiles.
   * - **A | B Split**
     - Vue avant / après avec un séparateur vertical déplaçable. Faites glisser la poignée pour balayer entre les deux
       images ; idéal pour montrer des ajustements de recette de développement ou comparer des exports. Nécessite exactement 2 sélectionnées.

Lorsque les deux images ont des dimensions différentes, ``B`` est rééchantillonné aux dimensions de ``A`` avec Lanczos. Les très grandes
images sont plafonnées à 2048 px sur le côté long en interne afin que superposition / différence restent interactives.

.. seealso::
   Pour une comparaison en ligne sans ouvrir de boîte de dialogue, utilisez **Split View** (``Shift + S``) ou
   **Lecture double page** (``Shift + D`` / ``Ctrl + Shift + D``) décrites dans la section Navigation.

Diaporama
^^^^^^^^^

Appuyez sur ``S`` ou clic droit > ``Slideshow`` pour démarrer un diaporama automatique.

- Intervalle par image ajustable
- Transition en fondu optionnelle entre les images (les deux sont retenus pour le prochain diaporama). Lancé depuis le mur, il commence sur la vignette sélectionnée ou ciblée ; ``Space`` met en pause et reprend, ``Esc`` l'arrête.

Histogramme RGB
^^^^^^^^^^^^^^^

Appuyez sur ``H`` en mode Deep Zoom pour superposer un histogramme RGB sur l'image. Appuyez à nouveau pour masquer.

Lecture d'animations
^^^^^^^^^^^^^^^^^^^^

À l'ouverture de fichiers GIF, APNG ou WebP animés, l'animation se lit automatiquement. Une animation qui occuperait
plus de 512 Mo une fois décodée est décodée image par image pendant la lecture : l'ouvrir
ne fige pas la fenêtre et ne remplit pas la mémoire.
Une image de 10 ms ou moins s'affiche 100 ms, comme dans les navigateurs : beaucoup de GIF comptent dessus.

Un TIFF multipage — un document numérisé — n'est pas lu comme une animation : il affiche une page à la fois, tournée avec ``,`` et ``.``, et l'indicateur donne le numéro de page. Les images qui ne sont pas une animation ne défilent jamais non plus : l'aperçu qu'un appareil photo intègre à un JPEG (MPF), les calques d'un PSD et l'image par défaut d'un APNG, l'image fixe destinée aux programmes qui ne gèrent pas l'APNG.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Touche
     - Action
   * - ``Space``
     - Lecture / Pause
   * - ``,``
     - Image précédente
   * - ``.``
     - Image suivante
   * - ``]``
     - Accélérer
   * - ``[``
     - Ralentir

Lecture vidéo
^^^^^^^^^^^^^^

Une vidéo (MP4, MOV, AVI, MKV, WebM, M4V, WMV, FLV, MPG/MPEG) ouverte depuis la grille de vignettes ou l'arborescence de fichiers se lit dans la visionneuse, avec le son. Une barre en bas contient lecture / pause, une barre de progression avec le temps écoulé et total, muet, volume, vitesse de lecture et boucle. Un clic sur l'image lance ou met en pause, un double-clic bascule le plein écran et la molette règle le volume. Le volume, le mode muet et la boucle sont conservés d'une session à l'autre. Les flèches passent toujours au fichier précédent ou suivant, et passer à un autre onglet met la vidéo en pause. Un fichier que le moteur multimédia ne sait pas lire garde son image d'aperçu et en affiche la raison. L'*Espace de travail Video Edit (onglet Video Edit)* découpe et exporte une vidéo.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Touche
     - Action
   * - ``Space``
     - Lecture / Pause
   * - ``,``
     - Reculer de 5 secondes
   * - ``.``
     - Avancer de 5 secondes
   * - ``]``
     - Plus vite (jusqu'à 4×)
   * - ``[``
     - Plus lent (jusqu'à 0,25×)

Gestes du pavé tactile
^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Geste
     - Action
   * - Pincement
     - Zoom avant / arrière en Deep Zoom (ancré au centre du pincement)
   * - Glissement horizontal
     - Image précédente / suivante

----

Organiser les images
--------------------

Notation et favoris
^^^^^^^^^^^^^^^^^^^

Les touches notent l'image affichée en Deep Zoom. Dans la grille, elles notent les vignettes sélectionnées, sinon celle choisie aux flèches, sinon celle sous la souris : les photos que prendrait une étiquette de couleur ou un marquage de tri. Si toutes ont déjà cette note, la touche l'efface.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Action
     - Touche
   * - Basculer favori
     - ``0``
   * - Noter de 1 à 5 étoiles
     - ``1`` ``2`` ``3`` ``4`` ``5`` (appuyer à nouveau pour effacer)

Étiquettes de couleur (F1 -- F5)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Marqueurs de couleur, stockés séparément de la notation 1 -- 5 étoiles. Utiles pour
une catégorisation rapide (par ex. rouge = à rejeter, vert = à conserver, bleu = à retoucher).

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Action
     - Touche
   * - Rouge / Jaune / Vert / Bleu / Violet
     - ``F1`` / ``F2`` / ``F3`` / ``F4`` / ``F5`` (appuyer à nouveau pour effacer ; sur une
       sélection, n'efface que si toutes les images sélectionnées ont déjà cette couleur)
   * - Appliquer par lot à la sélection
     - Sélectionnez plusieurs vignettes, puis appuyez sur la touche F correspondante
   * - Filtrer par couleur
     - ``Library`` > ``Filter`` > ``By Color Label`` > choisir une couleur / N'importe quelle étiquette / Aucune étiquette

La barre d'état affiche une pastille colorée pour l'image courante. Les vignettes affichent une bande colorée sur
le bord gauche. La **vue Liste** dispose de colonnes dédiées **Label** et **Rating** que vous pouvez
trier — cliquez sur n'importe quelle cellule de la colonne étoile pour définir la note sans quitter la liste.

Tri (Sélectionner / Rejeter)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Appuyez sur ``P`` pour retenir (pick) l'image ouverte ou les vignettes sélectionnées, sur ``Shift + X``
pour les rejeter et sur ``U`` pour retirer le marqueur. ``Library`` > ``Filter`` > ``By Cull State``
n'affiche ensuite que les images retenues, les images rejetées ou celles sans marqueur.

``Library`` > ``Workflow`` > ``Culling`` peut trier un dossier à votre place. Le tri automatique
(Auto-cull) garde l'image la plus nette de chaque groupe d'images qui se ressemblent, ou rejette les
images floues ou de faible qualité ; il ne modifie jamais un marqueur que vous avez posé à la main.
**Delete all rejects** supprime définitivement du disque les fichiers rejetés, après en avoir affiché
la liste.

Les photos en attente de suppression dans la corbeille sont exclues du tri. Fermer la fenêtre annule un tri automatique qui n’a pas encore été appliqué. Après confirmation d’une suppression définitive, la fenêtre se ferme une fois la liste mise à jour. Le filtre et l’ordre restent en place. Si la photo affichée est supprimée, une autre photo de la liste s’ouvre, le cas échéant.

Flux de travail photo (Photo Workflow)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Library`` > ``Workflow`` > ``Photo Workflow`` mène un ensemble de photos de la recherche à l'export
dans une seule fenêtre :

1. Ajoutez les résultats de ``Library Search``, depuis autant de dossiers que vous voulez.
2. Comparez les photos en surbrillance, puis retenez-les ou rejetez-les. **Pick** coche une photo ;
   **Reject** la décoche et ne supprime rien.
3. Appliquez l'un de vos préréglages de développement aux photos cochées.
4. Envoyez-les vers l'export par lots avec un préréglage d'export.

Un filtre ne fait que masquer des photos : celles qui sont cochées restent dans le traitement, et le
décompte indique combien sont masquées. L'ensemble est toujours là quand vous fermez et rouvrez la
fenêtre, jusqu'à ce que vous choisissiez **Clear workflow**.

Signets
^^^^^^^

Enregistrez les images fréquemment utilisées comme signets pour un accès rapide ultérieur.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Action
     - Méthode
   * - Ajouter / supprimer un signet
     - Appuyez sur ``B`` en mode Deep Zoom
   * - Gérer les signets
     - ``Library`` > ``Collections`` > ``Bookmarks``

Tags et albums
^^^^^^^^^^^^^^

Regroupez vos images avec des tags et des albums. Un nom contenant une barre oblique, comme
``trip/day1``, est un sous-tag, et ces tags sont les mêmes que ceux que *Tags hiérarchiques* présente
sous forme d'arbre. Le gestionnaire s'ouvre à côté de la fenêtre principale, si bien que vous pouvez
continuer à sélectionner des images pendant qu'il est ouvert.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Action
     - Méthode
   * - Ouvrir le gestionnaire
     - Appuyez sur ``T`` ou ``Library`` > ``Collections`` > ``Tags & Albums``
   * - Marquer une image
     - En Deep Zoom, clic droit > ``Tags`` ; pour les vignettes sélectionnées, clic droit >
       ``Batch Operations`` > ``Add to Tag``
   * - Ajouter à un album
     - En Deep Zoom, clic droit > ``Albums`` ; pour les vignettes sélectionnées, clic droit >
       ``Batch Operations`` > ``Add to Album``
   * - Filtrer par un seul tag / album
     - ``Library`` > ``Filter`` > ``By Tag`` / ``By Album``
   * - Filtre multi-tags (ET / OU)
     - ``Library`` > ``Filter`` > ``Multi-Tag Filter…`` — cochez plusieurs tags ou albums, choisissez N'importe (OU) ou Tous (ET)
   * - Nettoyer
     - **Clean Up…** dans le gestionnaire oublie les entrées des fichiers qui n'existent plus et fusionne
       les noms qui ne diffèrent que par la casse (celui qui compte le plus d'images garde son
       orthographe), une fois que vous avez confirmé les décomptes. Créer ou renommer un tag ou un album
       avec un nom qui ne diffère d'un autre que par la casse ou les espaces est refusé, tout comme un
       nom contenant une tabulation ou un saut de ligne

Tri et filtrage
^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Fonctionnalité
     - Emplacement dans le menu
   * - Trier par nom (ordre naturel : ``img2`` avant ``img10``)
     - ``Library`` > ``Sort`` > ``By Name``
   * - Trier par date de modification
     - ``Library`` > ``Sort`` > ``By Modified Date``
   * - Trier par date de création
     - ``Library`` > ``Sort`` > ``By Created Date``
   * - Trier par date de prise de vue (heure EXIF de l'appareil ; à défaut, la date de modification)
     - ``Library`` > ``Sort`` > ``By Date Taken``
   * - Trier par taille de fichier
     - ``Library`` > ``Sort`` > ``By File Size``
   * - Trier par résolution
     - ``Library`` > ``Sort`` > ``By Resolution``
   * - Croissant / Décroissant
     - ``Library`` > ``Sort`` > ``Ascending`` / ``Descending``
   * - Filtrer par extension
     - ``Library`` > ``Filter`` > ``By Extension`` > ``JPEG`` / ``PNG`` / ``RAW`` etc.
   * - Filtrer par note
     - ``Library`` > ``Filter`` > ``By Rating``
   * - Filtrer par étiquette de couleur
     - ``Library`` > ``Filter`` > ``By Color Label`` (Toutes / Toute étiquette / Aucune étiquette / Rouge / Jaune / Vert / Bleu / Violet)
   * - Filtre avancé
     - ``Library`` > ``Filter`` > ``Advanced Filter…`` — plage de résolution, plage de taille de fichier, orientation (paysage / portrait / carré), plage de dates de modification
   * - Effacer les filtres
     - ``Library`` > ``Filter`` > ``Clear Filter`` — retire toutes les conditions. Les entrées extension, note, étiquette de couleur, tri et mot-clé rejoignent la ligne de filtres au-dessus des vignettes comme conditions amovibles, donc elles se combinent entre elles et avec une recherche par nom

Recherche
^^^^^^^^^

Appuyez sur ``Ctrl + F`` ou ``/`` et saisissez un mot-clé pour rechercher des images dans le dossier courant par nom de fichier.

La recherche utilise une **correspondance approximative** avec un classement à trois niveaux (préfixe > sous-chaîne > sous-séquence) et
un **surlignage de sous-chaîne** dans les résultats. Appuyez sur ``Enter`` ou double-cliquez pour sauter à une image.

Pour sauter par **index d'image** plutôt que par nom, appuyez sur ``Ctrl + G`` pour la boîte de dialogue "Aller à".

----

Gérer les fichiers
-------------------

Imervue prend soin de ce qui accompagne une photo. Ses étoiles, ses tags, son étiquette de couleur, ses
notes et ses fichiers annexes la suivent quand vous la renommez, la déplacez ou la supprimez ici.

Copier-coller
^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Action
     - Méthode
   * - Copier l'image dans le presse-papiers
     - ``Ctrl + C`` en mode Deep Zoom
   * - Coller l'image du presse-papiers
     - ``File`` > ``Paste from Clipboard`` l'ouvre dans l'éditeur d'annotation (rien n'est enregistré) ;
       ``Ctrl + V`` l'enregistre sous ``pasted_<timestamp>.png`` dans le dossier courant et l'ouvre, ou
       ouvre un chemin de fichier copié dans le presse-papiers
   * - Surveiller automatiquement le presse-papiers
     - ``File`` > ``Auto-annotate Clipboard Images`` (bascule)

.. note::
   Lorsque la surveillance automatique est activée, à chaque fois qu'une nouvelle image apparaît dans le presse-papiers (par ex. depuis un outil de capture d'écran), l'éditeur d'annotation s'ouvre automatiquement.

Supprimer des images
^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Action
     - Méthode
   * - Supprimer l'image courante
     - Appuyez sur ``Delete``
   * - Supprimer les images sélectionnées
     - Sélectionner plusieurs, puis ``Delete`` ou clic droit > ``Delete Selected Images``

Les photos supprimées disparaissent immédiatement de la vue. ``Ctrl + Z`` annule la dernière modification ou suppression en attente et ignore les éléments déjà restaurés ou en cours de suppression. Le bouton Annuler de la notification ne restaure que les photos encore en attente pour cette suppression, tant qu’elle reste la dernière suppression annulable.

Les fichiers partent dans la
Corbeille du système quand vous fermez Imervue, ou quand vous choisissez ``File`` >
``Empty Pending Deletions to Recycle Bin``, qui indique d'abord combien il y en a.

Vérifiez la liste des fichiers avant de vider les suppressions en attente. Les fichiers portant le même nom affichent leur chemin complet. Sélectionnez une ligne pour consulter ou copier le chemin. L’option par défaut est d’annuler. Si la liste change, relancez la commande pour la vérifier.

Avant de supprimer un élément en attente, Imervue le compare aux informations enregistrées. Les fichiers modifiés ou impossibles à vérifier sont conservés, y compris les fichiers associés ajoutés ou modifiés. Vérifiez les chemins ignorés avant de relancer la suppression. Si une photo figure encore dans la liste des suppressions en attente, restaurez-la d’abord.

Cliquez sur **Review** dans la notification pour voir les chemins conservés. La liste s’ouvre directement dans la corbeille et à la fermeture de la fenêtre. Si les modifications sur un partage réseau ne peuvent pas être surveillées, revérifiez les fichiers et marquez-en huit au maximum à la fois pour la suppression.

Si la corbeille du système refuse des fichiers, vérifiez la liste complète. **Keep Them** est sélectionné par défaut. Entrée ou Échap laisse les fichiers à leur emplacement initial. **Delete Forever** supprime définitivement les éléments de la liste, y compris le contenu des dossiers indiqués.

Après le traitement des suppressions en attente dans le menu **File**, les photos conservées retrouvent leur place dans le dossier. Le filtre actuel reste actif. Vous pouvez toujours annuler les suppressions effectuées pendant cette opération.

Dans ``File`` > ``Recycle Bin``, sélectionnez les éléments en attente à restaurer ou à supprimer définitivement. Si la liste s’actualise à la suite d’une modification de la sélection, vérifiez les chemins et sélectionnez à nouveau les éléments.

Vérifiez les chemins avant de confirmer la suppression définitive. Les éléments dont la suppression a échoué réapparaissent dans la liste des suppressions en attente. Vous pouvez les restaurer ou réessayer. Si vous cliquez sur Fermer pendant la suppression, la fenêtre se ferme après la mise à jour de la liste.

La restauration et ``Ctrl + Z`` conservent le filtre et la photo affichée. Les photos reprennent l’ordre du dossier, même si vous les restaurez en plusieurs fois. Restaurer des photos d’un autre dossier laisse le dossier actuel ouvert.

Une carte mémoire, une clé USB ou un partage réseau n'a pas de Corbeille. Les fichiers que vous y
supprimez sont conservés jusqu'à la fermeture d'Imervue, qui en affiche alors la liste et demande s'il
faut les supprimer définitivement.

La suppression d’une photo entraîne celle des fichiers associés ``IMG.JPG.xmp`` et ``IMG.JPG.annotations.json``. Imervue conserve ``IMG.xmp`` si un autre fichier ``IMG.*``, par exemple la photo RAW, l’utilise encore ou si le dossier ne peut pas être vérifié. Cette règle s’applique aussi aux suppressions par lot.

Opérations par lots
^^^^^^^^^^^^^^^^^^^^

En mode vignettes, sélectionnez plusieurs images, puis clic droit > ``Batch Operations`` :

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Fonctionnalité
     - Description
   * - Renommer par lots
     - Renommer à l'aide de modèles : ``{name}``, ``{n}``, ``{ext}``
   * - Déplacer / Copier
     - Déplacer ou copier les images vers un autre dossier
   * - Tout faire pivoter
     - Faire pivoter toutes les images sélectionnées en une fois
   * - Export par lots
     - Convertir le format et redimensionner en masse
   * - Créer GIF / Vidéo
     - Animer la sélection en GIF ou en MP4 (voir *Créer un GIF / une vidéo*)
   * - Taguer par lieu
     - Ajouter aux mots-clés XMP de chaque photo géolocalisée la ville et le pays les plus proches
   * - Indexer les mots-clés
     - Ajouter à la bibliothèque les mots-clés XMP de la sélection
   * - Tri automatique : photos floues
     - Marquer les photos floues comme rejetées
   * - Tri automatique : faible qualité
     - Marquer comme rejeté le quart le plus faible de la sélection (netteté, exposition, contraste)
   * - Rotation automatique selon l'EXIF
     - Enregistrer une copie PNG redressée de chaque photo sous ``<name>_oriented.png``
   * - Combiner en PDF / TIFF…
     - Réunir la sélection, dans l'ordre d'affichage, en un seul PDF ou TIFF multipage
   * - Importer dans des dossiers datés…
     - Copier la sélection dans des dossiers ``YYYY/MM`` selon la date de prise de vue (EXIF, sinon la date
       du fichier) ; un fichier déjà présent garde son nom et le nouveau venu reçoit ``_1``
   * - Ajouter au tag
     - Appliquer le même tag à toutes les images sélectionnées
   * - Ajouter à un album
     - Placer toutes les images sélectionnées dans un album

Déplacer ou copier n'écrase jamais un fichier du même nom : il arrive sous
``name_1.ext``. Une photo renommée ou déplacée dans Imervue — renommage par lots,
renommage par jetons, arborescence, Déplacer / Copier, double volet, bac de
préparation, organisateur d'images — garde sa note, son favori, ses tags, son
étiquette de couleur, son titre, sa description, sa note de bibliothèque et son
marquage de tri (un dossier renommé ou déplacé, ceux de toutes ses photos). Ses
sidecars la suivent : ``IMG.xmp``, ``IMG.JPG.xmp`` et
``IMG.JPG.annotations.json``. Un ``IMG.xmp`` encore utilisé par le RAW d'une
paire RAW + JPEG est copié plutôt que déplacé.

Une photo renommée dans un autre programme pendant que son dossier est ouvert dans
Imervue garde les mêmes données ; celles que le nouveau nom avait déjà restent
telles quelles.

Rotation et retournement
^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - Action
     - Raccourci
     - Menu
   * - Rotation 90 ° horaire
     - ``R``
     - Clic droit > Modify > Rotate Clockwise
   * - Rotation 90 ° antihoraire
     - ``Shift + R``
     - Clic droit > Modify > Rotate Counter-clockwise
   * - Retournement horizontal
     - --
     - Clic droit > Modify > Flip Horizontal
   * - Retournement vertical
     - --
     - Clic droit > Modify > Flip Vertical
   * - Rotation sans perte
     - --
     - Clic droit > Lossless Rotate > Lossless Rotate CW / CCW. Seul un JPEG est vraiment
       sans perte (sa balise d'orientation change) ; PNG / BMP / TIFF / WebP /
       GIF sont décodés, tournés et réenregistrés (un WebP avec perte est réencodé) ;
       les RAW d'appareil, HEIC et fichiers multi-images sont refusés

Restaurer les fichiers écrasés
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Avant qu'Imervue n'écrase une photo — une modification ou des annotations enregistrées sur l'original, des métadonnées supprimées ou réécrites sur place, une rotation à réencoder —, il en garde une copie. ``File`` > ``Restore Overwritten Files…`` liste les copies, la plus récente d'abord, et en remet une ; la photo telle qu'elle était est gardée aussi, donc une restauration peut être annulée. Les 200 copies les plus récentes sont conservées, dans la limite de 2 Go.

Si la photo ouverte dans Modify a été remplacée, vérifiez-la avant de l’enregistrer. Imervue annule l’écrasement dès qu’il détecte ce changement, même pendant la confirmation. Les annotations non enregistrées restent associées à la première photo. Pour les retrouver, remettez cette photo au même emplacement sous le même nom et rouvrez-la avant de quitter Imervue.

----

Exporter des images
-------------------

Export individuel
^^^^^^^^^^^^^^^^^

Ouvrez une image (Deep Zoom), puis clic droit > ``Export / Save As``.

- Choisissez le format : PNG, JPEG, WebP, BMP, TIFF ; AVIF si Pillow prend en charge l'AVIF, HEIC et JPEG XL si ``pillow-heif`` / ``pillow-jxl-plugin`` est installé
- Ajustez la qualité (pour les formats avec perte)
- Choisissez les métadonnées à conserver : toutes, toutes sauf la localisation (par défaut) ou aucune. L'appareil, l'objectif et la date de prise de vue sont conservés ; le choix est mémorisé et l'export par lot propose la même option
- Aperçu de la taille de fichier estimée
- Choisissez un emplacement d'enregistrement. Le nom proposé est encore libre (``photo_1.png`` à côté de ``photo.png``) ; un fichier existant — surtout la photo elle-même — n'est remplacé qu'après confirmation

Préréglages d'export
^^^^^^^^^^^^^^^^^^^^^

L'export par lots (ci-dessous) propose une liste **Preset** qui remplit la taille, le format et la
qualité pour les cibles courantes ; avec **Custom**, c'est vous qui les choisissez :

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Préréglage
     - Sortie
   * - **Web — 1600 px JPEG**
     - Côté long jusqu'à 1600 px, JPEG qualité 85.
   * - **4K Web — 3840 px JPEG**
     - Côté long jusqu'à 3840 px, JPEG qualité 90.
   * - **Print — 300 DPI PNG**
     - Pleine résolution, PNG, 300 dpi.
   * - **Instagram — 1080×1080 square**
     - Recadrage carré centré, 1080 × 1080, JPEG qualité 90.
   * - **Thumbnail — 400 px JPEG**
     - Côté long jusqu'à 400 px, JPEG qualité 80.

Filigrane
^^^^^^^^^

L'export par lots peut aussi dessiner un filigrane texte sur chaque copie exportée : le texte,
sa position (un coin ou le centre) et son opacité. Les fichiers d'origine ne sont jamais modifiés.

Export par lots
^^^^^^^^^^^^^^^

Sélectionnez plusieurs images, puis clic droit > ``Batch Operations`` > ``Batch Export``.

La boîte de dialogue s'ouvre à côté de la fenêtre et porte d'emblée sur les photos sélectionnées, ou sur
toutes les photos affichées si aucune ne l'est. Un nom déjà pris reçoit un numéro : aucun fichier n'est
donc remplacé. **Run in Background** masque la boîte de dialogue pendant que la tâche se poursuit ;
ensuite, **Open Output Folder** et **Show Failures** vous montrent le résultat. Les réglages sont
mémorisés.

- Conversion de format uniforme
- Définir largeur / hauteur maximales (mise à l'échelle automatique du ratio d'aspect)
- Contrôle de la qualité
- Barre de progression en temps réel
- **Render on** : le CPU, ou un GPU dédié lorsque le plugin GPU Develop est installé (voir ci-dessous)

Plugin GPU Develop
^^^^^^^^^^^^^^^^^^

Le plugin **GPU Develop** (``Plugins`` > ``Download Plugins``, catégorie ``plugins``, nom ``gpu_develop``) accélère facultativement l’export par lots. ``Plugins`` > ``GPU Develop…`` installe ``wgpu`` au premier usage et identifie l’appareil. CPU par défaut ; GPU à choisir explicitement sous **Render on**.

- La balance des blancs, l'exposition, les hautes lumières / ombres, les blancs / noirs, la luminosité, le contraste, la vibrance, la saturation et la courbe tonale s'exécutent sur le GPU ; la rotation, les retournements, le recadrage et tout ce qui suit la courbe tonale (virage partiel, LUT, masques, niveaux et le reste) restent sur le CPU
- Seul un GPU dédié est utilisé, jamais un GPU intégré ni un moteur de rendu logiciel ; sous Windows, via Vulkan d'abord, puis Direct3D 12
- Une image sur laquelle le GPU échoue est rendue sur le CPU, si bien que l'export se termine quand même
- Les couleurs peuvent s'écarter de celles du CPU d'un pas d'arrondi. Une recette avec seuil ou
  postérisation, où cela se verrait, est rendue sur le CPU

Créer un GIF / une vidéo
^^^^^^^^^^^^^^^^^^^^^^^^^

Sélectionnez plusieurs images, puis clic droit > ``Batch Operations`` > ``Create GIF / Video``.

- Sortie GIF et MP4 ; le MP4 utilise le ffmpeg du PATH, sinon celui fourni avec la dépendance par défaut ``imageio-ffmpeg``
- Glisser pour réordonner les images
- Définir les images par seconde (FPS)
- Dimensions personnalisées
- Option de boucle : boucler indéfiniment ou, si elle est désactivée, lire une seule fois
- Le fichier proposé est ``output.gif`` à côté de la première image, numéroté (``output_1.gif``) si ce nom est pris ; un nom saisi qui existe déjà n'est remplacé qu'après confirmation

Galerie web
^^^^^^^^^^^

``Tools`` > ``Export`` > ``Web Gallery`` enregistre les images sélectionnées (ou tout le
dossier) sous forme de site autonome : ``index.html`` avec une lightbox, des vignettes JPEG et des
copies des originaux, sauf si vous décochez **Copier les originaux en pleine taille**. Vous
choisissez le titre de la page ainsi que la taille et la qualité des vignettes. Avec les originaux
copiés, la page n'a besoin d'aucun serveur : ouvrez-la depuis le disque ou déposez-la sur n'importe
quel hébergement statique. Sans eux, ses liens vers les images en pleine taille pointent vers les
photos de votre propre disque.

Cochez **Revue client** pour soumettre la galerie à l'avis de vos clients. Chaque image reçoit une
zone de commentaire ; les notes restent dans le navigateur du relecteur, et le bouton
**Export comments** de la page les enregistre toutes dans un seul fichier JSON.

Mise en page d'impression
^^^^^^^^^^^^^^^^^^^^^^^^^

``Tools`` > ``Export`` > ``Print Layout`` compose plusieurs images sur un PDF
multi-pages avec taille de page, orientation, grille, marges, gouttière et traits de
coupe configurables. Nécessite ``reportlab``.

----

Bibliothèque et gestion des métadonnées
----------------------------------------

Imervue maintient un index basé sur SQLite à ``%LOCALAPPDATA%/Imervue/library.db``
(Windows) ou ``~/.cache/imervue/library.db`` (POSIX) pour la recherche inter-dossiers,
les tags hiérarchiques, les albums intelligents, les empreintes perceptuelles, les notes et les indicateurs de tri.
Tout ce qui suit se trouve dans les menus ``Image``, ``Library`` et ``Tools`` sauf mention contraire.
Ils rangent les outils en sous-menus groupés par fonction — ``Image`` : ``Develop (Non-Destructive)``,
``Effects (Save a Copy)``, ``Retouch & Transform`` et ``Multi-Image`` ; ``Library`` : ``Collections``,
``Sort`` et ``Filter``, puis ``Library & Metadata`` et ``Workflow`` ; ``Tools`` : ``Workspaces``,
``Batch``, ``Views`` et ``Export`` — de sorte que chaque chemin ci-dessous est indiqué comme
``<menu>`` > ``<sous-menu>`` > ``<outil>``.

Recherche dans la bibliothèque
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Library Search`` vous permet d'ajouter un ou plusieurs **dossiers racine**
à un index global parcouru en arrière-plan. Une fois une racine indexée, vous pouvez y chercher
par nom de fichier, largeur / hauteur minimales et taille de fichier (jusqu'à 2000 résultats) ;
double-cliquez sur un résultat pour l'ouvrir. Un nouveau scan ne lit que les fichiers nouveaux ou modifiés depuis le précédent et, avec
**Compute perceptual hash** coché, ceux indexés plus tôt sans hachage ; les fichiers lus sont
décodés sur plusieurs threads à la fois.

``Library Search``, ``Find Similar Images`` et ``Semantic Search`` affichent une vignette à côté de chaque résultat, chargée en arrière-plan.

Clic droit > ``Search by Query…`` filtre le dossier courant avec un langage de requête compact, par exemple ``kw:beach rating:>=4 type:video place:Paris``. ``place:`` accepte une ville, un pays ou les deux (``Paris``, ``France``, ``Paris, France``) ; une valeur avec des espaces se met entre guillemets doubles (``place:"Rio de Janeiro"``).

Albums intelligents
^^^^^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Smart Albums`` persiste des règles de filtre (extensions, dimensions
minimales, étiquettes de couleur, note, favoris, état de tri, tags hiérarchiques,
sous-chaîne de nom) sous un nom convivial. Réappliquer un album filtre le dossier
actif selon les règles enregistrées.

Recherche d'images similaires
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Find Similar Images`` exécute un pHash DCT 64 bits sur
l'image Deep Zoom courante (ou la première vignette sélectionnée) et liste les correspondances proches
de l'index triées par distance de Hamming. Ajustez la valeur ``Max Hamming distance`` pour
élargir ou resserrer la maille.

Recherche sémantique (CLIP)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Semantic Search`` vous permet de taper une phrase en langage naturel
(par exemple *"golden retriever in snow"* ou *"neon street at night"*) et
renvoie, classées, les images du dossier ouvert. Chaque image est encodée avec un
encodeur vision/langage CLIP et stockée à côté de son chemin ; une requête textuelle est
encodée dans le même espace vectoriel et comparée par similarité cosinus.

Les encodages sont mis en cache dans ``%LOCALAPPDATA%/Imervue/clip_cache.npz`` (Windows) ou ``~/.cache/imervue/clip_cache.npz`` (POSIX) sous forme d'une seule archive ``.npz`` compacte. La boîte de dialogue cherche dans le dossier ouvert : elle n'encode que les images absentes du cache ou modifiées depuis (taille ou date de modification), si bien qu'une nouvelle recherche dans le même dossier démarre aussitôt, et les résultats ne viennent que de ce dossier.

.. note::
   La recherche sémantique exécute CLIP ViT-B/32 sur ``onnxruntime``, sans PyTorch. La première
   fois que vous l'ouvrez sans ``onnxruntime``, Imervue propose de l'installer ; le modèle
   (environ 150 Mo, quantifié en int8) est ensuite téléchargé une seule fois depuis Hugging Face
   à une révision figée, puis lu depuis le cache local. Il s'exécute sur un GPU NVIDIA via CUDA
   lorsque ``onnxruntime`` le prend en charge, sinon sur le CPU ; il ne choisit jamais un GPU
   intégré. Les encodages mis en cache par un autre modèle sont recalculés.

Tag automatique
^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Auto-Tag Images`` applique des tags heuristiques sous
``auto/...`` (``photo`` / ``document`` / ``screenshot`` / ``graphic`` / ``landscape`` /
``portrait``), déduits de la saturation des couleurs, des contours et de la forme de l'image telle
que la visionneuse l'affiche. S'exécute sur un thread de travail avec une barre de progression en direct.

Une fois que la recherche sémantique a téléchargé le modèle CLIP, le tag automatique étiquette
plutôt chaque image en zero-shot avec ce modèle : jusqu'à trois parmi ``photo``, ``document``,
``screenshot``, ``graphic``, ``illustration``, ``portrait``, ``landscape``, ``animal``, ``food``
et ``text``, la plus proche en premier. Une image que CLIP ne peut pas lire reçoit les tags
heuristiques, et le tag automatique ne lance jamais le téléchargement lui-même.

Tags hiérarchiques
^^^^^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Hierarchical Tags`` gère les tags structurés en arbre comme
``animal/cat/british``. Sélectionnez un tag pour voir chaque image sous cette branche
(descendants inclus). Marquez ou démarquez la sélection courante d'un clic.
Les tags hiérarchiques vivent dans l'index de la bibliothèque et sont complémentaires du système
de tags plat dans le menu contextuel.

Clic droit > ``Batch Operations`` > ``Index Keywords`` (vignettes sélectionnées) ajoute
à la bibliothèque les mots-clés XMP de la sélection. Une hiérarchie de mots-clés écrite par Lightroom ou darktable
(``lr:hierarchicalSubject``, ``Places|Taiwan|Taipei``) est rangée sous le chemin de
tag ``Places/Taiwan/Taipei``, et les mots-clés isolés ``Places`` / ``Taiwan`` /
``Taipei`` qui ne font que répéter ses niveaux ne sont pas ajoutés une seconde fois.

Vue chronologique
^^^^^^^^^^^^^^^^^

``Tools`` > ``Views`` > ``Timeline View`` regroupe l'ensemble d'images courant par jour,
mois ou année (groupé par date). La date est tirée de l'EXIF ``DateTimeOriginal``, puis de
``DateTimeDigitized``, puis de ``DateTime``, et sinon de l'heure de modification du fichier.
Double-cliquez sur une image pour l'ouvrir en Deep Zoom.

Vue calendrier
^^^^^^^^^^^^^^

``Tools`` > ``Views`` > ``Calendar View`` affiche un ``QCalendarWidget`` avec les jours
surlignés lorsque des photos ont été prises ce jour-là (EXIF ``DateTimeOriginal`` →
``DateTimeDigitized`` → ``DateTime`` → mtime du fichier). Sélectionner une date liste
ses images ; double-cliquez pour en ouvrir une dans la visionneuse principale.

Vue carte
^^^^^^^^^

``Tools`` > ``Views`` > ``Map View`` trace les images géolocalisées du dossier ouvert
sur une carte interactive Leaflet + OpenStreetMap, avec un marqueur par ville la plus proche
et le nombre de photos qui s'y trouvent (nécessite ``PySide6.QtWebEngineWidgets``). Sans
WebEngine, la boîte de dialogue se rabat sur une liste de ces lieux avec leur nombre de
photos et leurs coordonnées, afin que la fonctionnalité reste utilisable sur des
installations minimales.

Géolocalisation GPS
^^^^^^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``GPS Geotag`` lit les tags GPS EXIF existants et
vous laisse modifier ou définir de nouvelles coordonnées en degrés décimaux. Un JPEG est écrit
sur place sans paquet supplémentaire : seul son bloc EXIF change, les pixels, les autres tags et
la vignette restent intacts. Un WebP est traité de la même façon ; les autres formats ne peuvent pas être géotagués.

L'**éditeur EXIF** (bouton ``Edit EXIF`` du panneau Image Info) modifie la description, l'artiste, le copyright, la marque / le modèle de l'appareil et le commentaire. Un JPEG ou un WebP ne nécessite aucun paquet supplémentaire et seul son bloc EXIF est réécrit ; les autres formats indiquent pourquoi ils ne sont pas modifiables. **Describe**, à côté de la description, demande à un modèle de vision installé sur votre propre ordinateur un texte alternatif d'une phrase et le place dans le champ pour que vous le retouchiez avant **Save** : il faut que `Ollama <https://ollama.com>`__ tourne sur ``localhost:11434`` avec un modèle de vision (``ollama pull llava``), et quand aucun ne répond, la boîte de dialogue le signale et laisse le champ tel quel. L'image n'est envoyée qu'à ce serveur local.

Notes par image
^^^^^^^^^^^^^^^

Le panneau Image Info comporte une zone **Notes** pour l'image ouverte. Ce que vous y tapez est
enregistré au fur et à mesure et suit l'image quand vous la renommez ou la déplacez dans Imervue.

Export des métadonnées
^^^^^^^^^^^^^^^^^^^^^^^

``Library`` > ``Library & Metadata`` > ``Export Metadata (CSV / JSON)`` écrit une ligne par image dans
la vue courante couvrant EXIF, dimensions, étiquette de couleur, note, favori,
tags hiérarchiques, état de tri et notes. Utile pour injecter les décisions de tri
dans un tableur ou un flux de travail externe.

Fichiers annexes XMP
^^^^^^^^^^^^^^^^^^^^

Imervue peut lire et écrire des fichiers annexes Adobe XMP (``photo.jpg`` ↔
``photo.xmp``) afin que les notes, titres, descriptions, mots-clés et étiquettes de
couleur fassent l'aller-retour proprement avec Adobe Bridge et d'autres gestionnaires
de photos compatibles XMP.

L'enregistrement fusionne avec le sidecar existant : seuls ces champs changent, les réglages de développement, le recadrage et l'historique d'un autre logiciel y sont conservés, et un sidecar illisible n'est jamais écrasé.

Outre ``photo.xmp`` (Lightroom, Bridge), le ``photo.jpg.xmp`` qu'écrivent
darktable et digiKam est lu et mis à jour lorsqu'il est le seul sidecar. Les
étiquettes de couleur sont comprises dans les mots de Lightroom (``Red`` …
``Purple``) et de Bridge (``Select``, ``Second``, ``Approved``, ``Review``,
``To Do``). Une couleur nouvelle ou modifiée est exportée comme Lightroom l'écrit ;
un sidecar qui contient déjà le mot de Bridge pour la même couleur garde ce mot.
Une étiquette sans couleur (personnalisée) reste dans le sidecar.

Une photo rejetée — ``xmp:Rating`` -1 dans Lightroom, Bridge et darktable — est
importée comme **Reject** du tri, sans étoiles, et un Reject est exporté en -1.
Un sidecar non rejeté lève un Reject ; un Pick reste tel quel.

Un fichier sans sidecar est lu — et importé — depuis ce qu'il embarque lui-même :
son paquet XMP (JPEG, PNG, WebP, TIFF, CR3, RW2, RWL, ORF, RAF), puis son ``Rating`` / ``RatingPercent``
EXIF. C'est là que Lightroom garde la note et les mots-clés d'un JPEG, et que
l'Explorateur Windows et certains appareils gardent leurs étoiles. Un sidecar,
s'il existe, l'emporte.

``Library`` > ``Library & Metadata`` > ``XMP Sidecars`` comporte deux boutons qui s'appliquent
à toutes les images de la vue courante :

- **Export sidecars** — écrit la note / le titre / la description / les mots-clés /
  l'étiquette de couleur de chaque image dans son fichier annexe.
- **Import sidecars** — les relit dans les enregistrements propres à Imervue.

La note exportée est celle qu'indiquent les étoiles du panneau Image Info.

Renommage par lots avec jetons
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Tools`` > ``Batch`` > ``Token Batch Rename`` ouvre un tableau avec aperçu en direct dans lequel vous
saisissez un modèle comme ``{date:yyyymmdd}_{camera}_{counter:04}{ext}`` et voyez
exactement comment chaque fichier sera renommé. Les conflits sont mis en évidence afin que
rien ne soit écrasé. Jetons pris en charge : ``{name} {ext} {counter[:NN]}
{date[:fmt]} {width} {height} {wxh} {size_kb} {camera} {year} {month} {day}
{hour} {minute}``. Un nouveau nom que porte actuellement un autre
fichier sélectionné n'est pas un conflit : renuméroter (``002`` → ``003`` pendant que
``003`` → ``004``) ou échanger deux noms renomme toute la sélection. Batch Rename fait
de même.

Plateau de mise à disposition
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Library`` > ``Workflow`` > ``Staging Tray`` est un panier inter-dossiers. Ajoutez n'importe quel
ensemble de vignettes au plateau (la liste survit aux redémarrages), puis déplacez ou copiez tout le
plateau dans un dossier de destination en un clic. Utile pour rassembler des sélections de plusieurs
prises avant l'export.

Gestionnaire de fichiers à deux volets
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Library`` > ``Workflow`` > ``Dual-Pane File Manager`` ouvre une vue à deux arbres
en deux volets. Choisissez un dossier dans chaque volet et déplacez/copiez la sélection
entre eux sans quitter Imervue.

Glisser-déposer vers des applications externes
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Appuyez et faites glisser depuis une vignette **sélectionnée** pour déposer le fichier dans Explorer,
Chrome, Discord ou toute application qui accepte les URL de fichiers. L'aperçu du glissement est la
vignette.

----

Édition d'images (onglet Modify)
---------------------------------

Ouvrez une image et passez à l'onglet **Modify**, ou appuyez sur ``E`` pour aller directement à sa page
Annotate. Vous pouvez aussi déposer une photo sur l'onglet. ``Left Arrow`` et ``Right Arrow`` passent à
l'image précédente et à l'image suivante sans quitter l'éditeur.

.. image:: ../../Description/Images/en/modify.webp
   :alt: L'onglet Modify : les outils à gauche, la photo au centre, les réglages à droite

Le panneau **Tools** est à gauche. Le panneau **Adjustments**, à droite, contient les boutons
d'enregistrement et deux pages : **Develop** pour la lumière et la couleur, et **Annotate** pour les
outils de dessin.

Curseurs de développement
^^^^^^^^^^^^^^^^^^^^^^^^^^

Les quatre premiers curseurs sont toujours visibles ; **Advanced adjustments** affiche les autres. Un
curseur se remplit à partir de son milieu : s'il n'est pas rempli, il n'a pas été touché.
Double-cliquez sur un curseur pour le remettre à 0.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Curseur
     - Fonction
   * - Exposition
     - Ajustez la luminosité globale
   * - Luminosité
     - Affinez les zones claires et sombres
   * - Contraste
     - Ajustez l'écart entre les zones claires et sombres
   * - Saturation
     - Ajustez la vivacité des couleurs
   * - Balance des blancs — Température
     - Décalage chaud / froid (bleu → jaune) ; utile pour les éclairages mixtes ou les prises de vue en intérieur
   * - Balance des blancs — Teinte
     - Décalage magenta / vert ; corrige les dominantes fluorescentes
   * - Hautes lumières
     - Récupérez les hautes lumières brûlées ou poussez davantage les zones claires
   * - Ombres
     - Relevez ou écrasez les détails dans les zones tonales sombres
   * - Blancs
     - Poussez à droite pour étirer les tons les plus clairs jusqu'au blanc ; à gauche pour ramener le blanc à un gris
   * - Noirs
     - Poussez à gauche pour écraser les tons les plus sombres jusqu'au noir ; à droite pour relever le noir vers un gris délavé
   * - Vibrance
     - Renforcement intelligent de la saturation — protège les tons chair et les couleurs déjà saturées

Les réglages sont **non destructifs**. Ils sont conservés sous forme de recette propre à l'image et
appliqués chaque fois qu'elle est affichée ou exportée : vous pouvez donc les modifier à tout moment,
même après un redémarrage. Maintenez ``\`` sur le canevas pour voir la photo sans eux.

**Apply Crop** se contente d'enregistrer le recadrage dans la recette ; il fonctionne donc aussi sur un
RAW d'appareil photo ou un HEIC. Un deuxième recadrage resserre le premier ; ``Ctrl + Z`` ou **Reset**
rend le reste.

Enregistrer et annuler
^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Bouton
     - Rôle
   * - **Save copy…** (``Ctrl + Shift + S``)
     - Écrit l'image développée et annotée dans un nouveau fichier. L'original n'est pas touché
   * - **Overwrite original** (``Ctrl + S``)
     - Écrit le résultat par-dessus le fichier et conserve ses EXIF, son XMP et sa résolution. Une
       confirmation est d'abord demandée ; cochez **Don't ask again** pour ne plus la voir. Un RAW
       d'appareil photo, un HEIC, un fichier animé ou multipage n'est jamais écrasé ; le résultat va
       dans un nouveau fichier
   * - **Undo** / **Redo** (``Ctrl + Z`` / ``Ctrl + Y``)
     - Reculent et avancent dans les traits et les réglages, dans l'ordre où vous les avez faits
   * - **Reset**
     - Efface tous les réglages

Les annotations que vous n'avez pas enregistrées restent avec leur image quand vous passez à une autre.
La version antérieure d'un fichier écrasé peut être récupérée, voir *Restaurer les fichiers écrasés*.

Outils qui enregistrent une copie
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Les outils sous ``Image`` > ``Effects (Save a Copy)`` et ``Retouch & Transform`` écrivent leur résultat
à côté de l'original sous un nouveau nom, comme ``photo_clahe.png``, et numérotent le suivant
``photo_clahe_1.png``. La copie conserve l'appareil, la date de prise de vue, le lieu et la résolution.
La notification qui suit a un bouton **Open**. Chaque outil s'ouvre avec les réglages de sa dernière
utilisation.

Panneau Tools
^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Outil
     - Description
   * - Sélection
     - Sélectionner les annotations existantes ; glisser pour déplacer
   * - Rectangle
     - Tracer des rectangles
   * - Ellipse
     - Tracer des ellipses ou des cercles
   * - Ligne
     - Tracer des lignes droites
   * - Flèche
     - Tracer des flèches
   * - Main levée
     - Dessin à main levée
   * - Texte
     - Ajouter du texte à l'image
   * - Mosaïque
     - Pixeliser une région sélectionnée
   * - Flou
     - Flou gaussien sur une région sélectionnée
   * - Recadrage
     - Tracez la zone à conserver, puis appuyez sur **Apply Crop**
   * - Rotation / Retournement
     - Fait pivoter l'image de 90° ou la retourne en miroir

Types de pinceaux (page Annotate)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Pinceau
     - Effet
   * - Stylo
     - Trait fin standard, le pinceau le plus courant
   * - Marqueur
     - Traits plus épais, semi-transparents
   * - Crayon
     - Trait fin, légèrement atténué
   * - Surligneur
     - Large et très transparent, comme un véritable surligneur
   * - Aérographe
     - Effet de points dispersés
   * - Calligraphie
     - La largeur du trait varie selon la direction
   * - Aquarelle
     - Effet doux de mélange à bords humides
   * - Fusain
     - Trait rugueux et texturé
   * - Pastel gras
     - Texture cireuse, type pastel

Propriétés de dessin (page Annotate)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Propriété
     - Description
   * - Couleur
     - Cliquez sur l'échantillon de couleur pour choisir une couleur de dessin
   * - Épaisseur du trait
     - Faites glisser le curseur pour ajuster l'épaisseur du trait (1 -- 40)
   * - Opacité
     - Ajustez la transparence (0 % -- 100 %)
   * - Police
     - Choisissez la police pour l'outil Texte
   * - Taille de police
     - Ajustez la taille du texte (6 -- 200 px)

Envoyer une image vers Paint
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``File`` > ``Open Current Image in Paint`` ouvre l'image dans un nouveau document Paint. Vous choisissez
entre la version originale et la version développée, et si les annotations suivent. Les documents déjà
ouverts dans Paint ne sont pas affectés.

----

Développement avancé et composition
------------------------------------

Courbe tonale
^^^^^^^^^^^^^

``Image`` > ``Develop (Non-Destructive)`` > ``Tone Curve`` ouvre un éditeur de courbe à points déplaçables avec
quatre canaux (RGB, R, V, B). Clic gauche sur le canevas vide pour ajouter un point ;
glisser pour déplacer ; clic droit pour supprimer. Les points sont interpolés avec une
spline cubique monotone et stockés sur la recette de l'image, de sorte que la courbe s'applique
de manière non destructive au moment du rendu.

Appliquer un LUT .cube
^^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Develop (Non-Destructive)`` > ``Apply .cube LUT`` vous permet de choisir n'importe quel
fichier Adobe ``.cube`` (3D jusqu'à 65³, 1D jusqu'à 65 536 points). ``LUT_1D_INPUT_RANGE`` /
``LUT_3D_INPUT_RANGE`` de DaVinci Resolve fixe le domaine d'entrée comme le font ``DOMAIN_MIN`` /
``DOMAIN_MAX``. Le curseur d'intensité mélange le résultat à l'original. Le LUT et son intensité sont
enregistrés dans la recette.

Virage partiel
^^^^^^^^^^^^^^

``Image`` > ``Develop (Non-Destructive)`` > ``Split Toning`` applique des teintes distinctes aux ombres
et aux hautes lumières, avec une saturation par région et un pivot d'équilibre. Le réglage est
enregistré dans la recette et appliqué après la courbe tonale.

Masques d'ajustement local
^^^^^^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Develop (Non-Destructive)`` > ``Local Adjustment Masks`` superpose à l'image des masques
au pinceau, radiaux ou en dégradé linéaire. Chaque masque porte ses propres écarts d'exposition, de
luminosité, de contraste, de saturation, de température et de teinte, ainsi qu'un curseur de contour
progressif. Les masques sont enregistrés dans la recette : le fichier n'est donc jamais touché.

Épreuvage écran
^^^^^^^^^^^^^^^^

``Image`` > ``Develop (Non-Destructive)`` > ``Soft Proof`` charge un profil ICC, convertit l'
image à travers lui puis en retour, et met en évidence en magenta les pixels qui ont clippé
durant l'aller-retour — une vérification rapide de hors gamut avant l'impression.

Copies virtuelles
^^^^^^^^^^^^^^^^^

``Library`` > ``Workflow`` > ``Virtual Copies`` donne à chaque image des instantanés
de recette nommés. Capturez l'édition courante, continuez à expérimenter, et revenez à
n'importe quelle variante antérieure plus tard. Les variantes se trouvent à côté de la recette
maître dans le magasin de recettes et survivent à la réinitialisation du maître à l'identité.

Pinceau de correction
^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Healing Brush`` affiche l'image courante ajustée
à la fenêtre : la molette zoome autour du curseur, glisser avec le bouton du milieu ou Espace
déplace la vue et un double-clic la réajuste (Clone Stamp fonctionne de même). Clic gauche pour ajouter un spot circulaire ; clic droit sur un
spot existant pour le retirer ; le curseur de rayon règle la taille des nouveaux spots. À l'application,
l'inpainting d'OpenCV (Telea pour la vitesse, Navier-Stokes pour un mélange plus doux)
remplit chaque région masquée à partir des pixels environnants et le résultat est enregistré
dans un nouveau fichier.

Tampon de duplication
^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Clone Stamp`` copie un patch source à bord adouci sur
une destination — le complément à bord dur du pinceau de correction. Shift+clic
définit la source, un clic normal tamponne, clic droit annule. Le résultat est
écrit dans un nouveau fichier afin que l'original reste intact.

Recadrage / Redressement
^^^^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Crop / Straighten`` combine un rectangle de recadrage
normalisé (0..1) avec un angle de redressement allant jusqu'à ±15°. La sortie est
recadrée automatiquement au plus grand rectangle intérieur, afin que les photos ayant subi une rotation
n'aient pas de coins noirs.

Redressement automatique
^^^^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Auto-Straighten`` détecte l'horizon ou les lignes
verticales dominantes via la détection de lignes de Hough et propose une rotation. Un
clic applique le redressement ; vous pouvez d'abord ajuster l'angle si la
détection automatique choisit la mauvaise référence.

Correction d'objectif
^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Lens Correction`` expose quatre curseurs purement numpy :
distorsion radiale ``k1`` (en barillet / coussinet), correction du vignettage et
échelle radiale d'aberration chromatique par canal pour le rouge et le bleu. L'image
corrigée, de la même taille que l'original, est enregistrée dans un nouveau fichier.

Réduction du bruit / Accentuation
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Noise Reduction / Sharpening`` applique un débruitage
bilatéral (préservant les bords) suivi d'une accentuation par masque flou.
"Luminance only" conserve le bruit de couleur intact mais aplatit le grain sans
brouiller les bords chromatiques.

Ciel / Arrière-plan
^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Sky / Background`` remplace le ciel détecté par un
dégradé ou supprime l'arrière-plan vers transparent / blanc. Lorsque
``rembg`` (U²-Net) est installé, le masque du premier plan provient du
réseau de segmentation ; sinon la règle HSV heuristique est utilisée.

Détection de visages
^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Retouch & Transform`` > ``Face Detection`` applique la cascade de Haar pour visages de
face d'OpenCV à l'image courante et entoure chaque détection d'un rectangle.
Double-cliquez sur une ligne de la liste pour saisir le nom d'une personne ; **Save** enregistre les
noms dans la recette. L'outil trouve les visages tournés vers l'objectif, il ne reconnaît pas les
personnes.
Il nécessite OpenCV 4 (``pip install "opencv-python<5"``) : OpenCV 5 a supprimé les cascades de Haar,
et la boîte de dialogue le signale alors au lieu de lancer la détection.

Fusion HDR
^^^^^^^^^^

``Image`` > ``Multi-Image`` > ``HDR Merge`` combine deux expositions bracketées ou plus
en une seule image via la fusion d'exposition Mertens d'OpenCV. La case optionnelle
"Align exposures" exécute d'abord ``cv2.AlignMTB`` pour compenser un éventuel tremblement
à main levée. La sortie est enregistrée dans un fichier choisi par l'utilisateur — elle ne
touche à aucune image source.

Assemblage panoramique
^^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Multi-Image`` > ``Panorama Stitch`` enveloppe l'API de haut niveau
``Stitcher`` d'OpenCV. Choisissez le mode **Panorama** pour les paysages / panoramas urbains ou
le mode **Scans** pour les documents plats et les œuvres d'art. Les bords noirs produits par le
warp peuvent être recadrés automatiquement.

Empilement de focus
^^^^^^^^^^^^^^^^^^^

``Image`` > ``Multi-Image`` > ``Focus Stacking`` fusionne plusieurs prises à différentes
distances de mise au point. Pour chaque pixel, l'algorithme choisit la trame d'entrée qui présente la
plus haute netteté locale (variance laplacienne), puis lisse le masque de sélection avec un fondu
gaussien pour éviter les coutures. L'alignement ECC est activé par défaut pour les légers
décalages à main levée.

Effets tonaux et créatifs
^^^^^^^^^^^^^^^^^^^^^^^^^^

``Image`` > ``Effects (Save a Copy)`` rassemble un ensemble d'effets
ponctuels de type appliquer-et-enregistrer, chacun étant une fine boîte de
dialogue à curseurs au-dessus d'une transformation pure-NumPy (Frame & Caption
dessine avec Pillow ; la même logique est aussi exposée comme outil MCP) :

``Velvia``, ``Emboss``, ``Kaleidoscope``, ``Polar Coordinates``, ``Frosted Glass``, ``Graduated Density``, ``Defringe``, ``Film Negative``, ``Filmic Tone Map``, ``Tone Equalizer`` et ``Detail Equalizer`` affichent en haut de leur boîte de dialogue un aperçu en direct de la photo, redessiné peu après chaque réglage avec le même effet que celui d'Apply & Save. Leur ligne **Save to** affiche le nom de la copie et permet d'en choisir un autre emplacement ou nom. Avec plusieurs miniatures sélectionnées, la liste **Apply to** propose **The N selected photos** : les mêmes réglages s'appliquent à chacune en arrière-plan, une copie à côté de chaque photo, et une photo en échec est signalée pendant que les autres continuent.

- **Graduated Density** — un dégradé de densité neutre linéaire défini par angle,
  dureté et décalage, éventuellement teinté ; assombrit un ciel ou un premier plan
  sans masque manuel.
- **Tone Equalizer** — exposition indépendante par zone de luminance (un curseur
  pour chaque plage, des noirs → aux blancs) sur un masque lissé, de sorte que
  l'ajustement suit les tons de la scène.
- **Detail Equalizer** — un curseur de gain par bande de fréquence (texture fine →
  contraste grossier), l'alternative multi-échelle à un simple curseur de clarté.
- **Filmic Tone Map** — une atténuation des hautes lumières Reinhard ou Hable avec
  contraste pivoté et restauration de la saturation, pour les prises uniques à fort
  contraste.
- **Velvia** — un boost de saturation pondéré par la luminance qui intensifie les
  couleurs ternes tout en épargnant celles déjà saturées et les ombres.
- **Film Negative** — inverse un négatif couleur numérisé en éliminant la base
  orange du film estimée automatiquement, avec un curseur de gamma de sortie.
- **Defringe** — désature les franges d'aberration chromatique violettes/vertes le
  long des bords à fort contraste, en laissant intacte la couleur uniforme.
- **Emboss** — un relief en lumière directionnelle à partir du champ de hauteur de
  luminance (azimut / élévation / profondeur + une bascule niveaux de gris).
- **Polar Coordinates** — enroule l'image en disque ou la déroule (l'effet planète
  miniature / inversion polaire).
- **Kaleidoscope** — réfléchit un secteur angulaire en symétrie d'ordre ``n``.
- **Frosted Glass** — une dispersion locale de pixels déterministe et reproductible
  par graine.
- **Frame & Caption** — une bordure passe-partout de n'importe quelle couleur, un
  bandeau inférieur plus épais façon Polaroid en option et une légende incrustée
  dans ce bandeau, dans sa propre couleur.

----

Espace de travail Paint (onglet Paint)
--------------------------------------

**Paint** est un espace de travail de peinture avec calques, pinceaux, outils de bande dessinée et
animation image par image. Chaque dessin s'ouvre dans son propre onglet et garde son propre historique
d'annulation ; la première visite commence avec un canevas vierge.

.. image:: ../../Description/Images/en/paint.webp
   :alt: L'onglet Paint : la palette d'outils à gauche, le canevas et les panneaux Color, Brush, Layers et History

Les outils sont à gauche, les options de l'outil actif au-dessus du canevas et les panneaux à droite.
Faites glisser la poignée en haut de la palette d'outils pour l'ancrer à un autre bord ou la laisser
flotter.

Le menu ``Window`` affiche et masque les quatorze panneaux. Quatre sont ouverts au départ : Color, Brush,
Layers et History.

- **Drawing** — Couleur, Pinceau, Pot de peinture, Échantillons
- **Canvas** — Calques, Navigateur, Historique, Pages, Animation, Histogramme
- **Library** — Matériaux, Tampons, Pose, Référence

Des touches utiles pendant que vous dessinez : ``Tab`` masque tous les panneaux, ``,`` / ``.`` changent
le type de pinceau, ``0–9`` règlent l'opacité par paliers de 10 %, ``Alt+[`` / ``Alt+]`` changent le
calque actif, et un clic droit sur le canevas ouvre un petit menu. Les autres figurent dans
*Référence des raccourcis clavier*.

Palette d'outils (bande de gauche)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - Outil
     - Raccourci
     - Rôle
   * - Pinceau
     - ``B``
     - Peindre avec le type de pinceau actif
   * - Gomme
     - ``E``
     - Effacement alpha du calque actif
   * - Pot de peinture
     - ``G``
     - Remplissage avec tolérance / contigu / échantillonner tous les calques.
       Dans le dock Pot de peinture,
       **Auto-fill closed regions** remplit chaque zone
       fermée du dessin au trait (le calque de référence, sinon le calque
       actif) avec la couleur de premier plan ;
       **Base colours on a new layer** donne à chaque zone sa
       propre couleur en aplat — les couleurs du dock Échantillons quand il
       en affiche — sur un nouveau calque placé sous le dessin au trait, en
       laissant vides les traits et l'espace autour du dessin. Des traits
       sombres sur papier blanc fonctionnent aussi bien que des traits sur
       fond transparent
   * - Pipette
     - ``I``
     - Sélectionner la couleur de premier plan depuis le canevas
   * - Déplacer
     - ``V``
     - Translater le calque actif ou la sélection
   * - Rectangle / Lasso / Baguette / Sélection rapide
     - ``M`` / ``L`` / ``W``
     - Outils de sélection avec modes Remplacer / Ajouter / Soustraire / Intersection ;
       pour le Lasso, **Magnetic** dans la barre d'options aimante le contour sur
       le bord le plus marqué du calque dans un rayon de 10 px lorsque vous relâchez
   * - Texte
     - ``T``
     - Un clic ouvre la boîte de dialogue **Add Text** (police / taille / couleur /
       gras / italique) ; le texte va sur son propre calque, que Layer > Edit Text… rouvre pour en
       changer les mots ou l'aspect (peindre dessus le rend en simples pixels)
   * - Dégradé
     - ``U``
     - Remplissage par dégradé Linéaire / Radial / Angulaire / Diamant, de la
       couleur de premier plan à celle d'arrière-plan ou le long d'un dégradé
       enregistré à plusieurs points de couleur choisi sous **Colours** dans la
       barre d'options ; **Edit…** à côté crée, change et supprime ces dégradés
       (nom, points de couleur avec position et opacité), qui sont conservés d'une
       session à l'autre
   * - Flou / Doigt
     - ``R`` (Doigt)
     - Manipulation locale des pixels
   * - Dodge / Burn / Sponge
     -
     - Virage de chambre noire pondéré par le pinceau — Dodge éclaircit et Burn
       assombrit les tons moyens, Sponge désature ; aucune option
   * - Plume (Bézier)
     - ``P``
     - Tracé vectoriel avec édition des ancres et poignées ; **Smooth** dans la
       barre d'options trace une seule courbe lisse passant par tous les points
       cliqués au lieu de lignes droites
   * - Tampon de duplication
     - ``S``
     - Alt+clic définit la source, puis faites glisser pour tamponner avec la taille /
       dureté / opacité du pinceau
   * - Bulle de dialogue
     - ``Ctrl + B``
     - Faites glisser un cadre pour dessiner une bulle BD / manga (dessinée sans queue)
   * - Rectangle / Ellipse / Ligne / Polygone
     - ``Shift + R/E/I/P``
     - Primitives de forme vectorielle avec contour + remplissage ; maintenez ``Shift`` pour un carré / cercle ou une ligne par pas de 45°, ``Esc`` abandonne la forme en cours de tracé
   * - Recadrage
     - ``C``
     - Recadrage libre — faites glisser un rectangle ; le canevas est recadré au relâchement
   * - Transformation
     - ``Ctrl + T``
     - Un cadre autour de la sélection (ou des pixels visibles du calque) avec huit poignées de mise à l'échelle, une poignée de rotation et un intérieur déplaçable ; ``Enter`` l'applique en une seule étape d'annulation, ``Esc`` l'abandonne
   * - Main
     - ``H``
     - Panoramique du canevas par glissement du curseur ; maintenir ``Space`` donne une main temporaire avec n'importe quel outil, et glisser avec le bouton du milieu déplace aussi
   * - Loupe
     - ``Z``
     - Clic pour zoomer, Alt+clic pour dézoomer

Couleurs
^^^^^^^^

Le panneau **Color** présente un anneau pour la teinte autour d'un triangle pour la nuance, un champ
hexadécimal et des curseurs sous **Color channels**. L'emplacement d'arrière-plan est au départ « sans
couleur », ce qui peint de la transparence.

Le panneau **Swatches** affiche vos couleurs récentes ou une palette : Standard, Pastel et Manga, qui
sont intégrées, ou l'une des vôtres. **Save as Palette…** conserve les couleurs récentes sous un nom, et
**Delete Palette** retire l'une des vôtres. ``Filter`` > ``Match Swatches…`` repeint le calque avec les
couleurs affichées ici.

Pinceaux
^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Pinceau
     - Effet
   * - Crayon
     - Trait fin de graphite, légèrement texturé
   * - Stylo
     - Trait net avec anti-crénelage, pinceau du quotidien
   * - Marqueur
     - Traits larges et semi-transparents qui se superposent
   * - Aérographe
     - Points dispersés qui s'accumulent en une pulvérisation douce
   * - Aquarelle
     - Bord humide avec un intérieur plus clair, comme un pigment qui s'amasse sur le pourtour
   * - Sumi
     - Encre de style calligraphique avec des bords de pinceau sec

Pastel gras, Surligneur et Calligraphie sumi sont des préréglages de pinceau construits sur
ces types. Chaque pinceau expose Taille / Opacité / Dureté / Densité / Mode de fusion dans
le **dock Pinceau** ; la **barre d'options** supérieure porte Taille / Opacité / Dureté.
La pression du stylet de tablette module la taille et l'opacité du pinceau selon la courbe
définie dans ``Settings`` > ``Pressure Curve…`` (faites glisser un point, cliquez pour
en ajouter un, faites un clic droit pour en retirer un, ou partez de Linéaire / Douce /
Dure) ; une souris dessine à pleine pression. Dans le dock Pinceau, **Scatter** écarte
chaque empreinte du tracé jusqu'à la fraction réglée de la taille du pinceau,
**Colour jitter** décale la teinte, la saturation et la luminosité de chaque
empreinte, et **Follow pen tilt** affine la pointe perpendiculairement à
la direction dans laquelle penche le stylet de tablette et la fait pivoter pour la suivre
(le préréglage Calligraphie sumi l'active) ; un pinceau pixel art conserve sa pointe
carrée.
Utilisez ``Edit`` > ``Capture Brush Tip…`` pour transformer une sélection en
rectangle en pointe de pinceau personnalisée.

**Start taper** et **End taper**, dans le dock Pinceau, font commencer et finir un trait en
pointe, comme avec une plume, sur le nombre de pixels choisi. Ils agissent aussi à la
souris. La fin s'affine lorsque vous levez le stylet. **Opacity** est le maximum
que couvre un trait : il ne fonce pas là où il se croise lui-même, et un stylet peu appuyé
couvre moins. **Density** est la part que chaque empreinte en dépose : à 50 %, la couleur
s'accumule jusqu'à l'opacité à mesure que les empreintes se recouvrent, ce qui convient à un
aérographe. ``Erase``, le dernier mode de fusion, fait retirer au pinceau ce qui se trouve
dessous ; les préréglages Eraser soft et Eraser hard l'utilisent.

Le **dock Matériaux** liste vos propres matériaux avant les trames et textures
intégrées : les images du dossier ``materials`` situé dans le dossier du programme
d'Imervue (un dossier de premier niveau nommé ``texture``, ``tone``, ``pattern``,
``brush_tip`` ou ``pose`` les range dans cette catégorie) et les pointes de pinceau que
vous avez capturées. ``Edit`` > ``Save Selection as Material…`` y
enregistre la partie sélectionnée de l'image visible sous le nom et dans la catégorie de
votre choix (les pixels hors de la sélection deviennent transparents, et un matériau
antérieur du même nom est conservé) ; le nouveau matériau apparaît aussitôt dans le dock.

Calques
^^^^^^^

Le **dock Calque** offre des vignettes, des bascules de visibilité, un renommage en ligne,
la réorganisation avec les boutons ↑ / ↓ (ou ``Ctrl + ]`` / ``Ctrl + [``, ou glissez une ligne), ainsi que le mode
de fusion + l'opacité du calque actif. Le menu ``Layer`` ajoute :

- **Nouveau / Vectoriel / Dupliquer / Fusionner avec le calque inférieur** (``Ctrl + Shift + N`` /
  ``Ctrl + Shift + V`` / ``Ctrl + J`` / ``Ctrl + E``).
  Les calques vectoriels et de réglage ne gardent pas de pixels. Ce que vous y dessinez avec
  un autre outil que la plume va sur un nouveau calque juste au-dessus, en une seule étape d'annulation.
  Les outils qui modifient des pixels, comme la gomme, disent pourquoi c'est impossible et, sur un calque vectoriel, proposent d'en faire un calque ordinaire.
- **Groupes** — Group Layer (``Ctrl + G``) place le calque actif dans un nouveau groupe, Ungroup Layer (``Ctrl + Shift + G``) l'en sort (un groupe vidé disparaît), Show / Hide Group bascule tout le groupe ; une ligne groupée se lit ``▸ Group 1 / name`` (``▹`` tant qu'il est masqué)
- **Masques** — Ajouter un masque / Depuis la sélection / Inverser / Appliquer / Supprimer
  (``Ctrl + Shift + M`` ajoute ; ``Ctrl + Alt + Shift + M`` ajoute depuis la sélection)
- **Masque d'écrêtage** — activer / désactiver l'écrêtage du calque actif, qui est alors
  écrêté sur l'alpha du calque inférieur (``Ctrl + Alt + G``)
- **Effets de calque** — Ombre portée · Lueur externe · Contour ; effacer les effets
- **Calque de référence** — épingler un calque comme source avec laquelle le **Fill** compare les couleurs
- **Calque 1-bit** — basculer le calque actif en calque d'art au trait binaire
- **Divide Layer by Colour** — séparer un calque de couleurs plates en un calque
  par couleur pour des re-remplissages au pot faciles
- **Gradient Map** — sous-menu de préréglages (sépia / coucher de soleil / cyanotype …)

Sélections
^^^^^^^^^^^

Utilisez les outils rectangle / lasso / baguette / sélection rapide, puis l'entrée du menu **Edit**
**Stroke Selection…** pour tracer le contour de la sélection dans la couleur de
premier plan, avec la Largeur et la Position choisies dans la boîte de dialogue.
``Q`` bascule le **Quick Mask Mode** — peignez avec n'importe quel pinceau pour affiner
le bord de la sélection en rouge, puis appuyez à nouveau sur ``Q`` pour reconvertir en
sélection rectangulaire.

Annulation et historique
^^^^^^^^^^^^^^^^^^^^^^^^

Tout ce qui modifie un document peut être annulé : traits, calques, masques, sélections, filtres et
changements de taille d'image. Le panneau **History** énumère les étapes par leur nom ; cliquez sur l'une
d'elles pour y revenir ou y avancer. Chaque document conserve jusqu'à 50 étapes, moins pour les très
grands.

Animation
^^^^^^^^^

Le **dock Animation** transforme le document en bande d'images :

- ``+ Frame`` capture le dessin aplati dans une nouvelle image.
- Cliquez sur la vignette d'une image pour la charger dans le calque actif.
- ``Onion Skin`` (menu Affichage) superpose l'image précédente à faible alpha.
- ``▶ Play`` fait défiler les images à la cadence (FPS) choisie en aperçu par-dessus le canevas ; les calques restent tels quels, et cliquer sur une image la charge toujours dans le calque actif. Chaque document (onglet) garde ses propres images, enregistrées dans son fichier ``.imervue``.
- ``Export…`` enregistre les images en GIF animé, WebP ou PNG — le type de fichier
  choisi détermine le format, un nom sans extension devient un GIF — chaque image
  durant un tick de la cadence choisie. Le WebP est écrit sans perte ; le GIF réduit
  chaque image à 255 couleurs et rend transparents les pixels à peine visibles.

Vidéo en accéléré
^^^^^^^^^^^^^^^^^

.. image:: ../../Description/Images/en/timelapse.webp
   :alt: La fenêtre d'export d'une vidéo en accéléré : format, durée, taille et qualité

**File > Time-lapse > Record Time-lapse** enregistre la façon dont la toile active est peinte, pour l'exporter en vidéo :

- Un point rouge dans la barre d'état indique que l'enregistrement est en cours. Cliquez dessus pour arrêter et exporter, ou décochez l'entrée du menu.
- Seuls les changements sont enregistrés : les pauses n'apparaissent pas. L'enregistrement appartient à l'onglet où il a commencé, et fermer cet onglet y met fin.
- Choisissez **Pause Recording** pour omettre une partie du travail. **Resume Recording** affiche en une fois les modifications apportées pendant la pause. Pour exporter uniquement la partie qui précède la pause, cliquez sur l'indicateur de pause dans la barre d'état.
- L'export demande MP4, WebM ou GIF, la durée du dessin (ou combien de fois il va plus vite), le temps pendant lequel l'image terminée reste à la fin, le grand côté et la cadence. **Show the brush** dessine un anneau là où travaille le pinceau. La fenêtre d'export met à jour le nombre d'images et la taille estimée du fichier quand vous modifiez les réglages. Si vous changez de format, la fenêtre conserve séparément les fréquences d’images des vidéos et des GIF jusqu’à sa fermeture.
- Si l’ajout de l’extension risque d’écraser un fichier existant, Imervue demande d’abord confirmation.
- **Pace** indique comment la vidéo avance. **Even** suit la quantité dessinée : les parties rapides et les parties lentes progressent au même rythme. **As it was painted** suit le temps passé sur chaque partie : les traits rapides restent rapides et les lents restent lents, et à une vitesse de 1× la vidéo va aussi vite que vous avez peint. Les pauses de plus de 2 secondes sont ramenées à 2 secondes.
- L'enregistrement est conservé jusqu'à ce que vous en commenciez un autre ou fermiez Imervue ; **Export Time-lapse…** peut donc l'écrire de nouveau dans une autre taille. Imervue demande confirmation avant d'en supprimer un qui n'a jamais été exporté.
- La vidéo peut durer aussi longtemps que la peinture, même de nombreuses heures. Imervue prévient quand l'espace disque vient à manquer : pendant l'enregistrement, avant un export qui risque de ne pas tenir et pendant l'export. L'enregistrement s'arrête quand il reste 512 Mo, et ce qui a été enregistré jusque-là est conservé.
- L'export se fait en arrière-plan et nécessite ffmpeg, comme l'onglet Video Edit.
  Si le fichier de destination change en cours d’export, Imervue s’arrête avant de le remplacer. Vérifiez le fichier et réessayez ou choisissez un autre nom.

Choisissez **Preview…** pour vérifier le rythme et la position du pinceau avant l’enregistrement. Appuyez sur la barre d’espace (``Space``) pour suspendre ou reprendre la lecture, ou faites glisser le curseur pour examiner un instant précis. L’aperçu lit une sélection d’images en huit secondes au maximum. La vitesse affichée ne s’applique qu’à l’aperçu. Le temps indiqué est celui de la vidéo exportée. Les flèches gauche et droite permettent de parcourir les images de l’aperçu une à une.

.. image:: ../../Description/Images/en/timelapse_preview.webp
   :alt: Aperçu de la vidéo en accéléré avec commandes de lecture, curseur et temps de la vidéo

Menu Manga
^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Action
     - Description
   * - Découpeur de cases
     - ``Ctrl + Shift + P`` — divise le canevas en une grille de cases BD avec lignes / colonnes / gouttière / bordure / marge configurables ; avec **Snap to panel** coché dans la barre d'options du pinceau, chaque trait reste ensuite à l'intérieur de la case où il commence (jusqu'à ce que la taille du canevas change)
   * - Basculer en calque de trame
     - Convertir le calque actif en calque de trame (points de demi-teinte)
   * - Tamponner les numéros de page
     - Ajouter des numéros de page à travers des documents multi-pages
   * - Lignes de vitesse
     - Générateurs de lignes de vitesse Radiales / Parallèles / Explosion
   * - Action flash
     - Superposition de type explosion / impact dans le style manga
   * - Texte le long de la sélection…
     - Place du texte le long du contour de la sélection, sur un nouveau calque — le texte, la police, la taille, la couleur, le gras et l'italique proviennent de la boîte de dialogue **Ajouter du texte**

Filtres
^^^^^^^

Les filtres à un seul curseur — Postérisation, Seuil, Convertir en demi-teintes et
Correspondance de la couleur — affichent un aperçu en direct pendant que vous faites
glisser, sur les 480 × 480 pixels centraux du calque en taille réelle ; OK applique la
valeur à tout le calque. Les autres ouvrent une simple boîte de dialogue de paramètres
OK / Annuler :

- **Levels** — curseurs point noir / point blanc / gamma
- **Curves** — un préréglage (courbe en S, Déboucher les ombres, Compresser les hautes lumières) avec un curseur Intensité
- **Posterize** — quantifier la couleur en N paliers
- **Threshold** — convertir en noir / blanc pur selon un seuil
- **Auto Color Balance** — neutraliser les dominantes via grey-world / white-patch
- **Film Grain** — bruit de luminance avec taille et quantité réglables
- **Convert to Halftone** — trame de points de style journal
- **Match Colour** — demande une image de référence, puis donne au calque
  l'ambiance colorimétrique de cette image (chaque canal reprend la moyenne et la dispersion
  de la référence) ; **Strength** fond de l'image inchangée jusqu'à la correspondance complète
- **Match Swatches** — repeint chaque pixel dans la couleur la plus
  proche du dock Échantillons (choisissez ou importez d'abord des couleurs)

Aides à la visualisation
^^^^^^^^^^^^^^^^^^^^^^^^^

- **Pixel Grid** (``Ctrl + Shift + '``) — superpose une grille d'un pixel à fort zoom
- **Snap to Pixel / Edges** — Snap to Pixel pose les touches du pinceau et de la gomme sur des pixels entiers, avec des bords nets ; Snap to Edges attire les points vers les bords proches du canevas ou d'un calque
- **Onion Skin** — superpose l'image d'animation précédente
- **Bleed Guides** — guides de fond perdu / zone sûre pour l'impression
- **Rotation du canevas** (``Ctrl + Shift + H``) — rotation de la vue sans rasterisation
- L'onglet Paint masque la barre de menus d'Imervue, puisque Paint a la sienne ; **View > Show Imervue Menu Bar** la fait revenir, et la première visite d'une session le signale par une notification avec **Show It**.

E/S de fichiers
^^^^^^^^^^^^^^^

- **New Canvas…** (``Ctrl + N``) — un nouvel onglet de la taille choisie : un préréglage papier, manga ou écran (A4, page manga B5, 1080p, 4K …), un préréglage enregistré avec **Save as Preset…**, ou n'importe quelles largeur et hauteur jusqu'à 16384 px, sur fond blanc ou transparent (**New Tab** conserve le format blanc par défaut de 1024 × 1024)
- **Open Document…** (``Ctrl + O``) — PNG, JPEG, WebP, TIFF, BMP, PSD et ``.imervue``. Vous pouvez aussi
  déposer des fichiers sur le canevas, comme nouveaux documents ou comme calques du document ouvert
- **Save Document…** (``Ctrl + S``) / **Save Document As…** (``Ctrl + Shift + S``) — un fichier
  ``.imervue`` conserve tout ce que vous pouvez modifier. Le nom proposé n'est jamais celui de la photo
  dont vous êtes parti. **Save All Documents** enregistre tous les onglets modifiés
- **Open PSD…** / **Save as PSD…** — lit et écrit les calques et les modes de fusion PSD. Un PSD ne peut
  pas contenir certaines modifications, comme les masques ; Paint propose alors d'enregistrer aussi au
  format ``.imervue``
- **Export image…** — aplatir et enregistrer en PNG, JPEG, WebP, TIFF ou BMP, selon le type de fichier choisi (JPEG et BMP, qui ne gèrent pas la transparence, sur fond blanc).
- **Export pages → CBZ** / **→ PDF** — exporter les pages d'un projet BD ; **Save Comic Project…** conserve la BD entière, chaque page avec ses calques, dans un seul fichier ``.imervue-proj``, et **Open Comic Project…** la rouvre
- **Import brush preset…**, **Import palette…** — importer des pinceaux et des palettes depuis d'autres installations ou applications
- **Autosave** — toutes les 2 minutes, Paint garde un instantané de chaque document modifié, les huit
  derniers de chacun étant conservés. Si une session s'est arrêtée brusquement, un avis au démarrage suivant propose
  de les récupérer (**Restore**), et **File > Restore Autosave** fait de même à tout moment, chacun dans un
  nouvel onglet

Dispositions d'espace de travail
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Settings`` > ``Workspace Layouts…`` liste les dispositions intégrées
**Default**, **Drawing**, **BD** et **Compact**, ainsi que les vôtres. **Save current…** enregistre sous un nom lesquels des docks Calques / Couleur / Pinceau /
Navigateur / Historique / Référence sont affichés ; appliquer une disposition affiche ou
masque ces docks et place le premier dock affiché au premier plan. Les options d'outil et
la taille des docks ne sont pas enregistrées.

----

Espace de travail Video Edit (onglet Video Edit)
------------------------------------------------

.. image:: ../../Description/Images/en/video.webp
   :alt: L'onglet Video Edit avec deux segments sur la chronologie

L'onglet **Video Edit** (après Paint) découpe une vidéo en segments et exporte le résultat
avec ffmpeg — le binaire ``imageio-ffmpeg`` dont Imervue dépend déjà, ou un ``ffmpeg``
présent dans le ``PATH``. Passer à l'onglet pendant que la visionneuse affiche une vidéo la
charge ; ``Open Video…`` choisit un autre fichier et ``Use Viewer's Video`` reprend celle de
la visionneuse. Le fichier d'origine n'est jamais modifié. Un clic droit sur une vidéo dans la visionneuse ou sur le mur de vignettes propose ``Edit Video``, et une vidéo déposée sur cet onglet s'y ouvre ; une photo déposée sur Modify s'y ouvre pour être développée. Ouvrir une autre vidéo interrompt la lecture des informations de la précédente.

* **Preview** — le lecteur de la visionneuse : lecture / pause, barre de progression, volume,
  vitesse et boucle. La timeline en dessous affiche les segments conservés, les marques
  In / Out et la tête de lecture ; cliquez ou glissez dessus pour vous déplacer.
* **Cut** — ``Mark In`` / ``Mark Out`` fixent une plage à la tête de lecture et
  ``Add In–Out`` la conserve comme segment : le premier remplace la vidéo entière par
  défaut, les suivants s'ajoutent. ``Split at Playhead`` coupe en deux le segment sous la
  tête de lecture. La liste **Segments** les déplace (``Up`` / ``Down``), les supprime ou
  les rétablit (``Whole Video``), et l'export les enchaîne dans l'ordre de la liste. La liste de coupes est conservée par vidéo et revient quand le même fichier, inchangé, est rouvert ; ``Whole Video`` repart de zéro.
  Si la vidéo source change ou disparaît, l’éditeur conserve les coupes en cours et interrompt l’aperçu et l’export. Rétablissez le fichier d’origine ou rouvrez la vidéo et confirmez le remplacement de la liste de coupes.
  Si les dernières modifications ne peuvent pas être enregistrées, annulez la fermeture de la fenêtre et rétablissez l’accès à la vidéo d’origine.
* Double-cliquez sur un segment ou choisissez ``Trim…`` pour ajuster le début et la fin sans déplacer le segment. Entrez des secondes ou un code temporel comme ``1:02.350``, ou reprenez les repères avec ``Use In–Out``. Gardez au moins 100 ms. ``Duplicate`` place une copie juste après la ligne sélectionnée. Si des segments se chevauchent, la coupe porte en priorité sur le segment sélectionné.
* ``Preview Edit…`` (``P``) lit les segments dans l’ordre de sortie avec les réglages actuels de vitesse, d’image et de son. La chronologie numérotée affiche tout le montage. Cliquez pour vous déplacer ou choisissez une coupe dans ``Jump to`` pour lancer la lecture deux secondes avant. Sur une vidéo longue, l’aperçu couvre d’abord 30 secondes et inclut en entier les fondus qui chevauchent cet intervalle. Cliquez ailleurs ou choisissez ``Preview Full Edit``. L’aperçu utilise un MP4 temporaire de 854 × 480 pixels au maximum ou un M4A pour le son seul. Pour un GIF, vous voyez le rythme sans son avant la conversion de palette. Fermer la fenêtre annule la préparation et supprime l’aperçu.
  Quand la liste est longue, ouvrez une plage de numéros dans ``Jump to`` puis choisissez une coupe. Sur les deux lignes de temps, survolez un segment pour voir son numéro et ses heures de début et de fin, même si son numéro ne tient pas à l’écran.
  L’aperçu et l’export préservent le silence avant et après la piste audio ainsi que lors des brèves interruptions de l’enregistrement. Le son reste ainsi synchronisé avec l’image.
* **Output** — MP4 (H.264 + AAC), WebM (VP9 + Opus), GIF (avec une palette générée) ou
  audio seul (M4A) ; vitesse 0,25×–4× (le son garde sa hauteur), rotation 90° / 180° /
  270°, retournement, résolution (jamais agrandie), fréquence d'images, qualité,
  suppression du son, volume 0–200 % et fondu d'entrée / de sortie. Les réglages sont
  mémorisés et la durée de sortie est affichée.
  En M4A, vous pouvez régler le volume de la piste audio d’origine. En revenant au format MP4 ou WebM, vous retrouvez le réglage précédent de suppression du son.
  Lorsque les passages sont éloignés, l’éditeur peut éviter de décoder les images inutilisées. Il traite le son sur une seule ligne de temps pour conserver la durée des silences et la position des raccords.
  Sous Windows, vous pouvez aussi prévisualiser et exporter des centaines de segments en une fois.
  Chaque coupe est placée sur l’image de sortie la plus proche du temps cumulé. Cela évite le cumul des erreurs d’arrondi et les silences superflus aux raccords.
  Si un passage commence sur une image fixe, l’image déjà affichée est conservée. En choisissant la cadence d’origine, vous préservez la fluidité des mouvements après une longue pause.
* ``Export…`` — s'exécute en arrière-plan avec une barre de progression et ``Cancel``.
  L’export écrit d’abord dans un fichier temporaire. En cas d’annulation, de piste vide ou d’images manquantes, le fichier de destination reste intact. Si une partie du contenu manque, essayez d’allonger le passage ou de déplacer son début.
  Les noms longs des vidéos et des images gardent leur extension. Survolez la confirmation d’enregistrement pour voir le chemin complet, une erreur pour en lire les détails ou une notification abrégée pour lire le message en entier.
  Si le fichier de destination change en cours d’export, Imervue s’arrête avant de le remplacer. Vérifiez le fichier et réessayez ou choisissez un autre nom.
  ``Show in Folder`` affiche le résultat. Le titre de l'onglet affiche le pourcentage pendant l'export, et une notification avec ``Show in Folder`` apparaît à la fin, même depuis un autre onglet. Vous pouvez suivre la progression dans ``Background Jobs`` et annuler l’exportation depuis cette liste ou cet onglet avant même que ffmpeg ne signale sa progression.
* ``Save Frame…`` — enregistre l'image affichée en PNG à côté de la vidéo
  (``clip_frame_01-02-345.png``), sans jamais écraser une précédente.
  L’image et sa position dans la vidéo sont capturées au moment du clic. La lecture et le montage restent disponibles pendant l’enregistrement du PNG.
  Si le nom est déjà pris, les copies suivantes se terminent par ``_1.png``, ``_2.png``, etc. Seul le nom de la vidéo est raccourci si nécessaire pour conserver le repère temporel.
  Si vous changez d’onglet ou lancez un export, une notification vous indique si l’image a été enregistrée. En cas de succès, le bouton de la notification permet de sélectionner le PNG dans son dossier.

Les touches sont listées sous *Référence des raccourcis clavier*.

----

Espace de travail Puppet (onglet Puppet)
----------------------------------------

L'onglet **Puppet**, ouvert depuis ``Tools`` > ``Workspaces`` > ``Puppet``, est un système d'animation
de marionnettes 2D riggées conçu de zéro : rigs par déformation de maillage, paramètres, mouvements,
physique, expressions, groupes de poses, lip-sync et suivi par webcam,
**sans SDK propriétaire**, **sans** ``live2d-py``, et avec un format de fichier
``.puppet`` entièrement ouvert.

.. note::

   Le tutoriel complet de bout en bout — depuis une installation neuve jusqu'à un flux
   OBS en direct ou un MP4 cuit — se trouve dans ``puppet_guide.md`` à la racine du dépôt
   (avec les miroirs ``puppet_guide.zh-TW.md`` et ``puppet_guide.zh-CN.md``). Cette section
   est la référence ; le guide est le pas-à-pas.

::

   +-----------+----------------------+----------------+
   |  Barre    |                      |  Paramètres    |
   |  outils   |   Canevas GL         |    dock        |
   |           |                      |                |
   +-----------+----------------------+                |
   |               Dock Mouvements                     |
   +---------------------------------------------------+

Les docks de droite partagent une zone à onglets : **Parameters** (un curseur par paramètre), **Expressions** (activer ou désactiver chaque expression), **Pose** (choisir quel membre de chaque pose group est affiché ; un groupe montre son premier membre tant qu'aucun autre n'est choisi) et **Bones** (la hiérarchie des deformers).

Flux de travail de bout en bout
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

1. **Importer un PNG** — ``File`` > ``Import PNG…`` exécute
   ``puppet.auto_mesh.puppet_from_png`` : grille triangulée bornée par l'alpha,
   un drawable, prêt à rendre.
2. **Ajouter un déformateur** — ``Edit`` > ``Add Rotation Deformer`` (ancre + angle) ou
   ``Add Warp Deformer`` (treillis bilinéaire lignes × colonnes ; les sommets
   hors limites traversent sans changement).
3. **Ajouter un paramètre** — ``Edit`` > ``Add Parameter`` ajoute un curseur au dock
   **Parameters** à droite, avec un identifiant nommé automatiquement (``Param1``, ``Param2``, …).
4. **Définir des clés** — faites glisser le curseur vers un extrême, modifiez la forme du déformateur
   par code, appuyez sur **Set key**. Répétez au neutre et à l'extrême
   opposé. L'exécution interpolera désormais les champs du déformateur entre les clés adjacentes
   chaque fois que le curseur bouge. **Set key** ne stocke que les formes des déformateurs :
   **Edit mesh** déplace définitivement les sommets de repos du drawable, donc une
   édition du maillage n'entre pas dans une clé.
5. **Enregistrer** — ``Save As…`` écrit le rig + textures + mouvements + expressions
   + physique dans un seul zip ``.puppet`` que vous pouvez partager ou ouvrir plus tard via
   ``Open Puppet…``.

Essayer un exemple complet
^^^^^^^^^^^^^^^^^^^^^^^^^^

**Imeru** (``../Rigora/examples/puppet/imeru.puppet``). Imeru est la mascotte originale en pied d’Imervue, redessinée dans un style anime moderne avec des cheveux bleu-vert souples, une veste asymétrique cintrée, des manches froncées, un pan latéral superposé et des bottes détaillées. Le modèle de 1024 × 1664 utilise les illustrations transparentes originales de ``../Rigora/examples/puppet/imeru/artwork/``. Des maillages continus du corps et des manches préservent le dessin pendant les mouvements de tête, de cheveux et de bras ; des éléments faciaux distincts assurent les clignements, le regard et la parole. Les paramètres d’entrée standard, huit mouvements, sept expressions et les interactions tête/corps sont conservés. ``py -3 ../Rigora/examples/puppet/imeru/build.py`` reconstruit l’archive à partir de ces ressources. Ouvrez-la via **File > Examples > Imeru** ou **Open Puppet…**.

Le rig comporte tous les paramètres standard Cubism (``ParamAngleX/Y/Z``,
``ParamEyeLOpen/ROpen``, ``ParamBreath``, ``ParamMouthOpenY``, …) plus
``ParamArmLA/LB/RA/RB`` pour les bras, de sorte que chaque pilote d'entrée standard
(webcam, clignement, lip-sync, regard vers le curseur) le pilote sans configuration
par rig. Huit mouvements sont livrés dans le fichier : deux mouvements d'inactivité
en boucle dans le groupe ``Idle``, ``tap_head`` dans ``TapHead`` et ``shy``
dans ``TapBody`` (un clic sur sa tête ou son corps les joue), ainsi que ``greet``,
``wave``, ``surprised`` et ``sleepy`` dans ``Gesture`` ; sept expressions les
accompagnent (smile, happy, surprised, sad, angry, blush, sleepy).

Ouvrez l'onglet Puppet, cliquez sur **Open Puppet…**, pointez vers
``imeru.puppet`` — la figure apparaît centrée. Faites glisser n'importe quel curseur
de paramètre pour piloter une articulation, ou cliquez sur l'un des mouvements dans le dock
Mouvements — un simple clic associe le mouvement et démarre immédiatement la lecture.

**Exécuter l'exemple fourni, étape par étape :**

1. Lancez Imervue. Depuis les sources : ``python -m Imervue``. Depuis la
   build empaquetée : exécutez l'exécutable / bundle d'application ``Imervue``. Le
   répertoire ``examples/`` est intégré aux builds Nuitka et PyInstaller ; une
   installation pip / wheel ne l'inclut pas (depuis une copie des sources, les rigs
   se trouvent dans ``../Rigora/examples/puppet/``).
2. Choisissez ``Tools`` > ``Workspaces`` > ``Puppet``.
3. **File > Examples > Imeru** (ou la liste déroulante
   **Examples ▾** de la barre d'outils). Le rig se charge centré et
   le dock des paramètres se remplit de ses curseurs.
4. Dans le dock **Motions** en bas, simple-clic sur n'importe quelle entrée de mouvement
   (``idle_look``, ``wave``, ``tap_head`` …).
   La lecture démarre immédiatement ; un nouveau clic la relance, le bouton **Stop**
   du dock arrête la lecture, et choisir un autre mouvement fait un fondu enchaîné vers lui.
5. Basculez les interrupteurs d'entrée en direct sur la barre d'outils pour piloter le rig
   depuis vos propres entrées — **Drag-track head** pour tourner la tête et les yeux
   vers le curseur quand il se déplace sur le canevas,
   **Auto-blink** pour le clignement cyclique des yeux, **Auto idle** + **Idle
   motions** pour la respiration + les clips Idle aléatoires, **Mic lip-sync** pour
   l'ouverture de la bouche depuis le RMS du microphone, **Webcam tracking** pour la
   tête + yeux + bouche complets depuis MediaPipe FaceLandmarker.
6. **Reset to rest** sur la barre d'outils arrête tous les mouvements, désactive
   tous les pilotes en direct, efface les expressions / surcharges de pose, et ramène
   chaque paramètre à sa valeur par défaut — l'action canonique de "recommencer".
7. Pour ouvrir un autre rig plus tard : **File > Open Puppet…** choisit n'importe quel
   zip ``.puppet`` sur disque ; **File > Examples ▾** reste lié à la liste fournie.

Format de fichier ``.puppet`` (v1)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Un fichier ``.puppet`` est une archive zip :

::

   imeru.puppet
   ├── puppet.json              # required — manifest, drawables, deformers, parameters
   ├── textures/
   │   ├── face.png             # referenced by drawables[].texture
   │   └── body.png
   ├── motions/                 # optional
   │   ├── idle.json
   │   └── wave.json
   ├── expressions/             # optional
   │   └── smile.json
   └── physics.json             # optional

Exemple de ``puppet.json`` de premier niveau ::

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

La spécification complète (drawables, déformateurs, paramètres, mouvements, expressions,
pose, physique) se trouve dans `Rigora FORMAT.md <https://github.com/Jeffrey-Tool-Projects/Rigora/blob/main/rigora/puppet/FORMAT.md>`_ du dépôt. JSON +
PNG uniquement — aucun binaire propriétaire, entièrement diffable via git.

Le format est ouvert et vérifiable par machine :

- Un ``.puppet`` enregistré commence par une entrée ``mimetype`` non compressée contenant
  ``application/vnd.imervue.puppet+zip``, si bien qu'un programme peut le reconnaître dès
  ses premiers octets, et chaque fichier JSON nomme son JSON Schema dans ``$schema``.
- Quatre JSON Schemas (draft 2020-12) — ``puppet``, ``motion``, ``expression``
  et ``physics`` — sont publiés dans ``docs/schemas/`` ; les éditeurs qui suivent
  ``$schema`` vérifient un fichier au fil de la saisie.
- ``python -m Imervue.cli puppet-validate ../Rigora/examples/puppet/imeru.puppet`` (MCP
  ``puppet_validate``) vérifie un fichier par rapport aux schémas, aux règles du chargeur
  et aux vérifications du rig ; ``puppet-schema`` (MCP ``puppet_schema``) affiche un schéma.
- ``docs/examples/read_puppet.py`` lit un ``.puppet`` avec la seule bibliothèque standard
  de Python, comme référence pour d'autres programmes ; la spécification et les
  schémas sont sous licence MIT, si bien que n'importe quel programme peut lire ou écrire le format.
- Un fichier d'une version de format plus récente est refusé avec la version qu'il utilise,
  de sorte qu'un Imervue plus ancien invite à se mettre à jour au lieu de le lire de travers.

Référence de la barre d'outils
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

La barre d'outils porte **Examples ▾**, les six bascules en direct, **Edit mesh**,
**Record…** et **Reset to rest**. Toutes les autres entrées ci-dessous sont des éléments
du menu **File**, **Edit**, **Live**, **Output** ou **Tools** ; ces menus contiennent
aussi les entrées de la barre d'outils.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Action
     - Rôle
   * - Open Puppet… / Examples ▾
     - Charger un ``.puppet`` depuis le disque (menu **File**), ou choisir l'un des
       rigs fournis dans ``../Rigora/examples/puppet/`` depuis **Examples ▾** (le bouton de la
       barre d'outils, aussi dans **File**)
   * - Import PNG… / Import PSD… / Import Cubism…
     - Créer un maillage automatique pour un PNG, séparer un PSD par calques, ou échantillonner
       et reconstruire un rig Cubism. Le sélecteur Cubism accepte à la fois ``.moc3`` et
       ``.model3.json`` ; sans rig ouvert, l'un comme l'autre exécute la conversion
       complète ``.moc3 → .puppet`` (Cubism Native SDK fourni par l'utilisateur).
       Choisir ``.model3.json`` alors qu'un rig est chargé fusionne plutôt ses
       métadonnées JSON-only (mouvements / expressions / physique) sur le document actif.
   * - Recent
     - Rouvre rapidement une marionnette ouverte récemment
   * - Save As…
     - Écrit le rig actuel sous forme de zip ``.puppet``
   * - Add Rotation Deformer / Add Warp Deformer / Add Parameter
     - Construit le rig depuis le menu **Edit**
   * - Drag-track head
     - La tête et les yeux se tournent vers le curseur quand il se déplace sur le
       canevas : décalage du curseur → ``ParamAngleX`` / ``ParamAngleY`` +
       ``ParamEyeBallX`` / ``ParamEyeBallY``
   * - Auto-blink
     - Cycle cosinusoïdal fermeture→ouverture sur ``ParamEyeLOpen`` / ``ParamEyeROpen``
       toutes les ~4,5 s (le chemin d'écriture forcée contourne le saut "no-change" du canevas
       afin que les pilotes concurrents ne puissent pas bloquer le clignement)
   * - Mic lip-sync
     - RMS du microphone → ``ParamMouthOpenY`` (nécessite ``sounddevice``)
   * - Lip-sync from Audio File…
     - Menu **Live** : transforme un WAV (PCM 8, 16 ou 32 bits) en un mouvement
       nommé ``lipsync_<file>`` qui ouvre ``ParamMouthOpenY`` selon le volume,
       30 fois par seconde (les images clés qui n'apportent rien sont supprimées),
       et lit le WAV comme son du mouvement ; il remplace un mouvement du même nom
       et est sélectionné dans le dock Mouvements. Ne nécessite aucune dépendance
       optionnelle
   * - Webcam tracking
     - MediaPipe Tasks API FaceLandmarker → lacet / tangage / roulis de la tête +
       yeux + bouche (nécessite ``opencv-python`` + ``mediapipe`` ;
       ouvre une boîte de dialogue d'aperçu en direct avec les points clés détectés)
   * - Auto idle / Idle motions
     - Cycle de respiration + dérive sur les paramètres standard, plus un cycleur
       aléatoire optionnel parmi les mouvements du groupe Idle
   * - Edit mesh
     - Cliquer-glisser sur les sommets du canevas pour affiner le maillage
   * - Record motion
     - Menu **Output** uniquement : capture les changements de paramètres dans un nouveau
       ``Motion`` et l'ajoute au document — cuisson à partir d'une prise, sans création
       manuelle d'images clés
   * - Capture frame… / Record… / Export all motions…
     - Enregistrer un PNG, basculer un enregistrement GIF / WebM / MP4, ou
       rendre par lots chaque mouvement du rig dans son propre fichier (le tout via
       le même chemin de rendu hors écran "personnage seul" utilisé pour le streaming).
       Une image capturée garde la taille propre du rig (côté long d'au plus
       4096 px) sur fond transparent ; un enregistrement ou un export par lots
       fait tenir le personnage dans 1080 px sur fond blanc, car les images
       GIF / WebM / MP4 n'ont pas d'alpha
   * - Output > Virtual camera / NDI output
     - Surfaces de streaming en direct — voir *Streaming en direct vers OBS* ci-dessous
   * - Reset to rest
     - Arrête net le lecteur de mouvement, désactive tous les pilotes en direct,
       efface les expressions / groupes de pose, restaure les paramètres par défaut
   * - Fit to Window
     - Menu **Tools** : recentre et redimensionne la marionnette dans le canevas
   * - Repair Rig
     - Menu **Tools** : dans chaque drawable, supprime les triangles cassés et
       d'aire nulle, fusionne les sommets en double qui partagent la même position
       et le même UV (une couture de texture reste séparée), retire les sommets
       qu'aucun triangle n'utilise — les poids d'os et les vertex morphs suivent
       les sommets conservés — et fait en sorte que les poids d'os de chaque
       sommet totalisent 1 ; la barre d'état indique ce qui a changé

Enregistrer ses propres mouvements
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Pour capturer une prise personnalisée plutôt que de créer les images clés à la main :

1. Basculez **Output > Record motion** — une boîte de dialogue de nom apparaît.
2. Pendant l'enregistrement, faites glisser des curseurs, activez **Webcam tracking**, laissez la physique
   tourner, n'importe quoi qui écrive des valeurs de paramètres.
3. Désactivez **Record motion** — l'enregistreur cuit le flux capturé à 30 Hz dans un
   ``Motion`` avec une piste à segments linéaires par paramètre ayant effectivement bougé
   (les paramètres restés constants sont supprimés). Le nouveau mouvement apparaît immédiatement
   dans le dock **Motions** en bas, prêt à être joué / mis en boucle / enregistré.

Les mouvements personnalisés enregistrés ainsi font des allers-retours via le même fichier JSON
``motions/<name>.json`` que ceux créés à la main.

**Edit > Edit motion…** ouvre la timeline du mouvement que tient le lecteur :
faites glisser une clé ou une poignée de Bézier, remodelez la piste choisie selon
un easing nommé avec **Ease** et **Apply to Track** (31 courbes ; elastic et
bounce deviennent 16 clés linéaires par segment), ou allégez une prise à 30 Hz
avec **Simplify Keys**, qui supprime toute clé située à moins de la tolérance
(un pourcentage de la plage de chaque paramètre) de la droite passant par ses
voisines.

Streaming en direct vers OBS
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Deux chemins de sortie, les deux rendent la marionnette seule (pas de fond en damier,
pas de chrome d'éditeur) dans un framebuffer hors écran avant de la passer à la surface
de streaming. Le côté le plus long de la sortie est plafonné à 1080 px afin que les
canevas natifs Cubism (souvent hauts de 3000 à 8000 px) ne soient pas rejetés par les
pilotes de caméra virtuelle DirectShow.

**A. Caméra virtuelle** — apparaît comme une webcam dans la liste de sources *Video
Capture Device* d'OBS. ``pip install pyvirtualcam`` plus le pilote de la plateforme :
OBS Studio 26+ embarque le pilote *OBS Virtual Camera* sur Windows / macOS (cliquez
sur *Start Virtual Camera* dans OBS une fois pour l'enregistrer) ; Linux utilise
``v4l2loopback-dkms`` +
``modprobe v4l2loopback exclusive_caps=1 card_label="Imervue"``.
La bascule de menu **Output > Virtual camera** ouvre le flux.

DirectShow / AVFoundation / v4l2loopback sont uniquement RGB — pas de canal alpha —
donc Imervue remplit la zone hors du personnage avec
**magenta #FF00FF** comme clé chromatique. Retirez-la dans OBS via le
filtre Color Key :

1. Clic droit sur la source Video Capture Device > **Filters**
2. **Effect Filters > + > Color Key**
3. Définissez **Key Color Type** = ``Custom Color``,
   **Custom Color** = HEX ``FF00FF``,
   **Similarity** = ``80–300``,
   **Smoothness** = ``30–50``

Le filtre adhère à la source, donc la clé chromatique se réapplique automatiquement
chaque fois que la caméra virtuelle reprend.

**B. Sortie NDI** — diffusion LAN de moins de 50 ms transportant le RGBA, afin
qu'OBS / vMix composent directement par-dessus leurs propres scènes sans passe
de chroma key. ``pip install ndi-python`` + le runtime
`NDI Tools <https://ndi.video/tools/>`_ + le plugin
`obs-ndi <https://github.com/obs-ndi/obs-ndi/releases>`_.
La bascule de menu **Output > NDI output** diffuse la source (nom par défaut
*Imervue Puppet*).

``ndi-python`` ne fournit qu'une distribution source ; pip la construit
depuis du C++ au moment de l'installation. Les utilisateurs Windows ont besoin de
Visual Studio Build Tools 2022 (avec la charge de travail C++), CMake dans le PATH,
et du NDI SDK depuis <https://ndi.video/for-developers/ndi-sdk/> installé à
l'emplacement par défaut, avec la variable d'environnement ``NDI_SDK_DIR`` pointant vers lui.

Voir ``puppet_guide.md`` § 1.2 pour la marche à suivre complète plus la liste de
dépannage (caméra affichée en magenta, échec cmake de ndi-python, étirement de la
caméra virtuelle, etc.).

Dépendances optionnelles
^^^^^^^^^^^^^^^^^^^^^^^^^

* ``sounddevice`` — capture du microphone pour le lip-sync
* ``opencv-python`` + ``mediapipe`` — suivi facial par webcam
* ``imageio-ffmpeg`` — enregistrement MP4 / WebM (déjà livré pour
  la vidéo de diaporama)
* ``pyvirtualcam`` — sortie caméra virtuelle (voir *Streaming en direct vers OBS*)
* ``ndi-python`` — sortie NDI (voir *Streaming en direct vers OBS*)
* DLL du Cubism Native SDK fournie par l'utilisateur — conversion
  ``.moc3 → .puppet`` (la Free Material License de Live2D interdit la
  redistribution ; les utilisateurs déposent le SDK sous ``<cwd>/sdk/`` ou définissent
  la variable d'environnement ``CUBISM_CORE_DLL``)

L'onglet Puppet se dégrade gracieusement lorsqu'un paquet Python est absent — la
bascule correspondante reste désactivée et l'installateur de dépendances s'ouvre en
proposant de l'installer ; une fois le paquet installé, la bascule se réactive. Un
indice textuel n'apparaît que lorsque le paquet est présent mais que le périphérique
ou le pilote échoue. ``File > Install dependencies…`` installe par lot
chaque paquet Python optionnel en une seule fois.

----

Espace de travail Desktop Pet (onglet Desktop Pet)
--------------------------------------------------

Ouvert depuis ``Tools`` > ``Workspaces`` > ``Desktop Pet``, le **Desktop Pet** place n'importe quel personnage
``.puppet`` sur votre bureau sous forme de superposition sans cadre
et transparente. L'onglet lui-même est un panneau de contrôle ; le
personnage proprement dit est une fenêtre de premier niveau distincte
qui partage l'intégralité du runtime Puppet (mouvements, expressions,
physique, pilotes d'inactivité, entrée micro / webcam). Le pet peut
réagir aux clics, lancer des animations pilotées par minuterie,
suivre votre curseur, se masquer pendant qu'une autre application
est en plein écran, et prononcer des répliques personnalisées que
vous écrivez dans un fichier JSON.

Démarrage rapide
^^^^^^^^^^^^^^^^^

1. Choisissez ``Tools`` > ``Workspaces`` > ``Desktop Pet``.
2. Cliquez sur **Load bundled Imeru** pour utiliser le
   personnage inclus, ou sur **Open Puppet…** pour choisir votre
   propre fichier ``.puppet``.
3. La superposition apparaît sur votre bureau et la case **Show pet
   on desktop** est cochée automatiquement. (Si vous voulez masquer
   le pet sans fermer Imervue, décochez la case ou utilisez l'icône
   de la barre d'état système.)
4. Glissez le personnage à l'endroit voulu. Relâchez près d'un bord
   d'écran pour l'accrocher à ras de celui-ci.
5. Choisissez les **Live drivers** voulus — respiration
   d'inactivité, clignement, suivi du curseur, lip-sync micro,
   suivi webcam — depuis l'onglet de l'espace de travail ou depuis
   le menu contextuel du pet.

Tout ce que vous réglez survit au prochain lancement, donc l'étape
5 est une décision unique par rig / persona.

Charger un rig
^^^^^^^^^^^^^^

L'onglet expose trois chemins de chargement :

* **Open Puppet…** — choisissez n'importe quel fichier ``.puppet``
  sur disque.
* **Load bundled Imeru** — le personnage fourni avec Rigora.
* **Dernier rig** — le rig chargé précédemment se restaure
  automatiquement au démarrage d'Imervue depuis le champ de
  réglages ``last_rig_path`` ; l'onglet Desktop Pet ré-instancie
  la superposition de manière invisible afin que le pet ne soit
  qu'à un clic du même état que celui où vous l'avez laissé.

Un chargement réussi coche automatiquement **Show pet on desktop**
pour que le pet apparaisse immédiatement. Le chemin d'échec laisse
la case telle quelle et écrit l'erreur dans l'étiquette d'état de
l'onglet.

La fenêtre de superposition
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Le personnage vit dans une fenêtre de premier niveau distincte de
la fenêtre principale d'Imervue. La fenêtre est sans cadre, n'a
pas d'entrée dans la barre des tâches et (par défaut) reste
au-dessus de toutes les autres fenêtres.

.. list-table:: Comportements de la fenêtre
   :header-rows: 1
   :widths: 28 72

   * - Comportement
     - Détail
   * - Superposition sans cadre
     - Aucun chrome de fenêtre, aucun bouton réduire / fermer,
       aucune entrée dans la barre des tâches. Le personnage est
       l'intégralité de la surface visible.
   * - Arrière-plan transparent
     - Tout ce que le personnage ne couvre pas est entièrement
       transparent. Le bureau / l'application derrière le pet
       transparaissent pixel par pixel.
   * - Glisser-déplacer
     - Clic gauche maintenu n'importe où sur le corps, glissement,
       relâchement. Le glissement n'est reconnu comme un clic que
       si le curseur s'est déplacé de moins de six pixels — au-delà,
       le geste devient un déplacement et le gestionnaire de clic
       ne se déclenche pas.
   * - Accrochage aux bords
     - Relâchez près d'un bord d'écran (par défaut : à moins de
       24 px) et le pet « se cale » à ras de ce bord. Le seuil est
       configurable de 0 (désactivé) à 200 (très collant).
       L'accrochage s'effectue indépendamment sur chaque axe afin
       qu'un glissement dans un coin l'amarre aux deux bords à la
       fois.
   * - Limitation de débordement
     - Un glissement qui se termine au-delà d'un bord d'écran est
       ramené à l'intérieur. Vous ne pouvez pas abandonner le pet
       hors écran à un endroit où vous ne pourriez plus le saisir.
   * - Mode clic-traversant
     - Lorsqu'il est activé, chaque événement souris traverse le
       pet pour atteindre ce qui se trouve derrière lui. Le
       personnage reste visible mais il ne peut être ni glissé, ni
       cliqué-droit, ni utilisé pour déclencher des mouvements.
       Activez-le quand le pet est purement décoratif.
   * - Verrouiller la position
     - Désactive le glisser-déplacer sans affecter le
       clic-traversant. Utile quand vous avez placé le pet
       exactement où vous le souhaitez et ne voulez pas qu'un
       glissement accidentel le déplace.
   * - Toujours en dessous
     - Bascule le pet de toujours-au-dessus à toujours-en-dessous.
       Le pet se loge derrière toutes les autres fenêtres tel un
       widget de bureau. L'indicateur d'acceptation du focus est
       également désactivé afin que cliquer sur le pet ne le
       remonte pas au premier plan.
   * - Masquage en plein écran
     - Une scrutation d'arrière-plan à 1 Hz observe la fenêtre de
       premier plan sur le moniteur du pet. Lorsque cette fenêtre
       couvre ≥ 99 % de l'écran avec une tolérance par bord ≤ 4 px
       (attrapant à la fois le vrai plein écran et les jeux en
       fenêtré sans bordure), le pet se masque automatiquement.
       À la fin du plein écran, le pet réapparaît à sa position
       précédente. Le détecteur utilise l'API Win32
       ``GetWindowRect`` sous Windows ; sur macOS / Linux il
       devient un no-op silencieux (le pet reste visible).
   * - Mise en pause à l'arrêt
     - Le tick de rendu à ~30 FPS, le tick de script à 1 Hz et la
       scrutation du plein écran (sauf si c'est le plein écran qui
       a masqué le pet) s'arrêtent sur ``hideEvent`` et redémarrent
       au prochain ``showEvent``. Les minuteries des pilotes en
       direct (clignement, idle, mouvements idle, regard)
       continuent de tourner.
   * - Préréglages de taille
     - Petit (200 × 300), moyen (320 × 480), grand (480 × 720).
       Le pet se redimensionne autour de son centre actuel afin
       qu'un changement de taille ne le relocalise pas.
       L'accrochage est rejoué après le redimensionnement.
   * - Curseur d'opacité
     - 10 – 100 %. Agit au niveau fenêtre (via
       ``setWindowOpacity``) afin que tout le pet s'estompe, pas
       seulement la texture. Le plancher minimal de 10 % existe
       pour que vous puissiez toujours voir et saisir le pet —
       complètement invisible vous le ferait perdre.
   * - Mémoire de position
     - Le ``(x, y)`` post-accrochage après chaque relâchement est
       persisté, avec le moniteur sur lequel il se trouve. Au
       prochain lancement, le pet revient à cette position, bridée
       à l'intérieur de ce moniteur. Si le moniteur a disparu
       (vous l'avez débranché depuis le dernier lancement), le pet
       va sur le premier écran, sa position enregistrée y étant
       bridée. Le coin inférieur droit ne sert que si aucune
       position n'a jamais été enregistrée.

Modèle d'interaction
^^^^^^^^^^^^^^^^^^^^^

Le pet répond à la souris via trois canaux indépendants.

**Clic gauche sur le corps**

La position du clic est reconvertie en coordonnées de canevas
puppet (en annulant le pan / zoom du canevas) et passe par le
pipeline ``hit_test`` existant. Le résultat dicte le comportement
comme suit :

#. Si une ``HitArea`` couvre le drawable cliqué ET que cette zone
   a un mouvement attaché, le mouvement se joue.
#. Qu'un mouvement ait été joué ou non, le pet peut afficher une
   bulle de dialogue — voir la section *Script du pet* pour la
   priorité de sélection des répliques.
#. Si aucune zone cliquable ne couvre le clic, le pet se rabat sur
   une salutation (depuis la liste ``greetings`` du script ou la
   liste de repli intégrée).

Un geste de glisser-déplacer supprime le gestionnaire de clic, donc
déplacer le pet n'affiche pas de bulle de dialogue. Appuyer joue un
mouvement du groupe ``Drag`` du rig et relâcher après un glissement
en joue un de son groupe ``Land``, lorsque le rig possède ces
groupes.

**Clic droit n'importe où sur le corps**

Ouvre un menu contextuel avec la structure suivante :

* **Hide pet** — action de haut niveau qui ferme la superposition.
* Sous-menu **Live drivers** — sept bascules à cocher (Auto idle,
  Idle motions, Auto-blink, Drag-track head, Mouse gaze, Mic
  lip-sync, Webcam tracking). L'état coché reflète l'état des
  pilotes en direct, donc le menu indique ce qui tourne actuellement.
* Sous-menu **Play motion** — peuplé depuis la liste
  ``document.motions`` du rig actif. Sélectionner une entrée joue
  ce mouvement ; il ne prononce aucune réplique ``motion_lines``
  (celles-ci ne répondent qu'à un clic sur une zone cliquable).
* Sous-menu **Apply expression** — peuplé depuis
  ``document.expressions`` du rig. Chaque entrée est cochée tant
  que son expression est active ; en sélectionner une ajoute la
  superposition de paramètres de l'expression, la sélectionner à
  nouveau la retire.
* Sous-menu **Pose** — un sous-menu par pose group du rig (intitulé
  du nom affiché du groupe, sinon de son id) qui liste les membres du
  groupe ; le membre affiché est coché, et en sélectionner un autre
  l'affiche à sa place. Désactivé lorsque le rig n'a aucun pose group.
* Cinq bascules à cocher de haut niveau : **Lock position**,
  **Click-through**, **Always on bottom**, **Hide on fullscreen**,
  **Speech bubble** — accès rapide aux mêmes bascules de l'onglet
  espace de travail.
* Sous-menu **Size** — Small / Medium / Large ; le préréglage
  courant est coché.

Les sous-menus mouvement / expression sont désactivés lorsqu'aucun
rig n'est chargé.

**Icône de barre d'état système**

Une icône de barre d'état (instanciée uniquement sur les
plateformes signalant la prise en charge de la barre d'état)
fournit une quatrième surface pour les actions les plus courantes :

* Clic gauche bascule la visibilité du pet.
* Clic droit ouvre un menu avec **Show pet** (à cocher),
  **Click-through**, **Open puppet…**, **Hide pet**.
* Les éléments à cocher Show / Click-through reflètent l'état de
  l'espace de travail via ``sync_visibility`` /
  ``sync_click_through``, donc ils restent synchronisés quel que
  soit l'endroit où l'utilisateur bascule l'interrupteur
  correspondant.

Pilotes en direct
^^^^^^^^^^^^^^^^^

Chaque pilote en direct est créé paresseusement à la première
activation, donc un pet dormant ne paie aucun coût de minuterie /
thread pour les pilotes que vous n'allumez jamais. L'état de chaque
pilote est persisté ; activer, fermer Imervue puis relancer restaure
le rig avec les mêmes pilotes en marche. La superposition elle-même
n'apparaît au lancement que si **Show the pet when Imervue starts**
est coché dans le groupe Window de l'onglet.

.. list-table::
   :header-rows: 1
   :widths: 22 50 28

   * - Pilote
     - Ce qu'il fait
     - Dépendance optionnelle
   * - **Auto idle**
     - Respiration + dérive subtile sur les paramètres standard
       (``ParamBreath`` etc.) afin que le personnage paraisse
       vivant quand rien d'autre ne l'anime.
     - aucune
   * - **Idle motions**
     - Choisit aléatoirement un mouvement du groupe ``Idle`` du
       rig et le joue — un tout de suite à l'activation, puis
       toutes les quelques secondes. S'efface pendant qu'un
       mouvement hors Idle se joue.
     - aucune
   * - **Auto-blink**
     - Ferme et rouvre les yeux selon une courbe cosinus douce
       toutes les ~4,5 s. Le pilote force l'écriture du paramètre
       afin que les autres pilotes qui touchent aux valeurs
       d'ouverture des yeux ne suppriment pas le clignement.
     - aucune
   * - **Drag-track head**
     - La tête + les yeux tournent vers le curseur pendant qu'il
       se déplace sur le pet. Pilote
       ``ParamAngleX`` / ``ParamAngleY`` / ``ParamEyeBallX`` /
       ``ParamEyeBallY``.
     - aucune
   * - **Mouse gaze**
     - Les yeux et la tête suivent le curseur n'importe où à
       l'écran, par rapport au centre du pet (les yeux mènent).
       Pilote les mêmes quatre paramètres.
     - aucune
   * - **Mic lip-sync**
     - L'amplitude RMS du micro pilote ``ParamMouthOpenY``. La
       bouche s'ouvre proportionnellement au volume de votre voix,
       si bien que le personnage semble parler quand vous parlez.
     - ``sounddevice``
   * - **Webcam tracking**
     - MediaPipe FaceLandmarker lit votre webcam à ~30 FPS et
       pilote la pose de la tête + l'ouverture des yeux + les
       paramètres d'ouverture de la bouche. Aucune fenêtre
       d'aperçu ne s'ouvre pour le pet (l'aperçu de la caméra
       appartient à l'onglet Puppet).
     - ``opencv-python`` + ``mediapipe``

Les deux pilotes à dépendance optionnelle se dégradent gracieusement :
si le paquet requis n'est pas installé, basculer la case la fait
rebondir à l'état désactivé et l'étiquette d'état de l'espace de
travail affiche un indice « install sounddevice » / « install
opencv-python + mediapipe ».

Script du pet — voix personnalisée et événements planifiés
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

La bulle de dialogue du pet puise dans un fichier JSON que vous
pouvez écrire et charger depuis le groupe **Pet script** de
l'onglet. Le script régit cinq choses :

* **Greetings** — répliques par défaut au clic quand rien de plus
  spécifique ne correspond.
* **Time-of-day greetings** — salutations selon la tranche de
  l'horloge locale (``morning`` 05–11 h, ``afternoon`` 12–17 h,
  ``evening`` 18–21 h, ``night`` 22–04 h), utilisées avant les
  salutations simples ; une tranche sans répliques se rabat sur
  celles-ci.
* **Hit-area responses** — paniers de répliques par ``HitArea.id``.
* **Motion lines** — paniers de répliques par nom de mouvement,
  prononcés quand un clic sur une zone cliquable joue ce mouvement
  (pas quand un mouvement est lancé depuis le menu contextuel).
* **Scheduled chimes** — répliques pilotées par minuterie qui se
  déclenchent toutes les ``every_seconds`` de temps horloge
  monotone.

Schéma (versionné — les futurs champs sont compatibles ascendants) :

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

Règles de chargement :

* Les listes sont échantillonnées en tourniquet par panier afin
  que l'utilisateur ne voie pas deux fois la même réplique d'affilée.
* Les clés de niveau supérieur inconnues sont ignorées (compatibilité
  ascendante — un futur fichier v2 se charge encore sur un runtime
  v1).
* Les entrées de liste invalides (mauvais type, entrées planifiées
  malformées, ``every_seconds`` nul / négatif) sont ignorées — une
  ligne défectueuse ne fait pas échouer tout le chargement. Seul
  un JSON franchement non analysable lève une erreur et fait
  remonter le chemin dans l'étiquette d'état.
* La cascade zone cliquable / mouvement / salutation est en
  couches : un clic gauche consulte ``hit_responses[area.id]``
  d'abord, puis ``motion_lines[area.motion]``, puis
  ``time_of_day_greetings``, puis ``greetings``, puis le jeu de
  salutations par défaut intégré comme plancher.
* Le suivi du temps utilise ``time.monotonic`` afin que mettre le
  portable en veille ou faire bondir l'horloge système ne puisse
  pas déclencher en rafale des événements en file.

**Reset to default** abandonne le script utilisateur et revient au
jeu de salutations intégré ; le chemin de script persisté est
effacé afin que le prochain lancement ne le recharge pas.

Un exemple fonctionnel se trouve à
``../Rigora/examples/desktop_pet/imeru.petscript.json`` — six
salutations, une réplique pour chaque moment de la journée, deux
paniers de zones cliquables (``Head`` / ``Body``), des répliques
pour cinq mouvements (wave / greet / surprised / sleepy / shy) et
un rappel d'étirement de 30 minutes. Les noms des paniers sont
ceux des zones cliquables d'Imeru, donc sa tête et son corps
répondent aux clics ; un rig dont les zones cliquables portent les
noms de Cubism (``HitAreaHead`` / ``HitAreaBody``) a besoin de
paniers sous ces noms-là.

Persistance
^^^^^^^^^^^

Tout l'état Desktop Pet fait des allers-retours via
``user_setting_dict["desktop_pet"]`` (un emplacement du fichier
de réglages utilisateur standard d'Imervue). Chaque champ a une
valeur par défaut + un bridage de plage au chargement afin qu'un
fichier de réglages corrompu ne puisse pas faire planter le
démarrage.

.. list-table:: Champs persistés
   :header-rows: 1
   :widths: 28 18 54

   * - Champ
     - Défaut
     - Notes
   * - ``last_rig_path``
     - ``""``
     - Restauré automatiquement au lancement si le fichier existe
       encore.
   * - ``script_path``
     - ``""``
     - Restauré automatiquement au lancement si le script s'analyse
       encore ; un script illisible revient silencieusement aux
       valeurs par défaut.
   * - ``position``
     - ``[-1, -1]``
     - ``(x, y)`` en coordonnées écran du dernier relâchement de
       glissement. ``-1, -1`` (jamais enregistré) signifie
       « utiliser le coin inférieur droit ». Quand le moniteur
       enregistré a disparu, la position est bridée dans le
       premier écran.
   * - ``size_preset``
     - ``"medium"``
     - L'une de ``small`` / ``medium`` / ``large``.
   * - ``opacity``
     - ``1.0``
     - Les valeurs hors plage sont bridées à ``[0.1, 1.0]`` ;
       seule une valeur non numérique revient au défaut.
   * - ``click_through``
     - ``false``
     -
   * - ``anchor_locked``
     - ``false``
     -
   * - ``always_on_bottom``
     - ``false``
     - Mutuellement exclusif avec toujours-au-dessus.
   * - ``hide_on_fullscreen``
     - ``true``
     - Mettez ``false`` pour garder le pet visible pendant le
       plein écran.
   * - ``snap_threshold``
     - ``24``
     - Bridé à ``[0, 200]`` px.
   * - ``drivers``
     - ``auto_idle``, ``idle_motion``, ``auto_blink``
       ``true`` ; les autres ``false``
     - Sous-dict indexé par id de pilote (``auto_idle``,
       ``idle_motion``, ``auto_blink``, ``drag_track``,
       ``mouse_gaze``, ``mic_lipsync``, ``webcam_tracking``).
       Les clés inconnues font un aller-retour intactes pour la
       compatibilité ascendante.
   * - ``show_on_launch``
     - ``false``
     - Réglé par **Show the pet when Imervue starts** dans le
       groupe Window de l'onglet. Le rig et les pilotes sont
       restaurés au lancement dans tous les cas ; la superposition
       n'apparaît que si ce réglage est activé.
   * - ``speech_enabled``
     - ``true``
     - Quand c'est faux, la bulle de dialogue ne s'affiche jamais.
   * - ``hotkeys_enabled``
     - ``false``
     - Réglé par **Enable global hotkeys (needs pynput)** dans le
       groupe Global hotkeys de l'onglet.
   * - ``hotkeys``
     - ``{}``
     - Remplacements ``{action: key}`` des valeurs par défaut
       ``ctrl+shift+p`` (afficher / masquer), ``ctrl+shift+l``
       (verrouiller), ``ctrl+shift+t`` (clic traversant) et
       ``ctrl+shift+space`` (parler maintenant), réglés par les
       champs de touche du groupe Global hotkeys. Une touche déjà
       utilisée par une autre action y est refusée ; les touches
       enregistrées que deux actions partagent sont indiquées dans
       la ligne d'état à l'ouverture de l'onglet.

La fusion du dict de réglages se fait sur un niveau de
profondeur : des fichiers de réglages plus anciens auxquels
manquent des clés plus récentes produisent malgré tout un dict
d'état complet au chargement (les valeurs par défaut comblent les
lacunes) ; les clés plus récentes que vous avez sauvegardées
survivent à un retour vers un runtime plus ancien qui ne les
connaît pas.

Créer un nouveau pet
^^^^^^^^^^^^^^^^^^^^^

N'importe quel fichier ``.puppet`` fonctionne comme un personnage
Desktop Pet — l'onglet Desktop Pet est purement un moteur de rendu
+ coquille d'interaction ; la création de rig se fait dans l'onglet
Puppet (voir *Espace de travail Puppet (onglet Puppet)*).

Pour créer votre propre rig de pet :

#. Passez à l'onglet Puppet et importez une œuvre via
   **File > Import PNG…** ou **File > Import PSD…**, ou tirez un
   modèle Cubism via **File > Import Cubism…**.
#. Créez des déformateurs de rotation / warp, des paramètres, des
   mouvements, des expressions et (optionnellement) des zones
   cliquables liées à des parties du corps afin que le gestionnaire
   de clic gauche du Desktop Pet puisse déclencher des mouvements.
#. Enregistrez le rig via **File > Save As…** dans un zip
   ``.puppet``.
#. Revenez à l'onglet Desktop Pet et chargez le nouveau fichier
   via **Open Puppet…**.

Si votre rig définit des entrées ``HitArea``, vous pouvez écrire
des répliques de bulle par zone cliquable dans un
``.petscript.json`` dont les clés ``hit_responses`` correspondent
aux ids de zone.

Plugin d'intégrations
^^^^^^^^^^^^^^^^^^^^^^

Le plugin **Desktop Pet Integrations** (``Plugins`` > ``Download Plugins``, catégorie
``plugins``, nom ``pet_integrations``) permet au pet de réagir au monde extérieur. Il ajoute
``Plugins`` > ``Desktop Pet Integrations`` avec une entrée par intégration et une entrée
``Settings…`` pour leurs options ; une entrée peut être activée une fois le pet affiché, installe
d'abord le paquet optionnel dont elle a besoin et reste active d'un redémarrage à l'autre. C'est
aussi l'exemple complet d'un plugin qui étend le pet — voir *Écrire des plugins* et
``on_pet_created``.

.. list-table::
   :header-rows: 1
   :widths: 22 56 22

   * - Intégration
     - Ce que fait le pet
     - Prérequis
   * - Réagir aux événements OBS
     - Joue un mouvement du groupe ``Stream``, ``Record`` ou ``Scene`` lorsque la diffusion ou
       l'enregistrement démarre ou s'arrête, ou que la scène change. Réglez l'hôte, le port et le
       mot de passe du serveur WebSocket d'OBS dans ``Settings…``
     - ``obs-websocket-py`` (installé à la première utilisation) ; OBS avec son serveur
       WebSocket activé
   * - Réagir au chat Twitch
     - Rejoint le chat d'une chaîne et joue le groupe de mouvements associé à un mot-clé chaque
       fois qu'un message le contient (insensible à la casse ; lignes ``keyword = Group`` dans
       ``Settings…``). ``=hi`` ne correspond qu'à un message qui vaut exactement « hi »,
       ``!dance*`` à un message qui commence par « !dance », ``/go+al/`` à une expression
       régulière ; la première ligne correspondante l'emporte
     - Un nom de chaîne et un jeton ``oauth:``
   * - Webhook local (127.0.0.1)
     - Écoute sur ``http://127.0.0.1:9876/trigger`` (port dans ``Settings…``) un POST JSON
       ``{"group": "Wave", "speech": "Hi!"}`` — chaque champ peut être omis — envoyé par des
       scripts, un Stream Deck ou des outils d'automatisation. Si un jeton est défini, les
       requêtes doivent envoyer ``Authorization: Bearer <token>`` ; les requêtes provenant
       d'une page web distante sont refusées
     - Rien de plus
   * - Réagir aux notifications Windows
     - Joue le groupe ``Notify`` et prononce le titre de la notification lorsqu'une autre
       application affiche une notification Windows ; les applications listées dans les
       identifiants d'application ignorés sont sautées. Windows demande l'accès aux
       notifications la première fois
     - Windows ; les paquets de notification ``winrt`` (installés à la première utilisation)

Le webhook local et l'API VTube Studio refusent ``Origin: null``, même avec un jeton valide, car une page web isolée dans un bac à sable peut envoyer cette valeur. Les clients natifs sans en-tête ``Origin`` et les pages servies sur localhost restent pris en charge, selon l'authentification configurée. Le navigateur peut aussi envoyer ``null`` pour une page ouverte depuis le disque ; servez ces pages sur localhost.

Un rig ne réagit qu'aux groupes de mouvements qu'il possède ; un groupe manquant ne joue rien.

Dépannage
^^^^^^^^^^

**Le pet apparaît dans un rectangle gris au lieu d'être entièrement
transparent.** L'attribut d'arrière-plan translucide au niveau OS
requiert une surface GL consciente du canal alpha plus les
attributs correspondants sur le widget GL embarqué. Assurez-vous
qu'aucun outil tiers de gestion de fenêtres ne contourne l'attribut
``WA_TranslucentBackground`` sur la fenêtre de superposition
(certains gestionnaires de fenêtres personnalisés sous Linux le
font). Sous Windows / macOS cela devrait « juste fonctionner ».

**« Load bundled Imeru » signale que le fichier est introuvable.** Le fichier du personnage manque dans le
Rigora installé. Réinstallez Rigora.

**Le pet ne parle pas quand on clique.** Trois vérifications :

#. Assurez-vous que la bascule **Speech bubble on click** est
   activée (dans l'onglet ou le menu contextuel).
#. Si vous avez chargé un script personnalisé, vérifiez que le JSON
   s'analyse — l'étiquette d'état de l'onglet affiche l'erreur de
   chargement.
#. Si **Click-through** est activé, le clic va à la fenêtre
   derrière le pet ; désactivez-le dans l'onglet ou le menu de la
   barre d'état. (Avec la parole activée, chaque clic obtient une
   réplique : un rig sans zones cliquables ne joue aucun mouvement,
   mais le clic vous salue quand même.)

**La case du suivi webcam rebondit à l'état désactivé.** Le suivi
webcam a besoin de ``opencv-python`` et ``mediapipe`` installés
dans le même environnement Python que celui dans lequel tourne
Imervue. Installez avec ``pip install opencv-python mediapipe``.
Après installation, cochez à nouveau la case. Le pet n'ouvre
aucune fenêtre d'aperçu ; pour voir ce que la caméra détecte,
activez **Webcam tracking** dans l'onglet Puppet, qui affiche les
points caractéristiques du visage.

**Le pet ne se masque pas automatiquement pendant les applications
plein écran.** Le détecteur de plein écran scrute la fenêtre de
premier plan à 1 Hz. Sous Windows il utilise l'API Win32
``GetWindowRect`` ; sur macOS / Linux il n'a pas d'équivalent
multi-plateforme fiable et devient un no-op silencieux (le pet
reste visible). Pour Windows : assurez-vous que **Hide when other
app is fullscreen** est coché et vérifiez que la fenêtre plein
écran couvre bien ≥ 99 % du même moniteur que celui du pet.

**La position du pet dérive hors écran entre les lancements.** Cela
arrive quand l'écran sur lequel se trouvait le pet n'est plus
connecté au prochain lancement (station d'accueil portable,
second moniteur débranché). Le pet va alors sur le premier écran,
sa position enregistrée y étant bridée — glissez-le où
vous le voulez et la prochaine sauvegarde écrasera la position
obsolète.

----

Fenêtres et système
--------------------

Comment Imervue utilise vos écrans, et comment il s'intègre au système d'exploitation.

Multi-fenêtres
^^^^^^^^^^^^^^^

``File`` > ``New Window`` ouvre une autre fenêtre Imervue indépendante. Chaque fenêtre peut parcourir un dossier différent.

Préréglages de disposition d'espace de travail
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``File`` > ``Window Layouts…`` capture la géométrie courante de la fenêtre, la disposition
des docks / barres d'outils, la séparation arbre / visionneuse et le dossier racine actif sous un nom — puis
vous laisse basculer entre les dispositions enregistrées. Les dispositions des docks des onglets Imervue et Modify sont enregistrées aussi ; l'onglet actif ne l'est
pas. La boîte de dialogue prend en charge Enregistrer l'actuel, Charger, Renommer
et Supprimer. Les espaces de travail sont conservés dans ``user_setting.json`` (sous la clé
``workspaces``) et survivent aux sessions.

.. tip::
   Construisez un espace de travail **Browse** avec un arbre large à côté de la visionneuse, et un
   espace de travail **Focus** distinct avec l'arbre resserré et les docks inutiles
   fermés. Un clic place toute votre fenêtre dans la forme adéquate pour chaque tâche.

Définir comme fond d'écran
^^^^^^^^^^^^^^^^^^^^^^^^^^^

Clic droit en mode Deep Zoom > ``Set as Wallpaper`` pour définir l'image courante comme fond d'écran du bureau.

Pris en charge sur Windows, macOS et Linux (GNOME).

Windows rend le bureau noir, tout en signalant un succès, quand il reçoit un fichier qu'il ne sait pas décoder. Une image qui n'est ni JPEG, ni PNG, ni BMP — RAW d'appareil photo, HEIC, PSD, TGA, WebP et les autres formats qu'ouvre Imervue — ainsi qu'une photo à redresser sont donc transmises sous forme de copie JPEG de ce qu'affiche la visionneuse. La copie est conservée dans ``%LOCALAPPDATA%\Imervue\wallpaper`` (``~/.local/share/imervue/wallpaper`` sous macOS et Linux) ; seule la plus récente est gardée.

Association de fichiers (Windows)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Enregistrez Imervue comme visionneuse d'images dans l'Explorateur Windows :

1. ``File`` > ``File Association`` > ``Register 'Open with Imervue'``
2. Aucun droit administrateur n'est nécessaire : l'enregistrement écrit dans le registre de l'utilisateur courant.
3. Après l'enregistrement, clic droit sur n'importe quelle image dans l'Explorateur pour voir l'option ``Open with Imervue``.

Pour retirer : ``File`` > ``File Association`` > ``Remove file association``.

Langue
^^^^^^

Changez la langue de l'interface depuis ``View`` > ``Language`` :

- Anglais
- Chinois traditionnel (繁體中文)
- Chinois simplifié (简体中文)
- Coréen (한국어)
- Japonais (日本語)

La nouvelle langue s'applique aussitôt à toutes les fenêtres, menus et boîtes de
dialogue ouverts ; aucun redémarrage n'est nécessaire. Chaque entrée porte le nom de sa propre langue (avec son nom dans la langue actuelle entre parenthèses), et la langue utilisée est cochée. Le tout premier lancement démarre dans la langue du système si elle fait partie des cinq intégrées, sinon en anglais.

Les plugins peuvent ajouter leurs propres langues. **Español** est proposé exactement
ainsi : installez le plugin ``spanish_translation`` depuis le téléchargeur de plugins et il
apparaît dans ``View`` > ``Language`` aux côtés des cinq langues intégrées. Un plugin peut aussi
compléter les traductions d'une langue existante ; les clés déjà présentes ne sont jamais
écrasées, un plugin ne peut donc pas casser une chaîne livrée.

----

Système de plugins
-------------------

Imervue prend en charge les plugins pour des fonctionnalités étendues.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Action
     - Emplacement dans le menu
   * - Voir les plugins installés
     - ``Plugins`` > ``Manage Plugins``
   * - Télécharger de nouveaux plugins
     - ``Plugins`` > ``Download Plugins`` — La liste affiche la taille de téléchargement de chaque plugin et ``Update available`` quand une copie installée diffère du dépôt ; après un téléchargement les plugins se rechargent (après confirmation), sans redémarrage.
   * - Ouvrir le dossier des plugins
     - ``Plugins`` > ``Open Plugin Folder``
   * - Recharger les plugins
     - ``Plugins`` > ``Reload Plugins``

``Manage Plugins`` indique aussi ce dont chaque plugin a encore besoin, comme un paquet ou un modèle, et
pourquoi l'un d'eux n'a pas pu être chargé. Décochez-y un plugin pour ne plus le charger sans le
supprimer, puis choisissez ``Reload Plugins`` ou redémarrez. Si plusieurs fenêtres sont ouvertes,
rechargez les plugins dans chacune.

Écrire des plugins
^^^^^^^^^^^^^^^^^^^

Un plugin est un paquet Python placé dans ``plugins/<name>/`` — à côté du paquet ``Imervue``
dans une copie des sources, à côté de l'exécutable dans une version empaquetée (``Plugins`` >
``Open Plugin Folder`` l'ouvre). Son ``__init__.py`` affecte à ``plugin_class`` une sous-classe
de ``Imervue.plugin.plugin_base.ImervuePlugin`` ; un simple fichier ``.py`` dans ``plugins/`` se
charge aussi (sa première sous-classe de ``ImervuePlugin`` est utilisée), mais le téléchargeur
de plugins ne distribue que des paquets. Les attributs de classe ``plugin_name``,
``plugin_version``, ``plugin_description`` et ``plugin_author`` sont facultatifs
(``"Unnamed Plugin"``, ``"0.0.1"`` et des chaînes vides par défaut). Chaque fenêtre principale
crée sa propre instance de chaque plugin et se transmet elle-même, de sorte qu'un hook peut
utiliser ``self.main_window`` et ``self.viewer`` (le ``GPUImageView``). Ne redéfinissez que les
hooks dont vous avez besoin ; chaque appel est encapsulé, si bien qu'une exception est
journalisée sous le nom du plugin au lieu d'arrêter Imervue. Le guide complet, avec des
exemples, est
`PLUGIN_DEV_GUIDE.md <https://github.com/Jeffrey-Tool-Projects/Imervue/blob/main/PLUGIN_DEV_GUIDE.md>`_.
Outre les hooks, un plugin peut fournir à l'export par lots un autre moteur de rendu pour les
recettes de développement en enregistrant un ``BackendProvider`` avec
``Imervue.image.develop_backends.register`` dans ``on_plugin_loaded()`` ; le plugin GPU Develop
en est l'exemple.

Une boîte de dialogue qui applique une transformation d'image sur **OK** peut s'appuyer sur
``Imervue.plugin.tool_dialog.ToolDialogMixin`` pour la rangée de boutons, l'installation des
paquets optionnels, le thread worker et le toast de résultat : elle définit ``output_suffix`` et
les clés du toast, et renvoie la transformation depuis ``_transform()``. Un plugin qui importe du
code du programme principal ajouté après d'anciennes versions indique la version de l'API de
plugins dont il a besoin dans un fichier ``plugin.json`` placé à côté de son ``__init__.py``
(``{"min_api_version": 2}``). ``Plugins`` > ``Download Plugins`` refuse un tel plugin sur un
Imervue trop ancien et conserve toute copie déjà installée, en indiquant la version requise dans
la ligne d'état ; le chargeur de plugins l'ignore sans l'importer et consigne la raison dans le
journal.

.. list-table::
   :header-rows: 1
   :widths: 28 40 32

   * - Hook
     - Appelé quand
     - Arguments / valeur de retour
   * - ``register_languages()`` (méthode de classe)
     - Sur la classe du plugin avant la création de chaque instance (à chaque chargement et à
       chaque ``Reload Plugins``), et au démarrage avant la construction de la fenêtre
       principale lorsque la langue enregistrée n'est pas une langue intégrée ; ce passage au
       démarrage importe tous les plugins et n'exécute rien d'autre
     - Aucun argument. Appelez ici ``language_wrapper.register_language(language_code,
       display_name, word_dict)`` ; un code de langue intégrée est refusé. Une chaîne vide ou
       dont les ``{placeholders}`` diffèrent de ceux de l'anglais est écartée et journalisée
       (le texte intégré s'affiche), et les clés manquantes sont journalisées. Valeur de retour
       ignorée ; une exception est journalisée et le plugin se charge quand même
   * - ``on_plugin_loaded()``
     - Juste après la création de l'instance : pendant la construction de la fenêtre
       principale, et de nouveau après ``Plugins`` > ``Reload Plugins``
     - Aucun argument ; valeur de retour ignorée
   * - ``get_translations()``
     - Juste après ``on_plugin_loaded()``, une fois par chargement
     - Retourne ``{language_code: {key: text}}`` (par défaut ``{}``). Les chaînes sont
       fusionnées dans les tables de langue ; les clés existantes ne sont jamais écrasées et
       les codes de langue inconnus sont ignorés. Une chaîne vide, ou dont les
       ``{placeholders}`` diffèrent de ceux de la chaîne anglaise de cette clé dans les données
       retournées, est écartée ; les problèmes sont journalisés
   * - ``on_build_main_tabs(tabs)``
     - Une fois pendant la construction de la fenêtre principale, après les quatre onglets
       intégrés et avant ``on_build_menu_bar`` ; ``Reload Plugins`` ne le relance pas
     - ``tabs`` : le ``QTabWidget`` principal de la fenêtre ; ajoutez un onglet avec
       ``tabs.addTab(widget, label)``. Valeur de retour ignorée
   * - ``on_build_menu_bar(plugin_menu)``
     - Une fois après la construction du menu partagé ``Plugins``, et de nouveau après
       ``Reload Plugins``
     - ``plugin_menu`` : le ``QMenu`` ``Plugins`` (pas la ``QMenuBar``). Les entrées qu'un
       plugin ajoute ici n'importe où dans la barre de menus sont retirées au rechargement.
       Valeur de retour ignorée  ; avec ``menu_section = "develop"`` (ou une autre section du menu Image, Library ou Tools) il reçoit ce sous-menu à la place
   * - ``on_build_context_menu(menu, viewer)``
     - À chaque construction du menu clic droit de la visionneuse, après les entrées
       intégrées et juste avant son ouverture
     - ``menu`` : le ``QMenu`` contextuel ; ``viewer`` : le ``GPUImageView``. Valeur de
       retour ignorée
   * - ``on_folder_opened(folder_path, image_paths, viewer)``
     - Lorsque l'analyse d'un dossier ouvert se termine
     - ``folder_path`` : le dossier ; ``image_paths`` : toutes les images trouvées par
       l'analyse. Valeur de retour ignorée
   * - ``on_image_loaded(image_path, viewer)``
     - Chaque fois qu'une image s'affiche en pleine taille en deep zoom, quelle que soit la
       façon dont elle a été ouverte, et de nouveau lorsqu'elle est rechargée après une
       modification ; pas pour l'aperçu basse résolution affiché pendant le décodage d'une
       grande image
     - ``image_path`` : le chemin de l'image. Valeur de retour ignorée
   * - ``on_image_switched(image_path, viewer)``
     - Lorsque suivant / précédent (y compris le retour au début ou à la fin de la liste)
       passe à une autre image, dès que son chargement commence ; ``on_image_loaded`` suit
       une fois qu'elle est affichée. Ouvrir une image depuis la grille ou la pellicule ne
       l'appelle pas
     - ``image_path`` : la nouvelle image courante. Valeur de retour ignorée
   * - ``on_image_deleted(deleted_paths, viewer)``
     - Après la suppression douce d'images (placées sur la pile d'annulation) depuis la
       visionneuse — l'image courante ou les vignettes sélectionnées — ou depuis
       l'arborescence des dossiers ; pas pour un fichier que l'arborescence envoie
       directement à la Corbeille parce qu'il ne figure pas dans la liste d'images
     - ``deleted_paths`` : liste des chemins supprimés. Valeur de retour ignorée
   * - ``on_key_press(key, modifiers, viewer)``
     - À chaque appui de touche reçu par la visionneuse, avant ses touches intégrées et les
       raccourcis de Shortcut Settings ; les plugins sont consultés dans l'ordre de
       chargement. Une touche capturée d'abord par un raccourci de menu ou de fenêtre
       n'atteint jamais la visionneuse
     - ``key`` : un code ``Qt.Key`` (int) ; ``modifiers`` : les indicateurs
       ``Qt.KeyboardModifier``. Retournez ``True`` pour consommer la touche — les plugins
       suivants et le traitement par défaut sont ignorés ; retournez ``False`` (par défaut)
       pour la transmettre. Une exception compte comme ``False``
   * - ``on_pet_created(pet)``
     - Lorsque l'onglet Desktop Pet crée la fenêtre du pet, et juste après le chargement du
       plugin (ou l'exécution de ``Reload Plugins``) si le pet existe déjà
     - ``pet`` : la fenêtre du pet. Les plugins utilisent ``play_group(group)``,
       ``speak(line)``, ``speak_notification(line)``, ``speech_on``, ``setting(key, default)``,
       ``persist(**fields)``, ``add_integration(key, controller)`` /
       ``remove_integration(key)`` / ``integration(key)`` et les signaux ``hit_triggered``,
       ``moved`` et ``visibility_changed``. Valeur de retour ignorée
   * - ``on_app_closing(main_window)``
     - Lorsque la dernière fenêtre principale se ferme, après acceptation de l'invite de
       Paint sur les onglets non enregistrés et l'enregistrement des paramètres, juste avant
       le déchargement des plugins ; fermer une autre fenêtre ne l'appelle pas
     - ``main_window`` : la ``ImervueMainWindow`` qui se ferme. Valeur de retour ignorée
   * - ``on_plugin_unloaded()``
     - Lorsque la fenêtre du plugin se ferme (après ``on_app_closing`` pour la dernière
       fenêtre), et avant que ``Reload Plugins`` recharge les plugins ; les plugins sont
       déchargés dans l'ordre inverse de chargement
     - Aucun argument ; valeur de retour ignorée

----

Référence des raccourcis clavier
---------------------------------

``Help`` > ``Keyboard & Mouse Shortcuts`` liste les touches telles qu'elles sont réglées actuellement.
``File`` > ``Keyboard Shortcuts`` permet de les changer : cherchez une action ou une touche, appuyez sur
la nouvelle combinaison, ou choisissez **Clear** pour laisser une action sans touche. Une confirmation est
demandée avant de prendre une touche à une autre action. ``Esc``, ``Enter`` et les touches fléchées ne
peuvent pas être attribuées seules.

Navigation
^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Touche
     - Action
   * - ``Left`` / ``Right``
     - Image précédente / suivante
   * - Touches fléchées
     - Déplacer le cadre de focus d'une vignette à l'autre
   * - ``Ctrl + Shift + Left`` / ``Right``
     - Aller au dossier frère précédent / suivant contenant des images
   * - ``Alt + Left`` / ``Alt + Right``
     - Historique précédent / suivant (style navigateur)
   * - ``Ctrl + G``
     - Aller à l'image par numéro
   * - ``X``
     - Sauter à une image aléatoire
   * - Molette / Pincement
     - Zoomer / dézoomer
   * - Glissement horizontal
     - Image précédente / suivante
   * - Glisser-clic central
     - Panoramique
   * - ``F``
     - Plein écran
   * - ``Shift + Tab``
     - Mode cinéma (masquer toute l'interface)
   * - ``Ctrl + L``
     - Basculer Grille ↔ Liste (détails)
   * - ``Shift + S``
     - Vue divisée (deux images côte à côte)
   * - ``Shift + D`` / ``Ctrl + Shift + D``
     - Lecture double page / RTL (manga)
   * - ``Ctrl + Shift + M``
     - Miroir de l'image courante sur un second écran
   * - ``Esc``
     - Revenir aux vignettes / quitter le plein écran / fermer le mode double page ou liste
   * - ``W``
     - Ajuster à la largeur
   * - ``Shift + W``
     - Ajuster à la hauteur
   * - ``Shift + F``
     - Ajuster à la fenêtre
   * - ``-`` / ``=``
     - Zoom arrière / avant
   * - ``V``
     - Mode lecture : ajuster à la largeur, faire défiler pour lire, passer à l'image suivante à la fin
   * - ``Home``
     - Ajuster l'image entière à la fenêtre (dans la grille : retour en haut)

Édition
^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Touche
     - Action
   * - ``E``
     - Annoter l'image courante dans l'onglet Modify
   * - ``R``
     - Rotation horaire
   * - ``Shift + R``
     - Rotation antihoraire
   * - ``Ctrl + Z``
     - Annuler
   * - ``Ctrl + Shift + Z`` / ``Ctrl + Y``
     - Rétablir
   * - ``Delete``
     - Supprimer l'image

Organisation
^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Touche
     - Action
   * - ``0``
     - Basculer favori
   * - ``1`` -- ``5``
     - Noter (appuyer à nouveau pour effacer)
   * - ``F1`` -- ``F5``
     - Étiquette de couleur : rouge / jaune / vert / bleu / violet (appuyer sur la même touche pour effacer)
   * - ``P``
     - Tri : Sélectionner (à conserver)
   * - ``Shift + X``
     - Tri : Rejeter
   * - ``U``
     - Tri : Retirer le marquage
   * - ``B``
     - Basculer le signet
   * - ``T``
     - Gestionnaire de tags et albums

Outils et superpositions
^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Touche
     - Action
   * - ``Ctrl + F`` / ``/``
     - Recherche approximative avec surlignage des sous-chaînes
   * - ``Ctrl + C``
     - Copier l'image dans le presse-papiers
   * - ``Ctrl + V``
     - Coller depuis le presse-papiers
   * - ``H``
     - Histogramme RGB
   * - ``F8`` / ``Ctrl + F8``
     - Superposition d'infos OSD / HUD de débogage (VRAM, cache, threads)
   * - ``Shift + P``
     - Vue pixel (à partir de 400 % affiche le RGB / HEX sous le curseur ; la grille dès que ≤ 40 000 pixels de l'image sont à l'écran)
   * - ``Shift + M``
     - Faire défiler les modes de couleur (Normal / Niveaux de gris / Inversé / Sépia)
   * - ``L``
     - Loupe : une zone agrandie qui suit le curseur (également sur les vignettes)
   * - ``S``
     - Diaporama
   * - ``Ctrl + Shift + P``
     - Palette de commandes — toutes les actions de menu et les commandes clavier seules (**Keyboard > …**), chacune avec sa touche ; un nom anglais trouve une commande dans toute langue ; sur tous les onglets sauf Paint
   * - ``Alt + M``
     - Rejouer la dernière macro sur la sélection

Images animées
^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Touche
     - Action
   * - ``Space``
     - Lecture / Pause
   * - ``,``
     - Image précédente
   * - ``.``
     - Image suivante
   * - ``[``
     - Ralentir
   * - ``]``
     - Accélérer

Paint
^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Touche
     - Action
   * - ``[`` / ``]``
     - Diminuer / augmenter la taille du pinceau d'environ 15 %, avec l'affichage de la taille sur le canevas
   * - ``Shift + [`` / ``Shift + ]``
     - Diminuer / augmenter la taille du pinceau de 5 px
   * - ``Ctrl + Z``
     - Annuler
   * - ``Ctrl + Shift + Z`` / ``Ctrl + Y``
     - Rétablir
   * - ``Ctrl + X`` / ``Ctrl + C`` / ``Ctrl + V``
     - Couper / copier les pixels sélectionnés du calque actif (tout le calque sans sélection) ; coller le presse-papiers comme nouveau calque, sélectionné, à l'endroit d'où il a été copié
   * - ``Ctrl + A`` / ``Ctrl + D``
     - Tout sélectionner / Désélectionner
   * - ``Ctrl + 0`` / ``Ctrl + 1``
     - Ajuster à la fenêtre / Taille réelle (100 %)
   * - ``X``
     - Permuter les couleurs de premier plan / d'arrière-plan
   * - ``D``
     - Réinitialiser les couleurs en noir / blanc
   * - ``Ctrl + Tab`` / ``Ctrl + Shift + Tab``
     - Onglet Paint suivant / précédent

Les touches des outils sont listées sous *Palette d'outils (bande de gauche)* ; maintenir l'une d'elles (par exemple ``E`` en dessinant) emprunte l'outil jusqu'au relâchement, et un appui bref change d'outil comme d'habitude. Pinceau, Gomme, Flou, Doigt, Densité −, Densité +, Éponge et Tampon de duplication gardent chacun leur taille et leur opacité. ``Settings`` >
``Shortcuts…`` dans l'onglet Paint réassigne les touches des outils, de la taille du pinceau,
des calques, d'annulation / rétablissement, du presse-papiers, de sélection totale, de désélection, d'affichage et des couleurs
(``Ctrl + Y`` reste une seconde touche Rétablir).

Video Edit
^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Touche
     - Action
   * - ``Space``
     - Lecture / pause
   * - ``I`` / ``O``
     - Mark In / Mark Out à la tête de lecture
   * - ``A``
     - Ajouter la plage In–Out comme segment
   * - ``S``
     - Couper le segment sous la tête de lecture
   * - ``T``
     - Ajuster les limites du segment sélectionné
   * - ``D``
     - Dupliquer le segment sélectionné
   * - ``P``
     - Prévisualiser le montage dans l’ordre de sortie
   * - ``Delete``
     - Supprimer le segment sélectionné ; ``Ctrl + Z`` / ``Ctrl + Y`` annulent et rétablissent toute modification de la liste de coupes, et ouvrir une autre vidéo demande confirmation avant d'abandonner les segments créés
   * - ``Left`` / ``Right``
     - Image précédente / suivante
   * - ``Shift + Left`` / ``Shift + Right``
     - Reculer / avancer de 5 secondes
   * - ``Ctrl + G``
     - Atteindre un instant de la vidéo source ou de l’aperçu du montage

Vous pouvez aussi faire un clic droit sur la chronologie et choisir ``Go to Time…``. Saisissez des secondes, par exemple ``62,35``, ou un code temporel comme ``1:02.350``. L’aperçu tient compte des coupes et des changements de vitesse. Vous pouvez dépasser la plage en cours. Si vous indiquez la fin, l’aperçu atteint la dernière milliseconde lisible.

Maintenez la flèche gauche ou droite pour défiler image par image. Ajoutez ``Shift`` pour avancer ou reculer par pas de cinq secondes. Les commandes de montage, d’annulation, de rétablissement et de lecture ou pause s’exécutent une fois par appui. Il en va de même pour la barre d’espace dans l’aperçu.

----

Référence des menus Image, Library et Tools
--------------------------------------------

Survoler une entrée du menu affiche ce qu'elle fait — la première phrase de sa ligne ci-dessous.

Chaque entrée des menus ``Image``, ``Library`` et ``Tools``, sous-menu par sous-menu, dans l'ordre du menu. Beaucoup
ont une section plus détaillée ci-dessus ; cette liste est l'inventaire complet. Les entrées qui
enregistrent un nouveau fichier l'écrivent à côté de la source et ajoutent ``_1``, ``_2`` …
lorsque le nom est déjà pris ; les entrées marquées « enregistré dans la recette » sont des
modifications non destructives des réglages de développement de l'image. Les plugins peuvent
ajouter leurs propres entrées à ces sous-menus.

Sous-menu Develop (Non-Destructive)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Entrée
     - Rôle
   * - ``Before / After Compare``
     - Affiche l'image courante sans et avec sa recette de développement dans une seule vue,
       séparées par un séparateur déplaçable.
   * - ``Develop Presets…``
     - Enregistrez les réglages de la photo actuelle sous un nom. Si le nom existe déjà, Imervue
       demande confirmation avant de remplacer le préréglage. Choisissez Non pour conserver les
       réglages existants. Pour renommer un préréglage, utilisez un nom libre. Le préréglage
       enregistré ou renommé reste sélectionné. Vous pouvez appliquer le préréglage complet à une
       photo ou à la sélection, ou fusionner uniquement ses réglages actifs. Par exemple, la
       fusion d’un préréglage qui agit uniquement sur l’exposition préserve le recadrage de
       chaque photo. Imervue ignore les photos illisibles et enregistre le lot en une seule fois.
       En cas d’échec, vos réglages et votre sélection sont conservés pour une nouvelle
       tentative. Les vignettes et le film fixe reflètent aussi les modifications des copies qui
       partagent les mêmes réglages. La fusion conserve les valeurs non enregistrées des curseurs
       que le préréglage ne modifie pas.
       Les noms et la sélection restent inchangés quand vous changez de langue, même si un nom
       correspond au texte d’un bouton ou d’une invite.

       Si Imervue détecte une modification de la photo ou du préréglage pendant la
       confirmation, ou ne peut pas lire les réglages de la photo, le préréglage reste intact.
       Vérifiez la photo et le préréglage avant de réessayer. Si un préréglage est illisible,
       choisissez-en un autre.
   * - ``Tone Curve``
     - Modifie une courbe RGB principale et des courbes rouge, verte et bleue séparées sur un
       histogramme (cliquez pour ajouter un point, faites-le glisser pour le déplacer, clic droit
       pour le supprimer) ; enregistré dans la recette.
   * - ``Apply .cube LUT``
     - Applique un LUT 3D ou 1D Adobe ``.cube`` à une intensité réglable ; enregistré dans la
       recette, et ``Clear`` le retire.
   * - ``Split Toning``
     - Teinte les ombres et les hautes lumières avec une teinte et une saturation séparées, plus
       un curseur d'équilibre ; enregistré dans la recette.
   * - ``Local Adjustment Masks``
     - Ajoute des masques au pinceau, radiaux et en dégradé linéaire, chacun avec sa propre
       exposition, luminosité, contraste, saturation, température, teinte, hautes lumières,
       ombres et adoucissement ; enregistré dans la recette.
   * - ``Layers``
     - Empile jusqu'à huit calques de superposition texte, image ou LUT avec opacité et fusion
       normale, produit, écran ou incrustation ; enregistré dans la recette.
   * - ``Levels``
     - Règle le point noir, le point blanc et le gamma ; enregistré dans la recette.
   * - ``Channel Mixer``
     - Reconstruit chaque canal de sortie à partir des entrées rouge, verte et bleue pondérées
       plus un décalage, avec un mode monochrome pour la conversion en noir et blanc ;
       enregistré dans la recette.
   * - ``Gradient Map``
     - Fait passer la luminance par un dégradé prédéfini (Mono, Sepia, Cyanotype, Fire, Ocean,
       Magenta–Teal) à une intensité réglable, éventuellement interpolé dans l'espace perceptuel
       OkLCH ; enregistré dans la recette.
   * - ``Film Grain``
     - Ajoute un grain argentique procédural avec des réglages d'intensité, de taille du grain,
       de monochrome et de graine ; enregistré dans la recette.
   * - ``Lens Flare``
     - Ajoute un reflet d'objectif synthétique à une position choisie avec des réglages
       d'intensité, de taille du halo et de couleur ; enregistré dans la recette.
   * - ``Threshold / Posterize``
     - Applique un seuil noir et blanc (0 à 255) et / ou postérise chaque canal à 2 à 64
       niveaux ; enregistré dans la recette.
   * - ``Soft Proof``
     - Prévisualise l'image courante à travers un profil ICC de sortie choisi, en peignant en
       magenta les pixels hors gamut et en les comptant ; rien n'est enregistré.

Effets (enregistrer une copie)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Entrée
     - Rôle
   * - ``Auto Color Balance``
     - Supprime les dominantes de couleur avec la méthode gray-world, white-patch, niveaux
       automatiques (centile) ou Retinex, dosée par un curseur d'intensité, en enregistrant
       ``<name>_balanced.png``.
   * - ``Clarity / Dehaze``
     - Applique les curseurs de contraste local Dehaze, Clarity et Texture, en enregistrant
       ``<name>_local.png``.
   * - ``HSL / Color Mixer``
     - Ajuste séparément la teinte, la saturation et la luminance de huit bandes de couleur (du
       rouge au magenta), en enregistrant ``<name>_hsl.png``.
   * - ``CLAHE (Local Equalize)``
     - Renforce le contraste local par égalisation d'histogramme adaptative à contraste limité
       (limite d'écrêtage et nombre de tuiles) sur la luminance, en enregistrant
       ``<name>_clahe.png``.
   * - ``Flatten Background``
     - Supprime un dégradé d'arrière-plan doux comme la pollution lumineuse ou un éclairage
       inégal (soustraction), ou le vignetage (division), avec un degré réglable, en enregistrant
       ``<name>_flat.png``.
   * - ``Frame & Caption``
     - Ajoute une bordure de passe-partout colorée, une bande inférieure facultative de style
       Polaroid et une légende, en enregistrant ``<name>_framed.png``.
   * - ``Ordered Dither``
     - Réduit chaque canal à 2 à 8 niveaux avec un motif de tramage ordonné de Bayer pour un rendu
       d'impression rétro, en enregistrant ``<name>_dither.png``.
   * - ``Color Map``
     - Recolore la luminance de l'image à travers la palette viridis, magma ou jet, en
       enregistrant ``<name>_colormap.png``.
   * - ``Distort``
     - Fait tourbillonner, pince / bombe ou fait onduler l'image avec une intensité réglable, en
       enregistrant ``<name>_distort.png``.
   * - ``Polar Coordinates``
     - Enroule l'image en disque, ou déroule un disque en bande, avec inversion facultative du
       rayon, en enregistrant ``<name>_polar.png``.
   * - ``Kaleidoscope``
     - Reflète un secteur autour du centre en un motif symétrique avec un nombre de segments et
       une rotation choisis, en enregistrant ``<name>_kaleidoscope.png``.
   * - ``Frosted Glass``
     - Disperse chaque pixel vers une position voisine aléatoire (rayon en pixels, graine
       reproductible) pour un effet de verre texturé, en enregistrant ``<name>_frosted.png``.
   * - ``Pixel Sort``
     - Trie les pixels par luminosité le long des lignes ou des colonnes à l'intérieur d'une bande
       de luminosité basse / haute pour un effet glitch, en enregistrant
       ``<name>_pixelsort.png``.
   * - ``Solarize``
     - Inverse les tons au-dessus d'un seuil pour un effet de solarisation de chambre noire, dosé
       par un curseur de mélange, en enregistrant ``<name>_solarize.png``.
   * - ``Diffuse Glow``
     - Ajoute un halo doux de style Orton avec des réglages de quantité, de rayon et de seuil des
       hautes lumières, en enregistrant ``<name>_glow.png``.
   * - ``Graduated Density``
     - Assombrit un côté du cadre le long d'une ligne droite comme un filtre ND dégradé (angle,
       IL, dureté, décalage, teinte facultative), en enregistrant ``<name>_gradnd.png``.
   * - ``Velvia``
     - Renforce surtout les couleurs ternes, comme la pellicule inversible Velvia, avec des
       curseurs d'intensité et de protection des ombres, en enregistrant ``<name>_velvia.png``.
   * - ``Emboss``
     - Produit un relief éclairé depuis un azimut et une élévation choisis, avec un curseur de
       profondeur et une option niveaux de gris, en enregistrant ``<name>_emboss.png``.
   * - ``Defringe``
     - Désature les franges violettes, vertes ou toutes les franges colorées le long des contours
       à fort contraste, avec des curseurs de quantité et de seuil de contour, en enregistrant
       ``<name>_defringe.png``.
   * - ``Film Negative``
     - Convertit un négatif couleur numérisé en positif, en supprimant le masque orange du film
       (estimé automatiquement), avec un gamma de sortie, en enregistrant
       ``<name>_positive.png``.
   * - ``Filmic Tone Map``
     - Adoucit les hautes lumières avec une courbe filmique Reinhard ou Hable, avec des curseurs
       d'exposition, de point blanc, de contraste et de saturation, en enregistrant
       ``<name>_filmic.png``.
   * - ``Tone Equalizer``
     - Règle l'exposition séparément pour les noirs, les ombres, les tons moyens, les hautes
       lumières et les blancs, avec un lissage pour éviter les halos, en enregistrant
       ``<name>_toneeq.png``.
   * - ``Detail Equalizer``
     - Renforce ou réduit le contraste séparément dans les bandes de détails fins, moyens,
       grossiers et larges, en enregistrant ``<name>_detaileq.png``.
   * - ``Document Binarize``
     - Transforme une photo ou un scan de page en noir sur blanc net grâce au seuillage adaptatif
       de Sauvola (curseurs de taille de fenêtre et de k), en enregistrant ``<name>_bw.png`` à
       côté de la source.
   * - ``Otsu Threshold``
     - Convertit l'image courante en noir et blanc à son seuil global d'Otsu choisi
       automatiquement, avec une option d'inversion, en enregistrant ``<name>_otsu.png``.
   * - ``Meme Caption``
     - Ajoute des légendes de mème classiques en haut et en bas (texte blanc en majuscules avec un
       contour noir, retour à la ligne automatique) à l'image courante, en enregistrant
       ``<name>_meme.png``.

Sous-menu Retouch & Transform
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Entrée
     - Rôle
   * - ``AI Image Upscale``
     - Agrandit un dossier d'images avec Real-ESRGAN (général x4, anime x4 ou x2) ou un
       rééchantillonnage Lanczos, Bicubic ou Nearest ; les modèles IA installent
       ``onnxruntime`` à la demande et sont téléchargés automatiquement à la première
       utilisation (~65 Mo).
   * - ``Noise Reduction / Sharpening``
     - Applique une réduction de bruit préservant les contours (éventuellement sur la luminance
       uniquement) et une accentuation par masque flou avec quantité et rayon, en enregistrant
       dans un fichier choisi ; nécessite OpenCV (``opencv-python``).
   * - ``Healing Brush``
     - Supprime les taches sur lesquelles vous cliquez dans un aperçu (un clic droit supprime une
       tache) par inpainting avec la méthode Telea ou Navier-Stokes, en enregistrant dans un
       fichier choisi ; nécessite OpenCV.
   * - ``Clone Stamp``
     - Copie une zone à bords doux depuis un point source choisi par Maj+clic vers chaque point
       sur lequel vous cliquez dans un aperçu (un clic droit annule), en enregistrant le
       résultat dans un fichier choisi.
   * - ``Frequency Separation``
     - Sépare l'image courante, selon un rayon de flou choisi, en ``<name>_low.png`` (couleur et
       ton) et ``<name>_high.png`` (texture) pour la retouche dans un autre logiciel ;
       recombinez avec basse + (haute - 128).
   * - ``Smart Crop``
     - Suggère des recadrages basés sur la saillance (libre, 1:1, 4:5, 3:2, 16:9) qui placent le
       sujet sur un point de la règle des tiers, et écrit celui choisi dans la recette comme
       recadrage non destructif.
   * - ``Portrait Auto-Retouch``
     - Lisse les zones de teinte chair, supprime les yeux rouges et ajoute une passe
       d'accentuation finale, chacun avec son propre curseur, en enregistrant
       ``<name>_retouched.png``.
   * - ``Face Detection``
     - Détecte les visages dans l'image courante avec la cascade de Haar d'OpenCV et vous permet
       de nommer chacun ; les noms sont enregistrés avec la recette. Nécessite OpenCV 4
       (``opencv-python<5``).
   * - ``Sky / Background``
     - Remplace le ciel par un dégradé, ou supprime l'arrière-plan vers la transparence ou le
       blanc, en enregistrant dans un fichier choisi ; nécessite OpenCV, et utilise ``rembg``
       pour le détourage de l'arrière-plan lorsqu'il est installé.
   * - ``Crop / Straighten``
     - Fait pivoter jusqu'à ±15° (en rognant les coins vides) et recadre par coordonnées
       normalisées ou par un préréglage de rapport d'aspect, en enregistrant dans un fichier
       choisi ; le redressement nécessite OpenCV.
   * - ``Auto-Straighten``
     - Mesure l'inclinaison de l'horizon ou des lignes verticales, vous permet d'ajuster la
       rotation, et enregistre l'image redressée dans un fichier choisi ; nécessite OpenCV.
   * - ``Lens Correction``
     - Corrige la distorsion en barillet / coussinet, le vignetage et l'aberration chromatique
       rouge / bleu avec des curseurs, en enregistrant dans un fichier choisi.
   * - ``Scale Bar``
     - Incruste une barre d'échelle étalonnée dans l'image courante à partir d'une valeur en
       pixels par unité et d'un libellé d'unité, en enregistrant ``<name>_scalebar.png``.

Sous-menu Multi-Image
^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Entrée
     - Rôle
   * - ``HDR Merge``
     - Fusionne deux prises de vue ou plus exposées différemment par fusion d'exposition de
       Mertens (aucune donnée d'exposition nécessaire), en les alignant éventuellement d'abord ;
       nécessite OpenCV.
   * - ``Panorama Stitch``
     - Assemble deux prises de vue ou plus qui se chevauchent, prises dans l'ordre avec 20 à 40 %
       de recouvrement, en mode panorama ou numérisation à plat, en rognant éventuellement les
       bords noirs ; nécessite OpenCV.
   * - ``Focus Stacking``
     - Combine une série de mises au point en une seule image nette partout en conservant les
       pixels les plus nets de chaque image, en les alignant éventuellement d'abord ; nécessite
       OpenCV.
   * - ``Image Stack``
     - Combine pixel par pixel une rafale déjà alignée par moyenne, médiane, max, min ou moyenne
       avec rejet sigma, pour des poses longues, la suppression de foule ou des filés d'étoiles ;
       OpenCV n'est pas nécessaire.
   * - ``Anaglyph 3D``
     - Combine l'image courante (œil gauche) avec une image œil droit choisie en un anaglyphe
       rouge-cyan (méthode Dubois, couleur, gris ou vraie), en enregistrant
       ``<name>_anaglyph.png``.
   * - ``Deflicker (Time-lapse)``
     - Égalise la luminosité d'une image à l'autre sur les images de time-lapse du dossier
       courant (cible par moyenne glissante ou moyenne globale) et écrit les copies corrigées
       dans un sous-dossier ``deflickered/``, sans toucher aux originaux.
   * - ``Edit Animation``
     - Inverse, passe en boomerang, re-cadence (0,25x à 4x) ou optimise (fusionne les images
       répétées) le GIF, l'APNG ou le WebP animé courant, en enregistrant ``<name>_edited.gif``.

Sous-menu Library & Metadata
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Entrée
     - Rôle
   * - ``Library Search``
     - Gère les dossiers racines de la photothèque, les indexe (éventuellement avec des hachages
       perceptuels) et y recherche par nom de fichier, largeur / hauteur minimales et taille de
       fichier en Ko ; double-cliquez sur un résultat pour l'ouvrir.
   * - ``Smart Albums``
     - Enregistre des albums à règles (extensions, nom, étiquettes, lieu, taille et note
       minimales, étiquette de couleur, état de tri, favoris) et affiche leurs correspondances ;
       peut créer un album par ville à partir des données GPS, et importer ou exporter des
       albums.
   * - ``Find Similar Images``
     - Trouve les images de la photothèque qui ressemblent à l'image courante (ou à la première
       sélectionnée) par hachage perceptuel dans une distance de Hamming choisie ; analysez
       d'abord vos racines avec pHash dans ``Library Search``.
   * - ``Semantic Search``
     - Trouve les images du dossier courant qui correspondent à une description textuelle comme
       « plage au coucher du soleil » grâce à CLIP sur ``onnxruntime`` (dont l'installation est
       proposée à la première utilisation) ; le modèle d'environ 150 Mo se télécharge une seule
       fois.
   * - ``Find Duplicate Images``
     - Analyse un dossier (éventuellement avec ses sous-dossiers) à la recherche de doublons
       exacts par hachage de fichier ou d'images semblables par hachage perceptuel ; peut
       présélectionner toutes les copies sauf la meilleure de chaque groupe et déplacer la
       sélection vers la Corbeille.
   * - ``Auto-Tag Images``
     - Étiquette les images sélectionnées, ou tout le dossier, avec des étiquettes de contenu
       heuristiques (photo, document, capture d'écran, graphique, paysage, portrait) sous
       ``auto/`` dans l'arbre des étiquettes hiérarchiques, ou avec des libellés CLIP une fois
       que Semantic Search a téléchargé son modèle.
   * - ``Hierarchical Tags``
     - Crée et supprime des étiquettes arborescentes comme ``animal/cat/british``, liste les
       images placées sous une étiquette, et ajoute ou retire une étiquette aux vignettes
       sélectionnées.
   * - ``Export Metadata (CSV / JSON)``
     - Écrit un enregistrement par image de la vue courante (détails du fichier, champs EXIF clés
       comme l'appareil, l'objectif, l'exposition et l'ISO, note, étiquette de couleur,
       étiquettes et commentaire) dans un fichier CSV ou JSON.
   * - ``XMP Sidecars``
     - Exporte ou importe des fichiers annexes ``.xmp`` pour chaque image de la vue courante, afin
       que la note, le titre, la description, les mots-clés et l'étiquette de couleur fassent
       l'aller-retour avec Adobe Bridge, Lightroom et les autres outils compatibles XMP.
   * - ``GPS Geotag``
     - Écrit une latitude et une longitude (degrés décimaux) dans les balises GPS EXIF de l'image
       courante, en remplaçant celles déjà présentes ; fichiers JPEG et WebP uniquement.
   * - ``Geotag from GPX Track``
     - Fait correspondre les images sélectionnées (ou toute la vue) à une trace ``.gpx`` d'après
       leur heure de prise de vue EXIF : réglez l'écart entre l'horloge de l'appareil et l'UTC, la
       distance maximale entre une photo et un point de la trace (et l'interpolation ou non entre
       les points), voyez combien tombent sur la trace, puis écrivez leurs positions dans les
       balises GPS EXIF ; fichiers JPEG et WebP uniquement.
   * - ``Edit Capture Time``
     - Décale l'heure de prise de vue EXIF des images sélectionnées (ou de toute la vue) de jours,
       d'heures, de minutes et de secondes, ou d'après le moment où la première photo a réellement
       été prise, en réécrivant DateTimeOriginal, DateTimeDigitized et DateTime ; les photos sans
       heure de prise de vue EXIF ne sont pas modifiées, et seuls les JPEG et WebP peuvent être
       réécrits.
   * - ``Metadata Template``
     - Appose un titre, une description et des mots-clés séparés par des virgules sur les images
       sélectionnées (ou toute la vue). ``{filename}``, ``{name}``, ``{folder}``, ``{date}`` et
       ``{year}`` sont remplis pour chaque photo ; avec **Only fill empty fields** activé, une photo
       garde son propre titre et sa description et reçoit les mots-clés ; désactivé, le modèle les
       remplace et ses mots-clés remplacent les étiquettes de la photo. Une confirmation est
       demandée avant l'application et le modèle est mémorisé ; ``XMP Sidecars`` et
       ``Export Metadata`` écrivent le résultat.
   * - ``Thumbnail Cache``
     - Affiche l'espace disque utilisé par le cache de vignettes et permet de le vider.
   * - ``Steganography``
     - Cache un message texte dans les bits de poids faible de l'image courante, enregistrée sans
       perte sous ``<name>_stego.png``, ou révèle un message caché de cette façon.

Sous-menu Workflow
^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Entrée
     - Rôle
   * - ``Background Jobs``
     - Liste les tâches en cours et terminées, avec leurs fichiers et leurs échecs (voir
       *Tâches en arrière-plan*).
   * - ``Photo Workflow``
     - Mène les photos de la recherche à l'export, en passant par le tri et le développement (voir
       *Flux de travail photo (Photo Workflow)*).
   * - ``Culling``
     - Filtre le dossier courant sur les images retenues, rejetées ou non marquées, effectue un
       tri automatique en retenant l'image la plus nette de chaque groupe d'images semblables et
       en rejetant les autres, et peut supprimer définitivement tous les rejets. Le tri automatique ne modifie jamais un choix ou un rejet posé à la main, et la suppression définitive liste d'abord chaque rejet.
   * - ``Staging Tray``
     - Un panier persistant inter-dossiers : ajoutez-y les vignettes sélectionnées ou l'image
       courante depuis n'importe quel dossier, puis déplacez-les ou copiez-les toutes vers un
       seul dossier, ou affichez le plateau comme un album.
   * - ``Reference Panel``
     - Épingle des images de référence (ajoutées depuis des fichiers, par glisser-déposer ou
       depuis l'image courante) avec un grand aperçu pour une comparaison côte à côte ; la liste
       est conservée d'un redémarrage à l'autre.
   * - ``Virtual Copies``
     - Enregistre des instantanés nommés de la recette de développement de l'image courante et
       bascule entre eux sans dupliquer le fichier.
   * - ``Dual-Pane File Manager``
     - Deux arborescences de dossiers côte à côte pour copier ou déplacer la sélection de l'une
       vers l'autre, ou ouvrir un fichier dans la visionneuse.
   * - ``Macros``
     - Enregistre, modifie, nettoie et rejoue des macros d'actions de note, de favori,
       d'étiquette de couleur et d'étiquette sur les images sélectionnées.
   * - ``Watched Folder``
     - Sélectionnez un dossier et un préréglage. Si la liste est vide, enregistrez d’abord un
       préréglage. Si le préréglage choisi devient indisponible pendant la surveillance,
       sélectionnez-en un autre et cliquez sur Réessayer pour traiter les photos en attente. Si
       vous souhaitez inclure les sous-dossiers, cochez cette option avant de démarrer la
       surveillance. Imervue ignore les photos déjà présentes et enregistre les réglages de
       chaque nouveau lot en une fois. Le compteur indique le nombre de photos auxquelles le
       préréglage a été appliqué. Si l’enregistrement échoue, corrigez le problème puis
       réessayez. Imervue conserve le préréglage et inclut les photos arrivées depuis qui sont
       encore dans le dossier. Dès que le dossier redevient accessible, vous pouvez relancer
       l’analyse. Les fichiers vides ou illisibles restent en attente. Les photos déjà traitées
       restent inchangées. Arrêter la surveillance ou fermer la fenêtre vide la liste d’attente.
       Sous Windows, Imervue attend si le fichier est encore ouvert en écriture. Pour un
       transfert en plusieurs étapes, utilisez une extension temporaire comme ``.part`` et
       renommez le fichier une fois le transfert terminé.

Sous-menu Workspaces
^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Entrée
     - Rôle
   * - ``Puppet``
     - Ouvre l'espace de travail Puppet comme onglet (voir *Espace de travail Puppet (onglet
       Puppet)*). Son bouton de fermeture retire l'onglet et conserve l'espace de travail ;
       cette entrée le ramène.
   * - ``Desktop Pet``
     - Ouvre l'espace de travail Desktop Pet comme onglet (voir *Espace de travail Desktop Pet
       (onglet Desktop Pet)*). Fermer l'onglet laisse sur le bureau un compagnon affiché.

Sous-menu Batch
^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Entrée
     - Rôle
   * - ``Batch Format Conversion``
     - Convertit les images d'un dossier (le dossier courant par défaut) en PNG, JPEG, WebP, BMP
       ou TIFF, ou en HEIC / AVIF / JXL lorsque leurs encodeurs sont installés, avec des options
       de qualité, d'omission des fichiers déjà au bon format et d'envoi des originaux à la
       corbeille.
   * - ``Batch EXIF Strip``
     - Supprime les EXIF, le GPS et les autres métadonnées de toutes les images d'un dossier pour
       protéger la vie privée, soit en écrasant les originaux, soit en écrivant des copies
       nettoyées dans un dossier de sortie. Les copies nettoyées sont le choix par défaut (à côté des originaux si aucun dossier de sortie n'est indiqué) ; l'écrasement demande d'abord confirmation avec le nombre de fichiers, et les JPEG gardent leur compression.
   * - ``Image Sanitizer``
     - Re-rend les images d'un dossier à partir des pixels bruts, en supprimant toutes les
       données cachées (métadonnées, stéganographie, octets de fin) et en renommant chacune en
       date + chaîne aléatoire ; peut aussi agrandir les petites images vers une résolution
       cible, comme ``AI Image Upscale``.
   * - ``Image Organizer``
     - Trie les images d'un dossier dans des sous-dossiers par date (année-mois ou année),
       résolution, type de fichier, taille de fichier ou nombre fixe par dossier, en les copiant
       ou en les déplaçant, avec un aperçu.
   * - ``Token Batch Rename``
     - Renomme les images sélectionnées (ou tout le dossier) à partir d'un modèle à jetons comme
       ``{name}_{counter:04}`` ou ``{date}_{camera}``, avec un aperçu en direct qui signale les
       conflits ; les fichiers annexes, les notes et les étiquettes suivent les fichiers.

Sous-menu Views
^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Entrée
     - Rôle
   * - ``By day``
     - Sous ``Timeline View`` : remplace la vue principale par les images du dossier courant
       regroupées sous un en-tête par jour de prise de vue (date EXIF, sinon la date du
       fichier) ; double-cliquez sur une image pour l'ouvrir.
   * - ``By month``
     - Sous ``Timeline View`` : la même chronologie, regroupée par mois de prise de vue.
   * - ``By year``
     - Sous ``Timeline View`` : la même chronologie, regroupée par année de prise de vue.
   * - ``Calendar View``
     - Affiche un calendrier qui met en évidence les jours comportant des photos dans le dossier
       courant (par date de prise de vue) ; cliquez sur un jour pour lister ses images et
       double-cliquez sur l'une d'elles pour l'ouvrir.
   * - ``Map View``
     - Place les images géolocalisées du dossier courant sur une carte OpenStreetMap, un marqueur
       par ville la plus proche avec un compteur ; la carte se charge en ligne et se replie sur
       une liste de coordonnées sans QtWebEngine.
   * - ``Scopes & Inspector``
     - Analyse l'image courante dans des onglets : forme d'onde de luminance, parade RGB,
       exposition en fausses couleurs, focus peaking, Error Level Analysis et détection de
       clonage (copier-déplacer).
   * - ``Tiny Planet (360°)``
     - Reprojette un panorama 360° équirectangulaire 2:1 en « petite planète » carrée d'une
       taille choisie, en enregistrant ``<name>_planet.png`` ; avertit lorsque l'image n'est pas
       en 2:1.
   * - ``Image Statistics``
     - Affiche la moyenne, le minimum, le maximum, l'écart type et la médiane des canaux R, G, B
       et de luminance de l'image courante, et exporte son histogramme à 256 niveaux en CSV.
   * - ``Quality Report``
     - Liste des métriques de qualité sans référence pour l'image courante : colorfulness,
       entropie tonale, contraste RMS, densité de contours et bruit estimé.
   * - ``Test Chart``
     - Génère une mire d'étalonnage (barres de couleur SMPTE, coin de gris, rampe de dégradé,
       damier ou couleur unie) à une largeur et une hauteur choisies et l'enregistre dans un
       fichier.
   * - ``Off``
     - Sous ``Color blindness preview`` : désactive l'aperçu de déficience de la vision des
       couleurs.
   * - ``Protanopia (red-blind)``
     - Sous ``Color blindness preview`` : affiche l'image dans la visionneuse telle qu'une
       personne atteinte de protanopie la voit ; affichage uniquement, le fichier et sa recette
       restent intacts.
   * - ``Deuteranopia (green-blind)``
     - Sous ``Color blindness preview`` : simule la deutéranopie, la déficience rouge-vert la plus
       courante ; affichage uniquement.
   * - ``Tritanopia (blue-blind)``
     - Sous ``Color blindness preview`` : simule la tritanopie (déficience bleu-jaune) ;
       affichage uniquement.
   * - ``Achromatopsia (greyscale)``
     - Sous ``Color blindness preview`` : affiche l'image entièrement en niveaux de gris, comme
       avec l'achromatopsie ; affichage uniquement.

Sous-menu Export
^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Entrée
     - Rôle
   * - ``Contact Sheet PDF``
     - Dispose les vignettes des images sélectionnées (ou de tout le dossier) dans une grille
       lignes x colonnes sur des pages A4, A3, Letter ou Legal, avec des marges, un titre
       facultatif et des légendes de nom de fichier facultatives. Le champ **Layout** applique un
       préréglage — Default (4 × 5, 10 mm, avec légendes), Compact (6 × 8, 5 mm, sans légendes),
       Proof (5 × 6, 8 mm, avec légendes), Editorial (2 × 3, 18 mm, avec légendes) ou Index
       (8 × 10, 4 mm, sans légendes), en colonnes × lignes — et modifier à la main l'une de ces
       valeurs le fait passer en Custom.
   * - ``Web Gallery``
     - Exporte les images sélectionnées (ou tout le dossier) sous forme de galerie HTML autonome
       avec vignettes et lightbox ; peut copier les originaux et ajouter des zones de
       commentaires de validation client exportées en JSON.
   * - ``Slideshow Video``
     - Rend les images sélectionnées (ou tout le dossier) en MP4 avec une taille, une cadence
       d'images, une durée d'affichage, une qualité et une transition (fondu, fondu enchaîné,
       glissement ou balayage) choisies.
   * - ``Print Layout``
     - Dispose des images sur une grille PDF multi-pages avec taille de page, orientation,
       lignes, colonnes, marge, gouttière et traits de coupe ; nécessite le paquet facultatif
       ``reportlab``.
   * - ``Collage``
     - Compose les images sélectionnées (ou tout le dossier) en un montage en grille de 1 à 12
       colonnes, en enregistrant ``collage.png`` à côté de la première image.
   * - ``ID Photo Sheet``
     - Répète le portrait courant à un format d'identité (35 x 45 mm, 2 x 2 in, 33 x 48 mm ou
       50 x 70 mm) sur du papier 4x6, 5x7, A4 ou Letter à 300 DPI, en enregistrant
       ``<name>_idsheet.png``.
   * - ``Optimize to Target Size``
     - Réencode l'image courante en JPEG ou WebP à la qualité la plus élevée qui tient dans un
       budget de taille en Ko, en enregistrant ``<name>_opt.jpg`` ou ``<name>_opt.webp``.

----

Utilisation en ligne de commande
--------------------------------

::

   python -m Imervue                      # Lancement normal
   python -m Imervue /path/to/image       # Ouvrir une image précise
   python -m Imervue /path/to/folder      # Ouvrir un dossier précis
   python -m Imervue --debug              # Vérification du démarrage : la fenêtre se ferme seule après 10 secondes
   python -m Imervue --software_opengl    # Utiliser le rendu logiciel (quand le GPU n'est pas pris en charge)
   python -m Imervue a.jpg b.jpg c.jpg    # Ouvrir plusieurs fichiers, chacun dans un onglet
   python -m Imervue --new-window         # Lancer une fenêtre distincte

CLI de traitement par lots sans interface
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``Imervue.cli`` exécute les opérations d'image pures depuis un shell **sans démarrer
Qt**, ce qui le rend utilisable depuis des scripts, des étapes de CI et des serveurs sans
affichage::

   python -m Imervue.cli resize photos/ --max 1600 --out web/
   python -m Imervue.cli watermark a.jpg --text "(c) Me" --corner bottom-right
   python -m Imervue.cli info *.png --json
   python -m Imervue.cli list-ops          # affiche toutes les sous-commandes disponibles

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Sous-commande
     - Rôle
   * - ``info`` / ``stats``
     - Dimensions et format ; métriques de qualité sans référence (``--json`` pour une sortie exploitable par machine)
   * - ``convert`` / ``resize`` / ``thumbnail``
     - Conversion de format (``--format`` JPEG / PNG / WEBP / TIFF / BMP / AVIF / HEIC / JXL, ``--quality``) ; redimensionnement au grand côté (``--max``) ou à une ``--width`` / ``--height`` exacte ; boîte de vignette
   * - ``watermark`` / ``optimize``
     - Filigrane texte (``--text``, ``--corner``, ``--opacity``, ``--font-fraction``, ``--color R G B``, ``--no-shadow``) ; encoder sous un budget ``--max-kb``
   * - ``dehaze`` / ``clahe`` / ``dither`` / ``distort`` / ``painterly``
     - Défloutage par canal sombre, égalisation adaptative, tramage Bayer ordonné, swirl / pinch / ripple, coups de pinceau à l'huile (``--seed``)
   * - ``auto-orient`` / ``strip``
     - Appliquer l'orientation EXIF aux pixels ; réenregistrer sans EXIF / XMP / ICC
   * - ``collage`` / ``anaglyph``
     - Montage en grille (``--columns``, ``--cell-width`` / ``--cell-height``, ``--gap``, ``--margin``, ``--background R G B``) ; 3D rouge-cyan à partir d'une paire stéréo (``--method``)
   * - ``preset`` / ``pipeline``
     - Appliquer un préréglage de développement enregistré par son nom ; exécuter un pipeline JSON ordonné
   * - ``list-ops``
     - Lister toutes les sous-commandes (``--json`` pour une sortie exploitable par machine)

Les fichiers sont lus comme dans la visionneuse (voir *Comment les fichiers sont lus*) : redressés, en
sRGB, et les RAW d'appareil photo entièrement développés. ``resize`` et ``strip`` conservent la profondeur
de bits de la source et écrivent un RAW en PNG. Un fichier illisible est signalé, et les autres sont
traités quand même.

Les sous-commandes qui prennent des fichiers ou des dossiers (toutes sauf ``collage``, ``anaglyph`` et ``list-ops``) partagent ``--out`` (répertoire de sortie), ``--recursive``, ``--dry-run`` (lister les actions sans rien écrire), ``--overwrite`` et ``-j`` / ``--jobs`` (workers parallèles ; ``0`` utilise tous les cœurs). ``collage`` et ``anaglyph`` écrivent l'unique fichier désigné par ``--out``. ``--version`` affiche la version de la CLI.

Par défaut, un fichier qui existe déjà est conservé et l'entrée correspondante est ignorée.
``--output-conflict`` change ce comportement en ``rename`` ou ``replace``. ``--export-metadata`` choisit ce
que la sortie conserve (``all``, ``no_location`` ou ``none``), et ``--result-report`` écrit les résultats
dans un fichier JSON.

Chaque outil du serveur MCP (voir `Serveur MCP`_) est aussi une sous-commande. Dix d'entre eux sont les sous-commandes ci-dessus (``convert_format`` est ``convert``, ``quality_metrics`` est ``stats``, ``build_collage`` est ``collage``, etc.) ; les 48 autres exécutent le code propre de l'outil MCP :

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Type
     - Sous-commandes
   * - Retouches : écrivent ``<stem>_<name>.png`` à côté de chaque source, ou ``<stem>.png`` dans ``--out``
     - ``frame``, ``crop``, ``rotate``, ``solarize``, ``glow``, ``velvia``, ``emboss``, ``film-negative``, ``defringe``, ``graduated-density``, ``filmic-tonemap``, ``tone-equalizer``, ``detail-equalizer``, ``colormap``, ``false-color``, ``split-toning``, ``pixel-sort``, ``polar``, ``kaleidoscope``, ``frosted-glass``, ``local-contrast``, ``posterize``, ``gradient-map``, ``film-grain``, ``levels``, ``auto-color-balance``, ``channel-mixer``, ``curve``, ``lens-correction``
   * - Autres sorties
     - ``ela`` (carte Error Level Analysis en PNG), ``video-frame`` (une image d'une vidéo, ``--frame-index``), ``puppet-from-png`` (un rig ``.puppet``, ``--cell-size``)
   * - Rapports : un résultat par image, ``--json`` pour une sortie exploitable par machine
     - ``metadata``, ``xmp``, ``gps``, ``dominant-colors``, ``sharpness``, ``statistics``, ``histogram``, ``ocr``, ``puppet-inspect``, ``puppet-validate``
   * - Exécution unique avec sortie JSON
     - ``list-images FOLDER``, ``search FOLDER --query "..."``, ``similar FOLDER``, ``collection-stats FOLDER``, ``reverse-geocode --latitude .. --longitude ..``,
       ``puppet-schema --name ..``

Chaque paramètre MCP devient une option avec la même valeur par défaut et les mêmes valeurs autorisées : ``zone_gains`` devient ``--zone-gains``, un paramètre oui/non devient ``--grayscale`` / ``--no-grayscale``, et une couleur ou une ligne de matrice prend ses valeurs dans l'ordre (``--red 1 0 0``). ``python -m Imervue.cli <subcommand> --help`` les liste::

   python -m Imervue.cli film-grain photos/ --intensity 0.4 --seed 7 --out grain/
   python -m Imervue.cli crop a.jpg --x 0 --y 0 --width 800 --height 600
   python -m Imervue.cli histogram a.jpg --json
   python -m Imervue.cli search photos/ --query "ext:jpg width:>1920"

``pipeline FILE INPUTS…`` exécute une chaîne ordonnée d'opérations sur chaque entrée et écrit un
PNG par entrée : ``<stem>_pipeline.png`` à côté de la source, ou ``<stem>.png`` dans ``--out``.
``FILE`` est un JSON UTF-8 (une marque d'ordre des octets est acceptée) contenant soit une liste
d'étapes, soit un objet ``{"pipeline": [...]}``. Chaque étape est un objet avec un ``"op"`` qui
nomme l'opération, plus les paramètres de cette opération ; un paramètre omis prend sa valeur par
défaut, et les clés qu'une opération ne connaît pas sont ignorées. Un pipeline compte au plus
50 étapes ; un pipeline vide écrit chaque entrée telle que décodée. Le fichier est vérifié avant
la lecture de toute image : un fichier illisible ou impossible à analyser affiche ``error: …``,
et plus de 50 étapes, une étape sans nom ``"op"`` ou une opération inconnue affichent une ligne
``pipeline error: step N: …`` par problème ; dans les deux cas, la commande se termine avec le
code 2 et n'écrit rien. Un paramètre du mauvais type (``null``, du texte là où un nombre est
attendu) fait échouer cette image, ce qui est signalé, et le code de sortie est 1.

.. list-table::
   :header-rows: 1
   :widths: 14 44 42

   * - Op
     - Paramètres (valeurs par défaut)
     - Effet
   * - ``dehaze``
     - ``strength`` (``1.0`` ; borné à 0 – 1)
     - Suppression du voile par a priori du canal sombre ; ``0`` laisse l'image inchangée
   * - ``clahe``
     - ``clip`` (``2.0`` ; au moins 1), ``tiles`` (``8`` ; au moins 1)
     - Égalisation adaptative à contraste limité de la luminance sur une grille
       ``tiles`` × ``tiles``
   * - ``dither``
     - ``levels`` (``2`` ; borné à 2 – 8)
     - Tramage de Bayer ordonné 4×4 à ``levels`` valeurs par canal ; alpha conservé
   * - ``distort``
     - ``mode`` (``"swirl"`` : ``swirl`` / ``pinch`` / ``ripple``), ``strength`` (``0.5`` ;
       borné à -1 – 1)
     - Déformation géométrique autour du centre ; pour ``pinch``, une intensité positive bombe
       et une intensité négative pince
   * - ``clarity``
     - ``amount`` (``0.5`` ; -1 – 1, une valeur négative adoucit)
     - Contraste local à grand rayon, pondéré sur les tons moyens
   * - ``texture``
     - ``amount`` (``0.5`` ; -1 – 1, une valeur négative adoucit)
     - Contraste local à petit rayon, sur les détails fins
   * - ``grayscale``
     - aucun
     - Luma (0.299 R + 0.587 G + 0.114 B) dans les trois canaux ; alpha conservé
   * - ``invert``
     - aucun
     - Inverse R, G et B ; alpha conservé
   * - ``watermark``
     - ``text`` (``""`` : pas de filigrane), ``corner`` (``"bottom-right"`` : ``top-left`` /
       ``top-right`` / ``bottom-left`` / ``bottom-right`` / ``center`` ; toute autre valeur
       compte comme ``bottom-right``), ``opacity`` (``0.6`` ; borné à 0 – 1)
     - Texte blanc avec ombre portée, dimensionné à 3,5 % du grand côté ; les options
       ``--font-fraction``, ``--color`` et ``--no-shadow`` de la sous-commande ``watermark``
       n'ont pas de paramètre d'étape

Par exemple, ``look.json``::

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

Serveur MCP
-----------

Imervue intègre un serveur `Model Context Protocol <https://modelcontextprotocol.io>`_, afin qu'un
assistant IA puisse utiliser ses outils d'image sans fenêtre. Lancez-le avec ::

   python -m Imervue.mcp_server

Outils disponibles
^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Outil
     - Rôle
   * - ``list_images``
     - Liste les fichiers image d'un dossier (chemin, taille, mtime). Passez
       ``recursive=true`` pour parcourir les sous-dossiers.
   * - ``read_image_metadata``
     - Dimensions, format, tags EXIF et champs XMP (sidecar, sinon embarqués) pour une
       image. Les données manquantes sont rapportées comme la valeur vide appropriée
       plutôt que de lever une exception.
   * - ``read_xmp_tags``
     - Chemin rapide qui ne lit que le XMP (sidecar, sinon embarqué) — note, étiquette
       de couleur, mots-clés, titre, description.
   * - ``convert_format``
     - Convertit une image vers un autre format. Le format de destination est
       déduit du suffixe de destination (``png`` / ``jpg`` /
       ``jpeg`` / ``webp`` / ``tiff`` / ``bmp`` / ``avif``, plus ``heic`` /
       ``jxl`` lorsque leur backend optionnel est installé). L'option
       ``quality`` (1–100) s'applique à JPEG / WebP / AVIF / HEIC / JXL.
   * - ``puppet_from_png``
     - Construit un rig ``.puppet`` à partir d'un PNG en utilisant l'auto-mesh
       du plugin Puppet. Ensemence le catalogue de paramètres standard Cubism afin
       que le rig soit immédiatement pilotable.
   * - ``puppet_inspect``
     - Ouvre une archive ``.puppet`` et renvoie un inventaire structuré :
       drawables, déformateurs, paramètres, mouvements, expressions, zones de
       contact, parties, mélanges de paramètres et rigs physiques.
   * - ``puppet_validate`` / ``puppet_schema``
     - Vérifie un ``.puppet`` par rapport au format v1 (JSON Schemas, règles du
       chargeur, vérifications du rig) ; renvoie l'un de ses quatre JSON Schemas publiés.
   * - ``image_statistics`` / ``quality_metrics`` / ``read_histogram``
     - Moyenne/min/max/écart-type/médiane par canal, métriques de qualité sans
       référence (colorimétrie, entropie, contraste, densité de bords, bruit),
       et l'histogramme à 256 classes avec fractions d'écrêtage sur/sous-exposé.
   * - ``sharpness_score`` / ``ocr_text`` / ``image_thumbnail``
     - Score de flou par variance laplacienne, texte OCR Tesseract (dégradation
       propre en son absence), et un aperçu PNG base64 borné.
   * - ``find_similar``
     - Regroupe les images quasi-doublons par hachage perceptuel (seuil de
       Hamming). Rapporte la progression par fichier lorsqu'un jeton de
       progression est fourni.
   * - ``apply_watermark`` / ``apply_frame``
     - Incruster un filigrane texte, ou encadrer l'image dans un passe-partout /
       cadre Polaroid avec une légende optionnelle.
   * - ``build_collage``
     - Compose plusieurs images en une mosaïque en grille (colonnes, taille de
       cellule, espacement, marge, arrière-plan configurables). Rapporte la progression.
   * - ``crop_image`` / ``resize_image`` / ``rotate_image``
     - Recadrage en boîte de pixels, redimensionnement (un seul côté conserve le rapport
       d'aspect, les deux donnent une taille exacte), et
       rotation 90/180/270 sans perte ou retournement horizontal/vertical.
       Les tailles et coordonnées se rapportent à l'image redressée selon l'EXIF.
   * - ``collection_stats``
     - Synthétise les notes, favoris, étiquettes de couleur et états de tri d'un
       dossier (comptes, distribution 0–5 étoiles et moyenne).
   * - ``reverse_geocode`` / ``extract_video_frame``
     - Résout des coordonnées GPS vers la ville la plus proche hors ligne, et
       décode une image d'une vidéo en photo fixe.
   * - ``extract_gps`` / ``dominant_colors``
     - Lit la latitude/longitude GPS de l'EXIF (s'enchaîne avec ``reverse_geocode``) ;
       extrait une palette de couleurs par coupe médiane (rgb / hex / nombre de pixels).
   * - ``error_level_analysis``
     - Carte de falsification par Error-Level-Analysis (recompression JPEG) sous forme
       d'URI de données PNG (les zones retouchées ressortent sur le fond).
   * - ``search_images``
     - Filtre un dossier avec le DSL de requêtes des albums intelligents (extension / nom /
       taille / dimensions / rapport d'aspect / appareil EXIF / objectif / lieu).
   * - ``solarize_image`` / ``glow_image``
     - Applique une inversion tonale de solarisation ou une lueur diffuse / un bloom Orton,
       puis enregistre le résultat.
   * - ``velvia_image`` / ``emboss_image`` / ``defringe_image``
     - Renforcement de saturation Velvia pondéré par la luminance, relief en estampage à
       lumière directionnelle, et désaturation des franges violettes/vertes sur les bords.
   * - ``film_negative_image`` / ``graduated_density_image``
     - Inverse un négatif couleur numérisé (base du film automatique) et applique un
       dégradé linéaire de densité neutre graduée.
   * - ``filmic_tonemap_image`` / ``tone_equalizer_image`` / ``detail_equalizer_image``
     - Atténuation filmique des hautes lumières Reinhard/Hable, exposition par zone de
       luminance et contraste par bande de fréquences.
   * - ``colormap_image`` / ``false_color_image``
     - Recolore la luminance à travers une palette perceptuelle viridis/magma/jet, ou la
       projette sur une échelle d'exposition en fausses couleurs.
   * - ``dither_image`` / ``split_toning_image`` / ``pixel_sort_image``
     - Tramage ordonné (Bayer) sur quelques tons par canal, virage partiel ombres/hautes
       lumières, et tri de pixels par bandes de luminosité.
   * - ``polar_image`` / ``kaleidoscope_image``
     - Passe des coordonnées rectangulaires aux coordonnées polaires et inversement
       (petite planète), ou reflète le cadre en un nombre de secteurs de kaléidoscope.
   * - ``frosted_glass_image`` / ``clahe_image`` / ``local_contrast_image``
     - Diffusion en verre dépoli par voisins aléatoires, égalisation adaptative
       d'histogramme à contraste limité, et clarté des tons moyens + texture de détail fin.
   * - ``posterize_image`` / ``gradient_map_image``
     - Quantifie chaque canal en quelques aplats, ou remappe la luminance à travers un
       dégradé du noir au blanc mélangé selon l'intensité.
   * - ``film_grain_image`` / ``dehaze_image`` / ``distort_image``
     - Grain argentique gaussien réglable, suppression du voile par dark channel prior,
       et distorsion géométrique tourbillon / pincement / ondulation.
   * - ``levels_image`` / ``curve_image``
     - Niveaux point noir/blanc et gamma, et un préréglage de courbe tonale principale
       (courbe en S, déboucher les ombres, compresser les hautes lumières).
   * - ``auto_color_balance_image`` / ``channel_mixer_image``
     - Balance des blancs automatique (gray-world, white-patch, étirement par centile,
       retinex) et un mélangeur de canaux 3x3 avec conversion monochrome.
   * - ``lens_correction_image``
     - Corrige la distorsion en barillet/coussinet (k1), éclaircit ou accentue le
       vignetage des coins, et annule l'aberration chromatique rouge/bleu.

Chaque outil annonce un ``outputSchema`` JSON et des ``annotations`` lecture seule /
destructrices, et retourne son résultat sous forme de ``structuredContent`` aux côtés
de l'enveloppe texte (des champs issus de révisions ultérieures de MCP ; la poignée de main
annonce ``2025-03-26``), afin que les clients consomment des charges
typées sans réanalyse. Les outils de longue durée diffusent ``notifications/progress``
lorsque l'appelant fournit un jeton de progression.

Prompts
^^^^^^^

Le serveur expose quatre prompts via ``prompts/list`` / ``prompts/get`` :
``caption_image``, ``suggest_edits``, ``analyze_composition`` (une critique de
composition pilotée par la saillance) et ``flag_issues`` (un triage netteté
+ qualité + écrêtage). ``completion/complete`` suggère des valeurs pour le ``style``
de ``suggest_edits`` et le ``focus`` de ``analyze_composition``.

Connecter un client
^^^^^^^^^^^^^^^^^^^

Le fichier ``.mcp.json`` du dépôt configure le serveur pour les clients qui lisent les réglages du projet
quand vous ouvrez le dossier. Pour tout autre client, ajoutez la même entrée à sa configuration MCP :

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

``python`` doit être l'interpréteur de l'environnement où Imervue est installé ; indiquez son chemin
complet quand le client ne le trouve pas.

Surface du protocole
^^^^^^^^^^^^^^^^^^^^

Le serveur lit sur stdin des messages JSON-RPC 2.0 délimités par des sauts de ligne et écrit les
réponses et les notifications sur stdout, une ligne UTF-8 chacune. Il répond à ``initialize``
avec la version de protocole ``2025-03-26``, quelle que soit la version demandée par le client.
Les requêtes sont traitées une à la fois ; un lot (un tableau JSON) est refusé avec ``-32600``.

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - Méthode
     - Rôle
   * - ``initialize``
     - Poignée de main. Retourne ``protocolVersion`` ``2025-03-26``, ``serverInfo``
       (``imervue`` ``1.0.0``) et les capacités ``tools`` et ``prompts``
       (``listChanged: false``), ``resources`` (``subscribe: true``, ``listChanged: true``),
       ``completions`` et ``logging``.
   * - ``ping``
     - Retourne un résultat vide.
   * - ``tools/list``
     - Les 58 outils en une seule page, chacun avec ``inputSchema``, ``outputSchema`` et
       ``annotations`` (``readOnlyHint`` / ``destructiveHint`` / ``idempotentHint`` /
       ``openWorldHint``).
   * - ``tools/call``
     - Exécute ``{"name", "arguments"}``. Le résultat est un bloc de contenu ``text`` contenant
       la valeur de retour encodée en JSON, plus ``structuredContent`` lorsqu'il s'agit d'un
       objet. Un outil qui lève une exception, ou des arguments qui ne correspondent pas à ses
       paramètres, donnent ``isError: true`` et un texte ``Error: …`` au lieu d'une erreur de
       protocole ; un nom d'outil inconnu donne ``-32602``.
   * - ``prompts/list``
     - Les quatre prompts avec leurs arguments.
   * - ``prompts/get``
     - Construit les messages de ``{"name", "arguments"}`` ; ``caption_image`` et
       ``analyze_composition`` intègrent une vignette PNG sous forme de message image. Un prompt
       inconnu ou un ``path`` manquant donne ``-32602``.
   * - ``completion/complete``
     - Valeurs correspondant au préfixe saisi pour un argument ``ref/prompt`` : ``style`` de
       ``suggest_edits`` (general, portrait, landscape, product, street, food, macro) et
       ``focus`` de ``analyze_composition`` (all, framing, balance, subject, leading_lines).
       Tout autre argument reçoit une liste vide.
   * - ``resources/list``
     - Les images situées directement dans le dossier désigné par ``IMERVUE_MCP_ROOT`` (fichiers
       cachés et SVG exclus), 100 par page avec un ``nextCursor`` ; vide lorsque la variable
       n'est pas définie.
   * - ``resources/templates/list``
     - Les deux modèles d'URI du tableau ci-dessous.
   * - ``resources/read``
     - Lit une URI ``imervue://image/…`` (voir ci-dessous).
   * - ``resources/subscribe`` / ``resources/unsubscribe``
     - Ajoute ou retire une URI de l'ensemble qui reçoit ``notifications/resources/updated``.
   * - ``logging/setLevel``
     - Définit le niveau le plus bas (``debug``, ``info``, ``notice``, ``warning``, ``error``,
       ``critical``, ``alert``, ``emergency`` ; ``info`` au démarrage) envoyé sous forme de
       ``notifications/message`` ; toute autre valeur donne ``-32602``.
   * - ``notifications/*`` du client
     - Acceptées sans réponse (``notifications/initialized``, ``notifications/cancelled``, …) ;
       une annulation n'arrête pas un outil en cours d'exécution.
   * - ``notifications/progress`` (envoyée)
     - ``{progressToken, progress, total, message}`` pendant l'exécution de ``find_similar`` ou
       de ``build_collage``, lorsque la requête ``tools/call`` portait
       ``params._meta.progressToken`` (une chaîne ou un entier) ; ``progress`` ne fait
       qu'augmenter.
   * - ``notifications/resources/updated`` (envoyée)
     - ``{uri}`` lorsqu'un fichier de ``IMERVUE_MCP_ROOT`` change et que son URI de vignette est
       abonnée.
   * - ``notifications/resources/list_changed`` (envoyée)
     - À chaque changement dans ``IMERVUE_MCP_ROOT`` (surveillé avec watchdog, de façon non
       récursive), abonné ou non.
   * - ``notifications/message`` (envoyée)
     - Entrées de journal de niveau égal ou supérieur au niveau fixé par ``logging/setLevel``,
       envoyées via ``MCPServer.emit_log``. Les outils intégrés ne l'appellent pas, donc le
       serveur standard n'en envoie aucune.

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - URI
     - Retourne
   * - ``imervue://image/{path}``
     - Une vignette PNG de l'image — redressée, ajustée dans 256 px — sous forme de ``blob``
       base64 avec le ``mimeType`` ``image/png``. ``resources/list`` retourne des URI de cette
       forme.
   * - ``imervue://image/{path}/metadata``
     - Le résultat de ``read_image_metadata`` (dimensions, format, EXIF, XMP) sous forme de
       ``text`` JSON avec le ``mimeType`` ``application/json``.

``{path}`` est le chemin de fichier de l'image entièrement encodé en pourcentage, séparateurs et
deux-points du lecteur compris (``C:\photos\a.jpg`` devient
``imervue://image/C%3A%5Cphotos%5Ca.jpg``). Une lecture résout le chemin directement, elle
fonctionne donc pour n'importe quel fichier, pas seulement pour ceux situés sous
``IMERVUE_MCP_ROOT`` ; un chemin comportant un segment ``..`` donne ``-32602``, un fichier
manquant ``-32002`` et une URI d'un autre schéma ``-32602``.

Les erreurs utilisent les codes JSON-RPC ``-32700`` (une ligne qui n'est pas du JSON), ``-32600``
(pas un objet requête, ou pas de ``method``), ``-32601`` (méthode inconnue), ``-32602``
(paramètres invalides, outil ou prompt inconnu, niveau de journalisation ou curseur invalide, URI
de ressource non prise en charge), ``-32002`` (fichier de ressource introuvable) et ``-32603``
(erreur interne).

Des outils personnalisés peuvent être enregistrés en construisant :class:`MCPServer`, en appelant
:meth:`MCPServer.register` (nom, description, schéma d'entrée, gestionnaire, schéma de sortie et
annotations facultatifs ; un nom en double lève ``ValueError`` ; un gestionnaire doté d'un
paramètre ``progress`` reçoit un rapporteur de progression) et en transmettant chaque message à
:meth:`MCPServer.handle_message`, qui retourne la réponse, ou ``None`` pour une notification.
:func:`run` construit toujours son propre serveur avec les outils par défaut, donc un ensemble
personnalisé nécessite sa propre boucle ; affectez à ``server.notifier`` un ``Notifier`` sur le
flux de sortie pour que les notifications soient envoyées.
