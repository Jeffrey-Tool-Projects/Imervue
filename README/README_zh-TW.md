<p align="center">
  <img src="https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/main/Imervue.ico" alt="Imervue 標誌" width="112" height="112">
</p>

<h1 align="center">Imervue</h1>

<p align="center">
  瀏覽、整理、顯影、繪圖、剪片：一個桌面程式，照顧裝滿圖片的資料夾。
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <strong>繁體中文</strong> ·
  <a href="README_zh-CN.md">简体中文</a> ·
  <a href="README_ja.md">日本語</a> ·
  <a href="README_ko.md">한국어</a> ·
  <a href="README_es.md">Español</a> ·
  <a href="README_fr.md">Français</a> ·
  <a href="README_de.md">Deutsch</a> ·
  <a href="README_pt-BR.md">Português (BR)</a> ·
  <a href="README_ru.md">Русский</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/Imervue/"><img src="https://img.shields.io/pypi/v/Imervue" alt="PyPI 版本"></a>
  <a href="https://imervue.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/imervue/badge/?version=latest" alt="文件建置狀態"></a>
  <img src="https://img.shields.io/badge/python-%3E%3D3.11-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey" alt="Windows、macOS 與 Linux">
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT 授權"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_zh-tw.mp4"><img src="../Description/Images/intro_zh-tw.webp" alt="介紹影片：在 Imervue 裡看圖、評分、修圖、繪圖與剪影片" width="800"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_zh-tw.mp4"><strong>觀看介紹影片</strong></a>（一分鐘多一點，沒有聲音）<br>
  其他語言：<a href="../Description/Video/intro_en.mp4">English</a>、<a href="../Description/Video/intro_zh-cn.mp4">简体中文</a>、<a href="../Description/Video/intro_ja.mp4">日本語</a>、<a href="../Description/Video/intro_ko.mp4">한국어</a>
</p>

Imervue 用顯示卡繪製畫面，大型照片資料夾也能很快開啟；其餘工作也都在同一個視窗裡完成：評分與分揀、標籤與搜尋、非破壞性顯影、繪圖，以及剪輯影片。它在你自己的電腦上執行，不需要帳號，而且除非你要它寫入，否則不會動到原始檔案。

本專案仍在積極開發中，在 PyPI 上標示為 Pre-Alpha。

## 跟著 GIF 做五個練習

[下載 18 張風景圖（ZIP，10.4 MiB）](../Description/Examples/landscapes.zip)，解壓縮後把資料夾拖進 Imervue。剪片練習請另外下載[介紹影片（MP4）](../Description/Video/intro_zh-tw.mp4)。

