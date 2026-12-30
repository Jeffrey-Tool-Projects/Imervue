<p align="center">
  <img src="https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/main/Imervue.ico" alt="Imervue のロゴ" width="112" height="112">
</p>

<h1 align="center">Imervue</h1>

<p align="center">
  見る、選ぶ、現像する、描く、切り出す。画像でいっぱいのフォルダーのためのデスクトップアプリ。
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README_zh-TW.md">繁體中文</a> ·
  <a href="README_zh-CN.md">简体中文</a> ·
  <strong>日本語</strong> ·
  <a href="README_ko.md">한국어</a> ·
  <a href="README_es.md">Español</a> ·
  <a href="README_fr.md">Français</a> ·
  <a href="README_de.md">Deutsch</a> ·
  <a href="README_pt-BR.md">Português (BR)</a> ·
  <a href="README_ru.md">Русский</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/Imervue/"><img src="https://img.shields.io/pypi/v/Imervue" alt="PyPI のバージョン"></a>
  <a href="https://imervue.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/imervue/badge/?version=latest" alt="ドキュメントのビルド状態"></a>
  <img src="https://img.shields.io/badge/python-%3E%3D3.11-blue" alt="Python 3.11 以降">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey" alt="Windows、macOS、Linux">
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT ライセンス"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_ja.mp4"><img src="../Description/Images/intro_ja.webp" alt="紹介動画。Imervue で画像を見て、評価し、現像し、描き、動画を切る" width="800"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_ja.mp4"><strong>紹介動画を見る</strong></a>（1 分あまり、音声なし）<br>
  他の言語：<a href="../Description/Video/intro_en.mp4">English</a>、<a href="../Description/Video/intro_zh-tw.mp4">繁體中文</a>、<a href="../Description/Video/intro_zh-cn.mp4">简体中文</a>、<a href="../Description/Video/intro_ko.mp4">한국어</a>
</p>

Imervue は、画像をグラフィックスカードで描画するので、写真の多いフォルダーもすばやく開けます。その先の作業も同じウィンドウで行えます。評価と選別、タグと検索、非破壊の現像、描画、動画のカットまで揃っています。すべて自分のコンピューターで動き、アカウントは不要です。書き込みを指示するまで、元のファイルには手を加えません。

現在も活発に開発を進めており、PyPI では Pre-Alpha としています。

## GIF で見る 5 つの操作例

[風景画像 18 枚（ZIP, 10.4 MiB）](../Description/Examples/landscapes.zip)をダウンロードして展開し、フォルダーを Imervue にドラッグします。動画編集には[紹介動画（MP4）](../Description/Video/intro_ja.mp4)を保存して使います。

| GIF デモ | 試してみる手順 |
|---|---|
| [写真に星を付ける](../Description/Images/ja/rate.gif) | `DSC_2101.jpg` を選び、`5` で星を 5 つ付けます。`DSC_2106.jpg` にも星を 5 つ付けます。`P` で選択中の写真に採用マークを付けられます。 |
| [星 5 つの写真を探す](../Description/Images/ja/filter.gif) | `Ctrl+Shift+P` を押し、「評価で絞り込み」と入力します。★★★★★ を選んで `Enter` を押すと、先ほどの 2 枚だけが残ります。 |
| [調整前後を比べる](../Description/Images/ja/develop.gif) | **修正** で `DSC_2106.jpg` を開き、コントラストを上げます。`\` を押している間は元の色調に戻り、離すと調整後の画像が表示されます。 |
| [湖の風景に花を描く](../Description/Images/ja/paint.gif) | **ペイント** で `DSC_2101.jpg` を開きます。新規レイヤーに暗い色で枝を描き、ピンクの花を描き足します。レイヤーを隠すと元の湖が見えます。 |
| [動画を切り出す](../Description/Images/ja/cut.gif) | **動画編集** で MP4 を開き、`00:43` で `I`、`00:49` で `O` を押します。`A` で区間を追加し、`P` で確認します。GIF を選んで描画中の 6 秒間を書き出します。 |

## ウィンドウの構成

| タブ | できること |
|---|---|
| **Imervue** | フォルダーの閲覧、画像と動画の表示、評価、選別、タグ付け、検索、一括処理 |
| **修正** | スライダー、カーブ、LUT、マスクによる写真の現像と、トリミング、レタッチ、注釈 |
| **ペイント** | ブラシとレイヤーでの描画、漫画の制作、フレームアニメーション、PSD の読み込みと保存 |
| **動画編集** | 動画を編集し、離れた区間もプレビューして、MP4、WebM、GIF、音声として書き出し |
| **パペット** | 2D キャラクターのリギングとアニメーション。**ツール > ワークスペース** から開く |
| **デスクトップペット** | そのキャラクターをデスクトップに表示。**ツール > ワークスペース** から開く |

## インストール

Python 3.11 以降と、OpenGL に対応したグラフィックスドライバーが必要です。OpenGL を使えない場合は、`--software_opengl` を付けて起動してください。

```bash
pip install Imervue
python -m Imervue
```

Windows では、すぐに使える実行ファイル版も選べます。[リリースページ](https://github.com/Jeffrey-Tool-Projects/Imervue/releases)から `Imervue-windows-x64-<version>.zip` をダウンロードし、展開して `Imervue.exe` を実行してください。

ソースから実行する場合：

```bash
git clone https://github.com/Jeffrey-Tool-Projects/Imervue.git
cd Imervue
pip install -r requirements.txt
python -m Imervue
```

一部の機能には、標準ではインストールされないパッケージが必要です。足りないものがあると Imervue が知らせ、多くの場合はその場でインストールするかどうかを尋ねます。

| パッケージ | 使えるようになる機能 |
|---|---|
| `pillow-heif`、`pillow-jxl-plugin` | HEIC / HEIF と JPEG XL のファイル |
| `opencv-python<5` | HDR マージ、パノラマ合成、フォーカススタッキング、ヒーリングブラシ、顔検出 |
| `onnxruntime`、`huggingface_hub` | 文章による画像検索、自動タグ付け、AI 画像拡大 |
| `reportlab` | 印刷レイアウト |
| `sounddevice`、`mediapipe` | パペットのリップシンクとウェブカメラによるトラッキング |
| [Rigora](https://github.com/Jeffrey-Tool-Projects/Rigora) | パペットとデスクトップペットのワークスペース。それぞれのタブに **Rigora をインストール** ボタンがある |

PyPI の wheel と Windows の実行ファイル版には、現像とペイントを高速化するコンパイル済みカーネルが入っています。ソースからビルドする方法は[ユーザーガイド](https://imervue.readthedocs.io/en/latest/ja/index.html)で説明しています。

## はじめの一歩

1. **フォルダーを開きます。** **ファイル > フォルダーを開く** を選ぶか、ウィンドウにフォルダーをドロップします。
2. **サムネイルをクリックします。** 写真がキャンバス全体に表示されます。ホイールで拡大・縮小、ドラッグで移動、矢印キーで次の写真に進み、`Esc` で一覧に戻ります。
3. **撮った写真をキーボードで選り分けます。** `1`～`5` で評価、`P` で採用、`Shift+X` で却下、`F1`～`F5` で色を付けます。そのあと **その他のフィルター** で、必要な写真だけを表示できます。マーク用のキーや `Delete` を長押ししても、操作は一度だけです。
4. **写真を現像**します。**修正** タブのスライダーが元のファイルを変えることはありません。`E` を押すと、このタブの描画ツールが直接開きます。
5. **保存します。** **コピーを保存…** を使うか、複数の写真を選択して右クリック > **一括操作** > **一括エクスポート** を選びます。

コマンドが見つからないときは、`Ctrl+Shift+P` でコマンドパレットを開いてください。すべてのメニュー項目がキーとともに並んでいます。

![コマンドパレット。評価で絞り込むコマンドが並ぶ](../Description/Images/ja/palette.webp)

## 機能の紹介

### 閲覧と整理

![サムネイル一覧で開いたフォルダー。評価、カラーラベル、採用／却下のフラグが付いている](../Description/Images/ja/browse.webp)

- JPEG、PNG、TIFF、WebP、AVIF、GIF、SVG、PSD、JPEG 2000 などの画像、主要メーカー各社のカメラ RAW、音声付きの動画を開けます
- サムネイル一覧、並べ替えできるリスト、2 枚並べての表示、漫画向けの右開きの見開き表示、2 台目のモニターへのミラー表示があります
- 右クリックまたは Shift + F10 で写真のメニューを開けます
- 表示順にパスをコピーできます。サムネイルが表示されても元の写真を再度開けます
- 写真の場所を指定し直したり一覧から外したりしても、評価やメモは残ります
- 最近見たサムネイルを保持し、画面外のサムネイルは作成せずにファイル情報を表示します
- 絞り込みや名前の変更後も選択を保ち、ファイルを差し替えたときにサムネイルを更新します
- 先読みした写真が別のアプリで差し替えられた場合、切り替え時に新しい写真に保存された編集内容を適用します
- 一部の更新日時が表示できない場合も、選択を保ったまま解像度、ファイルサイズ、更新日時で並べ替えられます
- スクロールしながら評価やカラーラベルを確認でき、変更は並び順にすぐ反映されます
- リストで削除を取り消しても選択と並び順を維持
- Esc で最後に見た写真に戻ると、並べ替えが終わってもその行が表示されます
- 大半の PNG 画像はピクセルをデコードせずに解像度順に並べ替えられます
- 星、お気に入り、カラーラベル、採用／却下のフラグ、階層タグ、アルバム、ブックマーク、メモを付けられます
- ファイル名、更新日、評価、お気に入りで絞り込む間も、見つからない写真をバックグラウンドで確認します
- ショートカットで評価・採用・却下した後に次の写真へ進む設定
- カリングでは削除待ちの写真を除外します。ファイルツリーから別の写真を削除しても、表示中の写真は変わりません。大きなフォルダーで写真を 1 枚ずつ削除しても、毎回サムネイルの索引全体を作り直さずに済みます。
- フィルターで非表示の写真も、ファイルツリーから削除した後に復元できます
- 削除保留中の項目を含むフォルダーはファイルツリーに残ります
- スマートアルバム、類似画像検索、文章による検索に加え、タイムライン、カレンダー、マップでも探せます
- 名前の変更、形式の変換、書き出し、位置情報の付加、メタデータの削除をまとめて行えます。Imervue で写真を移動したときや名前の変更を検出したときも、評価とタグを引き継ぎます
- 評価、タイトル、キーワード、カラーラベルを、XMP を通じて Lightroom、Bridge、darktable、digiKam とやり取りできます
- JPEG を削除しても RAW と共有している XMP は保持
- 削除保留中の写真や付属ファイルが変更された場合や確認できない場合は保持。リストで Delete キーを押したときも、ファイルとサムネイルの版を照合します。

### 元の写真を残したまま現像

![露出、コントラスト、彩度を調整した修正タブ](../Description/Images/ja/modify.webp)

- 露出、ホワイトバランス、階調、トーンカーブ、`.cube` LUT、スプリットトーン、ローカルマスク、レイヤーは写真ごとのレシピとして保存されるので、いつでも変更やリセットができます
- プリセットの一括適用と、変更した項目だけを統合する操作に対応。サムネイルとフィルムストリップにも編集が反映されます
- プリセットの保存と名前の変更に対応。同じ名前で保存する際は上書き前に確認します
- フォルダーに届く写真にプリセットを一括適用します。サブフォルダーも対象にできます
- ヒーリング、コピースタンプ、レンズ補正、ノイズ軽減、HDR マージ、パノラマ合成、フォーカススタッキングは、結果を新しいファイルに保存します
- **元ファイルを上書き** は先に確認を表示します。上書きしても、**ファイル > 上書きしたファイルを復元…** で以前の状態に戻せます
- 元のファイルが別の写真に置き換わったことを検出すると、上書きを中止します

### 描画とアニメーション

![ツールパレットとカラーパネルを表示したペイントタブ](../Description/Images/ja/paint.webp)

- **ペイント** には、27 種類のツール、筆圧対応のブラシ、マスク、クリッピングと描画モード、漫画のコマ割り、トーン、集中線、オニオンスキン付きのフレーム一覧、タイムラプスの一時停止と再開、プレビュー、書き出しサイズの見積もり、自動保存があります
- **パペット** では、PNG や PSD から、または Live2D 公式の SDK を使って Live2D Cubism モデルからリグを作り、モーションを記録し、OBS に配信できます。**デスクトップペット** は、同じリグをデスクトップで動かします

### 動画編集

![動画編集タブ。タイムラインに 2 つの区間がある](../Description/Images/ja/video.webp)

- 元のファイルを変更せずに区間を調整、分割、複製、並べ替え、速度、サイズ、回転、音量を変更できます。変更していない元の動画を開き直すと、カットリストが復元されます。
- `P` で編集結果をプレビューし、元の動画でもプレビューでも `Ctrl+G` で指定した時刻へ移動できます。`Delete` を長押ししても、削除されるのは 1 区間だけです。
- 長いリストでは番号でつなぎ目に移動できます。音声が途切れた区間はプレビューでも書き出しでも無音のままです。
- 動画を無音に設定しても M4A の音量を調整できます。進捗が表示される前でも書き出しをキャンセルできます。
- Windows で数百の区間をまとめてプレビュー、書き出しできます。短い区間でもタイミングがずれず、開始位置の静止画も残ります。
- 動画編集で空のトラックやフレーム不足を検出した場合は既存のファイルを保持します。動画編集とタイムラプスのどちらも、書き出し中に保存先のファイルが変わった場合は上書きしません。
- フレームを動画と同じフォルダーに PNG で保存しながら、編集を続けられます。重複する名前には連番が付きます。動画編集の保存メッセージにポインターを合わせるとフルパスを確認できます。

## 覚えておくと便利なキー

| キー | 操作 |
|---|---|
| `Left` / `Right` | 前の画像 / 次の画像 |
| `Esc` | サムネイルに戻る |
| `F` / `Shift+Tab` | フルスクリーン / 画像以外をすべて隠す |
| `W` / `Shift+W` / `Home` | 幅に合わせる / 高さに合わせる / 全体を表示 |
| `1`～`5` / `0` | 星 / お気に入り |
| `P` / `Shift+X` / `U` | 採用 / 却下 / フラグを外す |
| `F1`～`F5` | カラーラベル |
| `E` / `R` | 修正タブで注釈 / 時計回りに回転 |
| `Ctrl+F` / `Ctrl+G` | 名前で検索 / 番号へ移動 |
| `Ctrl+L` | グリッドとリストの切り替え |
| `Delete` / `Ctrl+Z` | 削除 / 直近の有効な操作を元に戻す。`ファイル` > `ごみ箱` で復元。パスを確認できます。残した写真は元の位置に戻ります |
| `Ctrl+Shift+P` | コマンドパレット |

すべてのキーは **ヘルプ > キーボード・マウスのショートカット** で確認でき、**ファイル > キーボードショートカット** で変更できます。

## コマンドライン

```bash
python -m Imervue photo.jpg          # 画像を開く。複数のファイルはタブで開く
python -m Imervue path/to/folder     # フォルダーを開く
python -m Imervue --new-window       # 開いているウィンドウを使わず、別のウィンドウを開く
python -m Imervue --software_opengl  # グラフィックスカードなしで実行する
```

`Imervue.cli` は、ウィンドウを開かずに画像ツールを実行します。スクリプトやサーバーで使えます。

```bash
python -m Imervue.cli resize photos/ --max 1600 --out web/
python -m Imervue.cli watermark a.jpg --text "(c) Me" --corner bottom-right
python -m Imervue.cli crop a.jpg --x 0 --y 0 --width 800 --height 600
```

| 種類 | サブコマンド |
|---|---|
| 変換とサイズ | `convert`、`resize`、`thumbnail`、`optimize`、`auto-orient`、`strip` |
| 合成と書き込み | `watermark`、`collage`、`anaglyph`、`frame` |
| 調整 | `crop`、`rotate`、`levels`、`curve`、`auto-color-balance`、`channel-mixer`、`local-contrast`、`clahe`、`dehaze`、`split-toning`、`tone-equalizer`、`detail-equalizer`、`filmic-tonemap`、`graduated-density`、`lens-correction`、`defringe`、`film-negative` |
| エフェクト | `dither`、`distort`、`painterly`、`solarize`、`glow`、`velvia`、`emboss`、`colormap`、`false-color`、`gradient-map`、`posterize`、`film-grain`、`pixel-sort`、`polar`、`kaleidoscope`、`frosted-glass` |
| 情報の表示 | `info`、`stats`、`metadata`、`xmp`、`gps`、`dominant-colors`、`sharpness`、`statistics`、`histogram`、`ocr`、`ela` |
| フォルダーと場所 | `list-images`、`search`、`similar`、`collection-stats`、`reverse-geocode` |
| 動画とパペット | `video-frame`、`puppet-from-png`、`puppet-inspect`、`puppet-validate`、`puppet-schema` |
| 連続処理 | `preset`、`pipeline`、`list-ops` |

オプションは `python -m Imervue.cli <subcommand> --help` で確認できます。結果は元のファイルの隣か、`--out` で指定した場所に書き出されます。`--overwrite` を付けないかぎり、既存のファイルはそのまま残ります。

## MCP サーバー

Imervue には [Model Context Protocol](https://modelcontextprotocol.io) サーバーが入っていて、AI アシスタントがウィンドウを開かずに画像ツールを使えます。プロジェクト設定を読み込むクライアントなら、リポジトリの `.mcp.json` で設定が済みます。ほかのクライアントでは、MCP の設定に次の内容を追加してください。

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

| 種類 | ツール |
|---|---|
| 読み取り | `list_images`、`read_image_metadata`、`read_xmp_tags`、`image_thumbnail`、`extract_gps`、`reverse_geocode`、`ocr_text`、`extract_video_frame` |
| 分析 | `image_statistics`、`quality_metrics`、`read_histogram`、`sharpness_score`、`dominant_colors`、`error_level_analysis` |
| 検索 | `search_images`、`find_similar`、`collection_stats` |
| 変換と合成 | `convert_format`、`resize_image`、`crop_image`、`rotate_image`、`apply_watermark`、`apply_frame`、`build_collage` |
| 調整 | `levels_image`、`curve_image`、`auto_color_balance_image`、`channel_mixer_image`、`local_contrast_image`、`clahe_image`、`dehaze_image`、`split_toning_image`、`tone_equalizer_image`、`detail_equalizer_image`、`filmic_tonemap_image`、`graduated_density_image`、`lens_correction_image`、`defringe_image`、`film_negative_image` |
| エフェクト | `solarize_image`、`glow_image`、`velvia_image`、`emboss_image`、`colormap_image`、`false_color_image`、`gradient_map_image`、`posterize_image`、`dither_image`、`pixel_sort_image`、`polar_image`、`kaleidoscope_image`、`frosted_glass_image`、`film_grain_image`、`distort_image` |
| パペット | `puppet_from_png`、`puppet_inspect`、`puppet_validate`、`puppet_schema` |

プロンプトも 4 つあります：`caption_image`、`suggest_edits`、`analyze_composition`、`flag_issues`。

## プラグイン

**プラグイン > プラグインをダウンロード** から、AI による背景除去、ノイズ除去、オブジェクト除去、GPU 一括エクスポート、クラウド共有、スペイン語の表示言語などを追加できます。配布元は [Imervue_Plugins](https://github.com/Jeffrey-Plugin-Repos/Imervue_Plugins) で、更新があるものには一覧で印が付きます。

自分で作るには、`plugins/` にパッケージを置き、その `__init__.py` で `plugin_class` に `ImervuePlugin` のサブクラスを設定して、必要なフックをオーバーライドします。

| フック | 呼ばれるとき |
|---|---|
| `on_plugin_loaded`、`on_plugin_unloaded` | プラグインの開始後と、再読み込みの前またはウィンドウが閉じる前 |
| `on_build_main_tabs`、`on_build_menu_bar`、`on_build_context_menu` | タブ、プラグインメニュー、右クリックメニューを組み立てるとき |
| `on_folder_opened`、`on_image_loaded`、`on_image_switched`、`on_image_deleted` | ビューアーがフォルダーを開いたとき、画像の読み込み・切り替え・削除のとき |
| `on_key_press` | キーが押されるたび。`True` を返すと、そのキー入力を消費する |
| `on_pet_created` | デスクトップペットのウィンドウができたとき |
| `on_app_closing` | 最後のウィンドウが閉じるとき |
| `register_languages`、`get_translations` | 表示言語の追加、または既存の言語への文字列の追加 |

すべての説明とサンプルは [PLUGIN_DEV_GUIDE.md](../PLUGIN_DEV_GUIDE.md) にあります。

## 言語、設定、ログ

表示言語は、英語、繁体字中国語、簡体字中国語、日本語、韓国語から選べ、プラグインでスペイン語も追加できます。**表示 > 言語** で選ぶと、すぐに切り替わります。テーマは **ファイル > 環境設定** に 7 種類あり、既定はモダンダークです。

設定はプログラムの隣の `user_setting.json` に保存されます。**ファイル > プロファイル** を使うと、複数の設定を並べて使い分けられます。問題が起きたときは、**ヘルプ > サポート用バンドルを生成…** でログと設定を zip に保存し、[issue](https://github.com/Jeffrey-Tool-Projects/Imervue/issues) に添付してください。個人のパスと認証情報は取り除かれます。

## ドキュメント

| 資料 | 内容 |
|---|---|
| [ユーザーガイド](https://imervue.readthedocs.io/en/latest/ja/index.html) | すべての機能、メニュー項目、キー、オプション（10 言語） |
| [パペットガイド](../puppet_guide.md) | 最初のリグ作りから OBS でのライブ配信までの手順 |
| [プラグインガイド](../PLUGIN_DEV_GUIDE.md) | プラグインの作成と公開 |
| [アーキテクチャ](../architecture.md) | コードの構成（開発に参加する方向け） |
| [セキュリティポリシー](../SECURITY.md) | 脆弱性を非公開で報告する方法 |

## ライセンス

[MIT](../LICENSE)。Copyright (c) 2026 JE-Chen。同梱しているサードパーティ製コンポーネントは [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md) に記載しています。