| GIF 示範 | 跟著做 |
|---|---|
| [為照片評分](../Description/Images/zh-tw/rate.gif) | 選取 `DSC_2101.jpg`，按 `5` 給五顆星。再給 `DSC_2106.jpg` 五顆星。按 `P` 可以把選取的照片標為保留。 |
| [找出五星照片](../Description/Images/zh-tw/filter.gif) | 按 `Ctrl+Shift+P`，輸入「依評分」，選擇 ★★★★★ 後按 `Enter`。縮圖牆上就只剩剛才評為五星的兩張照片。 |
| [比較修圖前後](../Description/Images/zh-tw/develop.gif) | 在 **修改** 分頁開啟 `DSC_2106.jpg`，拉高對比。按住 `\` 看原來的色調，放開就能看到調整後的效果。 |
| [在湖景上畫花枝](../Description/Images/zh-tw/paint.gif) | 在 **繪圖** 分頁開啟 `DSC_2101.jpg`。新增圖層，畫出深色樹枝，再點上粉色花朵。隱藏這個圖層，就能看到原來的湖景。 |
| [擷取影片片段](../Description/Images/zh-tw/cut.gif) | 在 **影片編輯** 分頁開啟 MP4。移到 `00:43` 按 `I` 設起點，移到 `00:49` 按 `O` 設終點。按 `A` 加入片段，再按 `P` 預覽。選擇 GIF 格式，匯出這六秒的繪圖過程。 |

## 視窗裡有什麼

| 分頁 | 用途 |
|---|---|
| **Imervue** | 瀏覽資料夾、觀看圖片與影片、評分、分揀、加標籤、搜尋，以及執行批次工作 |
| **修改**（Modify） | 用滑桿、曲線、LUT 與遮罩為照片顯影，並可裁切、修圖與加上註解 |
| **繪圖**（Paint） | 用筆刷與圖層繪圖、畫漫畫、製作影格動畫，開啟與儲存 PSD |
| **影片編輯**（Video Edit） | 剪接與預覽影片，可從長片中擷取相隔較遠的片段，匯出為 MP4、WebM、GIF 或音訊 |
| **偶動畫**（Puppet） | 為 2D 角色綁骨並製作動畫；從 **工具 > 工作區** 開啟 |
| **桌面寵物**（Desktop Pet） | 讓那個角色出現在你的桌面上；從 **工具 > 工作區** 開啟 |

## 安裝

你需要 Python 3.11 以上版本，以及支援 OpenGL 的顯示卡驅動程式。沒有 OpenGL 時，請加上 `--software_opengl` 啟動。

```bash
pip install Imervue
python -m Imervue
```

在 Windows 上也可以改用現成的程式：從 [發行頁面](https://github.com/Jeffrey-Tool-Projects/Imervue/releases) 下載 `Imervue-windows-x64-<version>.zip`，解壓縮後執行 `Imervue.exe`。

從原始碼執行：

```bash
git clone https://github.com/Jeffrey-Tool-Projects/Imervue.git
cd Imervue
pip install -r requirements.txt
python -m Imervue
```

有些功能需要預設不會安裝的套件。缺少套件時 Imervue 會告訴你，很多時候還能直接替你安裝。

| 套件 | 增加的功能 |
|---|---|
| `pillow-heif`、`pillow-jxl-plugin` | HEIC / HEIF 與 JPEG XL 檔案 |
| `opencv-python<5` | HDR 合成、全景接圖、景深合成、修復筆刷、人臉偵測 |
| `onnxruntime`、`huggingface_hub` | 用文字描述搜尋、自動標記、AI 放大 |
| `reportlab` | 列印排版 |
| `sounddevice`、`mediapipe` | 偶動畫的對嘴與攝影機追蹤 |
| [Rigora](https://github.com/Jeffrey-Tool-Projects/Rigora) | 偶動畫與桌面寵物工作區；兩個分頁都有 **安裝 Rigora** 按鈕 |

PyPI 的 wheel 與 Windows 程式內含編譯好的核心，能加快顯影與繪圖。[使用手冊](https://imervue.readthedocs.io/en/latest/zh-tw/index.html) 說明如何從原始碼建置這些核心。

## 第一次使用

1. **開啟資料夾**：選擇 **檔案 > 開啟資料夾**，或直接把資料夾拖進視窗。
2. **點一下縮圖**，照片就會佔滿整個畫布。滾輪縮放，拖曳平移，方向鍵換到下一張，`Esc` 回到縮圖牆。
3. **用鍵盤挑照片**：`1`–`5` 評分，`P` 標為保留，`Shift+X` 標為剔除，`F1`–`F5` 設定顏色。接著用 **更多篩選** 只顯示你要的照片。長按標記鍵或 `Delete` 只會執行一次。
4. 在 **修改** 分頁**顯影照片**，滑桿不會改動檔案。按 `E` 會直接開啟這個分頁的繪圖工具。
5. **儲存**：按 **另存副本…**；要處理多張照片，就先選取，再按右鍵 > **批次操作** > **批次匯出**。

找不到指令？按 `Ctrl+Shift+P` 開啟指令面板，裡面列出所有選單項目與對應的按鍵。

![指令面板，列出依評分篩選的指令](../Description/Images/zh-tw/palette.webp)

## 功能一覽

### 瀏覽與整理

![在縮圖牆上開啟的資料夾，縮圖帶有評分、色彩標籤與分揀標記](../Description/Images/zh-tw/browse.webp)

- 可開啟 JPEG、PNG、TIFF、WebP、AVIF、GIF、SVG、PSD、JPEG 2000 等格式、各大廠牌的相機 RAW，以及有聲音的影片
- 縮圖牆、可排序的清單、兩張圖片並排、適合漫畫的右至左雙頁，以及第二螢幕鏡像
- 按滑鼠右鍵或 Shift + F10 開啟照片選單
- 依清單順序複製路徑。即使縮圖已顯示，也可重試開啟原圖
- 重新定位照片或從檢視中移除時，保留評分和備註
- 捲動清單查看檔案資訊時，略過畫面外的縮圖，並保留最近看過的縮圖
- 切換篩選或重新命名後保留選取，替換檔案後更新縮圖
- 若其他程式替換了預載的照片，切換時會開啟新照片並套用它自己的編輯設定
- 依解析度、檔案大小或修改時間排序時保留選取，即使有些日期無法顯示也一樣
- 捲動時就能查看評分和色標，更改標記後照片會依排序移到新位置
- 在清單中復原刪除時，保留選取範圍和排序
- 按 Esc 回到最後查看的照片，排序完成後仍看得到該列
- 依解析度排序時，多數 PNG 照片可略過像素解碼
- 星等、最愛、色彩標籤、保留 / 剔除標記、階層式標籤、相簿、書籤與筆記
- 依檔名、修改日期、評分或最愛篩選，同時在背景檢查遺失照片
- 可選擇用快捷鍵評分、保留或剔除照片後自動前進到下一張
- 分揀會略過待刪照片。從檔案樹刪除其他照片時，會保留目前檢視的照片。在大型資料夾逐張刪除照片時，不必每按一次刪除鍵就重建整份縮圖索引。
- 從檔案樹刪除被篩選條件隱藏的照片，也可以復原
- 若資料夾內還有待刪項目，檔案樹會先保留該資料夾
- 智慧相簿、相似圖片搜尋、用文字描述搜尋，以及時間軸、行事曆與地圖檢視
- 批次重新命名、轉檔、匯出、加上地理標記與移除中繼資料。在 Imervue 中移動照片或偵測到照片改名時，會保留評分和標籤
- 透過 XMP 與 Lightroom、Bridge、darktable 和 digiKam 交換評分、標題、關鍵字與色彩標籤
- 刪除 JPEG 時保留與 RAW 原檔共用的 XMP
- 清除待刪項目時，保留已變更或無法核對的照片與附屬檔案。在清單按下 Delete 時，也會比對檔案與縮圖的版本。

### 顯影不傷原檔

![修改分頁，已調整曝光、對比與飽和度](../Description/Images/zh-tw/modify.webp)

- 曝光、白平衡、各色調區段、色調曲線、`.cube` LUT、色調分離、局部遮罩與圖層都存成照片的「配方」，隨時可以修改或重設
- 將預設集一次套用到多張照片，或只合併有調整的項目。縮圖牆和底片列會同步更新
- 儲存或重新命名預設集。儲存同名預設集前，Imervue 會先詢問是否覆寫
- 監看資料夾，整批為新照片套用預設集。可選擇是否包含子資料夾
- 修復筆刷、複製印章、鏡頭校正、降噪、HDR 合成、全景接圖與景深合成會另存新檔
- **覆寫原檔** 會先詢問，之後也能用 **檔案 > 還原被覆寫的檔案…** 找回先前的版本
- 若偵測到原檔已換成另一張照片，Imervue 會停止覆寫

### 繪圖與動畫

![繪圖分頁的工具列與顏色面板](../Description/Images/zh-tw/paint.webp)

- **繪圖** 有 27 種工具、支援筆壓的筆刷、遮罩、剪裁與混合模式、漫畫分鏡、網點與集中線、附洋蔥皮的影格列、可暫停與繼續的縮時錄製、影片預覽與匯出容量預估，以及自動儲存
- **偶動畫** 可從 PNG 或 PSD 建立綁骨角色，也可透過 Live2D 官方 SDK 從 Live2D Cubism 模型建立，還能錄製動作並直播到 OBS；**桌面寵物** 則讓同樣的角色在桌面上活動

### 影片編輯

![影片編輯分頁，時間軸上有兩個片段](../Description/Images/zh-tw/video.webp)

- 修剪、分割、複製與重新排列片段，調整速度、尺寸、旋轉與音量，保留原始檔案。重新開啟未變動的原始影片時，會還原剪輯清單。
- 按 `P` 試看剪輯成果。在原片或預覽按 `Ctrl+G` 可跳到指定時間。長按 `Delete` 只移除一個片段。
- 接點多時可依編號分組跳轉。預覽與匯出都會保留音軌中斷時的靜音。
- 影片設為靜音時，仍可調整 M4A 音量。匯出時即使尚未顯示進度也能取消。
- 在 Windows 上也能一次預覽或匯出數百個片段。剪接短片段時能維持時間準確，並保留起點的靜止畫面。
- 影片剪輯若偵測到空白軌道或影格不足，會保留原有的目標檔。剪輯與縮時影片匯出期間，若目標檔有變更，系統也會停止寫入。
- 可在影片所在的資料夾另存 PNG 影格，儲存期間仍可繼續剪輯。重複儲存時會自動編號。將滑鼠停在剪輯頁面的儲存提示上，可查看完整路徑。

## 常用按鍵

| 按鍵 | 動作 |
|---|---|
| `Left` / `Right` | 上一張 / 下一張圖片 |
| `Esc` | 回到縮圖 |
| `F` / `Shift+Tab` | 全螢幕 / 只留下圖片，隱藏其他一切 |
| `W` / `Shift+W` / `Home` | 適應寬度 / 適應高度 / 顯示整張圖片 |
| `1`–`5` / `0` | 星等 / 最愛 |
| `P` / `Shift+X` / `U` | 保留 / 剔除 / 清除標記 |
| `F1`–`F5` | 色彩標籤 |
| `E` / `R` | 在修改分頁加上註解 / 順時針旋轉 |
| `Ctrl+F` / `Ctrl+G` | 依名稱搜尋 / 依編號跳轉 |
| `Ctrl+L` | 切換縮圖格與清單 |
| `Delete` / `Ctrl+Z` | 刪除 / 依序復原編輯與刪除。可從 `檔案` > `資源回收筒` 還原，確認前可核對路徑。選擇保留的照片會回到原位 |
| `Ctrl+Shift+P` | 指令面板 |

**說明 > 鍵盤與滑鼠快捷鍵** 列出所有按鍵，**檔案 > 鍵盤快捷鍵** 可以更改它們。

## 命令列

```bash
python -m Imervue photo.jpg          # 開啟圖片；多個檔案會各開一個分頁
python -m Imervue path/to/folder     # 開啟資料夾
python -m Imervue --new-window       # 另開一個視窗，不使用已開啟的視窗
python -m Imervue --software_opengl  # 不使用顯示卡執行
```

`Imervue.cli` 不必開啟視窗就能執行圖片工具，適合腳本與伺服器：

```bash
python -m Imervue.cli resize photos/ --max 1600 --out web/
python -m Imervue.cli watermark a.jpg --text "(c) Me" --corner bottom-right
python -m Imervue.cli crop a.jpg --x 0 --y 0 --width 800 --height 600
```

| 類別 | 子指令 |
|---|---|
| 轉檔與尺寸 | `convert`、`resize`、`thumbnail`、`optimize`、`auto-orient`、`strip` |
| 組合與標示 | `watermark`、`collage`、`anaglyph`、`frame` |
| 調整 | `crop`、`rotate`、`levels`、`curve`、`auto-color-balance`、`channel-mixer`、`local-contrast`、`clahe`、`dehaze`、`split-toning`、`tone-equalizer`、`detail-equalizer`、`filmic-tonemap`、`graduated-density`、`lens-correction`、`defringe`、`film-negative` |
| 效果 | `dither`、`distort`、`painterly`、`solarize`、`glow`、`velvia`、`emboss`、`colormap`、`false-color`、`gradient-map`、`posterize`、`film-grain`、`pixel-sort`、`polar`、`kaleidoscope`、`frosted-glass` |
| 報告 | `info`、`stats`、`metadata`、`xmp`、`gps`、`dominant-colors`、`sharpness`、`statistics`、`histogram`、`ocr`、`ela` |
| 資料夾與地點 | `list-images`、`search`、`similar`、`collection-stats`、`reverse-geocode` |
| 影片與偶動畫 | `video-frame`、`puppet-from-png`、`puppet-inspect`、`puppet-validate`、`puppet-schema` |
| 串接多個步驟 | `preset`、`pipeline`、`list-ops` |

`python -m Imervue.cli <subcommand> --help` 會列出該子指令的選項。輸出檔寫在來源旁邊或 `--out` 指定的位置；已存在的檔案會保留，除非加上 `--overwrite`。

## MCP 伺服器

Imervue 內建 [Model Context Protocol](https://modelcontextprotocol.io) 伺服器，讓 AI 助理不必開啟視窗，就能使用它的圖片工具。倉庫裡的 `.mcp.json` 已經替會讀取專案設定的客戶端設定好；其他客戶端請把以下內容加入它的 MCP 設定：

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

| 類別 | 工具 |
|---|---|
| 讀取 | `list_images`、`read_image_metadata`、`read_xmp_tags`、`image_thumbnail`、`extract_gps`、`reverse_geocode`、`ocr_text`、`extract_video_frame` |
| 分析 | `image_statistics`、`quality_metrics`、`read_histogram`、`sharpness_score`、`dominant_colors`、`error_level_analysis` |
| 尋找 | `search_images`、`find_similar`、`collection_stats` |
| 轉檔與組合 | `convert_format`、`resize_image`、`crop_image`、`rotate_image`、`apply_watermark`、`apply_frame`、`build_collage` |
| 調整 | `levels_image`、`curve_image`、`auto_color_balance_image`、`channel_mixer_image`、`local_contrast_image`、`clahe_image`、`dehaze_image`、`split_toning_image`、`tone_equalizer_image`、`detail_equalizer_image`、`filmic_tonemap_image`、`graduated_density_image`、`lens_correction_image`、`defringe_image`、`film_negative_image` |
| 效果 | `solarize_image`、`glow_image`、`velvia_image`、`emboss_image`、`colormap_image`、`false_color_image`、`gradient_map_image`、`posterize_image`、`dither_image`、`pixel_sort_image`、`polar_image`、`kaleidoscope_image`、`frosted_glass_image`、`film_grain_image`、`distort_image` |
| 偶動畫 | `puppet_from_png`、`puppet_inspect`、`puppet_validate`、`puppet_schema` |

另外提供四個 prompt：`caption_image`、`suggest_edits`、`analyze_composition` 與 `flag_issues`。

## 外掛

**插件 > 下載插件** 可安裝額外功能，例如 AI 去背、降噪、移除物件、GPU 批次匯出、雲端分享與西班牙文介面。外掛來自 [Imervue_Plugins](https://github.com/Jeffrey-Plugin-Repos/Imervue_Plugins)，清單會標示哪些有更新。

想自己寫外掛，就在 `plugins/` 放一個套件，在它的 `__init__.py` 把 `plugin_class` 設為 `ImervuePlugin` 的子類別，再覆寫你需要的鉤子：

| 鉤子 | 呼叫時機 |
|---|---|
| `on_plugin_loaded`、`on_plugin_unloaded` | 外掛啟動之後；外掛重新載入或所屬視窗關閉之前 |
| `on_build_main_tabs`、`on_build_menu_bar`、`on_build_context_menu` | 建立分頁、插件選單與右鍵選單時 |
| `on_folder_opened`、`on_image_loaded`、`on_image_switched`、`on_image_deleted` | 檢視器開啟資料夾，以及載入、切換或刪除圖片時 |
| `on_key_press` | 每次按下按鍵時；回傳 `True` 表示已處理該按鍵 |
| `on_pet_created` | 桌面寵物的視窗建立之後 |
| `on_app_closing` | 最後一個視窗關閉時 |
| `register_languages`、`get_translations` | 用來新增語言，或為既有語言補充字串 |

[PLUGIN_DEV_GUIDE.md](../PLUGIN_DEV_GUIDE.md) 有完整的參考說明與範例。

## 語言、設定與記錄檔

介面內建英文、繁體中文、簡體中文、日文與韓文，西班牙文則以外掛提供；用 **檢視 > 語言** 切換後立即生效。**檔案 > 偏好設定** 有七種主題，預設為「現代深色」。

設定存放在程式旁邊的 `user_setting.json`，**檔案 > 個人設定檔** 可同時保存多組設定。遇到問題時，**說明 > 產生支援回報壓縮檔…** 會把記錄檔與設定存成 zip，並移除個人路徑與憑證；請把它附在你的 [issue](https://github.com/Jeffrey-Tool-Projects/Imervue/issues) 中。

## 說明文件

| 文件 | 內容 |
|---|---|
| [使用手冊](https://imervue.readthedocs.io/en/latest/zh-tw/index.html) | 所有功能、選單項目、按鍵與選項，共十種語言 |
| [偶動畫指南](../puppet_guide.zh-TW.md) | 從第一個綁骨角色到 OBS 直播的完整教學 |
| [外掛指南](../PLUGIN_DEV_GUIDE.md) | 撰寫與發布外掛 |
| [架構](../architecture.md) | 程式碼的組織方式，寫給貢獻者 |
| [安全性政策](../SECURITY.md) | 如何私下回報漏洞 |

## 授權

[MIT](../LICENSE)。Copyright (c) 2026 JE-Chen。內附的第三方元件列在 [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md)。
