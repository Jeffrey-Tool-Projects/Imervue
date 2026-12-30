# Imervue 架構全覽 (architecture_explore)

> 產出日期：2026-08-03（全樹掃描）· 最後同步：2026-12-30 · 對應提交見 `git log -1 -- architecture_explore.md` · 分支 `dev` · 版本 `1.0.102`
>
> 本文件是一次「全樹掃描」的結果：以 AST 逐檔擷取模組 docstring、類別與公開函式，
> 再交叉比對實際程式碼撰寫而成。散文用繁體中文，模組名 / 路徑 / 型別一律保留英文。

---

## 目錄

1. [一句話定位](#1-一句話定位)
2. [規模統計](#2-規模統計)
3. [執行入口與啟動流程](#3-執行入口與啟動流程)
4. [頂層結構：一個主視窗、五個分頁](#4-頂層結構一個主視窗五個分頁)
5. [分層與依賴規則](#5-分層與依賴規則)
6. [套件逐一說明](#6-套件逐一說明)
   - [6.1 `Imervue/`（根層）](#61-imervue根層)
   - [6.2 `Imervue/system/`](#62-imervuesystem)
   - [6.3 `Imervue/user_settings/`](#63-imervueuser_settings)
   - [6.4 `Imervue/multi_language/`](#64-imervuemulti_language)
   - [6.5 `Imervue/sessions/`](#65-imervuesessions)
   - [6.6 `Imervue/macros/`](#66-imervuemacros)
   - [6.7 `Imervue/external/`](#67-imervueexternal)
   - [6.8 `Imervue/export/`](#68-imervueexport)
   - [6.9 `Imervue/image/`](#69-imervueimage純運算核心)
   - [6.10 `Imervue/gpu_image_view/`](#610-imervuegpu_image_view)
   - [6.11 `Imervue/library/`](#611-imervuelibrary)
   - [6.12 `Imervue/gui/`](#612-imervuegui)
   - [6.13 `Imervue/menu/`](#613-imervuemenu)
   - [6.14 `Imervue/paint/`](#614-imervuepaint)
   - [6.15 外部 `rigora.puppet`](#615-外部-rigorapuppet)
   - [6.16 外部 `rigora.desktop_pet`](#616-外部-rigoradesktop_pet)
   - [6.17 `Imervue/plugin/`](#617-imervueplugin)
   - [6.18 `Imervue/mcp_server/`](#618-imervuemcp_server)
   - [6.19 `Imervue/native/`](#619-imervuenative)
   - [6.20 `Imervue/video_edit/`](#620-imervuevideo_edit)
7. [`plugins/` 外掛實作](#7-plugins-外掛實作)
8. [`tests/` 測試體系](#8-tests-測試體系)
9. [建置、封裝與 CI](#9-建置封裝與-ci)
10. [跨切面模式（重要）](#10-跨切面模式重要)
11. [持久化檔案一覽](#11-持久化檔案一覽)
12. [架構注意事項與已知陷阱](#12-架構注意事項與已知陷阱)

---

## 1. 一句話定位

Imervue = **Image + Immerse + View**。以 PySide6 + OpenGL 打造的桌面應用，同時是：

| 身分 | 對應分頁 | 核心套件 |
| --- | --- | --- |
| GPU 加速的圖片瀏覽器 / 相片庫 | Tab 0 `Imervue` | `gpu_image_view/`、`library/` |
| 非破壞性顯影（Lightroom 式 recipe） | Tab 1 `Modify` | `image/recipe*.py`、`gui/develop_panel.py` |
| 全功能點陣繪圖 / 漫畫工作區 | Tab 2 `Paint` | `paint/` |
| 2D 骨架人偶動畫（Live2D Cubism 相容） | Tab 3 `Puppet` | 外部 `rigora.puppet` |
| 桌面寵物懸浮視窗 | Tab 4 `Desktop Pet` | 外部 `rigora.desktop_pet` |

另有兩條**非 GUI** 的對外介面：`Imervue/cli.py`（headless 批次 CLI）與
`Imervue/mcp_server/`（Model Context Protocol server，把 58 個影像工具暴露給 LLM 代理）。

**必要相依只有 11 個套件**：PySide6、qt-material、Pillow、PyOpenGL(+accelerate)、numpy、
rawpy、imageio(+ffmpeg)、defusedxml、watchdog。所有重量級 / ML 相依都被推到 `plugins/`。

---

## 2. 規模統計

| 區域 | 檔案數 | 行數 |
| --- | ---: | ---: |
| `tests/` | 1,057 | 209,751 |
| `Imervue/paint/`（含 `docks/`、`tools/`） | 254 | 50,056 |
| `Imervue/gui/` | 285 | 47,497 |
| `Imervue/image/` | 157 | 17,123 |
| `Imervue/gpu_image_view/`（含 `actions/`、`images/`） | 101 | 17,448 |
| `Imervue/multi_language/` | 9 | 18,663 |
| `Imervue/mcp_server/` | 22 | 4,952 |
| `Imervue/library/` | 53 | 5,529 |
| `Imervue/menu/` | 28 | 4,700 |
| `Imervue/` 根層 | 17 | 2,250 |
| `Imervue/plugin/` | 24 | 3,526 |
| `Imervue/system/` | 42 | 4,705 |
| `Imervue/export/` | 8 | 1,036 |
| `Imervue/user_settings/` | 11 | 1,336 |
| `Imervue/sessions/` + `macros/` + `external/` | 8 | 800 |
| `Imervue/video_edit/` | 18 | 3,783 |
| `plugins/`（19 個外掛） | 94 | 17,260 |
| `scripts/`（開發與發佈工具） | 20 | 3,950 |
| `Imervue/native/`（另有 `_core.cpp`、`_develop.cpp`、`_effects.cpp`、`_blend.cpp`、`_common.hpp` 共 2,124 行 C++） | 2 | 428 |
| **總計** | **2,210** | **414,793** |

其中 `Imervue/` 套件本身 1037 檔 / 183,412 行。

測試碼與產品碼比約 **1.04 : 1**（208,976 vs 200,667 行，產品碼含 `plugins/`）。

> 掃描各區域 Python 檔案並排除 `__pycache__`；不含外部 Rigora、`.audit/`、虛擬環境或建置產物。

---

## 3. 執行入口與啟動流程

進入點：`Imervue/__main__.py`（`py -m Imervue`）。

```
py -m Imervue [--debug] [--software_opengl] [--new-window] [files...]
   │
   ├─ 1. 凍結環境偵測 → 僅 Windows 預設 PYOPENGL_PLATFORM=nt；關閉 OpenGL_accelerate（Nuitka 打包後 Cython 擴充會壞）
   ├─ 2. Windows：強制 UTF-8 I/O（避免 CJK 顯示成 ?）
   ├─ 3. main()：setup_logging() + install_exception_logging()（在 import PySide6 之前，
   │      所以連啟動期的例外也會進 imervue.log）→ configure_pillow()（Pillow 像素上限依記憶體放寬、中途截斷的檔案讀到截斷處）
   ├─ 3b. _set_windows_app_user_model_id() → 工作列圖示身分
   ├─ 4. QApplication + setQuitOnLastWindowClosed(False)
   │      已有 Imervue 在執行（且未帶 --new-window / --debug）→ 把路徑交給它（system/single_instance.py）後結束
   ├─ 5. read_user_setting()  ← 必須在任何 widget 之前；第一次執行（沒有設定檔）時依系統語言選介面語言（system/first_run_language.py）
   │      load_and_apply_theme(app)       (system/themes.py)
   │      apply_ui_font(app, language)    (system/ui_font.py，要在 UI 縮放之前)
   │      load_and_apply_from_settings(app) (system/ui_scale.py)
   ├─ 6. ImervueMainWindow(debug=…)
   │      └─ 內部：apply_saved_language()（存下的不是內建語言時，先匯入外掛、
   │                只呼叫各外掛類別的 register_languages() 註冊語言）
   │                → 還原視窗幾何 → 建分頁（Paint、Video Edit 先是空頁，第一次打開才建；Puppet、Desktop Pet 啟動時不建分頁，
   │                  由「Tools > Workspaces」開啟；寵物設定為啟動時顯示時只建 PetWorkspace、不加分頁）→ create_menu()（選單列：File / Edit / View（含 Language）/ Image（Modify 在最上方）/ Library（Collections、Sort、Filter 在最上方）/ Tools /（外掛載入後插入 Plugins）/ Help）
   │                → QTimer(50ms) _finish_startup：視窗顯示後才 _init_plugin_system_example() 載入外掛，再開上次的資料夾，並提示 Paint 可還原的自動存檔（gui/paint_recovery_notice.py）
   │                → QTimer(800ms) 顯示 What's New / 首次導覽
   ├─ 7. InstanceServer 監聽之後的啟動，把它們的路徑交給 open_launch_paths
   └─ 8. 命令列帶檔案 → QTimer(100ms) open_launch_paths（每個檔案各開一個分頁）
```

**其他入口**

| 入口 | 檔案 | 用途 |
| --- | --- | --- |
| `py -m Imervue.cli …` | `Imervue/cli.py` | headless 批次：resize / watermark / info / convert，只用純 NumPy+Pillow 路徑，完全不起 Qt；每個 MCP 工具也是一個子指令（`cli_tools.py`）；直接執行時先 `configure_pillow()` |
| `py -m Imervue.mcp_server` | `Imervue/mcp_server/__main__.py` | stdio JSON-RPC 2.0 MCP server（啟動前 `configure_pillow()`） |
| `exe/start_Imervue.py` | — | PyInstaller / auto-py-to-exe 的啟動 shim |

---

## 4. 頂層結構：一個主視窗、四個固定分頁 + 兩個隨選工作區

`ImervueMainWindow(QMainWindow)`（`Imervue/Imervue_main_window.py`，568 行）是唯一的協調者；篩選列、遺失檔、資料夾監看、分頁、螢幕、檢視模式、狀態列、瀏覽模式、工作區分頁切換、隨選工作區分頁（`main_window_feature_tabs.py`）、導覽與拖放各由 `Imervue/gui/main_window_*.py` 的 mixin 提供。
中央是一個 `QTabWidget`：

```
ImervueMainWindow
├── QTabWidget (self._main_tabs)，右上角 PaletteButton 開啟命令面板
│   ├── Tab 0  "Imervue"       ← 巢狀 QMainWindow `_browse_window`（`gui/main_window_docks.py`）
│   │      ├── 左 dock「Folders」`_tree_dock`：tree_search (QLineEdit) + _FileTreeView
│   │      │        (FileTreeSortProxy → FolderThumbnailModel)
│   │      ├── 中央：QVBoxLayout
│   │      │      ├── QTabBar          ← 瀏覽器式圖片分頁（每頁 = 一張 deep-zoom 圖）
│   │      │      ├── `_filename_row`  ← 位置列：BreadcrumbBar · filename_label（開啟的照片）· BrowseControls（縮圖大小、縮圖格／清單）
│   │      │      ├── ImageFilterBar   ← 平時一行：檔名 / 更多篩選 / 張數；展開後第二排 tag / rating / date
│   │      │      └── QStackedWidget   0=GPUImageView（BrowserEmptyState 提示）1=ImageListView 2=DualImageView
│   │      ├── 右 dock「Image Info」`_info_dock`：ExifSidebar（dock 顯示時才讀 EXIF）
│   │      └── 右 dock「Image load issues」`_image_issue_dock`：ImageIssuePanel（有問題時才顯示）
│   ├── Tab 1  "Modify"        ← 巢狀 QMainWindow `_modify_window`：左 dock「Tools」| 中央 `CanvasHost`
│   │                             （提示文字 ↔ AnnotationCanvas）| 右 dock「Adjustments」
│   ├── Tab 2  "Paint"         ← `_paint_page`；PaintWorkspace 第一次用到才建立（`paint_workspace` property），有待還原的自動存檔時啟動就建；切回分頁保留現有文件，首次進入顯示空白畫布
│   ├── Tab 3  "Video Edit"    ← `_video_page`；VideoEditWorkspace（`Imervue/video_edit/`）第一次打開才建（`video_edit_workspace` property）；
│   │                             打開時若檢視器正顯示影片且分頁尚未載入，自動載入；右欄底部固定匯出控制項，切到其他分頁時暫停預覽
│   ├── （外掛 `on_build_main_tabs` 加的分頁）
│   ├── "Puppet"      ← 隨選：「Tools > Workspaces > Puppet」才建 `_puppet_page` 與分頁並建 PuppetWorkspace；
│   │                    分頁右側有關閉鈕，只移除分頁、保留工作區（未存的 puppet 不會遺失），再選選單回到同一頁
│   └── "Desktop Pet" ← 隨選，同上；寵物設定為啟動時顯示時啟動就建 `_pet_page` + PetWorkspace 但不加分頁（角色在另一個 top-level PetWindow）
├── QStatusBar  ← 訊息 + 色標籤 chip + index/解析度/大小/縮放/游標 + MemoryPressureIndicator + 進度條
└── 系統匣 PetTrayIcon（平台支援、且 PetWorkspace 已建立時）
```

Modern Dark／Light 共用有焦點提示的控制項、分頁導覽與表面色階。Paint 左側為可捲動雙欄工具盤，水平停靠改為兩列；右側預設為單一全高度分頁檢查器，優先顯示顏色／筆刷／圖層／素材，Window 選單仍按三組工作流程分類。既有版面不強制遷移；重設才回到新 inspector，首次顯示的預設尺寸也不覆寫已還原版面。Paint／Modify 的內容透過 PanelScrollArea 保持小視窗可用；既有 QScrollArea 不再套第二層。Modify 採雙欄圖示工具、顯影／註解分類及展開式進階控制。Puppet 採起始操作卡片、直播選單、分行參數滑桿；首次顯示後設定 inspector 寬度，載入文件才展開動作面板。Desktop Pet 上方保留角色選擇，下方四個可捲動設定分類，僅開分頁不建立 overlay。

所有工作區建好後呼叫 enable_control_tooltips，應用程式僅持有一個事件濾鏡；延遲對話框與動態選單由 Show／ToolTip 事件補齊，不使用輪詢。既有說明、路徑與模型 ToolTipRole 優先保留，生成提示可隨範圍、快捷鍵、分頁文字及語言更新，不讀取輸入欄位的值。全域提示濾鏡在首次 Qt 呼叫（含 event.type）前設重入保護，finally 還原；接收物件有效時，巢狀事件傳回 False 照常交 Qt 處理；接收物件已被刪除時則消耗事件。提示回呼中被刪除的 QObject／QAction 會略過，仍有效物件上的 RuntimeError 繼續拋出。主視窗與 Paint 各自保存強參照的分頁列，事件濾鏡不再呼叫 tabBar() 重取 wrapper。

資料夾掃描透過 FolderScanUpdates 合併密集批次，避免每 256 張重新啟動縮圖；最終仍採使用者排序。detect_renamed_paths 用集合做差集；ImageMetadataIndex 的 stat-only 快取與完整尺寸快取分開，prime／篩選／改名比對不開啟影像標頭。隱藏的 list 不填滿，切入 list 時只取已快取欄位，可見列才交背景 worker 補讀。切換路徑與關閉均取消掃描，空目錄完成後停止 busy 進度。檔案樹預覽以 first_image_path 串流挑出自然排序首張圖（O(n) 比較、O(1) 額外記憶體），並行解碼限制兩個；FolderThumbnailModel 在列舉前啟用 DontUseCustomDirectoryIcons，避免系統自訂資料夾圖示探查與掃描爭用。

**主視窗自己負責的職責**（其餘全部委派）：

- 分頁切換路由（`_on_main_tab_changed`）、Modify/Paint 分頁的左右鍵改為換圖（`eventFilter`），皆在 `gui/main_window_workspaces.py`；切換時建立 Video Edit / Puppet / Desktop Pet 工作區（`_build_optional_tab_on_open`，以分頁 widget 判斷、不靠 index）在 `gui/main_window_feature_tabs.py`
- 瀏覽模式切換 grid / list / dual、Theater mode（隱藏所有 chrome）、多螢幕鏡像視窗
- 檔名 / 標籤 / 星等 / 日期過濾列，以及「檔案不見了」的批次修復（自動比對同名、移除、換根目錄）
- 資料夾監控：開啟的資料夾約每秒輪詢一次修改時間（`system/folder_poll.py`，不持有目錄 handle，Windows 才能改名／搬移上層資料夾），變更經 500ms 去抖重掃；資料夾樹不監看（`DontWatchForChanges`），在 F5、回到前景、開啟的資料夾有變更時 refresh
- 視窗幾何存還原、**跨螢幕自適應**（`moveEvent` 300ms 去抖 → 重新 fit 圖片）
- 每資料夾的 view session 存還原、瀏覽器式圖片分頁狀態機
- 關閉時：Paint／Puppet 未存確認 → `close_guard.confirm_close_work`（執行中工作、Modify 未存註解）→ Modify 寫入防抖中的調整 → `commit_pending_deletions()` → 外掛 unload → 存設定

---

## 5. 分層與依賴規則

專案有一條貫穿全樹的硬規則：**純運算與 Qt 外殼必須分開**。

```
┌──────────────────────────────────────────────────────────┐
│ menu/            選單建構 → 呼叫 gui/ 對話框               │
├──────────────────────────────────────────────────────────┤
│ gui/             Qt 對話框外殼（滑桿、預覽、背景 worker）  │
│ gpu_image_view/  OpenGL widget + 協作者                    │
│ paint/ + 外部 Rigora       各自的工作區                  │
├──────────────────────────────────────────────────────────┤
│ image/  library/  export/    純邏輯：NumPy / Pillow / sqlite│
│                              無 Qt import，可在 worker 執行 │
├──────────────────────────────────────────────────────────┤
│ system/  user_settings/  multi_language/  plugin/          │
│                              基礎設施                       │
└──────────────────────────────────────────────────────────┘
```

具體表現：

- `gui/xxx_dialog.py` 幾乎都只是外殼，數學在 `image/xxx.py`。docstring 會明寫
  「Pure math in :mod:`Imervue.image.xxx`; this is the Qt shell」。
- 從 Qt 類別抽出的純函式（`vram_budget.py`、`layers.py`、`tile_layout.py`、`edge_snap.py`…）
  可以不開 GL context、不建 widget 就直接單元測試。
- `gpu_image_view.py`（351 行）本身只留 GL 生命週期與 Qt 事件轉發，
  其餘由八個 `view_*`／載入 mixin 與約 40 個 collaborator 模組分擔。

---

## 6. 套件逐一說明

### 6.1 `Imervue/`（根層）

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `cli_output.py` | 108 | CLI 目的檔去重與跨輸入覆寫檢查、共用原子輸出政策、optional metadata 與 committed file URI JSON 結果 |


| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `__main__.py` | 170 | `main()`：先設定 logging 與 excepthook，再 import Qt；CLI 參數解析（多個檔案、`--new-window`）、凍結環境修補（僅 Windows 預設 nt backend）、QApplication 建立、已有執行個體就交出路徑後結束、主視窗啟動與監聽之後的啟動 |
| `Imervue_main_window.py` | 568 | `ImervueMainWindow`：分頁協調者（3 個核心分頁 + 2 個選用分頁）（建構與啟動順序、服務／選單、What's New、剪貼簿註解、關閉確認後明確 shutdown Puppet／Desktop Pet 工作區、最後一個視窗的收尾）；其餘職責來自 `gui/main_window_*.py` 的十二個 mixin |
| `cli.py` | 199 | Headless CLI 入口、原生／MCP 命令分派與 list-ops；保留公開函式與共用命令表的匯入路徑。 |
| `cli_paths.py` | 70 | 輸入影像集合、RAW 輸出副檔名、目的路徑與共用 parent-traversal 驗證；保留各參數診斷。 |
| `cli_native.py` | 105 | 原生影像 writer adapters：保留 upright/sRGB/high-bit-depth 解碼及各編碼器選項。 |
| `cli_pipeline_steps.py` | 66 | JSON pipeline 的具名陣列轉換與參數 coercion；固定順序映射。 |
| `cli_pipeline.py` | 67 | Pipeline 檔案讀取、完整錯誤集合、階段執行與命令驗證順序。 |
| `cli_reports.py` | 47 | 唯讀 info/stats 與每檔錯誤隔離、JSON／文字報告順序。 |
| `cli_batch.py` | 88 | 先記錄缺檔、預演略過報表、批次目的規劃、交易式影像輸出、結果順序與報告衝突／exit-code 優先順序。 |
| `cli_workers.py` | 37 | Worker 數量選擇與取消協調；Ctrl+C 先設定 Event 再等待既有 encoder。 |
| `cli_composites.py` | 70 | Collage 與 stereo-pair anaglyph 命令，保留個別輸入與輸出錯誤政策。 |
| `cli_presets.py` | 33 | Develop preset 延後載入、查找與批次套用；保留 Namespace recipe 賦值時機。 |
| `cli_parser.py` | 170 | 原生命令宣告與 argparse 組裝；原生列、MCP bridge、list-ops 的順序及選項不變。 |
| `cli_tools.py` | 273 | 由 MCP 工具定義產生 CLI 子指令：`COVERED_BY`（10 個已有手寫子指令的工具）＋ `BRIDGED`（其餘 48 個的 CLI 名稱）；依 JSON schema 分三類（`source`+`destination` → 批次 writer、`path` → 每檔 reporter、其他 → 執行一次印 JSON），每個 schema 屬性變成 `--kebab-case` 選項（型別、預設、`enum` 照抄，布林用 `--x/--no-x`，定長陣列取 N 個值），直接呼叫 MCP 處理器；影片／OCR 後端的 `RuntimeError` 轉成 `ToolError`（`ValueError`）算單檔錯誤；`add_argument_as_written` 加選項後把 help 設回原文（Python 3.10 會替 `--x/--no-x` 的 help 補上 ` (default: …)`，之後的版本不會），`cli.py` 的手寫子指令也經它加選項 |
| `integration_guide.py` | 179 | 外掛系統初始化（載入後 `report_plugin_failures()` 以警告 toast 列出本視窗載入失敗的外掛，「詳細資訊」開啟管理外掛）：建立 `PluginManager`、dispatch 主分頁 hook、把外掛語言掛進語言選單（按 object name 找選單） |

### 6.2 `Imervue/system/`

作業系統與應用程式層級的基礎設施。

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `app_paths.py` | 109 | 凍結環境安全的路徑解析（icon / plugins / 設定檔），PyInstaller & Nuitka 都適用 |
| `clipboard_monitor.py` | 136 | ShareX 式剪貼簿監聽：PrintScreen 截圖 → 自動開啟註解視窗 |
| `disk_space.py` | 31 | `free_bytes(folder)`：該磁碟的剩餘空間，問不到就是 `None`；`size_text(bytes)`：給人看的容量文字（快取對話框、縮時影片的空間提醒） |
| `error_report.py` | 199 | 一鍵支援包產生器（本次與上次執行的日誌 `log_files()` + 環境資訊 + 去除個資的設定打包；選單先問存放位置） |
| `file_association.py` | 252 | 跨平台檔案關聯「用 Imervue 開啟」註冊 / 取消；副檔名即 `formats.STILL_IMAGE_EXTENSIONS`（排序），MIME 用 freedesktop shared-mime-info 的名稱 |
| `folder_poll.py` | 70 | `FolderPoller`：約每秒讀一次開啟資料夾的修改時間（`folder_signature`），變了就發 `directoryChanged`；取代 `QFileSystemWatcher`，因為任何變更通知 handle 都讓 Windows 不能改名或搬移上層資料夾 |
| `qimage_convert.py` | 33 | `pil_to_qimage()` / `qimage_to_pil()`：經 RGBA8888 並複製緩衝區的雙向轉換（標註與剪貼簿共用） |
| `log_setup.py` | 152 | 集中式 logging 設定（`add_exception_listener()` 讓視窗得知未處理例外，`install_exception_logging()` 也涵蓋 Python 執行緒；`current_log_file()`）：`setup_logging()`（可重複呼叫；`app_dir()` 不可寫時退到使用者目錄；凍結時不掛 stderr handler）與 `install_exception_logging()` |
| `macos_bundle.py` | 74 | macOS `.app` Info.plist 文件型別關聯；每種相機 RAW 對到 `public.camera-raw-image` |
| `onboarding.py` | 92 | 首次啟動導覽步驟註冊表（含 Paint 與 Video Edit 一步；文字用介面上的實際標籤） |
| `rigora_integration.py` | 103 | 選用 Rigora 套件的宿主橋接：初始化設定、一次匯入舊偏好、同步語言、連接背景工作登錄及關閉時儲存；缺少套件時提供安裝提示；`RIGORA_REQUIREMENT`／`RIGORA_INSTALL_ARGS` 固定 App 內安裝的來源（公開 GitHub 儲存庫 v0.1.1 commit 的原始碼壓縮檔，`--no-deps`，因為 Rigora 的相依都已是 Imervue 的相依；凍結版若讓 pip 解相依，會在 `lib/site-packages` 放第二份 PySide6 蓋過內建版）、`rigora_available()` 清 finder 快取後重試 import；開啟 Rigora 分頁時一併套用主程式語言與 UI 縮放（`sync_host_ui_scale`） |
| `release_notes.py` | 130 | What's-New 對話框的版本說明資料；`current_app_version()` 也查 `Imervue_dev`，`seen_marker()`（執行中版本與最新說明取較新者）存為已看過，原始碼執行或 dev 版不會每次啟動都跳出 |
| `themes.py` | 179 | 內建配色主題：`modern_dark`（預設）、`modern_light`、`default`（系統外觀）、Dracula、Nord、Solarized 深／淺；除系統外觀外都是同一份 QSS 換一組 `ThemeColours`。`apply_theme` 套 Fusion + 調色盤 + QSS + 控制項圖示，回到系統外觀時還原啟動時的 style 與調色盤；`active_colours()` / `rgb_floats()` 給 OpenGL 與 QPainter 手繪的地方取目前主題的顏色；`offer_modern_theme` 把仍在系統外觀的設定檔一次性換成預設主題；`theme_label` 取翻譯後的名稱 |
| `modern_theme.py` | 249 | 所有主題共用的外觀：`ThemeColours` 色票（含照片畫布 `canvas` 與鍵盤焦點 `focus`；Modern 兩組為中性灰，不影響判斷照片色彩）、`build_palette()`（Fusion 用的 `QPalette`，停用文字用 muted）、`build_stylesheet()`（分頁底線、dock 標題、捲軸、輸入框、按鈕；長度用 `em` 所以跟著 UI 縮放；QComboBox / QSpinBox 交給 `theme_controls.py`，因為 QSS 邊框會讓箭頭變空白） |
| `theme_controls.py` | 148 | 主題色的核取方塊、下拉、數字欄位與關閉鈕：`write_control_icons` 把線條圖示寫成 SVG 到 `user_data_dir()/theme`（檔名帶內容雜湊，已存在就不重寫），`themed_controls` 回傳接在主題 QSS 後的規則；資料夾寫不進去時記 log 並維持 Fusion 原樣 |
| `ui_font.py` | 62 | 介面字型：Windows 上拉丁字用 Segoe UI、各語言配自己的 CJK 字型，啟動時（UI 縮放之前）把過小的系統字級提到 `BASE_POINT_SIZE`；切換語言時 `set_font_families` 只換字型不改字級；macOS / Linux 維持桌面字型 |
| `best_effort.py` | 29 | `best_effort(step)`：不中斷呼叫端地執行一段收尾步驟，失敗時以 warning 帶 traceback 記錄（取代無聲的 `suppress(Exception)`） |
| `qt_translations.py` | 61 | `install_qt_translations(app, language)`：依介面語言載入 PySide6 附帶的 `qtbase_<locale>.qm`，讓 Qt 內建字串（確定 / 取消、是 / 否、檔案對話框、分頁關閉提示）跟著翻譯；西班牙文外掛可使用 `qtbase_es`。英文及未對應的語言會卸下舊翻譯 |
| `job_state.py` | 174 | 以鎖保護每項工作的成功、失敗與跳過紀錄。摘要和結束判定為 O(1)，已完成寫入的影片在後續清理時收到取消仍記為成功。 |
| `first_run_language.py` | 39 | 第一次執行時依系統偏好的介面語言選內建語言（`language_for_locale`、`adopt_system_language`）；已存的選擇不動 |
| `single_instance.py` | 102 | 單一執行個體：每位使用者一個本機 socket（`InstanceServer`），之後的啟動把路徑以一行 JSON 交給執行中的視窗（`send_to_running_instance`）；格式錯誤的行略過 |
| `qt_timers.py` | 27 | `call_later(ms, owner, fn)`：延遲呼叫，`owner`（QObject）先被銷毀就由 Qt 取消；取代 `QTimer.singleShot(ms, lambda: …)` 與 `singleShot(ms, obj.method)`，兩者在物件刪除後都照樣執行 |
| `file_manager.py` | 59 | `reveal_in_file_manager(path, select=)`：用 OS 的檔案總管開啟路徑（Windows `explorer`，命令列由 `explorer_command` 組成、路徑一律加引號，因為 Explorer 以逗號與 `=` 分隔參數；macOS `open [-R]`、Linux `xdg-open`），檔案總管啟動不了時丟 `OSError`；`reveal_or_warn` 包一層、失敗記警告，給沒有更好處理方式的選單動作用（檔案樹、右鍵選單、清單檢視、外掛選單） |
| `wallpaper.py` | 161 | `set_desktop_wallpaper(path)`：設為桌布（Windows `SystemParametersInfoW`、macOS 以 argv 傳路徑給 `osascript`、GNOME `gsettings` 同時設亮／暗色）；JPEG／PNG／BMP 以外的格式與帶 EXIF 方向的照片先經 `wallpaper_file` 存成檢視器所見的 JPEG 副本（轉正、sRGB、透明處鋪黑，放在 `%LOCALAPPDATA%/Imervue/wallpaper`，檔名隨來源的大小與修改時間變、只留最新一份；做不出副本時交原檔），因為 Windows 拿到解不開的檔案會回報成功卻把桌面變黑；失敗只記錄；右鍵選單在 `QThreadPool` 裡呼叫 |
| `local_origin.py` | 37 | `is_allowed_origin(origin)`：桌寵 webhook 與 puppet VTS API 共用；拒絕遠端網頁、opaque `null`、無法解析的主機／連接埠與空白字元；保留無 Origin 的原生客戶端及明確的本機來源 |
| `local_llm.py` | 46 | 對本機 LLM 伺服器（預設 Ollama）送 JSON：`validate_base_url`（loopback 的 http 或任何 https）、`post_json`；圖片說明與桌寵對話共用，不依賴 Qt |
| `deletion_guard.py` | 179 | `capture` 用 lstat 記錄當時的檔案與附屬檔案。`DeletionGuard` 在操作前解析每筆紀錄一次，將替換、變更或無從核對的項目列入 `protected`，不讓它們進入重試或永久刪除候選。 |
| `trash_ops.py` | 395 | **背景批次刪除**：`send2trash` 單次呼叫成本 ~0.27s，因此所有刪除必須走這裡，禁止 per-file 迴圈；刪除後各檔的 sidecar 同路處理（不計進結果）；`recycle_bin_holds`：Windows 上只有固定磁碟才交給 shell（記憶卡、USB 隨身碟、網路磁碟會被直接永久刪除），其餘留在原處算失敗；`purge_batch` 裡這類「送回收筒」的項目改為直接刪除（使用者已確認永久刪除）；`delete_outright(paths)`：確認後直接刪，資料夾連內容一起（`_unlink_chunk` 仍只刪檔案，culling 不會清空資料夾）；`PermanentDeleteWorker`（`delete_outright` 的背景版）。三種批次操作與工作執行緒都可共用 `guard`，於整批、逐檔重試及附屬檔案操作前重新核對。 |
| `file_transfer.py` | 362 | `transfer_into(sources, dest_dir, *, move)`：搬移／複製進資料夾一律走這裡；以 `batch_move_planner` 規劃不重複的檔名（依檔案系統大小寫規則），以 Windows rename／硬連結發布或 exclusive-create fallback 拒絕已存在目標；跨磁碟與資料夾搬移僅在完整複製成功後刪來源，失敗保留來源與可能的部分目標，不清除其他 writer 的內容（Move/Copy 對話框、雙窗格、staging tray 共用）；`carry_along(pairs, *, move)`：檔案搬移／改名／複製後帶走 sidecar（`IMG.xmp`、`IMG.JPG.xmp`、`IMG.JPG.annotations.json`；RAW+JPEG 共用的 `IMG.xmp` 改用複製），搬移時再呼叫 `follow_saved_data`；`carry_sidecars`：只搬 sidecar，worker 執行緒可用；`relink_saved_data` 在重新定位時先寫入圖庫，成功後才更新個人設定。`follow_saved_data(files, folders, *, keep_existing)`：設定（`path_metadata`）與圖庫（`image_index.move_paths`）的每路徑資料改指新路徑，資料夾展開成其下每個檔；`sidecars_of(path)`：只屬於這個檔的 sidecar（刪除時一起帶走）。`sidecar_candidates` 列出可能的附屬檔案，批次刪除在清理附屬檔案時共用 `AdobeSidecarOwners`，每輪對有 XMP 候選的資料夾只列舉一次。讀不到資料夾就保留可能共用的 XMP；`is_same_file(a, b)`：兩個路徑是否指同一個檔（Windows 只改大小寫的改名不算衝突） |
| `batch_rename.py` | 157 | `rename_files(pairs)`：一批改名，目標可以是批次內另一個檔目前的名稱（重新編號、互換）：依相依順序改，循環先借同資料夾的暫時名稱，失敗時放回原名；不覆蓋批次外的檔；sidecar 隨每次改名走，存的資料（評分、標籤、備註…）整批一次 `follow_saved_data`（Batch Rename、Token Batch Rename 共用） |
| `overwrite_journal.py` | 161 | 原地覆寫前的副本日誌：`keep_before_overwrite` 先把原檔複製到 `user_data_dir()/overwritten` 並記入 `journal.json`（最新 200 份、2 GB 內）；`restore_entry` 先保留現況再原子放回、`forget_entry`；`save_over_source`、`rewrite_exif`、EXIF 移除覆寫、重新編碼的旋轉都會呼叫；測試由 conftest 的 `_isolate_overwrite_journal` 導到自己的資料夾 |
| `atomic_write.py` | 36 | `replace_atomically(path, write)`：寫到 `.tmp` 兄弟檔再 `os.replace`，失敗時原檔完整、暫存檔刪除；所有覆寫使用者既有檔的存檔（EXIF 改寫、旋轉、套用裁切、PSD／puppet／paint 文件、`save_image` 的匯出與轉檔、Paint 匯出預設）都走它；`write_text_atomically(path, text)` 是文字版（XMP／註解 sidecar、素材庫索引、工作階段檔、桌寵腳本、註解專案） |
| `unreadable_guard.py` | 63 | `UnreadableFileGuard`：存檔在啟動時讀不到（JSON 壞掉、被其他程式占用）就 `note_unreadable`；每次存檔前 `clear_to_save`，第一次覆寫前先另存 `<檔名>.unreadable-<日期>-<時間>`，存不了副本就回 False、不覆寫（`user_setting_dict`、`recipe_store` 使用） |
| `free_names.py` | 33 | `free_names(directory, stems, ext)`：資料夾裡還沒被占用的檔名（`photo_clahe.png`，被占用就 `_1`、`_2`…；一組檔案共用一個編號；依檔案系統的大小寫規則比對，列不出內容的資料夾視為空的），寫新檔在使用者檔案旁邊的工具都經由它挑名（`_apply_save.output_path(s)`、Export 與 GIF／影片對話框的預設檔名、多頁拆分、EXIF 清除的副本；右鍵「依 EXIF 自動旋轉」經 `output_path`） |
| `hidden_files.py` | 37 | `is_hidden(entry)`：資料夾列舉要跳過的檔案，名稱以點開頭（macOS 在記憶卡與網路磁碟上寫的 `._photo.jpg`、`.Trashes`、`.Spotlight-V100`）或帶 Windows 隱藏屬性（檔案總管與資料夾樹也不顯示，`$RECYCLE.BIN`）；`DirEntry` 用列舉時已讀到的屬性，路徑則多一次 `stat`；讀不到的檔案不算隱藏 |
| `image_listing.py` | 71 | `list_images(folder, extensions, *, recursive=False, should_stop=None, on_error=None)` 與固定額外記憶體 `first_image_path`：批次工具、CLI 的資料夾參數、圖庫掃描、監看資料夾、樹狀圖示共用的資料夾列舉（依副檔名、自然排序、跳過隱藏檔，遞迴時不進隱藏資料夾，遞迴時每個資料夾前問 `should_stop`，預設保留讀取成功的部分，監看服務用錯誤回呼要求完整清單）；Batch Convert、EXIF 清除、影像整理、影像淨化、AI 放大、重複偵測、`cli.iter_image_paths`、`maintenance.scan_image_files`、`watch_folder.scan_images`、`folder_preview_path`、MCP 的 `list_images`／`find_similar`／`collection_stats`／smart album、resource 清單（`tools_read._folder_images`、`resources.list_resources`）都用它 |
| `natural_sort.py` | 29 | `natural_key(name)`：和檔案總管一樣的自然排序鍵（`img2` 在 `img10` 之前，不分大小寫，全形數字也算數字；相等時依小寫、原名定序）；檢視器的名稱排序（縮圖格、上下張、資料夾快取）、`sort_menu`、網頁相簿與各批次對話框的清單都用它，和檔案樹的 numeric `QCollator` 一致 |
| `pillow_setup.py` | 25 | `configure_pillow()`：GUI（`__main__.main`）、直接執行的 CLI、MCP server 啟動時套用的 Pillow 設定：`raise_pixel_limit()` 加上 `ImageFile.LOAD_TRUNCATED_IMAGES`，中途截斷的 JPEG／PNG／TIFF／GIF／BMP（下載或複製中斷、從故障記憶卡救回）像瀏覽器一樣讀到截斷處，不再整張打不開；整個行程生效，測試不經過這裡，所以測試裡仍是 Pillow 預設 |
| `pixel_limit.py` | 87 | `raise_pixel_limit()`：把 Pillow 的 `MAX_IMAGE_PIXELS` 依實體記憶體放寬（`total_memory_bytes()`；拒絕點落在解碼需要全部記憶體處，16 GB 約 13 億像素，不低於 Pillow 預設），由 `pillow_setup.configure_pillow()` 呼叫；`decode_slot(pixels)`：超過 Pillow 預設的巨圖一次只解一張（`image_loader` 的點陣解碼與縮圖使用），避免縮圖 worker 同時解多張全景圖耗盡記憶體 |
| `ui_scale.py` | 102 | 應用程式全域 UI 縮放係數（必須在任何 widget 佈局前套用）；`scale_factor()` / `scaled_px()` / `font_px()` 讓以像素寫死的寬高與 `font-size` 跟著縮放；`uniform_button_size(buttons, base)`：縮放後的基準尺寸再放大到最長的標籤，一組按鈕同尺寸（像素寫死的按鈕在日文、韓文或放大 UI 時會截字） |
| `watch_folder.py` | 214 | 監看資料夾的新照片，預設只看當層，勾選後包含子資料夾。完整掃描後依序逐檔通知，再送出整批，讀取失敗保留上次清單，可手動重試。在 Windows 檢查是否仍有程式寫入新檔；預設收檢視器能開的每種靜態格式（連線拍攝的 RAW 也算）；經 `list_images` 列舉，Mac 複製進來的 `._` 檔不觸發動作 |

### 6.3 `Imervue/user_settings/`

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `user_setting_dict.py` | 292 | **全域設定字典**。多帳號（profile）容器、v1→v2 自動遷移、去抖非同步存檔；RLock 序列化 profile 快照、建立／刪除／改名／切換移到 `profiles.py`（此處以模組 `__getattr__` 延遲轉出）與持久化，寫入成功才更新記憶體狀態；atomic JSON writer（`.tmp` + `os.replace`）；啟動時讀不到的設定檔交給 `UnreadableFileGuard` 看守（所有寫設定檔的路徑都走 `_save_settings`）；`unreadable_settings_file()` 給啟動時的警告用 |
| `profiles.py` | 125 | 設定 profile 的建立／刪除／改名／切換（自 `user_setting_dict` 拆出）：先存目前 profile、再改寫多 profile 檔，檔案寫成功才改記憶體中的清單；經 `_store.<name>` 呼叫，測試替換的存檔函式同樣生效 |
| `bookmark.py` | 90 | 跨資料夾書籤 / 收藏集合 |
| `code_replacements.py` | 69 | 片語展開（caption、keyword 用的縮寫） |
| `color_labels.py` | 120 | 每圖色標籤（紅/黃/綠/藍/紫），與五星評分獨立 |
| `metadata_template.py` | 95 | IPTC/XMP 欄位範本（stationery pad；`photo_tokens` 給每張的代換值，Metadata Template 對話框用） |
| `path_metadata.py` | 140 | 設定裡以圖片路徑為鍵的資料（評分、色標籤、標題、描述、收藏、書籤、staging tray、參考圖釘選、最近圖片、標籤與相簿成員）跟著改名／搬移的檔案走：`move_path_metadata(mapping, *, keep_existing)` 同時改鍵（`a→b` 與 `b→c` 並存也只搬一次），新路徑上前一個檔案留下的資料清掉；`folder_moves` 把資料夾搬移展開成其下每個路徑；`stored_paths` |
| `recent_image.py` | 65 | 最近資料夾 / 圖片追蹤，上限由設定控制 |
| `tag_validator.py` | 159 | 標籤 / 相簿集合的完整性檢查與清理（`name_problem` 擋只差大小寫的新名稱；`plan_cleanup` / `clean_collection` 給 Tags & Albums 的 Clean Up…） |
| `tags.py` | 181 | 自訂標籤（存在圖庫，與階層標籤共用；第一次使用時把設定檔的舊扁平標籤搬進圖庫，`migrate_json_tags`）與虛擬相簿（仍在設定檔）管理 |

### 6.4 `Imervue/multi_language/`

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `language_wrapper.py` | 161 | 單例 `language_wrapper`；`language_word_dict` 整個 session 是同一個物件，`reset_language()` 就地清空重填，快取它的 `self._lang` 在即時切換後也讀到新語言（外掛字串進來前先經 `translation_validation` 檢查、記錄問題，空字串或 `{placeholder}` 與英文不符的丟掉，改顯示內建文字）。內建 5 語言；`register_language()` 供外掛新增語言（重複註冊就地更新，作用中語言會重填），`merge_translations()` 供外掛補鍵（不覆寫既有鍵） |
| `english.py` | 3667 | 英文字典（**正規來源**，其他語言以它為鍵集基準） |
| `traditional_chinese.py` | 3624 | 繁體中文 |
| `chinese.py` | 3624 | 簡體中文 |
| `japanese.py` | 3639 | 日文 |
| `korean.py` | 3644 | 韓文 |
| `retranslation.py` | 123 | 即時換語言的純邏輯（`mnemonic_safe()` 讓選單／按鈕標籤的 `&` 照字面顯示，`translate_text` 也認得 `&&` 標籤）：`text_lookup()` 以同鍵建立「舊語言字串 → 新語言字串」對照（缺鍵回退英文），`translate_text()` 比對完全相同、前後空白、結尾冒號／省略號，以及「名稱: 值」的名稱部分 |
| `translation_validation.py` | 156 | 字典進入 `LanguageWrapper` 前的驗證（缺鍵 / 空值 / placeholder；`register_language` 與 `merge_translations` 都會跑） |

> 第 6 個語言（西班牙文）以 `plugins/spanish_translation/` 形式提供，示範外掛語言註冊流程。

### 6.5 `Imervue/sessions/`

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `session_manager.py` | 257 | Session / Workspace 存檔與還原；入口驗證 JSON object 與 tabs／selection list，再清理路徑 |
| `folder_session.py` | 38 | 每資料夾視圖 session 的純函式助手 |

### 6.6 `Imervue/macros/`

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `macro_manager.py` | 299 | 巨集錄製 / 重播：把一批動作套用到選取集 |
| `macro_step_validator.py` | 111 | 錄下來的巨集步驟驗證與整理 |

### 6.7 `Imervue/external/`

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `editors.py` | 93 | 外部編輯器啟動器。設定存在 `user_setting_dict["external_editors"]`，過濾無效設定並統一解析參數，以非阻塞 `subprocess.Popen` 與 `shell=False` 啟動；Windows 批次檔仍可能由系統 shell 解讀 |

### 6.8 `Imervue/export/`

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `contact_sheet.py` | 200 | 索引表 PDF 產生器，用 `QPdfWriter`+`QPainter`（不需 reportlab）；格子影像經 `decode_image` |
| `contact_sheet_layouts.py` | 55 | 具名版面預設（格線 / 邊界 / 說明文字；Contact Sheet 對話框的 Layout 選單用它） |
| `web_gallery.py` | 262 | 靜態 HTML 相簿產生器，成員 URL 逐路徑片段編碼，輸出自足資料夾（無外部 JS/CSS 相依）；縮圖經 `decode_image`（轉正、sRGB、RAW 可讀） |
| `slideshow_mp4.py` | 151 | 幻燈片 MP4 產生器（imageio + ffmpeg） |
| `slideshow_effects.py` | 101 | 純 NumPy 轉場效果（fade、dissolve、wipe…），逐幀決定性 |
| `cheat_sheet.py` | 245 | 可列印的快捷鍵速查表 PDF，隨當前語言產生 |
| `pdf_output.py` | 21 | `begin_pdf_painter`：在 `QPdfWriter` 上開啟 `QPainter`，目標無法寫入時丟 `OSError`（`QPdfWriter` 本身不丟例外，只讓 `begin` 回傳 `False`） |

### 6.9 `Imervue/image/`（純運算核心）

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `output_policy.py` | 110 | process-wide 目的地預約、rename/skip/replace、來源取代同意與取消前 atomic commit |
| `thumbnail_disk_cache.py` | 356 | 縮圖磁碟快取。以路徑、檔案版本、尺寸和編輯設定區分縮圖。`_KEY_VERSION` 管理一般影像格式，`_RAW_KEY_VERSION` 管理相機 RAW。背景盤點與前景寫入共用容量管理。 |
| `file_stat.py` | 33 | 從既有的 `stat` 取得檔案識別碼，供改名比對、監看及縮圖快取共用。核對解碼前兩次查詢的檔案版本，屬性相符時保留可用的識別碼。 |


157 個模組、17,065 行，**只有 `info.py` import Qt**（用 `QMessageBox` 顯示圖片資訊對話框），其餘都可在 worker
執行緒直接呼叫，也是 `cli.py`、`mcp_server/`、`plugins/` 共用的演算法庫。

#### 非破壞性顯影核心（最重要的三個檔）

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `recipe.py` | 189 | Recipe dataclass、固定具名階段與 inclusive 範圍執行；維持序列化、identity 與檔案旋轉的公開匯入路徑。 |
| `recipe_codec.py` | 73 | Recipe 序列化、未知欄位向前相容、子類別建構與穩定 thumbnail hash。`from_stored_dict` 會複製已存的資料，一般 `from_dict` 保留既有的複製深度。 |
| `recipe_identity.py` | 45 | Recipe 幾何、slider、曲線與 extra 的 identity 判斷及舊 EXIF 方位相容。 |
| `recipe_values.py` | 79 | Slider/curve 欄位分類、neutral extra 規則與 canonical 值轉換；normalized 固定建構 Recipe。 |
| `recipe_geometry.py` | 58 | RGBA 旋轉、翻轉、裁切及檔案 quarter-turn 後的 recipe 座標轉換。 |
| `recipe_pixels.py` | 94 | 白平衡、曝光、亮暗部、vibrance、PIL 色彩與 tone-curve 階段；曝光、亮度／對比、飽和度先試 `native.channel_gain`／`native.enhance`（重現 Pillow `ImageEnhance` 的 blend）。 |
| `recipe_optional_effects.py` | 76 | Levels、channel mixer、gradient map、lens flare、film grain 共用 lazy import/decode/apply 政策；decode 錯誤仍向外傳遞。 |
| `recipe_color_effects.py` | 76 | Split toning、LUT 與 threshold/posterize 各自的轉換及例外政策；保留 threshold 部分結果。 |
| `recipe_compositing.py` | 53 | Masks 與 layer stack 解碼、空集合短路及套用錯誤處理。 |
| `recipe_file_identity.py` | 115 | 取檔案開頭、中間和結尾各 4 KB，保留現行與舊版內容鍵。以大小、修改時間和檔案識別碼核對最近 8,192 個路徑。開檔後核對來源，讀取內容時釋放快取鎖。另存具名預設集時在輸入名稱前和寫入前重新取樣。 |
| `develop_preview.py` | 151 | Modify 的純 CPU 預覽：共享不變來源、快取完整幾何／低解析像素、縮放局部遮罩座標；全尺寸模式與 `Recipe.apply` 像素相同，每個具名階段之間檢查取消 |
| `recipe_store.py` | 318 | 單一 JSON 檔支撐的記憶體 recipe 索引 `RecipeStore`（組合下列三個 mixin）：以 identity 為主的 `get`/`set`/`delete`（identity recipe 只清掉主 recipe、保留虛擬副本）與以路徑為主的 `get_for_path`/`set_for_path`/`delete_for_path`。`get_for_decode` 一起回傳設定與查詢時的檔案屬性。另存預設集時用 `get_for_preset` 依現行或舊版識別碼唯讀查詢，區分未編修與無法讀取。讀取主設定、虛擬副本或移轉設定時給呼叫者獨立的副本，避免編輯者改動儲存庫中的圖層與曲線。批次套用或合併預設集時，`apply_preset` 先固定預設值與路徑順序，讀取識別碼期間若收到檔案改寫通知就重試一次。持鎖期間在副本裡更新主設定與移轉舊紀錄，存檔成功才替換記憶體索引並回傳已接受的路徑。`apply_preset_changes` 另以 `RecipeChanges` 傳回主設定識別碼和合併欄位。重試時另列已處理過同一主設定的副本，保留後續手動編輯。模組層單例 `recipe_store`（測試在此替換），`carry_recipe(path, change, transform)` 在改寫檔案（EXIF、無損旋轉）後讓 recipe 跟著檔案，於呼叫時讀取單例 |
| `recipe_store_identity.py` | 93 | `RecipeStoreIdentityMixin`：`rekey(old, new, transform)` 把 recipe 與虛擬副本搬到新 identity（不能全部轉換就不動，`_transformed_entry`），`identity_for(path)` 與解碼查詢共用同一套舊版設定移轉流程 |
| `recipe_store_persistence.py` | 134 | `RecipeStorePersistenceMixin`：延遲首次載入、逐筆與逐個變體的解碼過濾（解不開的單筆原樣寫回）、tmp + `os.replace` 原子存檔（排序鍵、縮排 2、保留非 ASCII）；讀不到的 store 檔由 `UnreadableFileGuard` 看守。批次寫入失敗會清掉暫存檔、回報錯誤。逐張編輯遇到寫入錯誤時仍保留記憶體裡的更新；`_RECIPE_DECODE_ERRORS` 與 `Imervue.recipe_store` logger 的擁有者 |
| `recipe_store_variants.py` | 117 | `RecipeStoreVariantsMixin`：**virtual copies**（同一張圖的具名 recipe 變體）的 list／get／save／delete／rename 與其路徑版包裝 |
| `recipe_adjustments.py` | 142 | `Recipe.apply` 用到的逐通道色調調整；白平衡、亮暗部、白／黑場、vibrance 各先試對應的 `native` 核心，否則跑 NumPy float32 |
| `develop_backends.py` | 136 | CPU fallback reason 與 generation-specific provider leases，保留其他視窗 GPU registration |
| `recipe_diff.py` | 63 | 兩個 recipe 的 diff 與選擇性合併 |
| `develop_presets.py` | 142 | 管理具名顯影預設。讀寫預設集時檢查裁切、曲線、調整值、圖層和遮罩容器。讀取時複製巢狀設定，保留原始可編修的數值。`write_preset` 回傳獲接受的路徑、識別碼與合併欄位供畫面更新。監看重試可傳入已完成的識別碼，避免重寫。既有套用與合併函式回傳照片數，也能逐張寫入自訂的儲存介面。 |

#### 色調 / 顏色

`curves.py`(245) 曲線 · `tone_curve.py`(157) flag-based 曲線（套用四張 LUT 先試 `native.tone_luts`） · `levels.py`(100) 黑白場+gamma（表經 `native.tone_luts` 套用） ·
`channel_mixer.py`(134) 3×3 矩陣 · `hsl_mixer.py`(109) 分頻 HSL · `split_toning.py`(76) ·
`gradient_map.py`(175) · `gradient_perceptual.py`(144) OkLab/OkLCH 感知混色 ·
`colormap.py`(63) 科學色階 · `lut.py`(271) Adobe `.cube` 讀取與套用（含 Resolve 的 `LUT_*_INPUT_RANGE`、BOM；3D LUT 先試 `native.effects.lut3d`）·
`auto_color_balance.py`(190) 四種自動白平衡 · `posterize.py`(142)（色調分離改為 256 項表，臨界值走 `native.effects.threshold`）· `solarize.py`(51) ·
`velvia.py`(65) 亮度加權飽和 · `film_negative.py`(67) 負片轉正 · `filmic_tonemap.py`(94) ·
`tone_equalizer.py`(80) 分區曝光 · `soft_proof.py`(65) ICC 軟打樣 + 色域外標示

#### 局部對比 / 細節 / 銳利化 / 降噪

`local_contrast.py`(104) clarity+texture · `clahe.py`(106) · `detail_equalizer.py`(75) 分尺度對比 ·
`denoise.py`(83) · `dehaze.py`(84) 暗通道先驗 · `defringe.py`(85) 邊緣色散 ·
`frequency_separation.py`(124) 高低頻分離 · `focus_peaking.py`(63) · `sharpness.py`(53) ·
`flatten_field.py`(97) 去漸層（光害/暗角）

#### 幾何 / 變形

`geometry.py`(150) 裁切+校正+透視 · `crop_geometry.py`(75) 純裁切幾何+三分線 ·
`auto_straighten.py`(92) Hough 水平線偵測 · `lens_correction.py`(150) 畸變/暗角/色差 ·
`distort.py`(65) swirl/pinch/ripple · `polar.py`(68) 極座標 · `kaleidoscope.py`(66) ·
`equirectangular.py`(77) 360° tiny planet · `resample.py`(43) 共用反向映射重採樣 ·
`orientation.py`(124) EXIF orientation：`QUARTER_TURN_CODES`、`exif_orientation`、`transpose_for`（轉完會清掉結果上的 EXIF / XMP 轉向標籤，避免再轉一次）與 `strip_xmp_orientation`

#### 藝術效果 / 疊加

`film_grain.py`(154)（雜訊仍由 NumPy 亂數產生，box blur 與疊加走 `native.effects`）· `lens_flare.py`(186)（`native.effects.lens_flare`，`exp` 捨入可差 1）· `glow.py`(70) Orton bloom · `emboss.py`(85) ·
`frosted_glass.py`(49) · `dither.py`(56) Bayer · `pixel_sort.py`(58) · `graduated_density.py`(103) ND 漸層 ·
`false_color.py`(56) 曝光分區上色 · `meme.py`(100) · `photo_frame.py`(67) 相框/拍立得/說明文字 ·
`watermark.py`(137) · `scale_bar.py`(71) 比例尺 · `test_charts.py`(75) 校正圖表產生

#### 多影像合成

`hdr_merge.py`(117) · `panorama.py`(84)（包 OpenCV `Stitcher`） · `focus_stack.py`(122) ·
`stack_blend.py`(120) 統計堆疊 · `collage.py`(64) · `anaglyph.py`(79) 紅藍 3D ·
`deflicker.py`(108) 縮時去閃 · `id_photo_sheet.py`(72) 證件照拼版 · `print_layout.py`(131) 列印拼版 PDF（reportlab；影像經 `decode_image`） ·
`multipage.py`(116) 多頁 PDF/TIFF 合併與拆分（`page_count`：頁數是影格數，但 PSD 的影格是同一張圖的圖層、相機 JPEG 的 MPF 預覽（Pillow 開成 MPO）不是一頁，都算 1 頁，只有 MPF 標成立體／多角度／全景的才有多頁；`in_place_save.frame_count` 也照這個算，右鍵「拆分頁面」也用它；合併時每頁經檢視器的 `decode_image` 轉正、轉 sRGB，以 `replace_atomically` 寫入；拆出的頁面經 `free_names` 一組挑名，不蓋掉上次拆出的頁面）

#### 遮罩 / 修補 / 圖層

`masks.py`(333) 筆刷/放射/線性遮罩（alpha 圖、混合與亮度／對比／飽和度先試 `native.effects`／`native.enhance`；筆刷只算每點的外接框） · `layers.py`(263) 疊加圖層合成（混合先試 `native.effects.layer_blend`）· `healing.py`(103) OpenCV inpaint ·
`clone_stamp.py`(137) · `inpaint.py`(59) 無模型擴散修補（只更新遮罩像素的 `native.diffuse` 優先） · `segmentation.py`(130) 天空/前景/背景遮罩 ·
`saliency.py`(170) 啟發式顯著性 + 三分法裁切建議

#### 二值化 / 文件

`binarize.py`(49) Sauvola · `otsu.py`(59) · `steganography.py`(75) LSB 隱寫 ·
`ela.py`(53) 錯誤層級分析 · `copy_move.py`(94) 複製貼上偽造偵測（區塊特徵走 `native.block_features`，鄰近配對以 NumPy 向量化）

#### I/O、格式與快取

`raw_loader.py`(218) 省記憶體 RAW 載入；`raw_dimensions()` 只讀標頭取成像尺寸；`develop_raw(path, *, thumbnail)` 顯像成 8-bit RGB（嵌入預覽經 `upright_preview` 依 libraw `flip` 轉正，沒有可用預覽就半尺寸顯像；縮圖 worker 也用它），`LibRawError` 轉 `OSError`，不依賴 Qt（MCP 伺服器也用） · `in_place_save.py`(308) `can_rewrite_in_place(path)` / `in_place_format(path)` / `frame_count(path)`：能否把編輯後的像素寫回原檔（RAW、HEIC、JXL、SVG、多影格一律否）；旋轉、Modify 套用裁切、註解儲存都先問它；`carried_save_kwargs(source, fmt, path)` 把原檔的描述性 EXIF（`descriptive_exif`，白名單、不帶轉向與 TIFF 版面標籤）/ ICC / DPI / XMP / PNG 文字 / 壓縮設定（`webp_is_lossless`）轉成重存參數；`save_over_source(path, edited)` 把編輯後（已轉正、sRGB）的影像原子寫回原檔並帶回這些 metadata（不帶 ICC 與轉向），Modify 套用裁切／儲存註解、註解編輯器的 Save 與 AI 放大的覆寫都走它；`save_edited_copy(source, edited, target)` 寫新檔時也帶回來源的描述性 EXIF 與 DPI（同格式則全套）；`descriptive_exif(..., keep_location=False)` 另外去掉 GPS IFD 與 XMP，`keep_maker_note=False`（匯出與換格式的副本）去掉 MakerNote；`can_rewrite_exif` / `rewrite_exif(path, update)`：只換 EXIF 區塊（JPEG 走 `jpeg_exif`、WebP 走 `webp_exif`）並原子寫回，GPS 地理標記與 EXIF 編輯器共用 · `export_metadata.py`(96) 匯出的 metadata 政策：`export_save_options(source, policy)` 依「全部／位置以外（預設）／無」回傳描述性 EXIF bytes 與 normalized sRGB ICC（none 空 dict），不帶轉向與像素尺寸 · `jpeg_orientation.py`(65) `set_jpeg_orientation(data, code)`：只改 JPEG 的 EXIF 轉向值（有標籤就原地改 2 bytes，沒有才重組 EXIF 或新增 APP1 段），像素與其他 metadata 不動 · `webp_exif.py`(105) `update_webp_exif(data, update)`：換掉 WebP 的 `EXIF` chunk（簡單格式先升級成帶 `VP8X` 的延伸格式、畫布與 alpha 旗標取自位元串流），影像資料位元組不變 · `jpeg_exif.py`(169) 只靠 Pillow 改 JPEG 的 EXIF：`header_segments` / `exif_segment` / `replace_exif_segment` 換掉 APP1 段、`serialize_exif(exif, original)` 補回 `Image.Exif.tobytes` 會丟的 IFD1 縮圖、`update_jpeg_exif(data, update)` 一次做完（像素位元組不變） · `exif_types.py`(121) `restore_types(payload, original)`：把 Pillow `Exif.tobytes` 猜錯的項目型別（UNDEFINED 被寫成 BYTE、非負 SRATIONAL 被寫成 RATIONAL）依 EXIF 規格表或原檔改回，只換同元素大小的型別，值與位移不動；`jpeg_exif`、`export_metadata`、`in_place_save` 序列化 EXIF 都經過它 · `exif_fields.py`(153) EXIF 編輯器的純邏輯：`EDITABLE_FIELDS`、`read_fields` / `apply_fields`（UTF-8 文字標籤、依區塊位元組序的 UNICODE UserComment，空白即移除）、`can_edit`（JPEG、WebP）、`save_fields`（經 `in_place_save.rewrite_exif` 原子寫回） · `dimensions.py`(91) `image_dimensions(path)` 讀取轉正後尺寸。RAW 走 libraw。靜態 PNG 跳過像素區塊，檢查檔尾的 EXIF 與文字資訊。動畫或超出掃描上限的檔案沿用 Pillow 讀法；`probe_image(path)` 另回報格式與模式（RAW 為副檔名與 `RGB`），CLI `info` 用它 · `heif_support.py`(60) HEIC / HEIF 經選用的 pillow-heif（1.x 起不處理 AVIF）· `avif_support.py`(18) AVIF 由 Pillow 內建外掛讀寫，`avif_available()` 回報這個 Pillow 有沒有 libavif · `jxl_support.py`(50) ·
`formats.py`(88) 能開的副檔名唯一來源：`COMMON_RASTER_EXTENSIONS`（Paint 開檔與拖放共用的 PNG、JPEG、WebP、BMP、TIFF）、`JPEG_EXTENSIONS`（`.jpg`／`.jpeg`／`.jpe`／`.jfif`／`.jif`，類型篩選、影像整理、各批次工具與 Paint 的 JPEG 判斷都用它）、`PILLOW_EXTRA_EXTENSIONS`（ICO、TGA、DDS、QOI、JPEG 2000、Netpbm、PCX、PSD 的合併圖：Pillow 自己讀得了，只供檢視，原地存檔不認得它們）、`RAW_EXTENSIONS`（LibRaw 讀得了的 23 種相機 RAW；RAW+JPEG 堆疊也用它）、`STILL_IMAGE_EXTENSIONS`（媒體庫）、`VIEWER_EXTENSIONS`（再加影片；檢視器、檔案樹、拖放、開啟對話框）、`RASTER_EXTENSIONS`（去掉要 Qt 的 SVG；CLI 與 MCP）、`ensure_pillow_opener(ext)` ·
`save_formats.py`(110) 輸出格式中繼資料與 `save_image`（寫到路徑一律原子替換）；HEIC、JXL 依選用套件，AVIF 依 Pillow 有無 libavif 決定是否提供· `optimize.py`(73) 目標檔案大小編碼 ·
`export_presets.py`(94) 匯出預設包 · `video_frames.py`(248) 影片解碼原語（瀏覽器與外掛共用）與 `find_ffmpeg`（PATH 上的 ffmpeg，否則 `imageio-ffmpeg` 附的；GIF／影片對話框與影片編輯分頁共用） ·
`pyramid.py`(40) `DeepZoomImage` 影像金字塔，記錄解碼前的來源版本與編修設定識別碼 · `tile_manager.py`(94) 圖磚 LRU 快取與淘汰 ·
`folder_index.py`(91) 每資料夾圖片清單快取（只用於依解析度排序：其他排序直接以 `scandir` 掃描，比逐檔確認快取的路徑還在快得多） ·
`read_errors.py`(15) `IMAGE_READ_ERRORS`：Pillow 讀圖失敗會丟的例外（`OSError`、`ValueError`、`SyntaxError`（損壞的 WebP EXIF）、`DecompressionBombError`）

#### 中繼資料

`xmp_sidecar.py`(209) XMP sidecar 公開 API（跨編輯器互通，重新匯出下列 `xmp_sidecar_*` 的公開名稱）；本身負責 `save` 與設定整合：`save` 合併進既有檔，只換評分／標籤／標題／描述／關鍵字／作者，其他編輯器寫的內容（RAW 顯影設定等）與命名空間前綴保留，無法解析的檔丟 `UnreadableSidecarError`（`OSError`）不覆寫；`xmp:Rating` -1（Lightroom／Bridge／darktable 的拒絕）與圖庫的挑片 reject 雙向對應；匯出照 Lightroom 寫法並保留同色的既有用字 ·
`xmp_sidecar_schema.py`(120) 命名空間、`XmpData`、`label_color`（Lightroom `Red` 與 Bridge `Select` 對到 Imervue 顏色）、Imervue 管理的屬性集合與剝除／殘留判斷 ·
`xmp_sidecar_parse.py`(99) 把已解析的 XMP 文件讀成 `XmpData`（跨多個 `rdf:Description` 合併；評分夾到 -1..5、`rdf:Alt` 取預設語言、`rdf:Bag`／`rdf:Seq`） ·
`xmp_sidecar_read.py`(130) 找 sidecar（`foo.xmp`（Adobe），只有 `foo.jpg.xmp`（darktable／digiKam）時用它）與 `load`；沒有 sidecar 時讀檔案內嵌的 XMP 封包（JPEG／PNG／WebP／TIFF／CR3／RW2／RWL／ORF／RAF）再以 EXIF `Rating`／`RatingPercent` 補評分（`load_embedded`，經 `metadata_sync.percent_to_rating`） ·
`xmp_sidecar_write.py`(142) 以 `xml.etree.ElementTree` 建新 sidecar 或合併進既有檔（既有檔經 defusedxml 解析），原子寫入 · `metadata_sync.py`(76) XMP↔EXIF 評分調和 ·
`raw_exif.py`(86) Pillow 打不開的 RAW 容器（CR3／RW2／RWL／ORF／RAF）的公開入口：`raw_exif` 依副檔名分派、中繼資料損壞時回 `None`、讀不到檔案才拋 `OSError`；`raw_xmp` 讀相機內嵌的 XMP（CR3 的 Adobe UUID 盒、TIFF tag 700、RAF JPEG XMP APP1），供相機內評分匯入；轉出 `top_level_box`／`raf_jpeg_header`／`jpeg_app1` · `raw_exif_cr3.py`(105) CR3 的 ISO-BMFF 盒：`top_level_box` 只讀盒標頭 seek 到頂層盒（UUID 盒支援 64 位元大小、拒絕截斷與不完整標頭、超過 `_MAX_METADATA_BYTES` 不讀），`_cr3_exif` 由 `moov` 內 Canon 盒的 `CMT1`／`CMT2`／`CMT4` 組出 IFD0 與 Exif／GPS 子 IFD（只有版本標籤的 GPS 不掛） · `raw_exif_raf.py`(54) RAF 內嵌相機 JPEG：`raf_jpeg_header` 依指標讀 JPEG 開頭（最多 512 KB）、`jpeg_app1` 只在影像資料前找指定簽章的 APP1、`_raf_exif` 讀其 EXIF · `raw_exif_tiff.py`(115) RW2／RWL／ORF：`_TiffMagic` 把廠商魔術數字讀成 42 讓 Pillow seek 讀取、子 IFD 在檔案開著時讀好，RW2／RWL 去掉 Panasonic 私有標籤但保留 ISO；另有 CR3／RAF 共用的 Pillow 載入小工具（`_load`／`_ifd0`／`_attach`，損壞只警告） · `gps.py`(84) EXIF GPS 擷取 · `gps_geotag.py`(84) 寫入（JPEG / WebP 經 `in_place_save.rewrite_exif`，不需 piexif） · `reverse_geocode.py`(151) 離線逆地理編碼 ·
`geo_keywords.py`(52) 地點寫進 XMP 關鍵字 · `exif_text.py`(110) EXIF 值給人看的寫法（`1/250s`、`f/8`、`24mm`、帶正負號的曝光補償、白平衡與閃光燈的文字），OSD、圖片資訊面板與視窗共用 · `face_detection.py`(148) 人臉偵測與人物標籤（Haar，需 OpenCV 4；缺時丟 `FaceDetectorUnavailableError`；cascade XML 由 Python 讀入後從記憶體載入，OpenCV 裝在非 ASCII 路徑下也能用） ·
`shown.py`(76) `as_shown(img, code=None)`：檢視器看到的樣子（先依內嵌描述檔轉 sRGB、再依 EXIF 轉正）；`open_shown(path)` 不靠 Qt 解整個檔案（相機 RAW 經 `develop_raw` 顯像，其餘先註冊 HEIC / JXL opener），`load_shown_rgb(path)` / `load_shown_rgba(path)` 建在它上面（16 位元與浮點灰階先縮放）；`as_shown_8bit(img, code=None, mode="RGBA")` 是送到螢幕的 8 位元版本，16 位元與浮點灰階先經 `to_eight_bit` 縮放、不讓 `convert` 截斷成全白（清單檢視、懸停預覽、比較、拖出、重複偵測、影像檢查、時間軸、圖層疊加、參考圖、CLIP 用它），`as_shown` 本身保留位元深度（EXIF 清除的副本仍是 16 位元）；預覽、工具輸入、匯出、Modify、註解、合成、OCR、CLIP、MCP、Paint 的姿勢圖／素材／參考圖都走它 · `high_bit_depth.py`(67) `to_eight_bit(img)`：16 位元灰階（`I;16` 各位元組序）依 0..65535 縮成 8 位元，32 位元整數在 16 位元內時同樣縮放、否則最小到最大拉伸，浮點在 0..1 內對應黑到白、否則拉伸，NaN 與無限大顯示黑色；其他模式原樣傳回（Pillow 的 `convert` 對這些模式是截斷，16 位元灰階掃描幾乎全白） · `color_profile.py`(86) `to_srgb(img)`：內嵌 ICC（Display P3、Adobe RGB、CMYK）轉 sRGB；灰階（`L`／`LA`）的灰階描述檔（Dot Gain 20%、Gray Gamma 1.8）先算成 256 階曲線（`_grey_curve`）再套到灰階值，結果仍是灰階；無描述檔、sRGB 或描述檔與模式不符時原樣回傳，transform 與曲線依描述檔快取 · `exif_merge.py`(86) `read_exif(path)`（任何格式的 EXIF，子 IFD 在檔案開著時讀好，RAW 容器經 `raw_exif`；GPS、拍攝時間、Token 重新命名、中繼資料匯出都用它）、`merged_exif(img 或 Exif)`、`get_exif_data(path)`（以標籤名稱回傳、HEIC／JXL 先註冊 opener；不依賴 Qt，MCP、圖庫、面板共用）：IFD0 + Exif 子 IFD、GPS 巢狀，與 Pillow 的 `_getexif()` 同形狀但每種格式都有 · `file_times.py`(28) 將檔案時間轉為本地日期或日期時間。無法轉換時保留其餘檔案屬性 · `info.py`(164) 圖片資訊組裝與對話框；EXIF 由 `exif_merge.get_exif_data` 讀，HEIC / JXL 也讀得到

#### 分析 / 品質

`histogram.py`(103) · `statistics.py`(65) 逐通道統計 + CSV · `scopes.py`(66) 波形/RGB parade ·
`quality_metrics.py`(88) 無參考品質 · `quality_score.py`(62) 篩選用技術評分 ·
`perceptual_hash.py`(157) pHash 與近似重複分組（`upright`：先依 EXIF 轉正再雜湊，未帶標籤者雜湊值不變；`grey_levels`：16 位元與浮點灰階先經 `to_eight_bit` 縮放再轉 8 位元灰階，dHash、aHash 與圖庫的 pHash 共用）

#### 其他

`browser_state.py`(49) 共用瀏覽狀態的公開匯入位置（再匯出下列 `browser_state_*` 兄弟模組的名稱）· `browser_state_index.py`(326) `ImageMeta` 與 `ImageMetadataIndex`（`begin_read` 和 `finish_read` 記錄每批背景工作還能更新哪些檔案。覆寫或恢復後，作廢該照片的日期、尺寸和取樣雜湊，保留改名比對所需的檔案資訊）：以 stat 為主的中繼資料快取（尺寸按需讀、暫時性 stat 失敗不快取、改名搬移、重新定位時移除舊紀錄、取樣雜湊）· `browser_state_filter.py`(123) `ImageFilterSpec`（含 Filter 選單的 `color`／`kind`／`cull`，`KIND_EXTENSIONS`）、`match_filter`／`filter_paths`、先比對其他條件再查日期、`refilter_keeping_current`（明確開啟的圖依資料夾順序保留）· `browser_state_query.py`(130) 每次篩選解析一次條件，批次查詢最愛時建立集合。判斷標籤、評分運算式（`>=`／`<=`／`>`／`<`／等於）、原始查詢 token（`tag:`／`rating:`／`date:`／檔名）· `browser_state_repair.py`(156) 確認遺失檔與一對一配對，保留已在清單中的目的檔。處理根目錄重定位和載入錯誤分類 · `browser_state_renames.py`(113) 依大小、修改時間、副檔名與檔案識別碼核對外部改名，只搬移配對明確的照片與檢視器快取 ·
`batch_move_planner.py`(114) 無碰撞批次搬移規劃 · `animation_edit.py`(95) GIF/APNG 反轉/回力鏢/速度 ·
`caption.py`(91) 本地視覺 LLM 產生 alt-text（經 `system/local_llm.post_json`；EXIF 編輯器的 Describe 用它） · `ocr.py`(159) Tesseract · `portrait_retouch.py`(177) ·
`speech_*`／`text_*` 相關在 `paint/`

### 6.10 `Imervue/gpu_image_view/`

OpenGL 檢視器。`GPUImageView(QOpenGLWidget)`（358 行）只保留 GL 生命週期與 Qt 事件覆寫，
其餘拆成約 40 個協作者。有兩種顯示狀態：**tile wall**（縮圖牆）與 **deep zoom**（單張深縮放）。

#### 檢視器主體與渲染

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `gpu_image_view.py` | 375 | 主 GL widget：建構子、worker pool／collaborator 初始化、`initializeGL`／`resizeGL`／`paintGL`（不巢狀：繪製中又來的重繪延到這一幀之後；每次重繪檢查影片疊層是否已不屬於目前畫面，是就延後停止）、show／hide（隱藏時暫停影片）／key／gesture／drag-drop 等 Qt 事件覆寫；其餘方法來自下面八個 mixin（皆排在 `QOpenGLWidget` 之前、不定義 `__init__`） |
| `view_recipe.py` | 162 | `ViewRecipeMixin`：開「修改」分頁並綁定當前圖（`annotate=True` 時切到註解頁）、recipe commit 推入 undo、依實際修改的路徑一次撤銷舊預取、更新縮圖，只重載正在顯示或載入的目標並保留縮放位置。隱藏的修改面板也按目前綁定的照片判斷是否更新，與預取、顯示中的影像和縮圖分開比對共用的編修設定。來源改寫和 CVD 切換沿用原有的單張重載入口 |
| `view_browse_actions.py` | 101 | `ViewBrowseActionsMixin` 同步目前路徑與狀態列。處理書籤、剪貼簿、快捷鍵、瀏覽歷史、色標、篩選、隨機跳圖與縮放位置。右鍵書籤沿用開啟選單時的路徑。 |
| `view_resources.py` | 223 | `ViewResourcesMixin`：tile wall／deep zoom 紋理釋放（含 make-current 守衛與 minimap；進出 deep zoom 時通知主視窗的 `deep_zoom_chrome` 收合／還原面板）、tile／deep-zoom／預取 worker 取消（cancel 退休 viewport queue／pending markers，實際解碼仍由 pool 持有到結束）、動畫播放起停、影片疊層起停（`_init_video` 第一次開影片時才建 `VideoPlayerOverlay`，檢視器不在畫面上時只載入不播放；`_clear_deep_zoom` 會 `_stop_video` 釋放檔案；`_video_is_stale` 供 `paintGL` 兜底未經 `_clear_deep_zoom` 離開的路徑）、清空 tile wall |
| `view_tile_grid.py` | 110 | `ViewTileGridMixin`：縮圖尺寸變更（牆上重建、deep zoom 中延後）、`tile_loader` 入口與 worker 回呼、hover 預覽、縮圖牆捲動夾限 |
| `view_state_init.py` | 283 | 建構子狀態初始化（tile grid、deep zoom、互動、顯示）；追蹤 cached tile 最大尺寸供 O(1) viewport bound，不碰 GL |
| `deep_zoom_loading.py` | 321 | `DeepZoomLoadingMixin`：開一張圖的狀態機（預覽及全尺寸工作各自在背景查詢並套用編輯設定、過期結果丟棄、暫時性錯誤最多重試兩次、原圖讀取成功時復原離線預覽、首幀通知；全尺寸圖上螢幕後分派外掛的 `on_image_loaded`；影片在載入封面影格的同時就交給影片疊層播放） |
| `shown_file_watch.py` | 113 | `ShownFileWatch` 監看放大中的照片，檔案改名後會沿用已載入的檔案簽章，繼續監看新路徑；`load_deep_zoom_image` 每次載入時 `follow` 並記下大小、修改時間與可用的檔案識別碼，供預載比對、漸進式解碼與刪除標記共用，之後每 `POLL_MS`（500 ms）用 `os.stat` 量一次，變了之後又連續一次沒變（寫完了）才經 `_reload_rewritten_image` 重新載入並重解縮圖；外部編輯器就地覆寫、寫副本再改名蓋過去、保留原修改時間的存檔都看得到。刻意不用 `QFileSystemWatcher` 監看檔案：在 Windows 上它讓其他程式改名蓋過去的存檔約一成被拒絕存取（實測 600 次 54 次），資料夾監看與 `os.stat` 都不會 |
| `view_fitting.py` | 304 | `ViewFittingMixin`：fit window/width/height、新圖初始視圖、版面／換螢幕／載入後的 settle 重算（`settle_poll`） |
| `prefetch_memory.py` | 134 | `PrefetchMemoryMixin`：相鄰圖預取與 RSS 壓力清理；CPU 陣列以視窗 RAM 配額判斷，不混用 VRAM |
| `view_mouse.py` | 222 | `ViewMouseMixin` 處理滾輪、觸控板、平移、框選縮放與雙擊。右鍵選單依點擊位置取圖，鍵盤選單依焦點取圖，兩者皆優先沿用選取範圍。 |
| `gl_renderer.py` | 349 | 現代 OpenGL 渲染器（VBO + GLSL），shader 編譯失敗時退回 immediate mode |
| `tile_grid_renderer.py` | 295 | 繪製、載入與淘汰共用 TileViewport；選取、鍵盤焦點、placeholder 與格線取目前主題的顏色。略過零面積的格子，超出本幀上傳額度時先畫 placeholder 並要求下一幀。畫完格線且無延後的上傳後，才允許排程預讀 |
| `tile_viewport.py` | 188 | 原尺寸模式在同一載入代次保留第一張有效縮圖的寬度，避免補圖時欄數變動。縮圖牆的唯一幾何來源：欄位水平置中（`grid_offset_x` 之上再加邊距）、列距 = 格子 + 檔名行（`caption_height`，跟著 UI 縮放）、`image_rect` 讓照片水平置中並貼齊格子底線；列／欄 buffer 候選與 cached 最大尺寸。繪製／載入／淘汰共用，捲動也只走 `clamp_wall_scroll` / `reveal_tile` / `scroll_to_tile` |
| `thumbnail_positions.py` | 58 | `ThumbnailPositions` 依最初出現的順序索引路徑。單張刪除只記錄空位，查詢時扣除前方空位並核對現有路徑。累積至多 4,096 個空位後重整位置。 |
| `thumbnail_queue.py` | 156 | 純運算 bounded 工作計畫；可見格全部取得縮圖或回報錯誤後才預讀上下各一個畫面（`LOOKAHEAD_SCREENS`）、捲動替換 unstarted work、路徑位置索引（尾端追加只索引新檔，單張移除核對位置，重複路徑或索引不符時重建。明確重新整理時核對原清單順序）、當前工作進度、filmstrip／retry 與 full-size extent 的 bounded backfill |
| `deep_zoom_renderer.py` | 281 | Deep-zoom 圖磚 + minimap GL 繪製（minimap 只在圖片超出畫布時顯示，見 `fit_view.minimap_visible`；底片條的 letterbox 帶照畫） |
| `overlay_painter.py` | 172 | `OverlayPainter`：`QPainter` 疊層的編排——依狀態挑出啟用的疊層並固定繪製順序、逐層隔離例外、合成到離屏 `QImage`；各疊層由下列四個 mixin 提供（文字與幾何在 `osd_text.py`、`hud_geometry.py`，圖磚徽章在 `tile_badges.py`） |
| `overlay_tiles.py` | 276 | `OverlayTilesMixin`：圖磚牆疊層——檔名標題、徽章、placeholder 轉圈、掃描中整牆轉圈（下方提示可直接點資料夾面板的圖片進 Deep Zoom）、載入失敗／遺失面板，以及會補畫淡入最後一幀的重繪計時器 |
| `overlay_hud.py` | 236 | `OverlayHudMixin`：縮放百分比、RGB 直方圖與裁切讀數、動畫幀指示、F3 OSD（EXIF 行快取）、Ctrl+F3 Debug HUD、短暫的快速中繼資料 HUD |
| `overlay_inspect.py` | 174 | `OverlayInspectMixin`：像素格線與 hover RGB HUD、deep zoom 與圖磚牆放大鏡、橡皮筋縮放框 |
| `overlay_filmstrip.py` | 141 | `OverlayFilmstripMixin`：底部 filmstrip（縮圖 pixmap 快取、缺圖時要求縮圖）、載入中低解析預覽與「Loading…」膠囊、載入失敗面板 |
| `overlay_style.py` | 26 | 疊層共用的字型與顏色常數，以及 numpy RGBA → `QPixmap` 轉換 |
| `video_player.py` | 510 | `VideoPlayerOverlay`：deep zoom 開影片時蓋在 GL 檢視器上的 QtMultimedia 播放器，影片編輯分頁也嵌入同一個類別當預覽（`QMediaPlayer` + `QAudioOutput` + `QVideoSink`）；每個解碼影格以 `toImage` 轉成 `QImage` 後 letterbox 繪製（不用 `QVideoWidget`，避免原生子視窗疊在 `QOpenGLWidget` 上），底部控制列有播放／暫停、可點擊跳轉的進度列、時間、靜音、音量、速度、循環；第一個影格到之前與播放失敗時不蓋住封面影格，失敗只畫原因。自身與所有控制項 `NoFocus`，鍵盤留給檢視器；點擊播放／暫停、雙擊全螢幕、滾輪調音量；音量／靜音／循環存在 `user_setting_dict["video_player"]`，剪輯預覽可停用寫回及內建時間顯示。等 Qt 媒體可定位時才執行最後一次跳轉；`stop` 清空 source 以釋放檔案（才能刪除／改名）；`open(autoplay=False)` 停在暫停狀態以解出第一張影格；找不到 multimedia 後端（`isAvailable()` 為 False，Qt 不會發 `errorOccurred`）時直接顯示原因；對外的 `position_changed`／`duration_changed`（經 slot 轉送：qint64 訊號不能直接接 `Signal(int)`）、`seek`、`position_ms`、`duration_ms`、`current_frame`、`is_playing` 給影片編輯分頁用 |
| `video_playback.py` | 138 | 影片播放器的純運算：時間碼、跳轉與速度階梯（`PLAYBACK_RATES` 0.25×–4×）、滾輪音量、letterbox 矩形、`player_is_stale` 判斷、`VideoPlayerPrefs`（`to_dict`／`from_dict`，壞值退回預設） |
| `tile_badges.py` | 135 | 圖磚徽章繪製（隨 UI 縮放）：pick ✓／reject ✕ 徽章（reject 調暗）、附首字母的色彩標籤條、收藏、書籤、星等、堆疊數、日期、影片播放圓鈕（純 `QPainter`，不需 GL） |
| `texture_upload.py` | 162 | 統一 RGBA 材質上傳（含 RGB→RGBA padding） |
| `pbo_uploader.py` | 243 | Pixel-Buffer-Object 串流上傳，避免 GUI 執行緒卡在驅動 staging copy |
| `gl_context.py` | 54 | 判斷在 `paintGL` 之外釋放材質時是否需要先 make-current |

#### 視圖數學（純函式，可無 GL 測試）

`viewport_math.py`(51) 螢幕↔影像座標 · `view_nav.py`(133) · `fit_view.py`(242) fit window/width/height（fit 會放大小圖填滿畫布，上限 `ZOOM_MAX`；底部只為底片條保留空間） ·
`view_state.py`(116) 每圖縮放記憶 + 隨機跳圖 · `view_animator.py`(206) 緩動（淡入、縮放、慣性平移）·
`minimap.py`(108) · `tile_layout.py`(148) 格線佈局 · `tile_focus.py`(93) 鍵盤焦點游標 ·
`filmstrip.py`(105) 底部縮圖帶佈局 · `video_badge.py`(57) ▶ 播放徽章幾何 ·
`osd_text.py`(88) OSD／Debug HUD 的文字（檔案大小、EXIF 行）· `hud_geometry.py`(71) hover HUD 與放大鏡的擺放與取樣範圍 ·
`screen_fit`(在 `gui/`) 與 `settle_poll`(在 `gui/`) 配合處理跨螢幕重排

#### 輸入與動作路由

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `input_controller.py` | 119 | `InputController` 外殼：組合縮放與 tile 兩個 mixin，持有觸控板 pinch／swipe 手勢；re-export 縮放上下限與步進常數 |
| `input_controller_zoom.py` | 219 | `InputZoomMixin`：滾輪／鍵盤縮放與縮放極限 toast、雙擊 fit↔100%、minimap 點擊導航、框選放大；擁有 `ZOOM_MIN`/`ZOOM_MAX` 與步進常數 |
| `tile_selection.py` | 49 | 縮圖牆標準多選的純邏輯：`select_range`（錨點到目標的範圍）、`click_selection`（Ctrl 切換並移動錨點、Shift 選範圍、Ctrl+Shift 加入範圍） |
| `input_controller_tiles.py` | 177 | `InputTileMixin`：hover 座標、中鍵平移與慣性、縮圖牆拖曳框選／拖出、Ctrl／Shift 點選多選（`click_select`）、放開時 tile 命中後以載入索引驗證路徑與 Deep Zoom 位置 |
| `key_input_handler.py` | 337 | 鍵盤事件路由，縮圖牆、Deep Zoom 和清單共用快捷鍵查詢，長按標記或刪除鍵只執行一次。自訂 F1–F5、F8 優先；Esc 先離開劇院模式；Esc 離開載入錯誤時取消該次自動重試，返回縮圖牆保留有效佇列、快取及捲動位置；cold／stale 與尺寸變更仍初始化重載 |
| `review_advance.py` | 58 | `advance_after_mark` 預設關閉。評分、保留或剔除後，只有焦點與下一張仍相符才前進。處理單張照片的快捷鍵時只讀目前與相鄰項目。 |
| `key_action_dispatcher.py` | 440 | 把 shortcut_manager 解析出的**動作名稱**表格化派送到檢視器操作；影片疊層播放中時，動畫鍵（Space、`,`／`.`、`[`／`]`）改為播放／暫停、前後跳 5 秒、調速 |
| `browse_features.py` | 195 | Deep-zoom 瀏覽行為：filmstrip 導航、閱讀模式捲動、平移夾限 |
| `history_controller.py` | 119 | Alt+←/→ 瀏覽歷史堆疊 |
| `drop_handler.py` | 67 | 拖放檔案/資料夾開啟 |
| `clipboard_paste.py` | 109 | 剪貼簿貼上圖片並插入模型 |
| `hover_preview_binding.py` | 55 | 縮圖懸停預覽彈窗綁定 |
| `cull_actions.py` | 124 | 色標籤與 pick/reject 挑片狀態套用；`resolve_cull_targets` 決定按鍵作用的照片：縮圖牆依序採用多選、方向鍵焦點框或滑鼠指向的縮圖。切到 Deep Zoom 則採用目前大圖，評分與我的最愛也用它；`apply_color_label`／`apply_cull_state` 可用 `targets=` 指定照片（清單檢視的選取列） |
| `status_info.py` | 104 | 狀態列欄位組裝與視窗標題（`window_title()`：「圖片或資料夾名 — Imervue」；縮圖牆有選取時顯示「已選 N / 總數」） |

#### 資源管理與效能

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `tile_loader.py` | 491 | 可見縮圖、filmstrip 與重試共用有限的 worker slots；每次交付核對工作身分，重複請求合併，原檔被覆寫時取消舊結果並另排一次。編輯設定變更時一起清掉受影響的縮圖與紋理，執行中的工作釋出名額後才補讀。繪圖端在幀末開放畫面外預讀。持有 `LoadThumbnailWorker`／`QThreadPool` 的使用點與每 4 秒離線掃描計時器；三個 `tile_loader_*` 兄弟模組的公開名稱都由此 re-export |
| `tile_loader_results.py` | 263 | 縮圖回傳時檢查載入代次和路徑，手動重試或更新照片後取消舊計時器、grid mutex 下寫入 tile cache、編修設定識別碼與檔案簽章、Missing／失敗狀態與一次性 toast、暫時性錯誤最多兩次退避重試、進度列合併更新（載完的縮圖牆只報一次，重繪不再重複；`paintGL` 裡只排 16 ms 計時器，不當場動狀態列）、undo／filmstrip 直接插入；落地取 worker 記下的檔案簽章，不在 GUI 執行緒 stat |
| `tile_loader_sync.py` | 275 | 圖片清單變動：增量同步保留暖快取；後續掃描或還原只新增照片時保留正在解碼的工作與同一世代的佇列，進度只查本次需要的縮圖，有圖片離開才取消重排；切換篩選時不比對改名，資料夾更新只採用已核對的配對，保留焦點、選取與有效的縮圖；換資料夾重置 view memory、冷快取 reload 與 filmstrip 去重的純函式判斷 |
| `tile_loader_offline.py` | 202 | 在背景比對檔案大小、修改時間、副檔名與可用的檔案識別碼：消失／恢復／被他程式覆寫的檔案切換狀態、重新解碼並批次 refetch 清單列；`note_landed_signature`／`take_landed_signature`：記錄縮圖 worker 讀到的檔案版本，落地時 GUI 執行緒直接取用（上限 4096 筆） |
| `tile_textures.py` | 161 | incoming mipmap 容量前先淘汰畫面外貼圖；使用共享 viewport 候選計算精確 cached visibility，GL 刪除成功才記帳；`UploadBudget`／`UPLOAD_BYTES_PER_FRAME`（16 MB）：一幀新上傳的紋理上限，第一張一定放行 |
| `tile_wall_loading.py` | 99 | 牆面 loading 狀態與轉圈幾何（大資料夾/網路磁碟不再空白） |
| `prefetch_scheduler.py` | 263 | QObject 預取協作者：預載工作取得編輯設定後才估算解碼記憶體，完成後改按金字塔用量計算。開啟相鄰照片時比對預載版本，過期的影像或錯誤改由前景重新讀取。取消後等工作結束才釋放保留空間 |
| `deep_zoom_priority.py` | 40 | 圖磚渲染優先權 |
| `ram_budget.py` | 135 | 純運算、thread-safe RAM admission；sensor/header 解碼估算、actual NumPy buffer 去重、cache／reservation 原子轉移、process cap 與公平視窗份額、optional psutil fallback |
| `vram_budget.py` | 67 | 純函式：使用者覆寫值 + 夾限策略 |
| `vram_detect.py` | 114 | 廠商 GL 探測實際 VRAM（原始 `glGetIntegerv` 讀進四個整數的緩衝區：PyOpenGL 不認得 ATI 查詢的大小，舊寫法讓驅動寫出界、毀損 Python 堆積） |
| `memory_pressure.py` | 246 | 狀態列記憶體壓力指示器（綠/黃/紅 + 百分比，點擊清快取） |
| `worker_pools.py` | 110 | 執行緒池分池策略：縮圖爆量不再和 deep-zoom worker 搶資源 |
| `signal_coalescer.py` | 74 | 持有單次觸發的 QTimer，在 GUI 執行緒合併同一幀的縮圖進度更新；計時器建立時連接回呼，強制更新時停止計時器 |
| `cvd_view_mode.py` | 98 | 色覺障礙模擬（view-time 模組級開關，載入時套用） |

#### `gpu_image_view/images/` — 載入層

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `image_loader.py` | 245 | **核心載入路徑**：`decode_image_file()`（解碼成檢視器看到的 RGBA，不套 recipe 與檢視模擬；Modify 與 Paint 用它當底圖）、`decode_image(path, *, max_edge=None)`（同一份解碼成 Pillow 影像，全不透明轉 RGB，可縮到長邊；輸出與預覽共用）、`load_image_file()`（RAW/SVG/HEIF/JXL/一般點陣 → RGBA，可套 recipe）、`open_path()` 對外入口（資料夾／檔案分派到 `image_loader_open`）；點陣圖（大圖與縮圖）先經 `to_eight_bit` 把 16 位元與浮點灰階縮成 8 位元、再轉 sRGB，並依 EXIF Orientation 轉正（舊 recipe 帶幾何時例外，見 `Recipe.base_is_oriented`）；能開的副檔名取自 `image/formats.py`；`_load_raw`、`decode_slot`、`load_image_file` 留在這裡供測試替換，並 re-export 三個子模組的所有名稱 |
| `image_loader_deep_zoom.py` | 126 | `LoadDeepZoomWorker` 在背景建立金字塔。預覽、預載及全尺寸影像都在解碼前核對設定所屬的檔案版本。換檔時重查一次並重估記憶體用量。所有結束路徑都發出 `completed`；解碼在呼叫時經 `image_loader.load_image_file` 查找，替換仍生效 |
| `image_loader_scan.py` | 199 | 資料夾列舉：`_is_listed`（跳過隱藏檔）、`_scan_images`（依排序一次排完，修改時間／大小取自 scandir 的 stat）、`_scan_images_for_user`（依解析度或拍攝日期這類要逐檔讀標頭的排序（`_HEADER_SORTS`）走 `folder_index` 快取）、`_sort_for_user`、`FolderScanWorker`（分批掃描大資料夾：第一批 32 張先送、之後每批 256；批次只按名稱或免開檔的排序，要讀標頭的排序只在最後一次；未中止就一定送 `finished`，失敗時保留已列出的檔案） |
| `image_loader_open.py` | 178 | 開啟資料夾／檔案到檢視器：漸進式資料夾掃描（`cancel_folder_scan` 世代號作廢過期批次、`FolderScanUpdates` 合併、結束時 HEIF 提示與 `dispatch_folder_opened`）、`_open_file`（整個資料夾重建清單，直接開啟的隱藏檔仍加進清單，重套瀏覽篩選）、RAW+JPEG 堆疊收合 |
| `images/folder_scan_updates.py` | 52 | 掃描首批立即呈現，其後 50ms 合併結果，結束採用最終排序；切換路徑與關閉時取消，避免重複重建與過期回呼 |
| `load_thumbnail_worker.py` | 206 | 單張縮圖解碼 `QRunnable`（點陣圖交給 `image_loader._load_raster_thumbnail`／`_load_raster`，和檢視器同一條解碼：EXIF 轉正、sRGB、16 位元灰階縮放、巨圖一次一張的 `decode_slot`；RAW 取 `raw_loader.develop_raw(thumbnail=True)` 的轉正預覽）。查詢磁碟快取與解碼前先核對編輯設定所屬的檔案版本。原尺寸影像也保留版本。先交付像素，縮小的預覽再寫入磁碟快取；解碼中被取消的縮圖仍可寫入快取 |
| `image_model.py` | 24 | `ImageModel`：目前資料夾的圖片路徑清單 |
| `prefetch.py` | 178 | 預載視窗大小與方向追蹤（`NavigationDirectionTracker`） |

#### `gpu_image_view/actions/` — 檢視器動作

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `delete.py` | 246 | **軟刪除 / 復原**。`record_delete_undo()` 記下當時的編輯位置與檔案資訊。`_latest_delete_index()` 略過已還原、空白及處理中的紀錄。`delete_is_latest()` 讓 Ctrl+Z 先復原最近的編輯或刪除，`announce_delete()` 的通知只還原原來那一批。`pending_deleted_paths` 也會隱藏處理中的 `purging_paths`。`pending_delete_actions()` 供 File 選單背景提交，`commit_pending_deletions()` 在關閉時批次送往系統資源回收筒並回報未移動的檔案 |
| `delete_observation.py` | 297 | `observe_delete` 和 `observe_paths` 比對畫面上的縮圖版本與待刪檔案，並記錄照片與附屬檔案的身分。比對時以目前顯示的照片或縮圖為準。清單中同一路徑的多個預覽若版本不一致，保留該檔案。大批項目由獨立執行緒讀取，無法確認原檔時保留。`guard_for` 合併同名紀錄，還原最後一筆時才取消共用的讀取工作。 |
| `delete_watch.py` | 173 | 短期監看標記到背景讀取之間的目錄異動。Windows 使用變更通知，Linux 使用 inotify。讀取完成、取消或啟動失敗都會釋放資源。 |
| `delete_view.py` | 196 | 檢視器與檔案樹共用 `apply_image_removal`。刪除其他照片時保留顯示或載入中的目標，更新鍵盤焦點、捲動、選取、快取與表格列。目標被移除時開鄰近照片，最後一張移除時停止載入、播放與監看 |
| `restore.py` | 279 | `remember_positions` 只記錄待刪照片在完整清單的位置。連續刪除時重用已核對的位置，重掃後重新計算缺口。`restore_images` 依現有順序與篩選批次還原，重掃後可補回原位置，保留焦點、放大或載入中的照片，並同步縮圖佇列。`rebase_after_purge` 依成功刪除的照片重算剩餘位置 |
| `select.py` | 232 | 上下張切換（含 wrap-around toast）、跳到上/下一個有圖的兄弟資料夾（和資料夾樹同一個順序：自然排序、略過隱藏資料夾）、框選圖磚；`selected_in_view_order` / `selection_or_all` 依瀏覽順序回傳選取（`selected_tiles` 是 set） |
| `batch_ops.py` | 291 | 批次重新命名（經 `batch_rename.rename_files`）/ 移動 / 複製（經 `file_transfer.transfer_into`，不覆蓋）/ 旋轉（逐檔走 `lossless_rotate`） |
| `compare_dialog.py` | 235 | 圖片比對：並排(2/4)、疊加(alpha)、差異(gain-boost)、A\|B 分割；`CompareDialog` 建構挑選面板與分頁、選取檢查與 `_warn`，`open_compare_dialog` 入口；仍是檢視與影像運算各名稱的匯入位置 |
| `compare_dialog_image_label.py` | 124 | `_ImageLabel`：比對用的單張檢視，等比縮放置中、滾輪縮放、拖曳平移並發出 `view_changed` 讓並排圖磚同步 |
| `compare_dialog_split_label.py` | 120 | `_SplitLabel`：A\|B 分割檢視，可拖曳分隔線（`split_changed`）與把手繪製 |
| `compare_dialog_math.py` | 79 | 比對影像運算：長邊上限的 RGBA 載入、`compute_overlay`、`compute_difference`、ndarray → QImage 複製 |
| `compare_dialog_modes.py` | 115 | `CompareModesMixin`：並排（含縮放/平移同步）、疊加、差異、分割四種模式與其滑桿處理 |
| `slideshow.py` | 295 | 幻燈片播放控制器 + 對話框（記住間隔與淡入淡出；從縮圖牆的選取或焦點縮圖開始；Space 暫停／繼續，`toggle_slideshow_pause`） |
| `animation_player.py` | 341 | GIF / APNG / Animated WebP 播放器；只有 `_ANIMATED_FORMATS`（GIF、PNG、WebP、AVIF、JXL）會播放，多頁 TIFF（`_PAGED_FORMATS`）是 `paged`：不播放、用逐格鍵翻頁、OSD 顯示「第 2/5 頁」（`anim_indicator_text`），其他 Pillow 回報多格的檔案（相機 JPEG 的 MPF 預覽被開成 MPO、PSD 的圖層）不當動畫；APNG 的預設影像（Pillow 的第 0 格、`default_image`）不播放，逐格與串流都從第 1 格起算（`_first`），載入後先把第一格放上畫面；每格和靜態圖一樣經 `to_eight_bit` 與 `to_srgb`；解碼後超過 `_DECODED_FRAMES_BUDGET`（512 MB）就改為串流：留住檔案位元組（BytesIO，不鎖檔），播到哪格才解哪格，只快取最後一格 |
| `search_dialog.py` | 274 | 檔名即時搜尋 |
| `goto_dialog.py` | 96 | Ctrl+G 跳至第 N 張 |
| `keyboard_actions.py` | 343 | 鍵盤快捷動作實作（Ctrl+C 複製檢視器顯示的金字塔底層，沒有時才解碼檔案；評分 `rate_current_image` 與我的最愛 `toggle_favorite` 作用在 `resolve_cull_targets` 的照片上，全都已是那個狀態時清除；兩者都可用 `targets=` 指定照片） |
| `lossless_rotate.py` | 117 | 90° 旋轉檔案：JPEG 只改 EXIF 轉向標籤（`jpeg_orientation`，不需 piexif、其餘位元組不變）；其他格式從檢視器看到的影像轉後原子重存，以 `in_place_save.carried_save_kwargs` 帶回 metadata 與壓縮設定；RAW、多影格等無法完整寫回的檔案拒絕處理；經 `recipe_store.carry_recipe` 讓 Modify recipe 跟著轉（`recipe.turned_with_file`） |
| `drag_out.py` | 75 | 從圖磚拖出檔案 URI 到 Explorer / Chrome / Discord |
| `recipe_commands.py` | 137 | `EditRecipeCommand`：顯影編輯的 undo/redo（存新舊 recipe dict 與主設定識別碼）。`notify_recipe_changes` 把已寫入的目標一次交給檢視器更新；`commit_recipe()` 讓所有 recipe 對話框推入同一個 undo stack，`working_recipe()` 給可編輯的獨立副本 |

### 6.11 `Imervue/library/`

SQLite 支撐的跨資料夾相片庫索引與整理演算法（純邏輯，無 Qt）。

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `image_index.py` | 149 | 公開 catalog API 與既有匯入位置，整合各資料領域的操作。 |
| `index_schema.py` | 93 | Additive schema 2 表格、索引與 schema version 寫入。 |
| `index_connection.py` | 113 | 維護寫入與查詢連線、資料庫路徑和鎖。搬移前區分圖庫未建立與無法存取，避免在未知狀態下重連。 |
| `index_snapshot.py` | 89 | Writer batch 與 reader snapshot；巢狀讀取共用快照，保持 read-own-writes 與 close/reopen 鎖順序。 |
| `index_images.py` | 114 | 影像欄位更新、None 保留／清空政策，以及釋放 reader 的分頁 fingerprint 列舉。 |
| `index_paths.py` | 83 | 在同一交易內搬移索引、備註、挑選狀態與標籤。重新定位只清空實際搬移列的檔案資訊，保留既有目的檔資料。 |
| `index_search.py` | 87 | ImageQuery 條件、排序及 pHash signed/unsigned 距離查詢。 |
| `index_tag_collection.py` | 111 | 整批標籤操作：`tag_collection`（每個標籤路徑與其直接圖片）、`rename_tag_path`（改名或搬移，含圖片與子標籤）、`prune_if_empty`、`replace_tag_collection`；Tags & Albums 的扁平標籤也存在這裡 |
| `index_tags.py` | 85 | 共用 tag path 正規化、階層節點識別、建立與遞迴刪除。 |
| `index_tag_links.py` | 84 | 影像 tag 指派、移除、路徑顯示與 descendant 查詢；多查詢共用一致快照。 |
| `index_notes.py` | 37 | 影像備註、空值刪除與時間戳。 |
| `index_culling.py` | 122 | Pick/reject/unflagged 持久化（`cull_states()` 依寫入次數與資料庫路徑快取、1 秒過期，供縮圖徽章每格繪製）及保留順序與重複值的篩選；`flag_unflagged()` 讓自動挑片只標記尚未標記的圖，不改手動標記。 |
| `index_collections.py` | 62 | Smart album 原始 JSON 與 library roots 持久化。 |
| `photo_workflow.py` | 72 | 無 Qt 的排序跨資料夾 cohort／勾選集合／挑片與預設狀態；過濾不改批次目標，拒絕排除而不刪檔 |
| `scanner.py` | 273 | 背景掃描器，走訪 library roots 填索引（走訪沿用 `maintenance.scan_image_files`，HEIC / JXL 先註冊解碼器）；增量：mtime + size 相同就跳過（要 pHash 而列上沒有時不跳過，補算）；要讀的檔在 `probe_workers()` 條執行緒（核心數 − 1，最多 8）上解碼、不持 DB 鎖，每 256 檔一個交易寫入；寫入時尺寸與 pHash 以這次讀到的為準（`set_decoded_fields`，沒讀就清空）；JobState 只在 chunk commit 後紀錄成功；exact-path failure retry，cancel hook 接共享生命週期 |
| `maintenance.py` | 82 | 索引與檔案系統對帳；僅刪除可讀 root 內經 lstat 確認不存在的項目，保留隱藏、範圍外與讀取失敗項目的 metadata；`scan_image_files()` 經 `list_images(recursive=True)` 收 `formats.STILL_IMAGE_EXTENSIONS`，跳過隱藏檔與隱藏資料夾（磁碟根目錄的 `$RECYCLE.BIN`、Mac 的 `.Trashes`），也是掃描器的走訪 |
| `smart_album.py` | 143 | Smart Albums：規則 JSON 保存／解碼（壞 JSON 視為空規則）與 `apply_to_paths` 的篩選順序（便宜的先、逐檔讀 EXIF／GPS 的後），依城市產生地點相簿；重新匯出各子模組的函式 |
| `smart_album_files.py` | 90 | Smart Album 逐檔規則：檔名 regex／glob、檔案大小與 mtime（stat）、EXIF 相機／鏡頭 |
| `smart_album_dimensions.py` | 59 | Smart Album 像素寬高與長寬比規則（只讀檔頭，讀不到就剔除） |
| `smart_album_catalog.py` | 70 | Smart Album 走使用者設定（色標、評分、最愛）與 `image_index` facade（cull、tag、日期）的規則 |
| `smart_album_location.py` | 53 | Smart Album 地點：`place_matches` 比對城市／國家、GPS `place` 篩選、依最近城市分組 |
| `search_query.py` | 219 | 自由文字查詢 → Smart Album 規則 |
| `album_io.py` | 74 | Smart Album 匯出 / 匯入為可攜 JSON |
| `clip_search.py` | 207 | CLIP 語意搜尋（「找出符合這句話的照片」）：`SemanticEmbedder` 協定、`ClipSearchIndex`（混入下面兩個 mixin）、`query_text(within=)` 餘弦排名（只在指定路徑裡排名）、`get_default_index` 單例；後端是 `clip_onnx` 的 ONNX 模型（不用 torch） |
| `clip_search_cache.py` | 93 | `ClipSearchIndex` 的 `save` / `load` mixin：`clip_cache.npz` 以 JSON bytes 存路徑與大小 / 修改時間簽章、另記模型 id（別的模型寫的快取不載入），`allow_pickle=False` 讀回，壞簽章逐筆作廢 |
| `clip_search_store.py` | 114 | `ClipSearchIndex` 的列管理 mixin：`add` / `add_many` / `remove` / `clear`、路徑對列號同步、`is_current` 依檔案大小與修改時間判斷可沿用；`_l2_normalise` |
| `clip_onnx.py` | 241 | CLIP ViT-B/32 的 onnxruntime 後端：Hugging Face `Xenova/clip-vit-base-patch32` 固定 commit 的 int8 量化文字 / 影像編碼器（約 150 MB，首次使用下載）；影像前處理（短邊 224 bicubic、中心裁切、OpenAI mean/std）；provider 只用 CUDA（一定是獨顯）或 CPU，不用 DirectML（混合筆電預設裝置常是內顯）；`rank_labels` 零樣本標籤；`default_embedder()` 讓語意搜尋與 Auto-Tag 共用一份模型 |
| `clip_tokenizer.py` | 151 | 純 Python 的 CLIP byte-level BPE 斷詞器（讀模型的 `vocab.json` / `merges.txt`，NFC、空白合併、小寫、依 Unicode 類別切段、`<|startoftext|>` / `<|endoftext|>` 任何位置都先切出），與 `tokenizers` 參考實作 5000 句隨機字串逐 id 相同 |
| `auto_tag.py` | 155 | 啟發式內容分類；CLIP 模型已下載時改用 `clip_onnx` 零樣本標籤（最多三個，提示詞向量依模型與標籤組快取），Auto-Tag 自己不觸發下載；批次在圖片之間檢查取消 |
| `phash.py` | 85 | 64-bit DCT pHash（轉正後經 `perceptual_hash.grey_levels` 取灰階） |
| `bloom_filter.py` | 150 | 純 Python bloom filter，快速判斷「看過這個指紋沒」 |
| `dedupe_resolver.py` | 60 | 從一組重複中挑出該保留的那張 |
| `stacks.py` | 84 | RAW + JPEG 配對堆疊 |
| `events.py` | 89 | 依拍攝時間間隔把照片分成「事件」 |
| `calendar_index.py` | 159 | 依拍攝日分桶，供 Calendar View；`capture_datetime()` 是讀拍攝時間的共用入口（Exif 子 IFD → IFD0 → 修改時間），整理工具、時間軸、圖片淨化都走它 |
| `capture_time.py` | 99 | 批次位移 EXIF 時間戳（`exif_capture_time` 只讀 EXIF、`write_capture_time` 就地改寫三個日期；Edit Capture Time 對話框用） |
| `date_import.py` | 103 | 依拍攝日匯入到日期資料夾 |
| `gpx_geotag.py` | 132 | GPX 軌跡對時取得座標（`match_photos` 對整批；Geotag from GPX Track 對話框用） |
| `cull_plans.py` | 60 | 自動篩選規劃（不寫旗標）：`plan_auto_cull` 支援相似照片保留最清楚、模糊、低品質三種方法，由 Culling 對話框在背景執行緒呼叫 |
| `auto_cull.py` | 60 | 依銳利度自動剔除模糊（每張經檢視器的 `decode_image` 讀成最長邊 512 px：RAW 走內嵌預覽、HEIC 可讀、已轉正；讀不了的跳過） |
| `quality_cull.py` | 57 | 依綜合技術品質剔除（每張經檢視器的 `decode_image` 讀成最長邊 512 px：RAW 走內嵌預覽、HEIC 可讀、已轉正；讀不了的跳過） |
| `group_cull.py` | 95 | 每組保留最佳一張 |
| `keyword_index.py` | 63 | XMP sidecar 關鍵字匯入索引；`lr:hierarchicalSubject`（`A\|B\|C`）轉成標籤路徑 `A/B/C`（`tag_paths`），只重複其層級的零散關鍵字不另加 |
| `keyword_vocabulary.py` | 163 | 受控詞彙展開（Photo Mechanic 式） |
| `keyword_vocabulary_store.py` | 44 | 詞彙的設定檔儲存 |
| `tag_relations.py` | 49 | 標籤共現 → 相關標籤建議 |
| `metadata_audit.py` | 40 | 找出中繼資料不完整的圖片 |
| `metadata_export.py` | 136 | 中繼資料 CSV / JSON 匯出（EXIF 欄位經 `exif_merge` 讀子 IFD，有理數輸出為數字） |
| `collection_stats.py` | 81 | 集合的評分/收藏/色標籤/挑片統計 |
| `reference_pins.py` | 95 | 釘選參考圖籃子 |
| `staging_tray.py` | 98 | 跨資料夾選取籃 |
| `token_rename.py` | 201 | Token 式批次改名；預覽時批次內其他檔目前的名稱不算衝突，實際改名交給 `batch_rename.rename_files` |

### 6.12 `Imervue/gui/`

| `batch_export_dialog.py` | 491 | 輸出政策／durable job／metadata：新 dialog 預設 CPU reference，GPU explicit opt-in；設定與 retry 保留所選 backend |


285 個檔、47,497 行。全部是 Qt 前端。多數對話框只是外殼，數學在 `image/`。

#### 主視窗組件（非對話框）

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `develop_panel.py` | 469 | Modify 控制器 `DevelopPanel`：狀態與綁定、undo／redo 步進、左右鍵切圖、右鍵選單與刪除、recipe 提交；`reload_from_store()` 接手外部（對話框、undo）改過的 recipe，`merge_from_store()` 保留不在預設集內的未儲存調整，來源不明時不寫回。移除重複路徑的其中一列後，切換至倖存列並保留該照片草稿；擁有 `recipe_store`（測試在此替換），覆寫後重設 recipe 並重載畫布與 viewer；右鍵選單分列「覆寫原檔」與「另存副本…」；行為組合自下列 mixin |
| `develop_annotation_drafts.py` | 105 | `DevelopAnnotationDraftsMixin`：未烘焙也未另存的註解按路徑與照片識別碼分開保留，畫布換圖時暫存、回到該圖時放回；覆寫或裁切後移除對應版本，另存副本只記錄實際存下的註解，刪圖成功後才丟棄該版本；`unsaved_annotation_paths()` 給關閉確認，`flush_pending_recipe()` 關閉時核對綁定照片後才寫入尚未提交的調整 |
| `develop_drawing_tools.py` | 208 | `DevelopDrawingToolsMixin`：雙欄向量工具盤與方向工具列、目前工具與切換（選取繪圖工具切至註解屬性）、裁切比例／取消、顏色／筆刷／字型轉送到畫布 |
| `develop_canvas_lifecycle.py` | 222 | `DevelopCanvasLifecycleMixin`：依路徑與 EXIF 方向快取來源解碼，綁定的照片改變時重建畫布、套 recipe 載入、建立內嵌 AnnotationCanvas 並重套繪圖狀態、確定性拆除舊畫布 |
| `develop_unified_undo.py` | 94 | `UnifiedUndoMixin`：Modify 的單一復原順序——監看畫布筆畫 undo stack 與配方 commit，Ctrl+Z／Ctrl+Y（畫布的 `undo_handler`／`redo_handler`）依先後取回最新的一筆；各區自己的 Undo 按鈕也會被記錄 |
| `edit_history.py` | 55 | `EditHistory`：兩種編輯（筆畫／配方）依序的純紀錄（pushed／undone／redone／reset） |
| `develop_canvas_save.py` | 188 | `DevelopCanvasSaveMixin`：套用裁切寫進配方的 crop（`composed_crop` 疊加已有裁切，原檔不動）、註解烘焙存回原檔（確認前後核對原檔與畫布，經 `confirm_once` 問一次，可「不再詢問」）（無法原地改寫的格式另存副本）；副本拒絕以原檔或其別名為目的（`is_source_destination`），成功後顯示存檔結果、失敗提示，畫布上的存檔 toast |
| `develop_save_controls.py` | 100 | `DevelopSaveControlsMixin`：副本（主要按鈕）／覆寫操作、原檔名稱（完整路徑在提示）與格式能力（`can_rewrite_in_place`）；`is_source_destination` 拒絕以副本覆蓋原檔或其別名（硬連結／符號連結） |
| `paint_handoff.py` | 138 | 原圖／目前顯影結果的明確交接（`PaintHandoffDialog`、`choose_paint_handoff`）；完整解析度與可選標註，新建 Paint 文件並保留既有 Undo |
| `remembered_options.py` | 110 | 一次性工具記住上次執行的設定（滑桿、數值框、選項、勾選，依種類與順序、檢查範圍；`remember_options`／`restore_options`），由 `apply_save_buttons(remember=)` 與外掛 `ToolDialogMixin` 使用 |
| `modeless.py` | 49 | 非強制回應面板：`show_modeless` 每個視窗每種面板一個，已開則帶到前面，關閉即刪除；`show_tool_dialog` 讓 34 個套用後另存的工具依工具與照片各開一個（Tags & Albums、Staging Tray、Auto-Tag） |
| `muted_text.py` | 60 | 提示文字顏色：把主題文字色往視窗背景淡化，但保持至少 4.5:1 對比（`faded_text`、`contrast_ratio`、`hint_style`）；取代各處寫死的 `#888` |
| `paint_recovery_notice.py` | 60 | 啟動時由主視窗提示 Paint 有可還原的自動存檔（`offer_paint_recovery`，20 秒、附「還原」按鈕開 Paint 並 `restore_all_autosaves`）；工作區不再重複提示 |
| `paint_menu_visibility.py` | 62 | Paint 分頁隱藏視窗選單列（`main_menu_visible`、`sync_main_menu_bar`；設定 `paint_shows_main_menu` 由 Paint「View > Show Imervue Menu Bar」切換），每個工作階段第一次開 Paint 以附「顯示」按鈕的 toast 說明怎麼叫回來 |
| `develop_adjustments.py` | 117 | `DevelopAdjustmentsMixin`：顯影／進階滑桿對應 recipe 與標籤、抑制回授、旋轉／翻轉／重設（僅預覽，重設才提交） |
| `develop_preview.py` | 169 | `PreviewScheduler`：每面板至多一個低解析與一個完整 worker，最新請求覆蓋等待項目，版本與取消雙重守衛；QImage 在背景準備，UI queued signal 安装；sender 由 application 持有至 queued delete |
| `develop_preview_panel.py` | 172 | `DevelopPreviewMixin`：拖曳低解析／防抖完整品質、幾何座標與狀態、過期結果檢查；按住反斜線比較未調整的相片（`geometry_only`、`_hold_to_compare`）；儲存／破壞性效果先取得完整像素，避免保存暫時預覽 |
| `develop_right_panel.py` | 349 | `DevelopRightPanelMixin`（繼承 `DevelopSaveControlsMixin`）：顯影／註解分類、可展開進階滑桿（`_add_adjustment`：名稱、靠右的數值與 `BipolarSlider`）、裁切控制與提示；共用覆寫／副本入口，Reset 與 Undo/Redo 分列適應窄欄；單層可捲動面板 |
| `annotation_canvas.py` | 233 | 註解畫布的 Qt 訊號、狀態與公開 API（`compare_requested`、`show_compare`）；組合輸入、選取、樣式、視埠與既有繪製／裁切功能，保留舊 helper／undo command 匯入位置；建立時注入可替換的完整品質 resolver，保護烘焙／存檔 |
| `annotation_commands.py` | 86 | 新增、刪除與移動／縮放的 undo commands；保留順序、選取狀態與獨立座標快照 |
| `annotation_geometry.py` | 110 | 原生尺寸 fit、線段距離、八方向控點、端點縮放與文字字型邊界的座標運算 |
| `annotation_style.py` | 46 | 工具預設樣式與選取項樣式共用更新政策；字型只改文字、筆刷只改自由手繪，保留值域限制 |
| `annotation_viewport.py` | 81 | 圖像／widget 座標互換與畫布圖層合成（底色為主題的 `canvas`）；底圖、效果預覽、標註、選取及裁切遮罩依序繪製 |
| `annotation_input.py` | 146 | inline 文字編輯生命週期、可重入提交防護、鍵盤快捷鍵（Ctrl+S 存檔、Ctrl+Shift+S 另存副本）、圖片導覽與右鍵選單事件 |
| `annotation_hit_test.py` | 81 | 最上層標註與選取控點命中；線段及自由手繪共用距離判斷，文字使用字型邊界 |
| `annotation_selection_drag.py` | 75 | 選取、移動及縮放手勢；拖曳以起始快照計算，放開時僅提交一筆 undo command |
| `annotation_creation.py` | 59 | 形狀與自由手繪建立／提交、退化筆畫判斷、馬賽克及模糊確認後的處理 |
| `annotation_pointer.py` | 67 | Qt pointer 事件依 crop／select／text／drawing 狀態路由；組合選取拖曳與建立手勢，保留 cursor 座標訊號 |
| `annotation_drawing.py` | 418 | `AnnotationDrawingMixin`：各種標註與九種筆刷的 QPainter 繪製、選取控點、裁切遮罩；`HANDLE_SIZE` |
| `annotation_crop.py` | 172 | `AnnotationCropMixin`：裁切工具的比例、控點命中與拖曳；`handle_cursor()` |
| `annotation_destructive.py` | 252 | `AnnotationDestructiveMixin` + `_BakeDestructiveCommand`：先解析完整品質，再顯示馬賽克／模糊強度對話框、區域預覽與烘焙進底圖 |
| `annotation_dialog.py` | 813 | macOS Preview 式標註對話框（只剩剪貼簿影像與沒有 Modify 分頁時使用；`annotate_in_modify` 把 E／Annotate 導到 Modify 分頁；編輯器版面、工具、快捷鍵、狀態列）；左側工具鈕與兩側面板寬度依標籤與 UI 縮放計算，不再寫死像素 |
| `annotation_file_actions.py` | 203 | `AnnotationFileActionsMixin`：標註的存檔／另存（`.tmp` 原子寫入；寫回原檔時經 `save_over_source` 保留 metadata）；模組層 `ask_save_as_path`（無法寫出的副檔名補 `.png`）/ `write_annotated` 也供 Modify 分頁在 RAW／HEIC／多影格上改存副本、複製到剪貼簿、存／讀 `.imervue_annot.json` 專案 |
| `confirmed_purge.py` | 44 | 挑片與資源回收筒共用 `ConfirmedPurgeMixin`，收到關閉請求後等 GUI 套用結果及背景工作結束，期間保持介面可用 |
| `dialog_rows.py` | 298 | 批次／資料夾／單張工具對話框共用的列與路徑挑選：`save_path_into()` / `open_path_into()`（檔案對話框選到的路徑寫入輸入框；`save_path_into` 也回傳它，取消時回傳 None）、`save_path_with_suffix()`（補副檔名後檢查最終檔名）、`may_replace()`（目標已存在又不是存檔對話框確認過的，經 `ask_to_replace()` 問要不要取代，預設不取代）、`PathListConfirmation` / `confirm_paths()`（列出檔案，同名時顯示完整路徑。鍵盤可查看及複製路徑，警示寬高配合螢幕與字級，初始焦點與預設皆為取消。`cancel_label` 可將按鈕標為保留。`confirm_label=None` 時僅提供關閉，不能確認刪除）、`confirm_once(parent, key, title, text)`（帶「不再詢問」的是／否確認，Yes 且勾選才記入 `skipped_confirmations`，`reset_skipped_confirmations()` 全部重問；測試以 `_ask_with_dont_ask_again` 自動回答）、`confirm(parent, title, text)`（刪除、清空、覆寫前的是／否確認，預設「否」；Qt 自己會把「是」設成預設，所有 `QMessageBox.question` 都要指定預設按鈕，`test_questions_default_to_no` 守著）、`image_save_filter()`（PNG / JPEG / TIFF 存檔篩選）；`path_browse_row()`（路徑輸入框＋瀏覽…）、`folder_picker_row()`（再加前置標籤）、`quality_slider()`（「品質：N」標籤＋0–100 滑桿）、`action_button_row()`（靠右按鈕列）；檔案對話框與顯示切換由呼叫端負責 |
| `color_swatch.py` | 46 | `ColorSwatchButton`：以目前顏色填滿的按鈕，點擊開啟 `QColorDialog`，`rgb()` 讀回（邊框與說明文字對話框用） |
| `file_filters.py` | 38 | 檔案對話框篩選字串：`name_filter(label, exts)`、`translated_filter(key, default, exts)`、`image_filter(exts)`（標籤走語言字典，副檔名樣式留在程式）；`viewer_filter()` 直接取 `formats.VIEWER_EXTENSIONS`，開啟圖片與重新定位遺失檔案的對話框因此列出檢視器能開的全部格式 |
| `slider_spin.py` | 78 | `make_slider_spin()` / `link_slider_spin()`：滑桿與數字框雙向同步，數字框寬度至少為設計值、不足時依內容加寬（訊號阻斷、每次編輯只回報一次）；取代各面板手寫的 `blockSignals` 配對 |
| `bipolar_slider.py` | 76 | `BipolarSlider`：由 0 往兩側填色的水平滑桿，未調整時不填色，按兩下歸零；自行繪製，顏色取自 palette |
| `image_filter_bar.py` | 281 | 圖片篩選列。可展開進階條件、選擇日期、移除單一條件、查看保留照片提示與遺失筆數。 |
| `image_filter_presence.py` | 171 | `MissingScan` 在背景檢查最多 3,000 列的檔案是否存在，取消過期要求，統計確定遺失的列數。回傳屬性時逐一核對檔案版本。 |
| `browser_empty_state.py` | 90 | BrowserEmptyState：隨檢視器 paint／resize／show 更新開始瀏覽、空資料夾與無符合圖片提示；開啟資料夾／清除篩選沿用主視窗入口，不輪詢、不改模型 |
| `panel_scroll.py` | 26 | PanelScrollArea：受控最小尺寸與可捲動 dock；既有 QScrollArea 不重複包裝，避免巢狀捲動 |
| `tool_icons.py` | 144 | 共享 palette-aware SVG 線條圖示引擎（`quiet=True` 選取時仍用文字色，`colour=` 固定顏色給影片控制列這種各主題都一樣深的底）；不用 Qt 內建圖示，它在每個主題都是黑的，供 Paint／Modify／標註視窗（`annotation_icon`）／Puppet 與 deep zoom 面板切換鈕使用 |
| `photo_canvas.py` | 18 | `on_photo_canvas(widget)`：把顯示圖片的元件標成照片畫布，底色由主題的 `canvas` 決定（QSS 規則在 `modern_theme.py`）；新的看圖畫面用它，不寫死底色（`tests/test_theme_colour_literals.py` 會擋） |
| `table_cells.py` | 47 | `fit_cell_widgets(table, column)`：依儲存格內元件的實際大小與 delegate 留的邊距決定列高和欄寬，字級或介面縮放變大時不裁字；兩個快捷鍵視窗使用 |
| `workspace_widgets.py` | 40 | WorkspaceWelcome：跟隨主題與縮放的標題、說明及主次操作卡片 |
| `control_tooltips.py` | 135 | 共用缺漏 Tip 補齊入口（只有圖示的按鈕以 Tip 作為無障礙名稱，`_name_icon_button`）、Qt Show／ToolTip 事件濾鏡、選單與分頁走訪、生成提示的儲存與更新；保留原文，Qt 呼叫前防重入與已刪除事件接收者處理；`_widget_tip` 為欄位模組的別名（測試修補點） |
| `control_tooltips_actions.py` | 82 | 已刪除 Qt 物件略過的 `live_call` 防護、QAction 提示（選擇／子選單／切換／動作及即時快捷鍵）與按鈕提示（清除欄位、分頁捲動、預設動作、圖示按鈕） |
| `control_tooltips_fields.py` | 84 | 畫布類別名稱對照提示、數值範圍／下拉／按鍵序列／文字欄位、標籤與停駐面板提示；不讀輸入值 |
| `control_tooltips_views.py` | 47 | 分頁提示生成與改名追蹤（保留自訂分頁提示）、項目檢視列與表頭的顯示文字提示，保留模型 ToolTipRole |
| `tooltip_text.py` | 165 | 多語言提示範本、`plain_label`（標籤：去 mnemonic）與 `plain_help`（說明文字：`&` 保留）、既有說明的工作區範圍解析、buddy／表單／網格／巢狀列欄位名稱；不讀輸入值 |
| `live_language.py` | 314 | `switch_language()`：不重開程式換語言。快照舊字典 → `apply_saved_language` → 同步已匯入的 Rigora 字典 → 重裝 `qtbase` 翻譯 → 走訪所有頂層視窗的 widget／QAction（每個物件只譯一次），替換文字、提示、標題、分頁、下拉項目、清單／樹／表格項目與 placeholder。顯影預設集的自訂名稱不翻譯。限制選單的最小寬度，滑鼠移入可看全名。工作流程選單仍會翻譯第一列的提示 |
| `main_window_filter.py` | 282 | `MainWindowFilterMixin`：檢視器上方的篩選列（檔名／副檔名／標籤／日期／評分，加上 Filter 選單的顏色／類型／分揀條件，`set_filter_condition`、`MENU_ONLY_CONDITIONS`）、套用並盡量保住目前圖片、狀態存回 |
| `main_window_missing.py` | 309 | 單筆與批次重新定位共用檢查。保留目的檔評分、備註與選取列，清理舊縮圖和載入錯誤。重試當前大圖或開啟縮圖牆指定的新檔，保留篩選與返回位置。若圖庫寫入失敗，顯示錯誤並保留原始列供重試。 |
| `main_window_folders.py` | 440 | `MainWindowFoldersMixin` 將改名配對交給縮圖牆和大圖檢視器，取消已離開檔案的預載。輪詢目前資料夾（回到前景時立刻檢查並 refresh 資料夾樹）；變更後由 `FolderRescanWorker` 在 thread pool 重新列出並排序，回到 GUI 執行緒以世代號丟棄過期結果、比對時排除待刪除的軟刪除檔，只有出現新檔才重讀資料夾樹；重整時保留大圖，若原圖離開清單則開啟鄰圖並同步清單。負責資料夾消失時的復原、每資料夾工作階段存取；`_prime_metadata` 以 `MetadataPrimeWorker` 在 thread pool 讀前 512 張的 stat，由 GUI 執行緒的 `finish_read` 排除過期紀錄；資料夾工作階段改 `schedule_save()` 延後寫入 |
| `main_window_tabs.py` | 262 | `MainWindowTabsMixin`：資料夾分頁的開關、移動、循環、右鍵選單，讓分頁、檔案樹與檢視器指向同一路徑；`open_launch_paths` 把啟動帶入的每個檔案各開一個分頁並把視窗帶到前面 |
| `main_window_screens.py` | 194 | `MainWindowScreensMixin`：視窗幾何存回（落在仍存在的螢幕上）、跨不同縮放比例螢幕時重算、移動／縮放後重新適配 |
| `main_window_views.py` | 161 | `MainWindowViewsMixin`：雙視窗、多螢幕視窗、劇院模式也藏 breadcrumb 與篩選列、劇院模式（快照用 `isHidden()`，別的分頁上的 dock 不會被當成隱藏；`_theater_docks_shown()` 讓存版面時劇院藏起的 dock 算顯示；離開劇院模式時請 `deep_zoom_chrome` 重新同步） |
| `deep_zoom_chrome.py` | 199 | Deep zoom 讓圖片佔滿版面：進入時把 Folders／Image Info dock 與篩選列收成位置列上的圖示按鈕（`DeepZoomChrome`，0 ms 單發計時器合併「清除→載入」），離開時還原進入前的可見狀態；浮動 dock 不動、劇院模式期間暫停；`uncollapsed()` 讓存 dock 版面時存的是未收合版面，`relayout()` 在套用版面後重新收合；純邏輯 `CollapseState`；`on_folded` 通知主視窗換上照片名稱或縮圖控制 |
| `main_window_status.py` | 204 | `MainWindowStatusMixin`：長狀態訊息保留首尾和全文提示（`StatusMessage`；`ElidedLabel` 畫面縮短但 `text()` 仍是全文，用於照片名稱與張數）、掃描進度條、檢視器專屬圖片資訊欄位依可用寬度顯示、記憶體壓力指示器的資料來源與清快取 |
| `main_window_workspaces.py` | 110 | `MainWindowWorkspacesMixin`：主分頁切換（Imervue／Modify／Paint；資料夾分頁快捷鍵只在 Imervue 分頁啟用）、`choose_paint_handoff` 經 `paint_handoff` 選原圖或顯影結果、把指定（預設目前）圖片解碼成新的 Paint 文件、Modify／Paint 主分頁列的左右鍵換圖（`eventFilter`），停在首尾時避免重開繪圖文件 |
| `main_window_navigation.py` | 179 | `MainWindowNavigationMixin`（拖放依所在分頁開啟，`drop_destination`：影片放到 Video Edit、相片放到 Modify，其他切回 Imervue 分頁；`open_and_focus_viewer`：樹中 Enter 開啟並把焦點交給檢視器；`open_parent_folder`：Alt+↑ 上一層）：檔案樹／breadcrumb 共用的 `navigate_to_path`（樹根一律經 `tree.set_root_path`）、啟動時開上次資料夾（含還原 deep zoom）、目錄載入後更新樹、整個視窗的拖放（只收資料夾與可檢視副檔名）；點資料夾／啟動資料夾改走 `_prime_metadata`（背景） |
| `main_window_layout.py` | 375 | `MainWindowLayoutMixin`：主視窗建構子呼叫的 `_build_*`（檔案樹與其上方的搜尋／排序控制、檢視器欄（`_build_location_row`：路徑、照片名稱、縮圖大小與檢視切換同一列 `_filename_row`，兼放 deep zoom 面板切換鈕）、圖片分頁列、視圖堆疊、工作區分頁（Modify、Paint，再交給 `_build_feature_tabs`）、狀態列與常駐工作指示器 `job_indicator`） |
| `main_window_feature_tabs.py` | 209 | `MainWindowFeatureTabsMixin`：隨選工作區分頁（`edit_video` 開啟影片到 Video Edit，同一個路徑若已更換檔案則重新載入，若未變動或仍在讀取就保留現況；Video Edit 匯出進度顯示在分頁標題，`video_tab_title`）。固定的 Video Edit 分頁（`_video_page`，`video_edit_workspace` property 第一次用到才建 `VideoEditWorkspace`；切到分頁時若檢視器正顯示影片就載入，切走就暫停）；Puppet／Desktop Pet 啟動時不加分頁，`open_puppet_tab`／`open_desktop_pet_tab`（Extra Tools > Workspaces）才加分頁、建工作區並切過去，分頁右側的關閉鈕（`close_feature_tab`）只移除分頁、保留工作區；`_build_puppet_workspace`、`_build_pet_workspace`（另建系統匣圖示並重接外掛的 pet hook；寵物設定為啟動時顯示就在啟動時建工作區、不加分頁）、`_on_rigora_installed`；`_build_optional_tab_on_open` 以分頁 widget（不是 index）判斷要建哪個工作區 |
| `main_window_docks.py` | 214 | `MainWindowDocksMixin`（存版面時劇院模式與 deep zoom 暫時藏起的 dock 先還原、套用／重設版面後重新收合）：Imervue 與 Modify 分頁各是一個巢狀 `QMainWindow`（`make_dock_host()`），側邊面板都是 dock（`add_dock()`，以固定 objectName 供 `saveState`）；版面存回設定（`browse_dock_state`、`modify_dock_state`）、`reset_panel_layout()`、給工作區預設用的 `dock_layout_states()` / `apply_dock_layout_states()`；`CanvasHost`：Modify 中央的提示文字 ↔ 畫布堆疊；純函式 `encode_dock_state()` / `decode_dock_state()` |
| `optional_tabs.py` | 95 | Puppet／Desktop Pet 工作區的 Rigora 閘門：`pet_shows_on_launch`；缺 Rigora 時 `prepare_workspace` 放提示與「安裝 Rigora」按鈕（開 `InstallDependenciesDialog`，裝好後回呼主視窗 `_on_rigora_installed` 拿掉提示、就地建工作區），`clear_install_notice` |
| `main_window_browse.py` | 199 | `MainWindowBrowseMixin`：縮圖牆／清單切換、清單啟動與重試共用 `open_listed_image`、從 deep zoom 返回、縮圖尺寸與間距；`preview_search_result` 把檔案樹搜尋結果交給 `navigate_to_path`（檔案時切回檢視器）；`refetch_list_rows` 更新清單，背景重讀已知檔案的屬性。`refetch_offline_rows` 保留暫時離線的檔案識別資料；`delete_list_selection` 走縮圖牆的 `delete_selected_tiles`（可復原、之後整批進回收筒），`undo_from_list` 執行檢視器的 undo 後只更新有變動的列，保留其他列的選取與游標；`after_deep_zoom_escape` 依路徑找出最後檢視的照片並保留多選，清單裡的 Esc 先離開全螢幕，否則回縮圖牆；`mark_list_selection` 把選取列交給評分、最愛、挑片、色彩標籤的同一組函式（`targets=`） |
| `annotation_models.py` | 183 | 註解資料模型（`Annotation`、`AnnotationProject` 的 dict／JSON 存讀、種類／筆刷／工具常數），無 Qt；保留 `bake`、`jitter_seed` 的匯入位置 |
| `annotation_render.py` | 156 | **無 Qt 的 PIL 渲染路徑** `bake()`（可在 worker / 測試中使用）：先套馬賽克／模糊，再把框、橢圓、線、箭頭、自由手繪、文字疊到透明層合成 |
| `annotation_brushes.py` | 207 | 九種自由手繪筆刷的 PIL 繪製與分派（未知筆刷退回 pen）、不透明度套用；`jitter_seed()` 給噴槍／水彩／炭筆／蠟筆穩定的亂數種子（CRC32，不受行程的 str hash 隨機化影響） |
| `annotation_fonts.py` | 105 | 烘焙文字的字型解析：Windows 字型登錄 → 各平台常見字型 → PIL 預設字型，依 (family, size) 快取 |
| `file_tree_commands.py` | 136 | 新增資料夾、重新命名、複製與預設程式開啟；保留 sidecar 搬移 |
| `file_tree_delete.py` | 100 | 單筆、批次與右鍵刪除共用分派。比對完整清單，保留含有待刪項目的資料夾。混合選取時先登記清單以外的檔案，再通知外掛。 |
| `file_tree_feedback.py` | 50 | 進度、單筆通知與批次結果；共用可選 toast 的延後訊息建立 |
| `file_tree_menus.py` | 137 | 空白區、單筆及多選右鍵選單與動態方法回呼 |
| `file_tree_paths.py` | 272 | 複本命名及刪除目標分類。合併等價路徑及重複子項目，保留待刪項目的父資料夾。POSIX 路徑會核對大小寫與 Unicode 候選，保留不同名稱的硬連結。 |
| `file_tree_textures.py` | 46 | 單次 GL context 切換釋放紋理並同步 VRAM 計量 |
| `file_tree_viewer_delete.py` | 74 | 可見列與篩選隱藏的照片共用一筆可復原操作。依完整資料夾順序記錄位置，只在可見列變動時更新檢視器。傳給外掛的路徑獨立於待刪紀錄。 |
| `file_tree_view.py` | 283 | 薄 Qt 視圖 `_FileTreeView`（混入 `FileTreeSortMixin`）：`set_root_path` 統一切換根目錄（先存舊狀態、協調排序／搜尋並非同步還原）；`show_folder` 對根目錄之內的資料夾只展開並選取（`keeps_root`），根目錄之外才換根、`FileTreeState`／`FileTreeSearch` 接線、縮圖尺寸、按鍵與滾輪事件；保留選取、隱藏列及垃圾桶工作者狀態，檔案操作以明確方法綁定到各 `file_tree_*` 模組；`directoryLoaded` 一連串只排一次 0 ms 的同步（`_loaded_sync_timer`），不是每個資料夾各走一次整棵樹 |
| `file_tree_sort_controls.py` | 215 | `FileTreeSortMixin` 與排序 widget：兩列顯示排序欄位＋語意方向、套用範圍（所有資料夾／此資料夾）＋選單；重設只在此資料夾有自己的順序時出現；右鍵排序選單共用有效設定 |
| `file_tree_sort.py` | 179 | `FileTreeSortProxy`：名稱、修改／建立時間、大小、類型（`type`）排序鍵與可切換資料夾優先；ToolTipRole 顯示實際建立／修改時間和檔案大小 |
| `file_tree_search.py` | 312 | 可取消背景遞迴搜尋面板（輸入文字後才顯示選項）與 `_Scan` worker；檔名／相對路徑結果、收合、獨立定位（展開祖先）與直接預覽訊號；保留查詢、選取與捲動位置，排除過期世代與隱藏列 |
| `file_tree_search_scan.py` | 67 | 純檔案系統走訪（無 Qt）：串流回報檔名符合項目，跳過隱藏檔與 reparse point（目錄連結），可取消、分批送出 |
| `file_tree_state.py` | 154 | `FileTreeState`：以路徑保存展開、多選、目前項目及捲動位置；等待 directoryLoaded 後還原，重新整理時重設載入狀態 |
| `file_tree_preferences.py` | 67 | `TreeSortSettings`：驗證全域設定與正規化根路徑的資料夾覆寫，統一序列化與持久化 |
| `file_tree_filter.py` | 94 | 重新載入目錄（`set_root_path(..., refresh=True)` 重新 stat）與依名稱、符合項目的祖先篩選已載入列；遞迴搜尋開啟時查詢交給 `FileTreeSearch`、已載入列篩選清空；沒有搜尋時只在先前搜尋藏過列（`_search_filtered`）才走整棵樹取消隱藏 |
| `file_tree_recycle.py` | 57 | 資料夾軟刪除 undo 記錄與還原前後的隱藏列同步；隱藏列變動後呼叫搜尋的 `exclude_hidden`，結果不列待刪資料夾；待刪除集合有變才讓遞迴搜尋結果 `exclude_hidden` |
| `file_tree_trash.py` | 222 | 排隊時記錄檔案與附屬檔案的身分。系統回收、確認、永久刪除與關閉時清理沿用同一份紀錄。等候執行緒退出才交付結果，關閉時集中列出已保留的路徑。 |
| `folder_thumbnail_model.py` | 179 | `QFileSystemModel` 子類，用資料夾第一張圖當樹狀圖示（`folder_preview_path` 經串流 `first_image_path`：自然排序首張、兩個預覽 worker、略過系統自訂圖示查詢、跳過 `._` 等隱藏檔，和縮圖牆的第一張一致；取代不穩定的 Windows shell 縮圖） |
| `image_list_cells.py` | 91 | 依角色回傳文字、縮圖、對齊、背景與提示，略過不處理的角色。清單在背景確認檔案狀態，排序中欄頭顯示「…」。 |
| `image_list_context.py` | 90 | 右鍵鎖定指向列，鍵盤鎖定目前選取列。選單關閉後釋放動作。重新定位前後都核對持久索引、主檢視清單與檔案狀態。 |
| `image_list_display.py` | 59 | 依欄位顯示照片資訊。評分、色標和遺失提示隨設定和語言更新。修改時間無法轉換時顯示「—」，仍以原始時間排序。 |
| `image_list_edit.py` | 107 | 由選取區間取得路徑及刪除游標。忽略長按重複事件，優先使用自訂快捷鍵。評分後先依原順序判斷自動前進，再調整排序並顯示目前照片。 |
| `image_list_fetch.py` | 377 | `_ReadQueue` 控制工作數，依畫面需求選擇檔案屬性、圖片尺寸或縮圖。相同路徑共用請求，縮圖與檔案版本一起交付。切換欄位時等待舊工作結束，丟棄過期回報並限制重試。 |
| `image_list_keyboard.py` | 33 | Route list activation and copy shortcuts after edit actions. |
| `image_list_model.py` | 148 | 保留來源次序、排序和目前列，重複路徑以列區分。分散刪除可集中到末尾處理。重設或銷毀時取消讀取並清空縮圖快取。 |
| `image_list_rows.py` | 193 | `_RowMeta` 合併檔案狀態與尺寸。`_PreviewCache` 優先保留畫面內的縮圖，依使用順序一起淘汰其他縮圖與其檔案版本。讀取失敗時共用佔位圖。 |
| `image_list_sort.py` | 289 | 依檔名、類型、標記與背景讀取的檔案資訊排序。分批載入時只接著讀尚未處理的檔案。每次排序讀一次標記表，依列身分重排 Qt 持久索引。單列評分或標記用二分搜尋，批次與重複路徑採穩定排序。 |
| `image_list_sort_worker.py` | 65 | 只讀取排序所缺的檔案屬性或影像尺寸，不建立縮圖。每讀一個檔案前檢查取消狀態，完成後傳回不可變的結果。 |
| `image_list_sync.py` | 141 | 依路徑與出現次數重用列及復原排序。背景排序中分批加入照片時，核對原清單後只新增尾端列，保留進行中的讀取。 |
| `image_list_values.py` | 74 | 評分查詢、星號位置與檔案大小格式。排序時可共用同一份評分表。 |
| `image_list_view.py` | 301 | 支援增量載入和刪除。標記刪除前只查快取，取得選取項目的預覽版本。捲動與排序後跳過隱藏列，依可見範圍更新待讀工作與快取。離開時暫停處理，返回或按方向鍵後追蹤目前照片。手動捲動可取消跟隨。 |
| `image_list_worker.py` | 119 | 依 `_Read` 讀取檔案屬性、轉正後尺寸或縮圖。查詢與解碼前檢查取消訊號。重用檔案屬性記錄縮圖來源版本。RAW 另查 libraw。回報後排程釋放訊號物件。 |
| `dual_image_view.py` | 200 | 雙圖 Split / Manga / RTL；可選 max_edge 限制來源預覽，原本完整尺寸 constructor 保持相容 |
| `exif_sidebar.py` | 441 | 圖片資訊面板（EXIF、星等元件、備註），由主視窗放進「Image Info」dock；沒有開啟圖片時只顯示說明，不列編輯鈕、星等與備註；`set_active()` 跟著 dock 的顯示狀態開關 EXIF 讀取；尺寸經 `scaled_px` 跟著 UI 縮放，顏色取自主題調色盤 |
| `breadcrumb_bar.py` | 175 | 麵包屑路徑列（`current_path()` 給上一層導覽；無捲軸；寬度等於路徑本身，照片名稱緊接在後；比可用空間寬時捲到尾端，顏色取自調色盤） |
| `browse_controls.py` | 121 | 位置列右側的 `BrowseControls`：縮圖大小滑桿（拖曳放開才套用，`show_size` 跟著 View 選單與 Ctrl+滾輪）與縮圖格／清單切換，點擊不搶鍵盤焦點；`show_folder_location` 是「目前顯示哪個資料夾」的唯一寫法（清空照片名稱、更新路徑列） |
| `timeline_view.py` | 364 | 時間軸檢視（年/月/日分組） |
| `toast.py` | 341 | 通知堆疊（各主題都用同一組深底白字）：每個宿主一個 `ToastManager`，最多同時顯示 3 張 `ToastCard`，依實際可用寬高換行、移動按鈕或保留頭尾，滑鼠停留時可看完整訊息；可帶一個動作按鈕、點擊關閉、滑鼠移入暫停計時、依層級決定顯示時間、以無障礙 Alert 通報；宿主是 `QMainWindow` 時疊在中央元件上（主視窗以自己為宿主，各分頁都看得到）；`ToastWidget.show_message` 保留舊呼叫 |
| `settings_notice.py` | 40 | `warn_if_settings_unreadable(parent)`：啟動時設定檔讀不到，就用非阻塞 `QMessageBox` 說明已改用預設值、副本會存在哪、怎麼取回（主視窗啟動後 800 ms 呼叫） |
| `deletion_notice.py` | 42 | `notify_protected` 提供保留項目的唯讀路徑清單。關閉程式與在回收筒中永久刪除時直接顯示，其他情況可從通知開啟。 |
| `pending_commit.py` | 230 | `PendingCommit` 在移往系統回收筒、確認與後續永久刪除期間保留原始動作與同一份 `DeletionGuard`。完成後移除成功的路徑，依目前篩選還原保留的照片並重算其他待刪位置。關閉視窗時等待背景工作，結算一次。與檔案樹共用 `start_delete_worker`，`join_without_delivery` 在檔案樹關閉時停用已排程的回呼 |
| `trash_failure_notice.py` | 133 | `offer_permanent_delete` 與 `offer_permanent_delete_async` 在系統回收筒拒收時列出所有不同路徑，預設保留。確認後重新核對檔案，略過已變更或無法確認的項目。資料夾包含其內容，檔案包含對應的附屬檔案。`commit_pending_in_background` 與 `finish_pending_commit` 分別由 File 選單與關閉視窗呼叫 |
| `hover_preview.py` | 298 | 縮圖懸停放大彈窗（在執行緒池解碼 `_DecodeJob`，快取 16 張、游標離開後的結果丟棄；`hover_preview_settings` 開關與延遲；預覽依 EXIF 轉正，標題列顯示圖片本身尺寸） |
| `image_issue_panel.py` | 254 | 圖片載入問題面板。依檔名排序，同一路徑的原圖、離線與縮圖錯誤共用一列，更新訊息時保留選取。重試會略過已隱藏和待刪的照片，重新定位會核對錯誤來源。 |
| `image_view_removal.py` | 128 | 清單與問題面板共用檢視移除流程，保留其餘列的選取與鍵盤焦點。中止已移除照片的讀取，清理快取與重試。 |
| `multi_monitor_window.py` | 295 | 多螢幕鏡像視窗 |
| `commands.py` | 147 | 命令面板在選單之外的命令：`keyboard_actions`（每個 Shortcut Settings 命令一個 QAction，經 `viewer.run_shortcut_action` 執行，離開 Imervue 分頁時停用並說明原因）、`shortcut_text`／`action_shortcut_text`（列上顯示按鍵）、`english_label`（英文名稱可搜尋）、`PaletteButton`（主分頁旁開啟命令面板的按鈕）、`install_palette_shortcut`／`refresh_palette_shortcut`（視窗層級快捷鍵，Paint 分頁停用，隨 Shortcut Settings 更新） |
| `command_palette.py` | 263 | 選單 QAction 加上 `commands` 的鍵盤命令模糊搜尋（顯示按鍵、比對英文名稱）、停用原因與不中斷回饋；依穩定識別碼保存最多 64 個最近／常用命令 |
| `menu_tree.py` | 64 | 不經 `QAction.menu()` 走訪選單樹（`submenu_index` / `iter_menu_actions`），見 §10.10；`shown_text()` 把標籤轉回選單實際顯示的文字（去掉助記符、`&&` 顯示為 `&`） |
| `modify_actions_widget.py` | 206 | 共用的 Modify 動作按鈕組（選單與右鍵共用；Annotate 走 `annotate_in_modify` 切到 Modify 分頁）；按鈕用 `uniform_button_size` 依標籤定尺寸 |
| `tab_sizing.py` | 37 | 主工作區、檢視器圖片、繪圖文件和側欄分頁共用字級：比內文大 1 px，不隨視窗寬度改變；應用程式字型改變（UI 縮放、語言）時更新，並保留捲動按鈕 |
| `main_tab_nav.py` | 47 | Modify/Paint 分頁左右鍵的純路由決策 |
| `screen_fit.py` | 62 | 換螢幕時主視窗自適應的純幾何 |
| `settle_poll.py` | 58 | **有界重試**：視窗還在 settle 時反覆重跑佈局步驟（解決 `singleShot(0)` 跨不了 OS 視窗變更的問題）；`owner=` 讓鏈隨物件銷毀而停 |
| `workspace_manager.py` | 158 | 具名工作區預設（幾何 + 佈局快照，含 Imervue / Modify 兩個分頁的 dock 版面） |
| `query_search.py` | 41 | 查詢字串輸入 → 過濾縮圖牆 |
| `photo_workflow_dialog.py` | 318 | 每視窗 modeless 搜尋→比較→挑片→既有顯影 preset→既有批次匯出；500 筆分頁、保留隱藏勾選／preset／回程，外部 DB 挑片同步，800px 來源比較。只通知檢視器更新已套用預設集的照片。從選項資料取得預設集名稱，區分提示列和同名預設集 |
| `background_jobs.py` | 159 | 跨視窗背景工作面板外殼：`job_registry()` 每個 QApplication 一份（存在 app 屬性）、`drain_background_jobs()`、`BackgroundJobsDialog`（取消／停止錄影、失敗重試、完整 JSON 報告、雙擊或「Open output」開啟成功輸出、開啟所在資料夾）與 `open_background_jobs()`；re-export `Job` / `JobRegistry` / `RetryFactory` |
| `background_jobs_registry.py` | 174 | `Job` + `JobRegistry`：register 時 setParent(None) 持有執行緒直到 actual exit；`add_activity` 追蹤 GUI 持有的錄影 activity（取消即完成片段，完成訊號後才 settle）；100ms 輪詢 immutable summaries、cooperative cancel、failure-only 單次 retry、單張 completed results、Clear finished、結束時 drain |
| `background_jobs_rows.py` | 105 | `JobRowsMixin`：工作摘要列（未 settle 的 terminal 顯示 finishing）、選取工作的 bounded 500 筆明細列（重建後保留選取的輸出列）與按鈕啟用狀態（activity 顯示 Stop） |
| `job_indicator.py` | 44 | 常駐狀態列的共享工作記錄入口；有執行中或失敗的工作時顯示數量，閒置時只顯示名稱 |
| `error_notifier.py` | 81 | `ErrorNotifier`：未處理例外經 queued signal 帶回 GUI 執行緒，顯示一則錯誤 toast（附「開啟記錄資料夾」），5 秒內只顯示一次；主視窗建立、關閉時解除 |
| `close_guard.py` | 94 | `busy_reasons()` 列出背景工作（最後一個視窗）與影片匯出。`confirm_close_work()` 依序確認執行中工作、Modify 未存註解，以及重試後仍無法保存的剪輯清單，預設保留視窗。 |
| `batch_shell.py` | 190 | 批次對話框共用骨架：`BatchSourceCombo`（選取 n／檢視中全部 n／資料夾…，不被記住）、`BatchResultRow`（開啟輸出資料夾、顯示失敗 n → Background Jobs）、`run_in_background_button`（隱藏對話框、工作結束自行關閉）、`open_batch_dialog`（非強制回應）；Batch Convert／Batch Export 使用 |
| `effect_sources.py` | 119 | 效果對話框的「Apply to：這張／選取的 N 張」（`SourceChoice` 只在選取兩張以上時出現）；`EffectBatchWorker(QThread)` 以同一轉換逐張處理、每張旁存副本並帶入其中繼資料，單張失敗回報後繼續（`JobState`）；`finish_batch` 收尾 |
| `live_preview.py` | 184 | `LivePreview`：效果對話框頂端的即時預覽（執行緒池讀入並縮到 360 px、`watch` 監看滑桿／數值框／下拉／勾選後延遲重繪、舊結果丟棄）；11 個 `EffectWorker` 對話框把轉換拆成 `_transform()`，套用與預覽共用 |
| `_apply_save.py` | 334 | **共用的「載入 → 套用 → 另存副本」骨架**（`EffectWorker(QThread)`；副本經 `save_rgba(..., metadata_from=來源)` 保留相機／日期／GPS／DPI；`output_row`／`chosen_output` 顯示並可改副本的存放位置），約 30 個單圖工具對話框與外掛的 `ToolDialogMixin` 共用；`load_rgba()` 回傳檢視器看到的陣列（RAW 全尺寸顯像、sRGB、依 EXIF 轉正）；`copy_suffix()` 讓副本沿用 Pillow 寫得出的來源副檔名（否則 `.png`）、`save_rgba()` 依副檔名存檔（JPEG／BMP 去 alpha、品質 95、一步取代）；`output_path(s)` 給出原圖旁不存在的檔名（`photo_clahe.png` → `_1` …，一組共用編號，由 `system/free_names` 挑名），工具再跑一次不會蓋掉上次結果；`finalize_worker()` 在 custom done 提前送達時 passive 背景退場，保留 owner／actual worker lifetime；`show_toast()`（可帶動作按鈕）/ `notify_saved()`（成功字串可換鍵，toast 附「開啟」按鈕，`open_result()` 讓檢視器顯示副本）回報結果（外掛也 import，見 architecture.md §6） |

#### 顯影 / 調色對話框（多為 `_apply_save` 外殼）

`tone_curve_dialog.py`(285) · `levels_dialog.py`(167) · `channel_mixer_dialog.py`(146) ·
`hsl_mixer_dialog.py`(132) · `split_toning_dialog.py`(111) · `gradient_map_dialog.py`(163) ·
`colormap_dialog.py`(93) · `lut_dialog.py`(109) · `posterize_dialog.py`(155) ·
`solarize_dialog.py`(141) · `velvia_dialog.py`(106) · `film_negative_dialog.py`(103) ·
`filmic_tonemap_dialog.py`(128) · `tone_equalizer_dialog.py`(118) · `detail_equalizer_dialog.py`(113) ·
`auto_color_balance_dialog.py`(200) · `local_contrast_dialog.py`(122) · `clahe_dialog.py`(102) ·
`defringe_dialog.py`(117) · `graduated_density_dialog.py`(135) · `soft_proof_dialog.py`(128) ·
`develop_presets_dialog.py`(249) 儲存前複查照片與目標預設集，確認覆寫時顯示原名、預設選「否」。重新命名時提示名稱重複。儲存後選取新名稱。批次套用與合併失敗時保留選取，顯示錯誤。 · `virtual_copies_dialog.py`(156) · `before_after_dialog.py`(183) 分割滑桿對照 ·
`layers_dialog.py`(290) 疊加圖層堆疊管理（清單、表單同步、增刪排序、Apply 送出序列化堆疊）· `layers_dialog_model.py`(78) 無 Qt 的圖層上下移、依種類預設參數新增、清單列摘要 · `layers_dialog_editor.py`(101) `LayersEditorMixin` 表單編輯寫回圖層與顏色／圖片／LUT 選取器 · `masks_dialog.py`(221) 局部調整遮罩

#### 效果 / 濾鏡對話框

`glow_dialog.py`(160) · `emboss_dialog.py`(118) · `film_grain_dialog.py`(133) · `lens_flare_dialog.py`(132) ·
`frosted_glass_dialog.py`(107) · `dither_dialog.py`(93) · `distort_dialog.py`(103) · `polar_dialog.py`(102) ·
`kaleidoscope_dialog.py`(103) · `pixel_sort_dialog.py`(108) · `meme_dialog.py`(96) ·
`photo_frame_dialog.py`(121) · `scale_bar_dialog.py`(108) · `anaglyph_dialog.py`(113) ·
`frequency_separation_dialog.py`(144) 輸出兩個圖層檔 · `binarize_dialog.py`(102) · `otsu_dialog.py`(91) ·
`flatten_field_dialog.py`(97) · `test_charts_dialog.py`(102) · `steganography_dialog.py`(127)

#### 幾何 / 修補 / 多圖

`crop_straighten_dialog.py`(206) · `auto_straighten_dialog.py`(191) · `lens_correction_dialog.py`(152) ·
`smart_crop_dialog.py`(123) 顯著性裁切建議 · `tiny_planet_dialog.py`(114) ·
`clone_stamp_dialog.py`(191) · `healing_brush_dialog.py`(225)（兩者的畫布繼承 `zoom_canvas.py`(178) `ZoomCanvas`：符合視窗、滾輪以游標為中心縮放、中鍵／空白鍵拖曳平移、雙擊回全圖；`ViewTransform` 純座標換算）· `sky_replace_dialog.py`(139) ·
`portrait_retouch_dialog.py`(163) · `noise_sharpen_dialog.py`(151) · `face_detection_dialog.py`(237) ·
`hdr_merge_dialog.py`(148) · `panorama_dialog.py`(160) · `focus_stack_dialog.py`(148) ·
`stack_blend_dialog.py`(168) · `collage_dialog.py`(87) · `deflicker_dialog.py`(241) 縮時去閃（檢視器解碼；輸出到 `deflickered/`，可寫回的格式沿用並帶 EXIF，RAW 存 PNG） ·
`id_photo_sheet_dialog.py`(108) · `print_layout_dialog.py`(222)

#### 批次 / 匯出 / 管理

`batch_convert_dialog.py`(529) 批次格式轉換（來源編輯後重掃、移除原圖前確認清單、registered JobState／failed-only retry、unique atomic 輸出／來源另存，經 `upright_image` 解碼、帶回描述性 EXIF 與 sRGB ICC；「刪除原檔」只把單影格點陣靜態圖一次送進資源回收筒） · `batch_export_dialog.py`(491) 批次匯出（格式、品質、縮放、浮水印、metadata；有顯影後端時多一列「運算裝置」，預設選第一個後端，worker 在自己的執行緒開啟算繪器、結束時關閉，`result_ready` 一定從 `finally` 發出） · `export_dialog.py`(270) 單張匯出（右鍵選單傳入原先指向的路徑，預設檔名經 `free_names` 挑還沒被占用的；目標就是原圖本身時另外詢問，其他既有檔案經 `dialog_rows.may_replace`，預設不取代） · `export_source.py`(55) `recipe_base_image()`（recipe 套用的底圖：轉正，舊幾何 recipe 例外；智慧裁切、人臉偵測在它上面算座標）、`upright_image()`（`image_loader.decode_image` 的別名入口；AI 放大與批次轉換共用） · `shown_qimage.py`(33) `shown_qimage(path, *, max_edge)`：檢視器解碼成 QImage，讀不到回傳空 QImage（比較、雙圖、多螢幕、資料夾縮圖取代 `QPixmap(path)`）、`open_export_source(path, renderer=None)`：兩個匯出共用的來源（經 `decode_image_file`：RAW 全尺寸、SVG 點陣化、sRGB、依 EXIF 轉正，再經 `develop_backends.render` 套 recipe，批次匯出可傳入 GPU 算繪器；輸出不帶 ICC 與轉向標籤，所以都烘進像素）· `export_metadata_combo.py`(44) `metadata_row()`：兩個匯出對話框共用的「Metadata」下拉（全部／位置以外／無），選擇記在 user settings `export_metadata` ·
`optimize_dialog.py`(113) 目標檔案大小 · `gif_video_dialog.py`(414) 多張圖做 GIF／MP4（ffmpeg 由 `video_frames.find_ffmpeg` 找）（預設輸出經 `free_names` 挑沒被占用的 `output.gif`；既有檔案經 `dialog_rows.may_replace` 詢問） · `contact_sheet_dialog.py`(239) Layout 預設選單（選了填入格線，手動改就回到 Custom） ·
`web_gallery_dialog.py`(160) · `slideshow_mp4_dialog.py`(194) · `image_organizer_dialog.py`(221) 圖片整理對話框：預覽計畫樹、開始／進度／結果、搬移後經 `follow_saved_data` 在 GUI 執行緒重新對應評分等資料（re-export 規劃與 worker 的名稱） · `image_organizer_plan.py`(106) 整理規劃純邏輯（不依賴 Qt）：掃描資料夾、依日期／解析度／類型／大小／固定張數分組（`plan_organization`） · `image_organizer_worker.py`(109) `_OrganizerWorker`（QThread：逐組複製或搬移、同名加 `_N`、帶上 sidecar，`result_ready` 一定發出） · `image_organizer_ui.py`(169) `OrganizerLayoutMixin`：來源、規則、各規則選項、輸出、複製／搬移、預覽樹與按鈕列 ·
`duplicate_detection_dialog.py`(310) 重複圖片對話框：檔案雜湊 + pHash 掃描、結果樹與縮圖（re-export 掃描與分群名稱） · `duplicate_detection_scan.py`(148) `_ScanWorker`（QThread：MD5 精確比對或 dHash 感知比對，逐檔發出進度與重複群組） · `duplicate_detection_clusters.py`(42) 重複分群純邏輯（不依賴 Qt）：union-find 依漢明距離合併、依掃描順序輸出群組 · `duplicate_detection_actions.py`(122) `DuplicateActionsMixin`：「選取多餘」（保留最佳）與批次刪除（`FileDeleteWorker`、資源回收筒拒收時詢問永久刪除） · `image_sanitize_dialog.py`(390) 淨化重繪對話框（剝除所有隱藏資料；re-export 核心與 worker 的名稱） · `image_sanitize_core.py`(314) 淨化純邏輯（不依賴 Qt）：從原始像素重建、LSB 擾亂、可選放大（`UpscaleSpec`）、日期 + 亂數命名、`SanitizeSettings` · `image_sanitize_worker.py`(130) `_SanitizeWorker`（QThread：先備妥傳統縮放或 ONNX session，再逐檔淨化，遞迴時鏡像子資料夾）·
`exif_strip_dialog.py`(321) EXIF 批次清除（覆寫原檔走 `replace_atomically`；另存的 `_clean` 副本經 `free_names` 挑名） · `token_rename_dialog.py`(125) · `culling_dialog.py`(346) 挑片（`cull_plans` 背景規劃三種自動篩選，可限定選取範圍，排除待復原圖片。取消後捨棄過期結果。永久刪除完成後依當下清單更新縮圖牆或放大檢視，等結果套用與背景工作退出後才關閉） ·
`ai_upscale_dialog.py`(303) AI 放大對話框外殼：來源／模型／倍率／覆寫／輸出各列與 `open_ai_upscale*` 入口；re-export 引擎與 worker 的名稱 · `ai_upscale_dialog_run.py`(121) `UpscaleRunMixin` 執行流程：檢查選項、AI 模型先經 `ensure_dependencies`、啟動 worker 並向 `job_registry` 登記重試 factory、結束時重設控制項、toast、覆寫後重載檢視器 · `ai_upscale_engine.py`(216) 純邏輯（不 import Qt）：Real-ESRGAN 模型登錄（固定 HuggingFace revision）、傳統重取樣方法、資料夾掃描、模型下載、ONNX 分塊推論與 provider 順序 · `ai_upscale_worker.py`(155) `_UpscaleWorker` QThread：逐張放大、記錄 `JobState`、模型下載或 session 建立失敗也一定發出 `result_ready`

#### 相片庫 / 中繼資料 / 搜尋

`library_search_dialog.py`(267) 多選或全部加入 Photo Workflow，重新開啟保留條件與結果 · `smart_albums_dialog.py`(298) · `semantic_search_dialog.py`(224) ·
`similar_search_dialog.py`(107) · `result_thumbnails.py`(93) 搜尋結果列旁的縮圖（執行緒池解碼、重填時丟棄舊列的結果；Library／Similar／Semantic Search 共用） · `advanced_filter_dialog.py`(291) · `tag_album_dialog.py`(129) Tags & Albums 外殼（新增／改名檢查名稱、Clean Up… 清掉已不存在的檔案並合併只差大小寫的名稱；re-export 右鍵子選單 `build_*`） · `tag_album_tags.py`(178) `TagTabMixin` Tags 分頁（建立／改名／刪除、移除圖片後保留選取、Show in Viewer） · `tag_album_albums.py`(169) `AlbumTabMixin` Albums 分頁 · `tag_album_menus.py`(180) 右鍵 Tags／Albums 子選單與批次加入（切換、+ New…、toast） · `tag_album_logic.py`(66) 純邏輯：列標籤、名稱輸入、可檢視檔案、Clean Up 摘要與共用翻譯鍵 ·
`tag_filter_dialog.py`(165) · `hierarchical_tags_dialog.py`(190) · `auto_tag_dialog.py`(159，WorkerHost 非阻塞關閉與逐張取消) ·
`keyword_editor_dialog.py`(217) · `keyword_vocabulary_dialog.py`(70) · `exif_editor.py`(217) EXIF 編輯對話框（外殼；讀寫在 `image/exif_fields`，不支援的格式顯示說明；Describe 以 `CaptionWorker`〔QRunnable〕向本機 Ollama 要描述填入 Description） ·
`gps_geotag_dialog.py`(90) · `gpx_geotag_dialog.py`(184) 用 GPX 軌跡對整批相片寫 GPS（時區、間隔上限、內插） · `capture_time_dialog.py`(193) 整批位移 EXIF 拍攝時間（輸入位移或第一張的正確時間） · `metadata_template_dialog.py`(179) 把記住的標題／描述／關鍵字範本（含 `{token}`）蓋到整批相片 · `map_view_dialog.py`(180) OSM 底圖 · `calendar_view_dialog.py`(108) ·
`events_dialog.py`(50) · `metadata_export_dialog.py`(94) · `xmp_sidecar_dialog.py`(125) ·
`bookmark_dialog.py`(345) · `staging_tray_dialog.py`(182) · `reference_panel_dialog.py`(300) ·
`image_statistics_dialog.py`(91) · `quality_report_dialog.py`(62) · `image_inspector_dialog.py`(84) 波形/parade/false colour/focus peaking ·
`ocr_dialog.py`(118)

#### 設定 / 系統

`preferences_dialog.py`(466) 偏好設定（分區塊捲動，搜尋欄與按鈕常駐，Ctrl+F 聚焦搜尋欄，單張照片評分或挑片後自動前進開關、主題選了即套用、取消還原；VRAM、UI 縮放、主題、瀏覽輔助、懸停預覽開關與延遲、RAW+JPEG 堆疊與剪貼簿自動標註（也在 Filter／File 選單）、重問已略過的確認問題） · `preferences_search.py`(56) 偏好設定搜尋：依標籤、勾選框、選項與說明文字隱藏不符的列，標題相符則整區保留 · `shortcut_settings_dialog.py`(528) 改綁已使用的快捷鍵前先確認，可搜尋動作與按鍵、每列「清除」解除綁定，唯讀列出檢視器內建按鍵並拒絕保留鍵（`FIXED_KEYS`、`reserved_key`） · `profiles_dialog.py`(208) 多帳號 ·
`workspace_dialog.py`(235) File > Window Layouts… · `overwrite_journal_dialog.py`(168) File > Restore Overwritten Files…（還原／在資料夾中顯示／刪除副本，還原後重新載入檢視器）· `external_editors_settings.py`(151) · `recycle_bin_dialog.py`(543) 資源回收筒（`_PendingRow` 保留原操作、路徑和位置。還原、永久刪除與確認返回時核對待刪項目，若已變動則更新清單，照片分批還原和 Ctrl+Z 共用 `restore_images`。永久刪除先列出路徑，`_PurgeAction` 保留原位置和檔案紀錄，失敗或無法核對的項目回到待刪清單） ·
`cache_maintenance_dialog.py`(46) · `watch_folder_dialog.py`(292) 開始前檢查預設集，分批套用後更新照片。等候仍在寫入的檔案，儲存失敗可重試。預設集失效時可選擇其他預設集重試 · `macro_manager_dialog.py`(334) ·
`dual_pane_dialog.py`(167) 雙窗格檔案管理 · `onboarding_dialog.py`(144) 首次導覽 · `whats_new_dialog.py`(143)

### 6.13 `Imervue/menu/`

選單建構層 —— 只負責組 `QAction` 與呼叫對應對話框，不含業務邏輯。

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `extra_tools_menu.py` | 498 | `build_extra_tools_menu` 建三個頂層選單 **Image**（Develop、Effects、Retouch、Multi-Image）／**Library**（`library_head` 先放 Collections、Sort、Filter，再放 Library & Metadata、Workflow）／**Tools**（Workspaces、Batch、Views、Export，object name 仍為 `extra_tools`）；以下是各子選單：原 Extra Tools 樹（每個項目懸停時顯示 `extra_tip_<key>` 用途說明，取自文件參考表的第一句；`tool_description`）：Workspaces（Puppet、Desktop Pet，呼叫主視窗的 `open_*_tab`）/ Batch（只放對整批檔案的工具：轉檔、EXIF 清除、清洗、整理、批次改名）/ Library（含 Steganography）/ Views / CVD / Workflow / Export（含 Optimize to Target Size）/ Develop（配方調整）/ Effects（另存副本的一次性效果，含 Binarize／Otsu／Meme）/ Retouch / Multi-image（含 Deflicker、Edit Animation）子選單的完整樹（順序、標籤 key、分隔線、CVD 預覽），各項目接到 `extra_tools_open_*.py` 的 `_open_*` 進入點。子選單帶 `extra_tools.<key>` object name（`submenu_object_name`），外掛靠它 `findChild` 放入口，是對 Imervue_Plugins 的契約 |
| `extra_tools_open_library.py` | 141 | Batch 與 Library & Metadata 子選單的 `_open_*` 進入點，各自延遲匯入對話框 |
| `extra_tools_open_views.py` | 116 | Views（含 Timeline）、Workflow、Export 子選單的 `_open_*` 進入點 |
| `extra_tools_open_develop.py` | 141 | Develop 子選單的色調／色彩項目進入點，含 `_open_layers`（圖層結果經 `commit_recipe` 成為可撤銷的一步） |
| `extra_tools_open_effects.py` | 174 | Develop 的創意特效、Retouch & Transform、Multi-Image 子選單的 `_open_*` 進入點 |
| `right_click_target.py` | 138 | `MenuTarget` stores the paths from the live selection, pointer, keyboard focus or zoom view. Recheck the target or decoder at activation. |
| `right_click_menu.py` | 195 | 組裝選單前先鎖定目標。外掛或選檔器關閉檢視器時，不再操作已銷毀的選單。 |
| `right_click_current.py` | 121 | Use the captured path for Copy Path, reveal, export, wallpaper and Edit Video. Copy Image and OCR require the matching active decoder. |
| `right_click_recovery.py` | 106 | 縮圖牆與大圖重新定位。對話框關閉後重新確認選單目標、檢視器與資料模型，再交給主視窗重連並開啟照片。 |
| `right_click_navigation.py` | 80 | Build image navigation, parent-folder, comparison and slideshow actions. |
| `right_click_library.py` | 83 | Use the menu target for image info, bookmarks, tags and albums. Also open search and events. |
| `right_click_maintenance.py` | 93 | Run library maintenance and ordered staging-tray operations. |
| `right_click_pages.py` | 90 | Split and combine multipage documents with read-error reporting. |
| `right_click_batch.py` | 92 | Pass captured paths to batch actions. Verify the live selection before commands that read it again. |
| `right_click_metadata.py` | 118 | Run metadata, culling, orientation and dated-import batches with count reporting. |
| `right_click_edit.py` | 106 | Verify the captured photo or selection before deleting, modifying or rotating. |
| `right_click_extra.py` | 97 | Build optional-tool actions and load their dialogs on activation. |
| `edit_menu.py` | 76 | 主視窗「編輯」選單：復原／重做／複製／貼上／全選／選取切換／刪除／搜尋／跳到圖片，經 `viewer.run_shortcut_action` 執行；按鍵只顯示（`WidgetShortcut`，不與 Modify／Paint 同鍵衝突），開啟時依 Shortcut Settings 更新，離開 Imervue 分頁時停用並說明 |
| `file_menu.py` | 657 | File 選單後接 Edit（`edit_menu`）與 View（縮圖大小、瀏覽模式、密度、面板，主視窗再加 Language；`_view_menu`）。`add_collections_menu` 供主視窗放進 Library。File：開啟資料夾/圖片、將目前圖片開成新的 Paint 文件、Collections 子選單（顯示最愛／書籤／Tags & Albums／暫存區，`_add_collections_menu`）、「清空待刪除項目到資源回收筒（N）…」（開選單時顯示不重複的路徑數，空白或處理中停用。`confirm_commit_pending` 列出所有目標，返回時核對檢視器、操作與路徑）、新視窗、檔案關聯註冊、剪貼簿貼上、書籤、標籤相簿、快捷鍵設定、偏好設定、回收桶、多帳號、Session、工作區、外部編輯器 |
| `menu_mnemonics.py` | 98 | 頂層選單 Alt 助記鍵：`assign_mnemonics`（慣用字母→標題中其他字母→CJK 標題後綴 `(&X)`，不重複）、`apply_menu_mnemonics`／`refresh_menu_mnemonics`（建選單後、外掛選單加入後、即時切換語言後重套；`retranslation.without_mnemonic` 先剝除） |
| `tip_menu.py` | 331 | Help 選單（`menu_help_title`，`_help_menu`，留在選單列最後）：快捷鍵速查對話框（Keyboard 分頁依 `KEYBOARD_ROWS` 讀 `shortcut_manager` 目前的綁定） |
| `filter_menu.py` | 228 | Filter（主視窗放在 Library 內，`parent` 參數）：副檔名 / 色彩標籤 / 星等 / 標籤 / 分揀狀態經 `set_filter_condition` 成為篩選列的條件（可疊加、顯示為 chip），相簿另行過濾，多標籤與進階過濾，RAW+JPEG 堆疊，清除篩選 |
| `plugin_menu.py` | 412 | Plugins 選單插在 Help 前（`_help_menu`），父物件為選單列；外掛管理：檢視已載入（欄名用 `plugin_col_*` 字串）、以勾選清單開關每個外掛（`plugin_switches`）、下載、開啟資料夾；重新載入與關閉鈕在底部；記錄外掛加進選單的入口（`dispatch_plugin_menus`），重新載入前先移除（`remove_plugin_menu_entries`） |
| `recent_menu.py` | 195 | 最近資料夾 / 最近圖片子選單（teardown-safe，會自動剔除不存在路徑） |
| `sort_menu.py` | 187 | Sort（主視窗放在 Library 內，`parent` 參數）：依名稱 / 修改日期 / 建立日期 / 拍攝日期（`library.calendar_index.capture_datetime`：EXIF 拍攝時間，沒有就用修改時間；同一秒的連拍依檔名）/ 大小 / 解析度排序 |
| `language_menu.py` | 91 | Language（主視窗放在 View 最後，`parent` 參數）：各語言以自身名稱（括號附目前語言的名稱）顯示，開啟時勾選使用中的語言（`sync_language_menu`，外掛語言亦同）；選擇後經 `gui/live_language.switch_language` 立即套用到所有開著的視窗，不需重啟；選單 object name `language_menu` |
| `modify_menu.py` | 36 | Deep-Zoom 專用的「修改」動作，主視窗放在 Image 選單最上方（`parent` 參數），看圖時才顯示 |

### 6.14 `Imervue/paint/`

254 個檔、50,056 行 —— 全樹最大的子系統，是一個完整的點陣繪圖 + 漫畫製作工作區。

#### 核心文件模型與畫布

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `document.py` | 159 | `PaintDocument` 的內容所有權與領域操作組合；deepcopy 排除 listener 與快取，adopt_content 保留文件身分；共用 listener 快照通知，避免回呼中訂閱／退訂改動本次通知 |
| `document_layer_access.py` | 57 | 圖層與 active layer 查找、索引驗證及名稱 AND-token 搜尋 |
| `document_layer_creation.py` | 87 | 建立 raster／adjustment／vector 圖層，共用插入與 active／reference 索引更新後的一次通知 |
| `document_layer_order.py` | 95 | 移除、獨立複製與排序圖層（`reorder_layers` 依排列重排、`stack_order_from_rows` 由 dock 列序換算），保持 mask／vector 可變資料所有權及 reference 指向 |
| `document_layer_properties.py` | 108 | 圖層效果、鎖定、tone／binary、標籤與一般屬性；解析圖層後才轉換輸入，只在值改變時通知 |
| `document_reference.py` | 68 | Bucket reference 指向與插入／移除／交換時的索引追蹤 |
| `document_layer_visibility.py` | 15 | 圖層與所屬群組的有效可見性純判斷 |
| `document_state.py` | 74 | 單影像載入與完整 state replacement；先驗證尺寸／selection，再安裝內容 |
| `document_masks.py` | 98 | 圖層 mask 建立、selection 轉 mask、反轉、烘焙與啟用狀態 |
| `document_selection.py` | 70 | Active selection 與幾何變換的全 selection remap；selection 更新只通知，不清除 composite |
| `document_named_selections.py` | 48 | 具獨立陣列所有權的命名 selection 儲存、還原與刪除 |
| `document_composite.py` | 135 | 不與 layer buffer 別名的 composite cache、bounded damage 合併及需要全圖時的重算 fallback；`watch_damage(callback)` 逐次通報每個變動框（合併之前；整張變動給 `None`），回傳取消函式 |
| `document_geometry.py` | 241 | `DocumentGeometryMixin`：裁切（矩形／選取／非透明）、翻轉、90/180° 旋轉、縮放、自由變形，圖層、遮罩、向量筆畫與已存選取一起改 |
| `document_merge.py` | 201 | `DocumentMergeMixin`：依色塊拆分作用中圖層、向下合併、合併可見、平面化 |
| `document_groups.py` | 136 | `DocumentGroupsMixin`：圖層群組的建立／刪除／改名、成員與群組屬性 |
| `canvas.py` | 410 | `PaintCanvas`：GPU 加速的中央繪圖表面——Qt 訊號、建構與初始狀態、工具游標（`cursor_for_tool`）、工具預覽／出血線／洋蔥皮／尺寸 HUD／像素格線設定；文件、GL 生命週期、疊加繪製、輸入、視圖變換來自下面五個 mixin，`PointerEvent`、`DEFAULT_CANVAS_*` 等由 `__all__` re-export |
| `canvas_document.py` | 192 | `PaintCanvasDocumentMixin` + `DEFAULT_CANVAS_*`：載入影像／空白畫布、換頁換文件、文件變更觸發整張重傳、選取遮罩與行進螞蟻外框 |
| `canvas_gl.py` | 311 | `PaintCanvasGLMixin`：`initializeGL`／`resizeGL`／`paintGL`、顯示後與繪製時的適配補救、GL context 存活檢查、文件貼圖（整張或損壞矩形子區域）與棋盤格貼圖上傳 |
| `canvas_overlays.py` | 575 | `PaintCanvasOverlaysMixin`：棋盤背景（`build_checker_pattern`）、行進螞蟻選取框、工具預覽、多邊形預覽、出血線、洋蔥皮、尺寸 HUD、拖放高亮、像素格線 VBO |
| `pan_gesture.py` | 55 | `PanGesture`：哪個按鍵開始平移（中鍵、Hand 工具的左鍵、按住 Space 的左鍵），只有起始按鍵放開才結束；失焦重設；Alt 留給工具 |
| `canvas_input.py` | 388 | `PaintCanvasInputMixin`：指標與繪圖板事件、平移縮放（`PanGesture`：中鍵、Hand 工具、按住 Space；由起始按鍵放開結束）、鋼筆與素材拖放。內部素材插入後建立 Undo 步驟，外部檔案交給工作區處理 |
| `canvas_view.py` | 187 | `PaintCanvasViewMixin` + `ZOOM_MIN`/`ZOOM_MAX`、`clamp_zoom()`、`wrap_rotation()`：縮放、繞中心旋轉、適配、螢幕↔影像座標 |
| `pointer_event.py` | 35 | `PointerEvent`（工具收到的指標快照）與 `ToolDispatcher` 型別；不依賴 Qt widget |
| `compositing.py` | 147 | 純 NumPy 圖層合成公開入口：`composite_stack`（單圖層快速路徑 + 逐層合成）；再匯出 `LAYER_BLEND_MODES`、`composite_layer_pair`、`composite_region` |
| `compositing_pair.py` | 102 | `composite_layer_pair`：兩張 RGBA 依混色模式、不透明度與遮罩做 straight-alpha 合成，輸入形狀／dtype 驗證；`LAYER_BLEND_MODES` 擁有者 |
| `compositing_layer.py` | 108 | 逐層前處理（全圖與區域合成共用）：群組可見／不透明度、向量快取重繪、tone / binary 渲染、剪裁遮罩、blend-if 遮罩、調整圖層 |
| `compositing_region.py` | 146 | `composite_region`：只重合成髒矩形；含效果或調整圖層、矩形越界、圖層尺寸不符時回傳 `None` 讓呼叫端改用全圖合成 |
| `layer_model.py` | 117 | 圖層與圖層群組資料模型 |
| `pixel_target.py` | 167 | 作用中圖層存不了像素（向量、調整）時畫到哪裡：`DRAWING_TOOLS` 先畫進空緩衝、有像素才在上方建立新圖層，`RETOUCHING_TOOLS` 拒絕；新工具必須歸類。`DrawTarget` 給選單動作用，`PixelTargetGuard` 給 dispatcher 用；不依賴 Qt |
| `pixel_target_notice.py` | 94 | 上述決定的 toast：告知新圖層名稱，或說明為何不能改並提供「轉成一般圖層」；`layer_to_change()` 是修改像素的選單動作的共同入口 |
| `layer_ops.py` | 171 | 向下合併 / 合併可見 / 平面化的純函式 |
| `document_io.py` | 259 | 原生 .imervue NPZ 文件公開讀寫入口（檔案／記憶體、原子保存、`allow_pickle=False`）；file／buffer 共用 metadata 型別驗證，格式錯誤統一 `ValueError`；metadata／群組／具名選取／選取解碼；再匯出 `FORMAT_VERSION`、`_document_to_arrays` |
| `document_io_write.py` | 124 | .imervue 編碼端：擁有 `FORMAT_VERSION`，把 PaintDocument 轉成 NPZ 陣列與 metadata JSON（圖層／群組／具名選取／PanelLayout／reference） |
| `document_io_layers.py` | 153 | .imervue 圖層解碼：圖片／遮罩形狀與 dtype 驗證，blend／調整／效果／tone／binary／blend-if／向量／色標容錯還原 |
| `psd_io.py` | 258 | Photoshop `.psd` 匯入 / 匯出（互通子集）公開入口：`save_psd`（原子取代寫入）/ `load_psd` 與檔頭驗證；再匯出 `psd_io_*` 所有名稱，`_pack_layer_and_mask_section` 等步驟經本模組 globals 解析故 patch 仍有效 |
| `psd_io_format.py` | 171 | PSD 格式常數（檔頭、通道、混合模式鍵、圖層旗標、壓縮、區段分隔）、有界 `_Cursor`、PackBits RLE 解碼、Pascal 字串讀寫、通道 ID → RGBA 平面 |
| `psd_io_write.py` | 292 | 偵測無法保留的編輯，PSD 寫入各區段：檔頭、圖層 + 遮罩區段（`lsct` 群組分隔、`luni` Unicode 名稱）、原始未壓縮通道與合成影像，位元組完全決定性 |
| `psd_io_read_layers.py` | 204 | PSD 讀取：圖層記錄與附加資訊（`luni` / `lsct`）解析，由下而上走訪記錄並依區段分隔重建圖層群組 |
| `psd_io_read_pixels.py` | 177 | PSD 讀取：原始 / PackBits 通道平面解碼、圖層貼到全畫布（裁切超出畫布部分）、尾端合成影像區段 |
| `undo_stack.py` | 217 | 每文件 512 MiB／50 步驟容量歷史（快照帶 `label`；`history()` 與 `jump_to()` 給 History dock）；不可變共用像素與完整 metadata 復原、存活圖層身分；available_snapshot 提供已持有快照，背景保存不在 timer 捕捉整張陣列 |
| `history_pixels.py` | 163 | 純運算 256px 不可變 tile、弱 interning 索引、完整／區域 capture 與差異 patch，計算唯一資料及 Python 狀態容量 |
| `damage.py` | 151 | 破損矩形記帳，供部分材質上傳；另有 `(x, y, w, h)` 元組版的 `union_rects()` / `from_rect()` 給修飾工具累積筆畫用 |
| `blend_modes.py` | 65 | 共用 RGB 混色模式數學 |
| `blend_if.py` | 333 | Blend-If：依亮度範圍決定逐像素可見度 |

#### 筆刷引擎

`brush_engine.py`(445) 純 NumPy 光柵化：`BrushStroke` 筆畫狀態機與選項；`set_pressure` 讓每個筆觸點的大小與不透明度跟著筆壓內插；`take_damage` 只交出上次之後新畫的範圍；並轉出下兩檔的名稱 · `brush_kernels.py`(160) 圓形 / 方形筆尖核（直徑等於 size、邊緣抗鋸齒；1、2 像素為實心）、`subpixel_kernel` 依小數位置平移核、筆觸點間距與線段內插、依選項取筆畫基礎核 · `brush_dab.py`(321) `dab_origin` 決定各尺寸筆觸點落在哪些像素（CPU、GPU 與所有修圖工具共用），單一筆觸點合成（混色、橡皮擦、邊界裁切、取色、破損矩形聯集；normal 混色先試 `native.effects.brush_normal`，其他 11 種模式先試 `native.effects.brush_blend`，都直接寫入畫布的切片） · `stroke_wash.py`(177) 一筆已塗上的量：不透明度是整筆的上限、密度是每個筆觸點走多少，混合模式只跟筆畫前的圖層混一次（記下筆畫前的圖層磚塊與每像素覆蓋率；一般模式 100% 不透明且滿筆壓時不用它，直接畫；鏡像筆畫共用一份；筆刷、橡皮擦、鋼筆線與向量線條都經 `lay_dab`／`erase_dab`） · `gpu_brush.py`(700) OpenGL FBO+GLSL 加速（散佈、色彩抖動、跟隨筆傾斜的筆畫留在 CPU）·
`painterly.py`(312) 筆畫式油畫算繪（Hertzmann 的多尺寸彎曲筆畫；每筆用 `BrushStroke` 畫，沿筆向抹出刷毛紋、以高度打光做出厚塗；只用 NumPy：高斯模糊借 `image/local_contrast.gaussian_plane`；CLI 的 `painterly` 子指令與 WaywardCrown 的頭像產生器用它，見 `architecture.md` §6）· `brush_dynamics.py`(150) · `brush_random.py`(169) 每筆觸點的散佈 / 色彩抖動 / 依筆傾斜收窄並轉向筆尖（`BrushStroke` 依 Brush dock 設定套用）· `brush_cursor.py`(515) 筆跡游標預覽 ·
`brush_presets.py`(376) · `default_brush_presets.py`（隨附筆刷；載入時把舊版讀成 Normal 的兩支橡皮擦改回 `erase`）(179) · `brush_preset_io.py`(240) 含外部格式匯入 ·
`brush_preset_dialog.py`(264) · `brush_kind_preview.py`(89) · `brush_tip_capture.py`(137) 從選區擷取筆尖 ·
`custom_brush.py`(97) · `pressure_curve.py`(146) + `pressure_curve_dialog.py`(255) 筆壓曲線 ·
`stabilizer.py`(84) 筆畫穩定器 · `catmull_rom_spline.py`(80) 平滑重採樣（鋼筆 Options bar 的 Smooth：穿過各點的一條曲線）· `symmetry.py`(85) 對稱繪製 ·
`smudge.py`(120) 塗抹/混色筆 · `blur.py`(74) · `dodge_burn.py`(100) · `sponge.py`(68) ·
`stamp_tool.py`(149) + `stroke_along_path.py`(116) · `tapered_stroke.py`(271) 起筆／收筆漸細：`make_strokes(options, count)` 決定用一般筆畫或 `TaperedStroke`；筆下先畫全寬並保留底下的像素，提筆後還原最後一段再畫成尖的，鏡像筆畫共用一個 `_Gesture` 一起還原（只走 CPU）

#### 選取 / 變形

`selection.py`(300)（套索多邊形填色先試 `native.polygon_mask`）· `selection_ops.py`(335) 選區精修（擴大／縮小／平滑都經 `_grow`／`_shrink`，先試 `native.dilate4`／`erode4`） · `selection_transform.py`(202) 仿射變換（雙線性取樣器公開給變形工具）·
`marquee.py`(93) 選區邊界線段 · `quick_mask.py`(219) 快速遮罩 · `magnetic_lasso.py`(118) 磁性套索（Options bar 的 Magnetic，放開時把套索輪廓吸到 10 px 內最強邊緣）·
`stroke_selection.py`(140) 描邊選區 · `transform_handles.py`(270) 變形框幾何 · `drag_constraints.py`(54) Shift 拖曳限制（正方、45°）與可用 Esc 放棄拖曳的工具集合 · `transform_session.py`(137) 變形工具一次操作：起始框（選取 → 可見像素 → 整張）、`transform_box` 疊層、`warp_to_box`（Enter 套用、Esc 放棄）· `liquify.py`(262) + `liquify_dialog.py`(289) 液化 ·
`crop.py`(93) + `crop_tool.py`(90) · `canvas_transforms.py`(76) · `image_resize.py`(149)

#### 填色 / 形狀 / 向量 / 文字

`fill.py`(377) 洪水填色（連通區先試 `native.flood_fill4`）· `auto_region_fill.py`(258) 一次填滿所有封閉區（連通塊標記先試 `native.label4`）· `auto_base_color.py`(350) 線稿自動平塗（Bucket dock 的 Base colours：每個封閉區一色、放在線稿下的新圖層；先試 `native.label4`，否則以列段 union-find 標記區域，編號相同）·
`divide_layer.py`(158) 依顏色拆圖層 · `gradient.py`(168) + `gradient_editor.py`(324) 多色標漸層（存在設定，增刪移改色標）+ `gradient_editor_dialog.py`(256) 漸層編輯器（Options bar 的 Edit…）+
`gradient_map_presets.py`(88) · `shape_engine.py`(268)（描邊內緣經 `selection_ops._shrink`）·
`bezier_path.py`(217) + `pen_commit.py`(138) 鋼筆工具 ·
`vector_layer.py`(330) 非破壞性向量線條 · `binary_layer.py`(139) 1-bit 墨線圖層 ·
`image_trace.py`(223) 遮罩 → 輪廓向量化（`find_contours` 先試 `native.contours`；樣式表 13／14 曾對調，洞的輪廓不會閉合，2026-12-04 修正） ·
`text_render.py`(225) · `text_tool.py`(233) 文字工具（有工作區時放到可編輯的文字圖層） · `text_on_path.py`(173) 沿折線排字 ·
`text_on_selection.py`(92) 沿選區輪廓排字（Manga > Text Along Selection…，新「Text」圖層）

#### 顏色

`color_math.py`(83) · `color_wheel.py`(242) + `color_wheel_widget.py`(210) 順時針色相環與明度／飽和度漸層三角，顯色和選色共用三角形權重· `color_palette.py`(189) 具名調色盤（內建 Standard／Pastel／Manga + 自訂；Swatches dock 的選單、Match Swatches 用它）+
`color_palette_io.py`(303) 外部調色盤格式 · `swatch_panel.py`(342) ·
`palette_extract.py`(168) median-cut 抽色 · `match_color.py`(96) Filter > Match Colour…（參考圖片的色調）· `match_palette.py`(108) Filter > Match Swatches…（換成最近的色票顏色）·
`color_blindness.py`(118) CVD 模擬 ·
`adjustments.py`(278) 純 NumPy 非破壞性調整：`Adjustment`、依種類分派的 `apply_adjustment` 與色調種類（levels／curves／亮度對比／posterize／threshold），並轉出下列模組的公開名稱 + `adjustments_params.py`(111) 調整種類登錄、`DEFAULT_PARAMS` 與 selective color 色相區段 + `adjustments_color.py`(322) 色彩種類（HSV／色彩平衡／selective color／photo filter／HSL／channel mixer）與向量化 HSV／HSL 轉換 + `adjustments_gradient.py`(88) Gradient Map（亮度經多色標 LUT） · `histogram.py`(128) + `histogram_dock.py`(141)

#### 漫畫 / 網點

`manga_menu.py`(625) · `manga_panels.py`(300) 分鏡版面與 PanelLayout JSON 編解碼（原生文件與自動快照保留配置；Panel Cutter 把版面存在 `document.panel_layout`，筆刷的 Snap to panel 經 `ToolDispatcher` 的 `panel_layout_provider` 依它裁切；`layout_for_canvas` 在畫布尺寸變了後不再套用） ·
`halftone.py`(357) 網點引擎 · `speedlines.py`(210) · `speech_bubble.py`(204) 對話框氣泡 ·
`comic_stamps.py`(266) + `stamp_dock.py`(88) · `flash_effect.py`(132) 爆炸效果 ·
`bleed_guides.py`(154) 裁切/出血/安全線 · `page_templates.py`(266) ·
`page_numbering.py`(156) · `page_dock.py`(350) 頁面瀏覽 · `paint_project.py`(147) 多頁專案 +
`paint_project_io.py`(114) `.imervue-proj` 整本漫畫存檔（File > Save / Open Comic Project…）+ `paint_project_export.py`(135，PNG／PDF 原子寫入，逐頁提交) · `new_project_dialog.py`(105)

#### 動畫

`animation.py`(478) 時間軸 + 洋蔥皮 · `animation_timeline.py`(198) 純 NumPy 模型 ·
`animation_dock.py`(359) 幀條 + 播放控制（播放只發 `playback_frame`／`playback_stopped`，在畫布上預覽、不改圖層）+ Export…（GIF／WebP／APNG）· `animation_export.py`(194) 動畫匯出透過 atomic sibling 寫入，成功才取代目的檔，吃 dock 的 `AnimationTimeline` 或 `Animation`，`export_animation` 依副檔名選格式

#### 素材 / 參考 / 姿勢

`material_library.py`(330) 素材索引；`material_dock_index` = 使用者的 `<app_dir>/materials/` 與擷取的筆刷形狀 + 內建程序化素材 · `material_procedural.py`(221) 程序化材質 · `material_drop.py`(121) ·
`save_region_as_material.py`(113) Edit > Save Selection as Material…（不覆寫同名素材） · `reference_dock.py`(259) Paint 參考圖 dock（經 `decode_image_file` 以檢視器的樣子顯示：轉正、sRGB、RAW 顯像） ·
`pose_skeleton.py`(210) + `pose_dock.py`(185) + `pose_drop.py`(128) 2D 火柴人姿勢參考

#### 輔助線 / 檢視

`rulers.py`(492) 繪圖輔助尺 · `snap_guides.py`(124) ·
`visual_guides.py`(262) 像素格線 · `multi_view.py`(247) 同文件第二視窗 ·
`size_hud.py`(138) + `size_hud_bridge.py`(63) 筆刷大小 HUD · `welcome_overlay.py`(275) 依畫布寬高調整歡迎面板，窄版堆疊按鈕，最近檔案中段省略並保留完整路徑提示 ·
`layer_thumbnail.py`(183) · `layer_effects.py`(329) 陰影/外光暈/描邊（描邊帶經 `selection_ops._grow`／`_shrink`）

#### 縮時影片

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `timelapse_controller.py` | 554 | `TimelapseController`：File ▸ Time-lapse 選單、狀態列紅點、開始／暫停／繼續／停止／匯出／捨棄，未匯出的內容刪除前先詢問；錄製、匯出前與匯出中磁碟空間快不夠時提醒，目標檔有變更時提示另存或重試；`PaintWorkspace.timelapse()` 取用，`confirm_close` 與 `close_tab` 會通知它 |
| `timelapse_recorder.py` | 267 | `TimelapseRecorder`：訂閱 `watch_damage`，依畫過的長度（對角線 1/100）擷取，暫停前送出最後一筆並取消訂閱，繼續時重新計時並擷取目前畫布；單一寫入執行緒，以 128 MiB 為待寫門檻，忙碌時暫停或換文件會額外保留一份最新快照並累計筆畫長度；整張變動另有節流 |
| `timelapse_store.py` | 265 | `TimelapseStore`：暫存資料夾裡只增不改的 `changes.bin`（有變的像素存成 PNG 片段，連同畫了多長與畫在第幾秒）、`replay(stops)` 逐塊重播並檢查取消要求、`change_bytes` 快取估算所需的片段大小總和、`acquire`／`release`／`retire` 讓預覽或匯出中的資料夾晚點刪；剩不到 2 GB 先標記 `low_on_space`、不到 512 MB 就停；`detail`（完成圖每像素的 JPEG 大小）供估算影片容量；啟動時清掉遺留資料夾 |
| `timelapse_video.py` | 349 | 純邏輯：`TimelapseSettings`、`entry_shares`＋`plan_stops`（匯出時以 `_stop_batches` 分批規劃影格，依步調分配：畫過的長度，或實際作畫的時間）、`estimated_bytes`（預估容量，含 GIF 每格的固定開銷）、`FrameMaker`（縮放、置中、筆刷圈）、`make_preview`（沿用匯出時的取樣與繪圖，最多 60 張加一張停留畫面）、GIF 調色盤、ffmpeg 指令 |
| `timelapse_export.py` | 122 | `TimelapseExportWorker(FfmpegExportWorker)`：逐格經 stdin 餵給 ffmpeg，準備 GIF 調色盤與重播途中皆可取消；邊寫邊推算剩下的容量，不夠時發 `low_space`，沒救時以 `DISK_FULL` 結束 |
| `timelapse_dialog.py` | 255 | `TimelapseDialog`：步調、長度與倍速連動（含低於 0.1 倍的慢動作）、切換格式時分別記住影片與 GIF 的影格率、即時顯示影格數與預估容量、依目前設定開啟預覽 |
| `timelapse_preview.py` | 201 | `TimelapsePreviewDialog`：在背景讀取抽樣影格，沿用匯出時間軸，八秒內播完。讀取錯誤會記錄並釋放錄影，空白鍵切換播放與暫停，方向鍵逐張檢視，關閉時由 `WorkerHostMixin` 取消讀取並等背景執行緒結束 |

#### 工作區骨架與選單

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `paint_workspace.py` | 413 | 頂層 PaintWorkspace 協調者：建構順序、畫布／dispatcher 接線、load_image 來源路徑傳遞、confirm_close 由主視窗呼叫、選單列；行為交給下列 workspace_* mixin（新 mixin 排在既有 mixin 之前，保持原方法優先序）；再匯出 `_pointer_button_held` |
| `tool_dispatcher.py` | 572 | 工具事件路由與手勢提交；`pointer_at`／`pointer_travel` 記錄筆在畫布上的位置與畫過的總長（縮時錄製用）；累計筆刷／橡皮擦 damage，僅提交回呼期間提供區域 hints；切頁、切工具與部分失敗保守捕捉 |
| `tool_state.py` | 244 | Paint tool state, public settings exports, persistence, and listeners. |
| `tool_state_brush_fill.py` | 48 | Apply atomic brush and fill snapshot changes. |
| `tool_state_codec.py` | 119 | Encode whole tool state and recover defaults from persisted settings. |
| `tool_state_color_values.py` | 50 | Validate RGB input and decode stored colors and recent history. |
| `tool_state_colors.py` | 65 | Edit foreground/background colors and publish recent-color history. |
| `tool_state_gradient.py` | 33 | Update gradient fields in their observable mutation order. |
| `tool_state_history.py` | 50 | Maintain recent-color order and decode its persisted representation. |
| `tool_state_normalize.py` | 69 | Normalize live brush and fill field values without changing snapshot identity. |
| `tool_state_options.py` | 88 | Select tools, modes, and ordinary per-tool options; `set_tool` keeps each `SIZED_TOOLS` tool's own size and opacity (`tool_brush`, `tool_brush_from_dict`). |
| `tool_state_ruler.py` | 30 | Validate whole-ruler replacements and keyword ruler updates. |
| `tool_state_settings.py` | 200 | Immutable tool snapshots, supported choices, defaults, and event channels. |
| `tool_state_settings_codec.py` | 66 | Encode and recover brush/fill snapshots with their stored field sets. |
| `tool_state_subtool_codec.py` | 42 | Encode named sub-tools and discard malformed stored presets. |
| `tool_state_subtools.py` | 69 | Manage named preset buckets and apply snapshots in event order. |
| `tool_icons.py` | 4 | 共享 gui.tool_icons 的相容匯出，維持 Paint 工具 API |
| `tool_palette.py` | 100 | ToolPalette：雙欄圖示工具盤（圖示 28、按鈕 42 邏輯像素），水平停靠時重排為兩列；可捲動、可存取名稱、各工具沿用 QAction 與快捷鍵提示 |
| `tool_bar.py` | 578 | 圖示工具盤可重選，上方選項列可橫向捲動，提供前景色按鈕、筆刷設定與滑桿數值；按鈕、選取、提示沿用 QAction／ToolState，工具按鍵由 tools_menu 獨佔；兩個工具列具穩定 objectName 可保存位置 |
| `document_status.py` | 76 | 無 Qt 的文件來源／原生或 PSD 保存／扁平輸出／快照状态；文件替換重設、共用分頁及狀態提示 |
| `document_files.py` | 244 | Ctrl+O 開啟 .imervue、PSD 或常用圖片，來源與儲存目標分開；另存從上次存檔處或來源相片旁（名稱加 `_edit`）開始（`suggested_save_path`）。Ctrl+S 儲存、Ctrl+Shift+S 另存及依序儲存全部支援原生文件、PSD、PNG、JPEG、WebP、TIFF、BMP。保護其他分頁的來源與儲存路徑，補副檔名後確認覆寫，無法保留編輯內容時寫入副本，保留圖層及修改狀態 |
| `workspace_tabs.py` | 336 | 多文件分頁與唯一髒狀態；非作用分頁關閉儲存指定文件，切換時同步縮放、游標並清除舊座標；來源／保存／快照共用提示 |
| `workspace_docks.py` | 454 | 分頁式全高度 inspector（新版面只開 `LEAN_DOCKS` 的 Color／Brush／Layers／History，其餘由 Window 選單打開；勾選依 `isHidden`）、Window 選單三組邏輯分類、可捲動 dock 與穩定 objectName 的版面存還原；重設解除浮動並把工具列放回左側；未還原版面時首次顯示後才設定預設寬度；inspector 分頁不截字（ElideNone + 捲動箭頭） |
| `workspace_content.py` | 282 | 文件內容命令（動畫影格／洋蔥皮、播放時以洋蔥皮疊層預覽影格、`_document_timeline` 讓 Animation dock 跟著目前文件的 `animation`（每份文件各自的影格，存進 `.imervue` 的 `anim_frame_<i>`）、姿勢／貼章插入、自動區域填色與底色、漫畫頁切換）；ContentOpsMixin 組合下列三個 mixin |
| `workspace_quick_mask.py` | 101 | QuickMaskMixin：快速遮罩進出（同步工具狀態的游標旗標）；以圖層身分與進入時的文件還原原始像素並轉回選取 |
| `workspace_materials.py` | 128 | MaterialDropMixin：素材依類別分派（姿勢貼成圖層、紋理／網點／圖樣平鋪並遵守選取、筆刷筆尖綁定）；透過 workspace_history 提交 Undo 與髒狀態 |
| `workspace_secondary_views.py` | 69 | SecondaryViewMixin：總覽／鏡像／平鋪預覽副視窗的開啟、關閉追蹤與合成影像推送 |
| `workspace_history.py` | 21 | 圖層選單、漫畫圖層、素材插入、濾鏡、Image 選單變形／尺寸、描邊選取、姿勢／貼章與自動填色共用的完整編輯提交邊界（一個 undo 快照並標記分頁已修改） |
| `workspace_undo.py` | 218 | 每畫布一個 Undo 堆疊（文件物件替換時重建；手勢以目前工具命名，`_refresh_history_dock` 填 History dock、`jump_to_history_state` 點擊跳步）；完整 history/damage 提交與修改標記；按住滑鼠時延後 Undo／Redo；剩餘步數 toast，無 toast 時退回狀態列 |
| `workspace_drop.py` | 187 | 外部拖放每批選擇開為新分頁或加入目前文件為圖層。每個檔案合成一層，超出畫布時等比縮小，整批一次復原 |
| `workspace_canvas_events.py` | 143 | 工具狀態事件、筆刷環游標、依工具顯示面板（畫筆帶出調色盤，Tab 隱藏期間保留配置）、hover／載入狀態訊息；導覽器預覽與直方圖以 160 ms 計時器合併並推送副視窗 |
| `workspace_canvas_menu.py` | 84 | 畫布右鍵快速選單（Undo／Redo、剪下／複製／貼上／全選／取消選取（`edit_menu.CLIPBOARD_ACTIONS`）、符合視窗／100 %）與選取輔助 |
| `workspace_tab_strip.py` | 69 | 分頁列「+」角落按鈕；eventFilter：畫布縮放時置中歡迎提示，分頁列中鍵關閉分頁，其餘交給 Qt 基底 |
| `workspace_status.py` | 345 | 狀態列與縮放指示；文件修改／保存位置、快照結果與上次時間；完整提示共用 document_status |
| `workspace_shortcuts.py` | 333 | 快捷鍵、筆刷調整（`[` / `]` 經 `bump_brush_size` 依比例調整並顯示大小）、歡迎畫面的「開啟檔案」與 Ctrl+O 共用圖片及文件選擇器；圖層排序完成時提交 Undo，邊界不建立空步驟 |
| `workspace_presets.py` | 265 + `workspace_preset_dialog.py`(332) | 具名 dock 佈局預設 |
| `workspace_autosave.py` | 144 | AutosaveMixin 組合下列三個 mixin；週期 timer（最少 1 秒、重用）、同步 explicit snapshot、每文件 saved／failed 狀態與時間、失敗 toast |
| `workspace_autosave_queue.py` | 90 | dirty tabs 共用 immutable committed snapshots 至背景 queue（無 QObject 時同步寫入）；每文件 pending 狀態，late output 取消並丟棄 |
| `workspace_autosave_recovery.py` | 139 | 復原候選列表、每文件最新可讀快照開新髒分頁、只認領未被其他分頁擁有的檔案、啟動時 toast／狀態列提示 |
| `workspace_autosave_files.py` | 60 | 每分頁擁有的快照路徑；關閉分頁／放棄時只刪自己的檔案，無法刪除記錄警告 |
| `autosave_jobs.py` | 159 | 一個背景 writer／每文件最新 pending；immutable materialization／NPZ 壓縮／file IO，application-owned QObject signals 與取消後清除 late snapshots，queued UI 完成與 sender retirement |
| `auto_save.py` | 268 | Qt-free 原生快照／原子 metadata、每文件八份 quota、排序與損壞快照回復，供同步入口與背景 writer 共用 |
| `shortcut_registry.py` | 189 + `shortcut_binding.py`(111) + `shortcut_dialog.py`(181) + `shortcuts_dialog.py`(107) | 可自訂快捷鍵登錄；`shortcut_binding.py` 標記擁有各登錄項的 `QAction` / `QShortcut`，把使用者重新指定的鍵套上去（只換登錄表的那個鍵，保留別名）；`fixed_shortcut_keys` 列出登錄表外動作已占用的鍵，對話框把撞到的列標紅並說明被誰占用 |
| `recent_files.py` | 72 | 最近開啟清單 |
| `export_presets.py` | 278 | 批次匯出設定檔 |
| `canvas_presets.py` | 184 + `new_canvas_dialog.py`(136) | File > New Canvas… 的尺寸預設（紙張／漫畫／螢幕 + 自訂，存在設定）與對話框（尺寸、白或透明背景）|
| 選單 | — | `text_layer.py`(97) 可編輯文字圖層（`TextLayerData` 存文字與設定、`add_text_layer`／`edit_text_layer` 重新繪製；在上面繪圖時 `workspace_undo._rasterise_painted_text` 清掉）、`layer_grouping.py`(58) Layer 選單的編入／移出群組與顯示／隱藏群組（純邏輯）、`paint_menu_bar.py`(90)、`file_menu.py`(278) 建 File 選單並保留共用的選檔對話框與成功/錯誤回饋（`_FileMenuBridge` 由下列 mixin 組成）、`file_menu_projects.py`(168) 漫畫專案的新建/開啟/儲存與頁面匯出 CBZ/PDF、`file_menu_recent.py`(83) 原生文件保存及格式分流的 Recent 子選單、`file_menu_psd.py`(170) 保留完整 PSD 圖層的開啟/儲存與純邏輯 commit 輔助、`file_menu_transfer.py`(146) 筆刷預設/調色盤匯入與依副檔名決定格式的 Export image…、`edit_menu.py`(356)、`clipboard_ops.py`(87) 剪貼簿純邏輯（複製／剪下選取像素、貼上位置）、`edit_clipboard.py`(96) 經系統剪貼簿的剪下／複製／貼上為新圖層（Edit 選單的 `CLIPBOARD_ACTIONS`，Ctrl+D 也在此）、`spring_tool.py`(53) 按住工具鍵暫借工具、放開回到前一個（`tools_menu` 的 `_KeyReleaseFilter` 餵入放開事件）、`image_menu.py`(251)、`layer_menu.py`(399)、`filter_menu.py`(570)、`view_menu.py`(305)、`tools_menu.py`(222)、`settings_menu.py`(151)、`filter_preview_dialog.py`(199) 單一滑桿濾鏡的即時預覽（圖層中央 480×480 原尺寸裁切） |

#### `paint/docks/`（9 檔 · 2,002 行）

`brushes.py`(499) 筆刷與填色 dock · `layers.py`(333) 圖層 dock 本體：建構、列刷新（新到舊、搜尋過濾時停用隱藏圖層的編輯按鈕、44 像素縮圖、可見勾選）、換文件與快捷鍵提示（完整操作後發出 edit_committed，列選取不建立 Undo 步驟） ·
`layers_stack.py`(88) 圖層 dock 堆疊動作 mixin：新增／刪除／複製／上下移與調整圖層選單（不重名命名） ·
`layers_edits.py`(93) 圖層 dock 編輯 mixin：列選取、拖曳列重排圖層、行內改名／可見度、不透明度、混合模式、透明度鎖定寫回文件 · `color.py`(418) 顏色 dock（色輪、HSB／RGB 滑桿、hex）·
`materials.py`(265) 素材庫 dock · `navigators.py`(249) 導覽器 / 歷史 / 頁面導覽 dock ·
`_helpers.py`(195) 共用元件（`layer_row_label` 在圖層列前標出群組、`strip_row_label` 改名時拿掉）、可縮放的符號按鈕與色票、圖示與混合模式下拉選單

#### `paint/tools/`（7 檔 · 1,907 行）

`painting.py`(489) 筆刷/橡皮/填色/滴管；筆刷與橡皮在移動中持續套用筆壓；橡皮逐 dab 回報 damage · `shapes.py`(451) 形狀與裁切（Shift 正方／正圓／45° 線，經 `drag_constraints`） ·
`special.py`(363) 鋼筆/仿製印章/變形控點/對話氣泡 · `select.py`(320) 矩形/套索/魔術棒/快速選取、選取區搬移 ·
`retouch.py`(127) 漸層（前景→背景或存下的多色標漸層）/塗抹；轉出模糊/加深減淡/海綿 ·
`retouch_dab.py`(156) 模糊/加深減淡/海綿：共用 `_DabStrokeTool` 的按下/拖曳/放開 dab 筆觸協定與 damage，各工具只提供 `_dab`

### 6.15 外部 `rigora.puppet`

Puppet 文件、Cubism 匯入、變形與物理、畫布、直播輸入、錄影及編輯器均由外部 Rigora 套件提供。Imervue 不再保留本地實作。GUI、CLI 與 MCP 入口維持原名；未安裝 Rigora 時顯示安裝提示。安裝方式見 README，Rigora 尚未公開發行套件。

`Imervue/system/rigora_integration.py` 負責初始化 Rigora 自有設定、首次匯入舊偏好、同步語言、接上 Imervue 工作登錄及關閉時寫入設定。Rigora 的五種內建翻譯、模型快取與設定檔均由自身管理，不再匯入 Imervue。

Imeru 與桌面寵物腳本位於 `rigora/resources/examples/`，以 `rigora.system.app_paths.examples_dir()` 取得安裝位置。完整模組地圖與素材建置流程見 Rigora 的 `architecture.md` 與 `examples/puppet/`。

### 6.16 外部 `rigora.desktop_pet`

Desktop Pet 分頁保留在 Imervue；外部 `PetWorkspace`、`PetWindow`、行為控制器、腳本與系統匣實作均位於 Rigora。主視窗仍負責分頁開關、延遲建立與 shutdown，Rigora 自行管理桌寵設定。外掛的 `on_pet_created` 與 `IntegrationController` 契約保留，匯入改用 `rigora.desktop_pet`。

### 6.17 `Imervue/plugin/`

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `installation.py` | 68 | process-wide installer 互斥、唯一 staging、保留 models/assets 與 directory swap rollback |


| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `status.py` | 46 | pure observed resource registry，per-window load scopes／shared dependency/model/backend outcomes，immutable snapshots |


| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `plugin_base.py` | 276 | `ImervuePlugin` 基底類別，13 個 hook 加上類別方法 `register_languages()`（主視窗建立前註冊外掛語言）：`on_plugin_loaded/unloaded`、`on_build_menu_bar`、`on_build_context_menu`、`on_build_main_tabs`、`on_image_loaded/folder_opened/image_switched/image_deleted`、`on_key_press`、`get_translations`、`on_pet_created`（寵物視窗建立時，或外掛載入時寵物已存在）、`on_app_closing` |
| `plugin_manager.py` | 158 | `PluginManager`（混入 `PluginDispatchMixin`）：discover/load，instantiate failures 報狀態、partial-load cleanup 與 explicit fresh module reload；`unload_all` 反向順序；各視窗 instance 獨立；`register_plugin_languages`／`apply_saved_language` 啟動前註冊外掛語言（預設目錄經 `_plugins_dir`，測試 patch 此名稱） |
| `plugin_switches.py` | 37 | 外掛開關：`user_setting_dict["disabled_plugins"]` 的讀寫（`disabled_plugins`、`is_plugin_enabled`、`set_plugin_enabled`），探索時略過關掉的外掛 |
| `plugin_discovery.py` | 165 | 外掛探索管線：依目錄再依名稱列候選（目錄 prepend 到 `sys.path`）、`plugin.json` API gate、import package／單檔外掛、找 `plugin_class` 或第一個 `ImervuePlugin` 子類；每步失敗都記 log、發 `failed` 狀態並跳過 |
| `plugin_dispatch.py` | 135 | `PluginDispatchMixin`：`dispatch_*` hook 依載入順序送給各外掛（選單 hook 依外掛的 `menu_section` 改給對應的工具子選單（在 Image／Library／Tools 之下），`section_menu`），單一外掛 hook 例外記 log 後繼續下一個；`dispatch_key_press` 第一個吃下事件即停；`connect_pet_hooks` 只連一次 Desktop Pet 訊號 |
| `plugin_downloader.py` | 135 | 外掛下載的公開入口與發佈 repo 契約：`REPO_BRANCH`（`main`）／`REPO_TREE_URL`／`RAW_BASE_URL`／`PLUGIN_CATEGORIES`、一次遞迴 git-tree 呼叫的純函式 `parse_plugin_tree`（只收 `plugins`/`languages` 類別、只收外掛目錄下的扁平檔，跳過 dot／dunder 目錄）、`is_safe_path_component` 路徑檢查、`_github_get`、`_get_plugin_dir`，以及 `_https_urlopen` 守衛（拒絕非 https scheme）；以 `__all__` 轉出 workers 與 dialog（`plugin_menu`、測試仍從這裡 import，並 patch 這裡的網路 helper） |
| `plugin_downloader_workers.py` | 140 | `FetchPluginListWorker`（列清單）與 `DownloadPluginWorker`（檔案走 raw.githubusercontent，先下載到暫存目錄，換上前用 `plugin_api.check_compatible` 拒絕需要較新 Imervue 的外掛並保留已安裝版本，狀態列顯示 `needs_newer_text`；one atomic plugin job／failure retry `_retry_download` 與 cooperative cancellation）；`_https_urlopen`／`_github_get`／`_get_plugin_dir` 在呼叫時經 `plugin_downloader` 讀取 |
| `plugin_downloader_dialog.py` | 249 | `PluginDownloaderDialog`（混入 `PluginDownloaderInstalledMixin`）：開啟即抓清單、依類別建樹、下載（登記 background job）與進度／完成／錯誤回報；關閉時以非阻塞 WorkerHost retirement，已完成安裝保留 |
| `plugin_downloader_installed.py` | 216 | `PluginDownloaderInstalledMixin`：已安裝外掛偵測（含 `__init__.py` 的目錄）、以 git blob id 比對是否有更新（`plugin_state`、`git_blob_sha`）、下載大小（`format_size`）、選取列決定下載／重裝／刪除按鈕、確認後刪除（`delete_plugin_folder` 送資源回收筒、失敗時說明並保留；確認文字列出 `models/` 裡的模型檔數）、刷新狀態欄；`_get_plugin_dir` 在呼叫時經 `plugin_downloader` 讀取 |
| `pip_installer.py` | 330 | 外掛相依的公開入口：`ensure_dependencies` nonblocking dependency gate（`_EnsureDepsHelper` 背景檢查、parent 已刪則 cancelled、缺套件開安裝對話框）、標準 `_https_urlopen` 守衛（拒絕非 https scheme）、`register_translations`；以 `__all__` 轉出下列 sibling 模組與 `python_finder` 的名稱（外掛與測試仍從這裡 import） |
| `pip_embed_python.py` | 224 | 找不到 Python 時（Windows）下載 embeddable Python：釘選 SHA-256 驗證 zip 與 pip wheel、拒絕 zip-slip、啟用 `import site`、從 wheel 安裝 pip；下載在呼叫時經 `pip_installer._https_urlopen` |
| `pip_install_workers.py` | 270 | `check_missing_packages`（凍結時查檔案系統，不在背景 import native DLL）與背景 worker：找 Python、檢查套件、安裝後 import（失敗不回報假成功）、`_InstallWorker` 逐套件在 constraints 下 `pip install`，interpreter install 互斥；持有實際 pip 子行程，取消與 stdout 靜默期限（`Timer`）可終止並 reap，finally 關閉管線與計時器；`install_args` 讓呼叫端加上每個套件共用的 pip 參數（Rigora 用 `--no-deps`） |
| `pip_install_dialog.py` | 271 | `InstallDependenciesDialog`：搜尋／下載 Python → 安裝 → import → 成功 callback（callback 失敗可重試），發布 status，關閉時以 WorkerHost 非阻塞 retirement；`install_args` 讓呼叫端加上每個套件共用的 pip 參數（Rigora 用 `--no-deps`） |
| `python_finder.py` | 245 | 找有 pip 的 Python 直譯器：非凍結用 `sys.executable`，凍結時依序查 PATH、registry／安裝資料夾（或 Unix 路徑）、內嵌 Python；`_verify_python` 以 `pip --version` 驗證（Windows 上以 thread error mode 讓載入錯誤直接回傳，不跳錯誤對話框） |
| `pip_constraints.py` | 50 | 外掛相依安裝的 pip 約束（純函式）：所有 OpenCV 發行版鎖在 5 以下（共用同一個 `cv2` 目錄；OpenCV 5 移除了 Haar 分類器），組 `pip install -c` 指令 |
| `model_dir.py` | 50 | 外掛模型目錄的共用解析 |
| `plugin_api.py` | 80 | **外掛 API 版本**（純函式）：`PLUGIN_API_VERSION`（4：`menu_section`）、讀外掛目錄的 `plugin.json`（`min_api_version`，沒有檔案視為 1）、`check_compatible` 對需要較新版本的外掛丟 `IncompatiblePluginError`；docstring 列出每一版新增的主程式介面 |
| `tool_dialog.py` | 139 | **`ToolDialogMixin`**（外掛 API 2）：外掛單次影像工具對話框的共用流程，OK → `_required_packages` 的套件安裝詢問 → `EffectWorker` 跑 `_transform()` → 存 `<stem>_<output_suffix>.png` → toast 結果並在成功時關閉；含 `WorkerHostMixin`。並轉出 `make_slider`、`slider_row`、`output_path`、`show_toast` 給外掛用；shared transform jobs／settings-only retry factory，原生 cross-project constructors 不變 |
| `subprocess_util.py` | 36 | 外掛 worker 呼叫子 Python 的共用 helper |
| `worker_host.py` | 112 | **`WorkerHostMixin`**：QDialog 共用非阻塞拆卸；中斷／斷開輸出，標題取消狀態與 disabled controls，背景退場完成後才完成原始結果；non-Qt adapter 保留同步契約 |
| `worker_retirement.py` | 90 | 獨立 QThread 持有 owner／reparented workers；背景 stop／abort／wait，queued terminal slot 以 wait(0) 確认 TLS exit 後釋放；owner destroyed 保護與 final app-exit drain |

### 6.18 `Imervue/mcp_server/`

把 Imervue 的影像能力以 Model Context Protocol 暴露給 LLM 代理。**完全無 Qt、無選用相依**。

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `server.py` | 200 | MCP 伺服器的對外匯入點：`Tool`／`MCPServer`（工具註冊、`handle_message` 分派、resource／log 推播通知、progress 注入）與 `_METHOD_HANDLERS`（已註冊的 JSON-RPC 方法名稱）；re-export 其餘三個 `server_*` 模組的名稱 |
| `server_methods.py` | 147 | `MethodHandlersMixin`：`initialize`、`ping`、`tools/*`、`prompts/*`、`resources/*`、`completion/complete`、`logging/setLevel` 各方法的 `_on_*` 處理器（驗證 params，以 `_MCPError` 回協定錯誤） |
| `server_jsonrpc.py` | 93 | 協定常數（`PROTOCOL_VERSION`、`SERVER_NAME`…）、JSON-RPC 成功／錯誤信封、`tools/list` 描述、`tools/call` 的 `content` 信封、`_MCPError`、`_required_uri` |
| `server_transport.py` | 116 | stdio 傳輸：`run()` 讀換行分隔的 JSON-RPC、回覆走共用鎖的 `Notifier`，`_force_utf8`，以及監看 resource root 的 watchdog `_start_resource_watcher` |
| `tools.py` | 176 | 工具集的對外門面：re-export 全部 58 個處理器，`_TOOL_DEFINITIONS`（讀取類在前、編輯類在後，即 `tools/list` 順序）與 `register_default_tools` |
| `tools_read.py` | 616 | 22 個讀取／分析類處理器：`list_images`、`read_image_metadata`、`read_xmp_tags`、`extract_gps`、`image_statistics`、`quality_metrics`、`ocr_text`、`find_similar`、`search_images`、`convert_format`、`puppet_inspect`、`puppet_validate`、`puppet_schema`… |
| `tools_edit.py` | 419 | 寫出類處理器的匯入位置（`tool_defs_edit`、`tools.py`、`cli_native` 都從這裡取），re-export 全部 36 個；本身持有浮水印、外框、拼貼、裁切／縮放（`_resize_dims`）／旋轉 |
| `tools_edit_effects.py` | 304 | 20 個色調／色彩／風格化／細節效果處理器（`solarize_image`、`glow_image`、`velvia_image`、`tone_equalizer_image`、`kaleidoscope_image`、`clahe_image`、`local_contrast_image`…） |
| `tools_edit_grading.py` | 196 | 10 個調色／曲線／鏡頭效果處理器（`posterize_image`、`levels_image`、`channel_mixer_image`、`curve_image`、`lens_correction_image`…） |
| `tools_edit_support.py` | 92 | 寫出類處理器共用：`_validated_destination`、`_validated_rgb_triplet`、`_guard_output_pixels`（100 MP 上限）、`_save_image_to`（無 alpha 格式先轉 RGB，經 `replace_atomically` 原子替換輸出，失敗保留既有目的檔）、`_apply_effect_and_save` |
| `tool_support.py` | 77 | 兩組處理器共用：`IMAGE_EXTENSIONS`（即 `formats.RASTER_EXTENSIONS`）、`NO_ALPHA_FORMATS`、`open_upright` / `load_rgba_array`（委派 `shown.open_shown` / `load_shown_rgba`，RAW 經 libraw 顯像；每個工具都在依 EXIF 轉正後的影像上運作，尺寸與座標也以它為準）、`validated_dir`／`validated_file`、`json_safe` |
| `tool_defs_read.py` | 387 | `READ_TOOL_DEFINITIONS`：讀取類工具的名稱、描述、輸入 schema、處理器 |
| `tool_defs_edit.py` | 929 | `EDIT_TOOL_DEFINITIONS`：寫出類工具的同上資料 |
| `tool_schemas.py` | 602 | 每個工具的輸出 schema 與 annotation（有 parity test 強制與 `_TOOL_DEFINITIONS` 對齊） |
| `prompts.py` | 228 | 影像助理的 prompt 範本 |
| `resources.py` | 134 | 把圖片暴露成可讀 MCP resource |
| `progress.py` | 66 | 長時間工具呼叫的進度通知 |
| `notifications.py` | 66 | 同步 stdio 迴圈上的 server-push 通知 |
| `completion.py` | 39 | prompt 參數值建議 |
| `logging.py` | 38 | RFC 5424 嚴重度與 emit 過濾 |

---

### 6.19 `Imervue/native/`

選用的 C++ 核心：只收 Python 寫成逐像素迴圈、或整張圖反覆跑的運算（已向量化、只跑一次的 NumPy 程式本來就在 C 裡跑，搬過來幾乎沒收益）。編譯時關閉浮點收縮（MSVC `/fp:precise`、GCC／Clang `-ffp-contract=off`），讓核心的捨入與 Python 參考實作一致。擴充模組 `Imervue.native._core` 由根目錄 `setup.py`（38 行）在 `IMERVUE_BUILD_NATIVE=1` 時以 C++17 建置，`optional=True`：沒有編譯器也照常安裝。只用 CPython C API 與 buffer protocol，不需要 NumPy 標頭或 binding 函式庫，建置依賴只有已鎖定的 setuptools。

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `__init__.py` | 263 | 包裝層：`available()`、`reset()`（測試用）與每個核心的 wrapper（`flood_fill4`、`label4`、`polygon_mask`、`contours`、`block_features`、`min_vertical_seam`、`diffuse`、`dilate4`、`erode4`，以及 develop 階段的 `channel_gain`、`highlights_shadows`、`whites_blacks`、`vibrance`、`enhance`、`tone_luts`）；負責配置輸出陣列、轉成連續的 1-byte 遮罩或 float64，grow／shrink 以 `np.packbits` 打包成每字 64 像素再交給核心；擴充模組不存在、`IMERVUE_NATIVE=0`、或輸入超出核心處理範圍（非有限座標、空遮罩、非 HxWx4 uint8）時回傳 `None`，呼叫端改跑自己的 Python／NumPy 實作 |
| `_common.hpp` | 185 | 四個原始檔共用：`View`（維度、C 連續、item 大小、可寫入檢查，離開範圍自動 release）、`RowView`（列之間可有間隔的 HxWx4 切片，給筆刷寫入畫布的一塊）、`same_shape`、`require_columns`、`rgba_pair`、`for_each_pixel`，以及把列切成每執行緒一帶的 `parallel_bands`／`parallel_rows`（在釋放 GIL 後呼叫） |
| `_core.cpp` | 692 | 模組本體：4 連通 scanline flood（`flood_fill4`、`label4`）、偶奇規則多邊形掃描填色（`polygon_fill`）、marching squares + 線段串接（`contours`，點以兩倍整數座標比對，結果以 bytes 回傳）、copy-move 區塊均值／標準差（`block_features`）、float32 接縫 DP（`min_vertical_seam`，平手與 NaN 同 `numpy.argmin`）、只更新遮罩像素的擴散修補（`diffuse`）、位元平行的 4 鄰域擴張／侵蝕（`grow_bits`，一次處理 64 像素）；`PyInit__core` 再加入 `_develop.cpp`、`_effects.cpp` 與 `_blend.cpp` 的函式；計算期間釋放 GIL |
| `_develop.cpp` | 348 | Modify develop 前段，每階段一個多執行緒 pass、之間仍是 uint8（與 Python 管線一致）：`channel_gain`（白平衡、曝光）、`highlights_shadows`、`whites_blacks`、`vibrance`，逐步重現 NumPy float32 運算（Python float 先捨入成 float32）；`pil_enhance` 重現 Pillow `ImageEnhance` 的 Brightness／Contrast／Color（Pillow 整數 luma、`Image.blend` 截斷，外插才裁切，factor 0／1 直接複製）；`apply_luts`（色調曲線、色階、色調分離）。輸出只取決於同通道輸入位元組的階段先算 256 項表再查表，結果與逐像素相同 |
| `_effects.cpp` | 701 | develop 後段與筆刷：`lut3d`（三線性內插；NumPy 的 `float32 - int32` 升為 float64，所以內插與混合以 double 計算）、`mask_alpha`（放射／線性／筆刷遮罩 alpha，筆刷只算外接框）、`alpha_blend`、`box_blur`（重現底片顆粒的邊緣填補與 float32 累加）、`add_noise`、`lens_flare`（`expf`，可差 1）、`split_toning`、`channel_mixer`、`threshold`、`gradient_map`、`brush_normal`（整數 alpha-over，透明像素先換成筆刷色） |
| `_blend.cpp` | 198 | 混合模式：`brush_blend`（筆刷 normal 以外的 11 種模式，`blend_modes.blend_rgb` 逐式照抄，透明像素先換成筆刷色，寫入畫布切片）、`layer_blend`（develop 圖層堆疊的 normal／multiply／screen／overlay 與不透明度）；兩者都是 float32，唯一的函式庫呼叫是 IEEE 精確的 `sqrt`，所以逐位元相同 |
| `effects.py` | 165 | `_effects.cpp` 與 `_blend.cpp` 的 wrapper；介面與 `__init__.py` 相同（無法執行時回傳 `None`，筆刷回傳 `False`）；`_BRUSH_MODES` 必須與 `blend_modes.BLEND_MODES` 同順序（`tests/test_native_effects.py` 把關） |

呼叫端先試 native，拿到 `None` 才走原本的程式；原本的程式保留為參考實作，`tests/test_native.py` 逐位元比對兩條路徑（`block_features` 的浮點加總順序與 NumPy 不同，測試圖上結果相同）。外掛（`ai_smart_resize`、`ai_object_remove`）以 `try: from Imervue import native` 與 `getattr` 取用，所以裝在沒有這些核心的舊版 Imervue 上也照常運作。實測（Windows、MSVC 2022、Python 3.14，Python 路徑 → 原生）：4K 全開畫布油漆桶 4.7 s → 46 ms；4K 線稿標記 10.5 s → 52 ms；1080p 選區描摹 4.2 s → 14 ms；4K 套索 600 點 589 ms → 40 ms；1080p copy-move 1.4 s → 140 ms；1080p 一條接縫 6.7 s → 333 ms；1080p 擴散修補 300×200 洞 13.8 s → 215 ms；4K 選區擴大 40 px 490 ms → 42 ms、3 px 37 ms → 11 ms；4K develop 配方（11 個滑桿 + 色調曲線）4–5 s → 225 ms，位元組完全相同（約定容差為每 8-bit 通道 ±1，`tests/test_native_develop.py`）。develop 後段（4K）：3D LUT 7.0 s → 187 ms、三個局部遮罩 6.8 s → 645 ms、分割色調 928 → 71 ms、色版混合器 1016 → 40 ms、色階／漸層對應／臨界值／色調分離約 15–25 倍、鏡頭光暈 936 → 153 ms、底片顆粒約 2 倍（亂數占大半）；水彩筆刷 200 px 一筆 2.8 s → 296 ms；其他 11 種筆刷模式 120 px 一筆 0.43–0.70 s → 0.13–0.19 s；圖層堆疊一層（4K）文字 0.78–0.99 s → 0.10–0.14 s、LUT 圖層 9.3–10.2 s → 0.23–0.29 s、圖片圖層 1.0–1.4 s → 0.41–0.46 s（其餘為 Pillow 解碼與縮放）（`tests/test_native_effects.py`，除鏡頭光暈外逐位元相同）。

### 6.20 `Imervue/video_edit/`

影片編輯分頁（主分頁 3，Paint 之後）。把一段影片切成有順序的片段，套用變速、旋轉、翻轉、縮放、影格率、品質、音量、淡入淡出後用 ffmpeg 一次匯出。純邏輯與 Qt 殼分開：`project.py`、`ffmpeg_command.py`、`preview_plan.py` 不 import Qt。ffmpeg 一律在 QThread 上跑，GUI 執行緒不等子行程。

| 模組 | 行數 | 功用 |
| --- | ---: | --- |
| `__init__.py` | 7 | 套件說明 |
| `project.py` | 256 | 純資料：`Segment`（`[start_ms, end_ms)`，`to_dict`／`from_dict`）、`make_segment`（任一順序、夾在影片長度內、短於 `MIN_SEGMENT_MS` 給 `None`）、`whole_video`、`split_segments`、`move_segment`、`remove_segment`、`duplicate_segment`、`segment_index_at`（重疊時優先選取的片段）、`total_duration_ms`；`VideoExportSettings`（格式 MP4／WebM／GIF／M4A、速度、旋轉、翻轉、高度、影格率、品質、靜音、音量、淡入淡出；`from_dict` 逐欄驗證，布林只收真的 bool），存在 `user_setting_dict["video_edit"]`；時間軸像素換算 `ms_to_x`／`x_to_ms`、`format_time_ms` |
| `file_state.py` | 42 | `file_state` 依讀取或替換需求決定是否跟隨符號連結，取得裝置、檔案識別碼、大小與奈秒修改時間，以不可變的 `FileState` 比對檔案是否被修改或替換。只有檔案不存在才回傳 `None`。 |
| `ffmpeg_command.py` | 540 | 純函式。`parse_probe` 讀取 `ffmpeg -i` 的長度、尺寸與影音軌道。若 `tbr` 高於平均幀率且不超過 120 fps，採用該播放幀率以保留靜止後的動作。`check_exportable` 驗證片段與軌道，`export_command` 要求 FFmpeg 在輸出軌道為空時失敗，`expected_frame_count` 供匯出完成時比對。`_picture_windows` 最多開 4 個畫面輸入，跳過無用區間並保留原始時間。`_FramePlan` 依累計時間、倍速及輸出幀率分配影格，保留起點仍在顯示的畫面。多段畫面用 `concat` 重建連續時間，音訊獨立接合，`aresample` 以 1 毫秒為修正門檻。`apad` 補靜音時若缺時間戳，按樣本數補上。預覽先縮至 854×480 以內，共用輸入的音訊以跳轉位置為基準。支援倍速、旋轉、翻轉、縮放、淡入淡出、音量、MP4／WebM 偶數尺寸與 GIF 調色盤。`progress_fraction` 讀取以微秒計的 `out_time_us` 或 `out_time_ms`。另有 `same_file`、`changes_speed`、`MUXERS` 與 `snapshot_name`。 |
| `workers.py` | 459 | `ProbeWorker` 在背景讀取來源資訊，逾時 30 秒。成功時將來源的 `FileState` 存入 `ProbeResult`。匯出與預覽在編碼前後比對來源，發現變動則回報 `SOURCE_CHANGED` 並保留目標檔。`FfmpegExportWorker` 管理影片與繪畫縮時輸出的 `JobState`、進度及取消，stderr 寫入暫存檔。`ExportWorker` 在確認編碼成功、未取消且可取得的最終影格數符合預期後，才允許 `move_into_place` 安裝輸出。影片與繪畫縮時匯出在選定檔名時記錄目標狀態，編碼前及每次嘗試寫入前都重新比對，若有變動則保留原狀並回報 `TARGET_CHANGED`。部分檔以 `.<name>.<hex>.part` 放在目標旁，避免縮圖牆開啟鎖定。遇到 `PermissionError` 最多嘗試替換 5 次，每次先檢查取消，仍失敗回報 `TARGET_LOCKED`。取消或失敗時清除暫存，短暫鎖定會重試。命令太長（`E2BIG` 或 Windows 206）時用 `-/filter_complex` 讀取暫存檔並重試。`_FfmpegWorker` 在啟動前後檢查取消，`abort` 與 `requestInterruption` 可中斷程序，Windows 使用 `CREATE_NO_WINDOW`，工作執行緒負責回收並發出 `done`。 |
| `timeline_widget.py` | 205 | `TimelineWidget` 快取透明片段圖層，片段、總長、字型、尺寸或像素比例改變時重畫。選取框、標記與播放頭獨立繪製。放不下編號時省略字樣，停留在片段上會顯示編號和起訖時間，優先顯示選取的片段。點擊或拖曳發出 `seek_requested(ms)`，`position_ms()` 回傳播放頭在時間軸的時間 |
| `status_label.py` | 96 | `VideoStatusLabel` 依可用寬度、字型與語言顯示完整路徑、檔名或保留副檔名的簡稱。保留原文供工具提示及螢幕閱讀器使用。記錄儲存影格的進度訊息是否已被取代。`announce_output` 用於匯出影片及影格的通知，成功通知附上結果檔案的位置。 |
| `snapshot_job.py` | 47 | `SnapshotJob` 在按下「儲存畫面」時複製當下的像素、來源和時間碼，在背景編碼並儲存 PNG。關閉分頁或視窗後仍由 `retire_workers` 等候寫入，介面不必等待。 |
| `snapshot.py` | 96 | `save_snapshot` 在影片旁編碼一次 PNG，保留時間碼並依檔案系統限制縮短原檔名。以不覆寫的方式存檔，遇到同名檔案才試下一個編號。 |
| `settings_panel.py` | 190 | `data_combo`／`select_data`（下拉選單共用，縮時對話框也用）、`VideoSettingsPanel`：輸出設定表單，欄位過長時折行，每次修改發出 `changed(VideoExportSettings)`；`preferences()` 保存影片的「移除聲音」選擇。`effective_settings` 讓 M4A 保留音軌並可調整音量，載入設定與變更格式都沿用這項規則。GIF 保持靜音 |
| `cut_lists.py` | 92 | `remember_cut_list` 與 `remembered_cut_list` 在 `video_cut_lists` 保存最近 50 部影片的清單。保存與清除前先核對來源，還原時比對裝置、檔案識別碼、大小和奈秒修改時間。舊清單首次通過大小與秒數比對後補記身分。原檔放回時，重新開啟、切換或關閉會重試儲存未寫入的修改。 |
| `time_dialog.py` | 110 | `GoToTimeDialog` 共用修剪的時間格式解析，檢查範圍與焦點來源。時間軸選單與快捷鍵共用 `ask_time` |
| `shortcuts.py` | 65 | `workspace_shortcuts` 設定編輯和播放按鍵。`install_time_action` 將 Ctrl+G 綁在對應編輯區與預覽時間軸的右鍵選單，停用長按重複 |
| `trim_dialog.py` | 99 | `TrimDialog`：雙擊或按 T 修剪選取的片段。`parse_time_ms` 以整數解析秒數或時間碼，也能帶入現有入點與出點，依影片長度及最短片段長度驗證 |
| `preview_plan.py` | 92 | `output_timeline` 累計片段長度後才依倍速取整，`preview_plan` 把成片時間映射回原片範圍，保留片段順序與重複區段。可預覽完整剪輯或指定位置附近 30 秒，碰到淡入淡出會延伸到片頭或片尾。GIF 用靜音 MP4 模擬影格率，M4A 僅含聲音 |
| `preview_dialog.py` | 352 | `EditPreviewDialog` 以獨立播放器試播剪輯（空白鍵長按只切換一次，Ctrl+G 以輸出時間定位，可重建範圍外的預覽），可跳至接點前 2 秒或片尾前 5 秒。接點選單依畫面高度分組，展開時才建立下一層。拖曳時只處理最後的位置，已產生的區間可直接定位。來源改變或無法取得時提示重新開啟。預覽與匯出若缺少片段資料，會提示調整起點或長度，工具提示保留原始錯誤。`_PreviewWorker` 共用匯出流程，關閉時由對話框或取消工作的背景執行緒清除暫存檔 |
| `segment_history.py` | 53 | `SegmentHistory`：剪輯清單的 undo／redo（最多 100 個 `CutListState`，包含片段、是否為初始清單與選取列，重複不記，新編輯清掉 redo） |
| `workspace.py` | 982 | `VideoEditWorkspace`（沒有影片時以 `WorkspaceWelcome` 卡片提供開啟方式；`export_progress` 訊號；匯出完成以視窗 toast 告知並附「在資料夾中顯示」；Ctrl+Z／Ctrl+Y 復原剪輯清單；有編輯時，開啟另一支影片或重新載入已變更的同名影片都會先詢問；拒絕匯出到正在編輯的原始影片：它也開在預覽裡，Windows 不能覆蓋）：預覽（嵌入 `VideoPlayerOverlay`）、時間軸、操作鈕（`_ActionRow` 依內容寬度換行，開啟／使用檢視器的影片／存畫面；入點／出點／加入／分割）、片段清單（原位修剪、複製到下一列、上下移、移除、整段影片），取消反白即停用片段操作，右欄依控制項最小寬度調整、輸出設定、固定匯出區（預覽剪輯、匯出、進度、取消、在資料夾中顯示），取得媒體資訊前與匯出中共用按鈕與快捷鍵的編輯限制；第一個加入的入點–出點取代預設的整段影片，之後累加；快捷鍵 Space、I、O、A、S、T、D、P、Delete、Ctrl+G（輸入原片時間）、←／→（一格）、Shift+←／→（5 秒），`WidgetWithChildrenShortcut`，僅方向鍵與 Shift+方向鍵可長按連續移動；切換影片或 `shutdown` 時中止舊工作，僅接受目前工作發出的結果和進度，`retire_workers` 在背景等候尚未退出的執行緒 |

## 7. `plugins/` 外掛實作

**外掛 vs 主程式的判準不是「AI 功能就進外掛」，而是相依表面：**

進外掛的條件（任一成立）：① 需要重量級 / 選用執行期相依（rembg、onnxruntime、torch、opencv、大模型權重）；
② 需要失敗隔離（ML / GPU / CUDA 崩潰不該拖垮檢視器）；③ 需要獨立發版節奏。

留在主程式：跑在預設相依集、失敗最多壞一張圖、屬於日常瀏覽 / 顯影流程。例外：AI 放大（`gui/ai_upscale_dialog.py`）與 CLIP 語意搜尋 / Auto-Tag（`library/clip_onnx.py`）在主程式裡，首次使用才經 `ensure_dependencies` 安裝 onnxruntime，模型依固定 revision 下載。

| 外掛 | 檔案/行數 | 功用 | 重量級相依 |
| --- | --- | --- | --- |
| `safety_review` | 27 / 5,497 | NSFW 偵測與馬賽克（預設動畫模式，僅生殖器與肛門，**絕不處理乳頭/胸部**）。動畫生殖器由 `deepghs/anime_censor_detection`（YOLOv8s，釘選 revision）偵測、肛門由 `krau/anime-body-part-yolo26m`（區分臀部與肛門，釘選 revision）精準定位，EraX 僅用於選用場景或離線後備；自訂 `.pt` 支援原生 YOLO-seg 遮罩（`r.masks`），FastSAM 精確模式合併框內包含段落並於過滿時退回內縮橢圓（0.88）；鄰近交合橋接僅補狹窄接縫且偵測框支援負值內縮。含手動編輯器、YOLO 資料集匯出、fine-tune 腳本；對話框以 `_dialogs.py` 為對外匯入位置（擁有 Scan All 介面），其餘拆到 `_dialogs_common.py`（`_ensure_deps` 依賴閘門、時間／摘要格式、檢視器重載、`_WorkerHostMixin` 收尾）、`_dialogs_widgets.py`（模式／樣式／範圍／類別設定列與 `_SettingsDialogBase`）、`_dialogs_scan_run.py`（Scan All 鎖定、建 worker、進度與摘要 mixin）、`_dialogs_single.py`／`_dialogs_batch.py`（單張／批次對話框）；手動編輯器 `_manual_dialog.py`（對話框與 `_DetectWorker`）另拆 `_manual_dialog_canvas.py`（畫布狀態與繪製）、`_manual_dialog_input.py`（滑鼠／鍵盤編輯 mixin）、`_manual_dialog_actions.py`（資料集資料夾、YOLO 匯出與套用 mixin）；打碼幾何與繪製集中在 `_censor_core.py`，App 內偵測與凍結環境的 `_runner.py`（以同層檔案載入）共用；`_runner.py` 的 argv 解析在 `_runner_args.py`、批次逐張記帳（輸出路徑、形狀重試/降級、失敗資料夾與 `censor_failed.log`）在 `_runner_batch.py`，同樣以同層檔案載入並由 `_runner` 再匯出；`_workers.py` 留 App 內 `_SingleWorker` / `_BatchWorker` 並再匯出全部 worker 名稱，輸出/失敗路徑在 `_workers_paths.py`，凍結環境的子行程 worker（固定 argv、無 shell，讀 stdout 協定）在 `_workers_subprocess.py`；NudeNet 偵測器一律包成 `_AnyPathDetector`（先 `np.fromfile` + `cv2.imdecode` 解碼再交給它，Windows 上路徑含非 ASCII 字元也讀得到）；存檔一律走 `_censor_core._save_as`（`.tmp` + `os.replace`，覆寫原檔模式失敗也不毀原圖） | nudenet, ultralytics, huggingface_hub |
| `spanish_translation` | 3 / 2,442 | 西班牙文語言外掛，透過 `register_languages()` 註冊。涵蓋照片清單、檔案重新定位、載入問題、監看資料夾與預設集管理。 | — |
| `pet_integrations` | 9 / 1,736 | 桌面寵物整合（OBS 事件、Twitch 聊天關鍵字〔`=hi` 整則、`!dance*` 開頭、`/re/` 正規式，經主程式 `desktop_pet.command_parser`〕、本機 webhook `127.0.0.1:9876/trigger`、Windows 通知），也是寵物外掛的範例：`on_pet_created` 把四個 `IntegrationController` 交給寵物（`add_integration`）並恢復存成開啟的；外掛選單的核取項目（缺套件先 `ensure_dependencies`）與設定對話框；卸載時 `remove_integration` | obs-websocket-py、winrt（首次使用時安裝） |
| `anime_cull` | 10 / 2,093 | 三段式 AI 動畫挑圖外掛（加入共享「AI 工具」子選單與右鍵選單）：第一層以 `krau/anime-body-part-yolo26m`（釘選 revision）快速過濾人數超標／不足、多手／多腳、單臉多眼、單人重疊雙臉（雙人接吻不誤殺）與選用缺頭檢查（`_rules.py` 純規則、`_engine.py` 推論與安全動作）；中層預設啟用 WD14 動漫標籤審查（`_wd14_tagger.py`，`SmilingWolf/wd-swinv2-tagger-v3` ONNX、釘選 revision、CPU 0 VRAM）高精度挑除乳交／口交／手交配斷面圖、無性愛特寫配斷面圖、斷面圖與受精圖混在同一張、多餘尾巴（不誤判獸耳與雙馬尾）及人數標籤超標；第二層可選連地端 Ollama／LM Studio OpenAI 相容 VL（`_vl_client.py`，loopback HTTP／遠端 HTTPS 守衛、EXIF 轉正縮圖、8 GB 顯存友善的 `huihui_ai/qwen3.5-abliterated:4b`／`huihui_ai/qwen3-vl-abliterated:4b-instruct` 預設、`think: false` 與保守 `min_confidence=0.80` 門檻防誤殺）抓怪姿勢、肢體缺失、異常背景、多餘／斷裂尾巴、手部扭曲畸形，以及純／超大斷面圖；僅標記 Reject 或複製／移動至 `_cull_rejected` 並寫出 `cull_report.json`/`.txt`，絕不直接刪原檔（`_worker.py`、`_dialog.py`、`_translations.py`） | ultralytics, onnxruntime, huggingface_hub, httpx |
| `ai_background_remover` | 5 / 1,004 | rembg (U²-Net) 去背，單張 + 批次，凍結環境走子行程（`_rembg_runner.py`，stdout `PROGRESS:` / `OK:` / `BATCH_OK:` / `ERROR:` 協定；成功與失敗路徑均以 `finally` 回收子行程）。`ai_background_remover.py` 是外掛本體（選單 / 右鍵 hook、凍結環境偵測、`ensure_dependencies`）並 re-export 其餘名稱；`ai_background_remover_workers.py` 擁有 runner / `models/` 路徑與 `U2NET_HOME`，放子行程與行程內兩組 worker；`ai_background_remover_dialogs.py` 是單張 / 批次對話框與模型清單 | rembg, onnxruntime |
| `ai_object_remove` | 4 / 842 | 點選物件 → 洪水填色遮罩（主程式有 `Imervue.native` 時走 `flood_fill4`）→ 擴散修補；另有 SAM ONNX point-prompt 路徑 | onnxruntime (SAM) |
| `object_splitter` | 4 / 704 | 去背 + 連通元件（`_components.py`，scipy 為主、BFS 後備，外掛與 `_runner.py` 共用）→ 每個物件存成透明 PNG | rembg |
| `gpu_develop` | 7 / 691 | 可選 API-3 wgpu batch provider；只選 discrete GPU，Vulkan/D3D12/Metal policy、bounded buffer slices、whole-image contrast two-pass、GPU table/mixed math 與 CPU remainder。threshold/posterize enabled 時整個 recipe CPU reference，避免 1-byte rounding 經 discontinuity 放大。新匯出 dialog 預設 CPU；GPU explicit opt-in，normal mixed recipes approximation 非 byte exact，裝置／runtime 失敗 CPU fallback。actual fixed 640k/24MP/60MP reports 見 docs/performance/gpu-develop-20261007.md；無模型權重、不是 HDR/wide-gamut editor | wgpu（首次使用時安裝） |
| `video_source` | 3 / 616 | 瀏覽影片並抽出靜幀 | imageio-ffmpeg |
| `cloud_share` | 3 / 486 | 上傳到 WebDAV / Imgur（HTTPS-only 守衛）；uploaders.py 將 WebDAV 檔名編為單一路徑片段，保留 base query／fragment；僅在使用者按下上傳時執行 | — |
| `ai_motion_deblur` | 3 / 480 | Wiener 反捲積 + 選用 ONNX | onnxruntime |
| `ai_portrait_relight` | 3 / 464 | 啟發式 Lambert 打光 + 選用 ONNX | onnxruntime |
| `ai_smart_resize` | 3 / 463 | Seam carving 內容感知縮放；接縫搜尋在主程式有 `Imervue.native` 時走 `min_vertical_seam`，刪除／插入接縫以 NumPy 向量化 | — (重運算) |
| `npr_filters` | 3 / 428 | 鉛筆 / 油畫 / 水彩 / 線稿 | opencv-python |
| `ai_colorize` | 3 / 406 | 黑白上色：啟發式調色盤 + ONNX | onnxruntime |
| `ai_denoise` | 3 / 366 | 雙邊濾波（純 NumPy）或 ONNX 神經降噪 | onnxruntime |
| `ai_style_transfer` | 3 / 309 | ONNX 快速神經風格轉換，自動探索 `models/*.onnx` | onnxruntime |
| `portrait_mode` | 3 / 307 | rembg 主體遮罩 + 背景模糊（假淺景深） | rembg |
| `png_to_icon` | 2 / 195 | PNG → 多尺寸 `.ico` + `.png`（純函式 `write_icon_set`，測試 `tests/test_png_to_icon.py`） | — (Pillow 為預設相依) |
| `ai_outpaint` | 3 / 192 | 擴張畫布 + 擴散填補邊界 | — |

上表的 `ai_colorize`、`ai_denoise`、`ai_motion_deblur`、`ai_portrait_relight`、`ai_smart_resize`、`ai_style_transfer`、`npr_filters`、`portrait_mode`、`ai_outpaint` 這 9 個單圖工具都以主程式的 `ToolDialogMixin` 建對話框（只留 `_transform()` / `_required_packages()` 與 toast 鍵），`ai_object_remove`、`cloud_share` 用它的 `show_toast` / `output_path`；這 11 個都帶 `plugin.json`（`{"min_api_version": 2}`）；`gpu_develop` 使用 API 3 的 provider-specific unregister，manifest 為 `min_api_version: 3`。

**發佈規則（硬性要求）**：`/plugins/` 在本 repo 是 gitignored（新檔要 `git add -f`），
且外掛透過另一個公開 repo `D:\Codes\Imervue_Plugins`（remote `Jeffrey-Plugin-Repos/Imervue_Plugins`）
發給使用者。下載器讀的是 **`main` 分支**，且只抓外掛目錄下的**扁平檔案**（`models/` 之類子目錄不會下載）。

---

## 8. `tests/` 測試體系

1,055 個 Python 檔、208,976 行。`pyproject.toml` 定義三個互斥層級 marker：

| 層級 | 定義 | 判定方式 |
| --- | --- | --- |
| `fast` | 不建 Qt widget、不跨子系統 | 預設 |
| `gui` | 建立或操作 Qt widget | fixture 用到 `qapp`/`qtbot`，或原始碼含 `PySide6.QtWidgets` |
| `integration` | 跨多個子系統或完整流程 | 檔名含 `integration` / `_full` 結尾 |

`conftest.py` 在 collection 期自動分類並依 `--test-layer` 取捨，同時把 `plugins/` 注入 `sys.path`
（鏡像執行期 `plugin_manager` 的行為），讓測試能 `from ai_denoise.denoise import …`。

**共用 fixture**：`qapp`、`tmp_path`、`sample_*_array`、`image_folder`、`pump_until`（等候排隊中的 Qt 訊號）、
`fake_clipboard`（行程內剪貼簿），以及 autouse 的 `_isolate_user_settings`（把設定路徑導開，測試絕不寫真的
`user_setting.json`）、`os_trash`（以行程內假回收筒取代 `send2trash`，測試絕不碰系統資源回收筒）和 `_restore_app_appearance`（還原測試改過的 QApplication 字型與樣式表，避免同一 xdist worker 後續檔案的元件尺寸被改變）。

Windows 的 `offscreen` 平台不會自動列出系統字型；`qapp` 在字型資料庫為空時載入系統的 Segoe UI 與 Courier New，並沿用原字級把預設字型設為 Segoe UI，讓頁碼、沿選取範圍文字、字型預覽與介面縮放測試使用真實字形。字型預覽測試切換到資料庫內另一個字型，不假設某個字型在所有作業系統都有安裝。

**輔助模組**：`_qt_skip.py`（GL widget 的 CI skip marker）、`_instant_worker.py`、`_toast_spy.py`、`_app_appearance.py`（`app_appearance_restored`：字型與樣式表還原 context manager）。

**CI 的行程結束碼**：`CI=true` 時 `conftest.py` 為了避開 Qt teardown 的 access violation 會提前結束行程，結束碼一律是
pytest 回報的那一個。`pytest_sessionfinish` 把它記在該次執行的 `config.stash`；全過（0）時 `pytest_unconfigure` 在印完
摘要後直接 `TerminateProcess`，其餘由 `pytest_configure` 註冊的 `atexit` 以該結束碼 `os._exit`。session 沒跑完就沒有
結束碼可帶（例如選項打錯），兩層都不介入，行程照 pytest 自己的結束碼結束。pytest 是以 `tests.conftest` 載入這個檔，
測試要用它一律寫 `from tests import conftest` 或 `from tests.conftest import …`；裸的 `import conftest` 會把同一個檔
再執行一份。`tests/test_conftest_exit_status.py` 以子行程實跑三種結束碼（有失敗、全過、選項錯誤），並掃描 `tests/`
不得出現裸 import。
子程序同時將 rootdir 與 confcutdir 設為自己的測試目錄，保留專案設定與 fixture 插件；
跨磁碟的單檔 probe 不再掃描系統暫存目錄的相鄰路徑。消失目錄的回歸測試驗證隔離邊界。

本次完整審核回歸：`test_full_review_boundaries.py`（MCP 原子輸出／像素上限、maintenance、session、frozen 平台）、`test_full_review_runtime.py`（真實 pip 子行程、profile 同步競爭、跨程序搬移、無 hardlink 退路、WebDAV）、`test_full_review_ui_failures.py`（Paint 寫入失敗與壞文件、gallery URL）、`test_review_puppet_fixes.py`（輸出名稱、recorder、VTS、teardown）、`test_frozen_startup_probe.py`（probe 拒絕非 frozen 與預選平台）。既有 `test_file_transfer.py` 配合新的搬移呼叫更新；`test_auto_tag_dialog.py`、`test_reject_gap_dialogs.py`、`test_main_window_close.py`、`test_pet_shutdown.py` 與 `test_puppet_input_engine_viseme.py` 涵蓋取消與生命週期。

### Qt / OpenGL 在無頭 CI 上的硬規則

GitHub Actions Windows runner 在同一個 pytest session 建太多 `QOpenGLWidget` 會
`Windows fatal exception: access violation`（offscreen GL surface pool 有限，溢出會毀壞行程記憶體）。

因此**每個會建構 `PetWindow` / `PuppetCanvas` / `PuppetWorkspace` 或任何 `QOpenGLWidget` 子類的測試檔**
都必須在模組頂端加：

```python
from _qt_skip import pytestmark  # noqa: E402,F401
```

驗證：`CI=true py -m pytest <file> -q` — 檔內每個測試都必須是 `s`。

`.github/workflows/test.yml` 的獨立 `real-gl` job 在 Ubuntu 24.04／Mesa software GL／Xvfb 使用 `CI=false`、`QT_QPA_PLATFORM=xcb`，不改 Windows guard。實際 shader／FBO／像素與 GL handles 驗證、完整工作區切頁／多文件復原／異常與 multiwindow close 選取十個案例，全部在同一行程執行（涵蓋拆掉一個視窗後再建下一個；`vram_detect` 的堆積溢位就是這樣抓到的）；JUnit 報告（可多份）合計必須至少十個通過、零 skipped／failed／error 且有 actual renderer property。`scripts/verify_gl_report.py` 拒絕未執行／只有 skip 的假成功，artifact 保留七天；此 job 也是 dev 發佈必要條件。GL CI 是實際 API correctness，不是硬體 GPU throughput。詳見 `docs/testing-real-gl.md`。

一般 suite 的 `test_autosave_crash_integration.py` 以 fresh child／isolated profile 實跑兩份背景 autosave，再於第三份 bundle 與 metadata commit 之間 os._exit(23)；新的復原子程序只還原兩份 coherent versions 到 dirty tabs、忽略 orphan 且不可重複復原。`test_workspace_lifecycle_gl.py` 的 five cases 在實際 windows／workers 驗證切頁、Undo／Redo／mask、關閉取消、寫入中關閉、磁碟滿／permission、damaged image handoff、多視窗 GL release；所有 GL 模組仍保留 shared skip marker。

---

## 9. 建置、封裝與 CI

| 項目 | 檔案 | 說明 |
| --- | --- | --- |
| 封裝版影片播放檢查 | `.github/workflows/exe-video.yml`、`scripts/check_exe_video.py`（77 行）、`scripts/exe_video_probe.py`（91 行）、`tests/test_check_exe_video.py` | 下載最新發佈的 Windows 壓縮檔，把 probe 放進它的 `plugins/`，在程式內用影片編輯頁的播放器播一段測試影片，確認有不同的畫面、播放位置前進、解碼出的聲音不是靜音；發佈後、手動或改到這些檔案時執行，不發佈任何東西 |
| Frozen 啟動 probe | `.github/workflows/frozen-startup.yml`、`scripts/frozen_startup_probe.py`（58 行） | PyInstaller 將未改寫的入口檔封裝為 data；驗證入口 SHA-256、native GL backend／GL entry point，且不得載入 Qt。PR／手動 Linux、macOS matrix 保留 JSON 與 build log。2026-10-28 原生 Windows、Linux、macOS probes 均通過，後兩者以 CI run 40690538119 產物核對入口 hash 與 native backend。只驗證 frozen import，未建立 GUI／GL context |
| PyInstaller | `Imervue.spec` / `Imervue_mac.spec` | Windows / macOS spec |
| Nuitka | `build_nuitka/`、`nuitka.md` | 需在 import OpenGL 前關掉 `USE_ACCELERATE` |
| auto-py-to-exe | `packaging/auto_py_to_exe_config.json` | |
| AppImage | `packaging/build_appimage.sh` | Linux |
| 跨平台說明 | `packaging/CROSS_PLATFORM.md` | |
| CI | `.github/workflows/test.yml`、`release.yml` | release.yml 釘死所有相依且 wheels-only；**Nuitka 只有 sdist，必須維持 `--no-binary` 豁免**。持有 PyPI token 的兩個 job（`release.yml` 的 `release`、`test.yml` 的 `publish-dev`）只安裝雜湊鎖定的 `.github/requirements/publish.txt`（`build`、`twine`、`setuptools`，由同目錄的 `publish.in` 產生，指令寫在 `publish.in` 開頭），並以 `python -m build --no-isolation` 建置，所以建置後端也是鎖定的那一版；這兩個 job 出現其他 `pip install`、隔離建置，或 `build-system.requires` 的下限高於鎖定版本時，`tests/test_workflow_actions.py` 會失敗 |
| dev 頻道發佈 | `test.yml` 的 `dev-version`／`native-wheels`／`publish-dev` job、`scripts/dev_release.py`、`dev.toml` | 推到 `dev` 時 `dev-version` 以 `dev_release.py prepare` 從 `dev.toml` 寫出帶新版號的 `pyproject.toml`（artifact `dev-pyproject`），`native-wheels` 以它建平台 wheel；`lint`／`docs`／`fast`／`extended`／`real-gl` 全過後 `publish-dev` 建 sdist 與純 Python wheel、加入平台 wheel、`native_wheels.py verify` 後上傳；只在該 commit 仍是 `dev` 頂端、且純 Python wheel 與 PyPI 上最新一版不同（或最新一版沒有平台 wheel）時才上傳。版號由 `dev_release.py` 取 PyPI 最新版加一個 patch（`dev.toml` 的版號只是下限），不回寫 repo。建置工具與 release.yml 相同：兩邊都只安裝 `.github/requirements/publish.txt`，並以 `python -m build --no-isolation` 建置（`tests/test_dev_release.py` 把關）；`dev.toml` 與 `pyproject.toml` 出貨內容一致由 `tests/test_packaging_metadata.py` 把關 |
| 實際 GL regression | `scripts/verify_gl_report.py`、`tests/test_workspace_lifecycle_gl.py`、`tests/test_tile_textures_gl.py` | 獨立 Linux／Mesa／Xvfb job；先 ldd 檢查 XCB／GLX runtime，uncaptured Qt diagnostics，再 no-skip／case count／renderer evidence gate；像素、貼圖容量／zoom／handles 與跨工作區／多文件／異常／多視窗行為；正常 Windows headless jobs 仍 skip GL construction |
| 正式程式碼複雜度盤點 | `scripts/complexity_inventory.py`（323 行）、`tests/test_complexity_inventory.py` | 依檔名分頁取得 Codacy 指定分支的完整分析，前後核對提交；逐一比對 Imervue 與 plugins 的來源雜湊。超標、缺漏、來源變更、讀取失敗均不可算通過；基準與執行規則記於 `docs/quality/`，不調高門檻或新增排除 |
| 介紹影片與截圖 | `scripts/make_intro.py`（345 行）、`intro_stage.py`（430 行）、`intro_scenes.py`（429 行）、`intro_photos.py`（317 行）、`tests/test_make_intro.py` | 從程式本身重拍 `Description/`：每種語言一個子程序，暫存設定檔與繪出來的風景照，視窗不顯示在桌面；`intro_stage` 是攝影機（抓視窗時略過已釋放的對話框、推軌、游標、按鍵標示、寫入 ffmpeg），`intro_scenes` 是各場景，`make_intro` 管語言字詞、排程與動態圖。介面改版後執行 `py scripts/make_intro.py --pictures` |
| 開發效能基準 | `scripts/performance_benchmark.py`（466 行）、`performance_support.py`（187 行）、`performance_gl.py`（88 行）、`performance_ram.py`（107 行）、`performance_autosave.py`（101 行）、`performance_workers.py`（141 行）、`library_concurrency_benchmark.py`（85 行）、`gpu_develop_benchmark.py`（176 行） | 新子程序／隔離 profile、固定合成資料、RSS／原始樣本／真實 GL 像素；Modify 分別記錄 UI 請求、低解析／完整結果、CPU 與 heartbeat，來源雜湊辨識未提交工作樹。Paint 額外記錄同筆畫提交後的 retained history bytes 與明確 damage hints。背景 autosave 分開記錄 UI enqueue、worker materialize／compress-write、request-to-recorded、heartbeat 與 RSS。worker 工具以真實 QDialog／QThread 驗證不可中斷與 blocking stop 下 UI／actual retirement／heartbeat。RAM 工具以提供的 RAW／raster 跑兩個真實 decoder、保留結果、actual bytes／ticket peak／RSS 與 admission refusal，fresh profile 隔離使用者資料。只限 checkout，不進產品 CLI；`docs/performance/` 保存基準／門檻，測試涵蓋擁有權、報告、子程序／GL 與換行無關雜湊 |
| 原生 C++ 核心 | `setup.py`、`Imervue/native/*.cpp`／`_common.hpp`、`MANIFEST.in`、`.github/workflows/native-wheels.yml`、`scripts/native_wheels.py`（195 行） | `IMERVUE_BUILD_NATIVE=1` 時以 `optional` 擴充模組建置（沒有編譯器仍可安裝，退回 NumPy），`require` 時建置失敗即報錯；未設定則是純 Python wheel。`test.yml` 的 `fast`／`extended` 以 `require` 就地建置並 import 確認。`native-wheels.yml`（reusable，不碰 PyPI token）以 cibuildwheel 4 建 16 個平台 wheel：CPython 3.11–3.14 × Windows x64、Linux x86_64 manylinux、macOS arm64／x86_64（x86_64 在 arm64 runner 交叉編譯，之後 `intel-mac` job 在 `macos-15-intel` 上對每個 Python 以 `native_wheels.py load` 載入並執行兩個核心）；工具來自雜湊鎖定的 `native-wheels.txt`，每個 build 環境以 `--no-isolation` 使用 `native-build.txt` 的 setuptools（與 `publish.txt` 同版，`tests/test_native_wheels.py` 把關）；Windows wheel 由 delvewheel 修復，把 `msvcp140.dll` 換名收進 `imervue.libs` 並在 `Imervue/__init__.py` 加 DLL 路徑（Python 不附 C++ runtime；2026-12-04 在沒有 VC++ redistributable 的機器上驗證過安裝後可用）。`native_wheels.py check` 確認每個 wheel 都含 `_core` 並直接從 wheel 載入本機那一個、以 memoryview 呼叫 `label4`／`flood_fill4`；`verify` 在上傳前要求一個 sdist、一個 `py3-none-any` 與 16 個平台 wheel、版本一致。pull request 也會建 wheel，讓 Linux／macOS 的編譯錯誤在合併到 `main`（會先推 tag）之前出現 |
| PyPI 套件內容 | `pyproject.toml`、`dev.toml` 的 `[tool.setuptools.packages] find`，`MANIFEST.in` | 兩個 wheel 都只裝一個頂層套件 `Imervue`：`find` 的 `include = ["Imervue", "Imervue.*"]` 把套件探索限制在它底下，否則有 `__init__.py` 的 `tests/` 會被裝成頂層 `tests` 套件。sdist 也不帶測試（`MANIFEST.in` 最後一行的 `prune tests`；少了它 setuptools 會自動把 `tests/test_*.py` 收進 sdist），測試只從 repo 的 checkout 執行。`namespaces = false` 會丟掉沒有 `__init__.py` 的目錄。三件事都由 `tests/test_packaging_metadata.py` 把關 |
| 文件 | `docs/`（Sphinx，10 語言）+ `README.md` 與 `README/`（9 語言） | `README.md` 與 `docs/en` 是正規來源：README 是入口頁（安裝、第一次使用、CLI／MCP／鉤子一覽），逐項說明只寫在手冊；介紹影片與截圖在 `Description/`（`Video/intro_<語言>.mp4`、`Images/intro_<語言>.webp` 動態圖、`Images/<語言>/*.webp`，影片與截圖有 en／zh-tw／zh-cn／ja／ko 五種，其餘語言的文件用英文版；`README.md` 以 `dev` 的完整網址引用：PyPI 頁面需要完整網址，而 `main` 要到下次發佈才有新圖；翻譯版用相對路徑；`docs/conf.py` 把影片複製到手冊的 `_static`；`tests/test_docs_pictures.py` 檢查引用的檔案都在、`Description/` 裡沒有多餘的），`docs/_static/manual.css` 讓表格文字換行。法、德、西、葡、俄文手冊的選單與按鈕名稱用英文（介面沒有這些語言，西班牙文是外掛），中日韓用介面實際顯示的名稱；CI 以 `sphinx -W` 建置，警告即失敗。翻譯檔裡行內標記緊鄰中日韓文字時，要在標記與文字之間加 `\ `（跳脫空白），CJK 標題底線要以顯示寬度（全形算 2）計 |

### 品質閘（專案規範的 Definition of Done）

任何行為變更提交前必須全過：

```bash
py -m pytest tests/                        # 單元測試（新程式必須有新測試）
py -m ruff check .                         # 無新錯誤（含 plugins/：respect-gitignore = false）
py -m bandit -c pyproject.toml -r Imervue/ plugins/  # 必須 "No issues identified"（-c 不可省）
```

外加：commit message 不得含任何 AI 工具 / 模型名稱，不得有 `Co-Authored-By`。

**ruff 設定重點**：line-length 100，啟用 `E/F/W/B/SIM/UP/PL/S/C90/N`，
`mccabe.max-complexity = 15`（工作區規則的上限，專案只能更嚴不能放寬）。
Qt override 的 camelCase（N802/N803/N806/N815）與品牌名 `Imervue`（N999）已豁免。

**外部儀表板**：Codacy（`app.codacy.com/gh/JeffreyChen-s-Utils/Imervue`）與
SonarCloud（`JeffreyChen-s-Utils_Imervue`）。

---

## 10. 跨切面模式（重要）

這些模式反覆出現在全樹，改動時務必沿用而非另起爐灶。

### 10.1 Pure logic / Qt shell 二分

單圖工具的標準形狀：`Imervue/image/<feature>.py`（純 NumPy）+ `Imervue/gui/<feature>_dialog.py`（Qt 外殼）
+ `Imervue/menu/extra_tools_open_*.py` 的一個 `_open_<feature>()`，再由 `extra_tools_menu.py` 掛上選單項目。

### 10.2 `_apply_save.py` 骨架

約 30 個「載入當前圖 → 套用 → 另存副本」對話框共用 `gui/_apply_save.py` 的 `EffectWorker(QThread)`。
新增同型工具時直接接上，不要再手寫 worker。
外掛的同型對話框改繼承 `plugin/tool_dialog.py` 的 `ToolDialogMixin`（9 個影像外掛），只寫 `_transform()` 與 toast 鍵；用到它的外掛要在 `plugin.json` 宣告外掛 API 2（`plugin/plugin_api.py`，`tests/test_plugin_api.py` 檢查）。

### 10.3 `WorkerHostMixin`

`Imervue/plugin/worker_host.py`。凡是擁有背景 `QThread` 的 `QDialog` 都繼承它，
解決關閉對話框時 `QThread destroyed while still running` 的當機。它覆寫 `done()`（`accept()`、`reject()` 都走到這裡）與 `closeEvent`；UI 只要求中斷、斷開 worker 輸出、暫停 controls 並更新標題，立即返回。`worker_retirement.py` 持有宿主並將 worker reparent 到獨立 retirement QThread，在背景呼叫 stop／abort 與 wait。所有 worker 確實退出後，以 queued signal 完成第一個 dialog result；晚到的 accept 不可覆寫 cancel，關閉事件在等待中 ignore。宿主提前 destroyed 仍保留執行緒，不再觸碰 UI。retirement 自身 finished 之後也以 wait(0) 檢查 TLS 退場，不在 UI join。**不要手寫 `closeEvent` / `accept` 拆卸邏輯。**

取消 hooks 必須只操作 thread-safe flags／子程序，不能操作 GUI；現有 bundled consumers 的 hooks 符合此契約。`_apply_save.finalize_worker` 對共享工具的 custom done 也使用 passive retirement（不取消成功輸出），避免 result signal 早於 run／TLS 結束時 UI 等待。non-Qt adapters 保留同步 duck-typed teardown。最終 application event-loop exit 才 drain 尚未退出的 retirement threads，這個終止等待不在可繼續操作的 dialog-cancel 延遲門檻內。

### 10.4 Collaborator 拆解

`GPUImageView`、`PetWindow`、`PaintWorkspace` 都遵循同一手法：Qt 類別只留事件覆寫與生命週期，
行為搬進具名 collaborator（`InputController`、`OverlayPainter`、`PetInteraction`、`ToolDispatcher`…），
再把其中的數學抽成純函式模組讓它可被無 GL 測試。

### 10.5 `settle_poll` / `singleShot(0)` 陷阱

`singleShot(0)` 的重試鏈跨不過作業系統的視窗變更（換螢幕、還原幾何）。
正解是 `gui/settle_poll.py` 的 `poll_settle`：有界地重跑佈局步驟直到穩定。
新增類似邏輯時必須同時檢查所有呼叫端。
能交給 Qt 佈局的就不要自己算：Modify 分頁原本用 `QSplitter.setSizes` 加 `poll_settle` 維持中央畫布寬度，
改成巢狀 `QMainWindow` 的 dock 之後中央 widget 的寬度由佈局決定，那條重算鏈整個移除。

延遲呼叫一律走 `system/qt_timers.call_later(ms, owner, fn)`，不寫 `QTimer.singleShot(ms, lambda: …)` 或 `QTimer.singleShot(ms, obj.method)`：
lambda 與綁定方法都不會隨物件刪除而取消（PySide6 6.11 實測：Python 方法與 `widget.update` 這類 C++ 槽都照樣執行），只有帶 context 的多載
會被 Qt 自動取消。`tests/test_qt_timers.py` 會拒絕 bare-lambda `singleShot`，以及主程式裡的 `singleShot(ms, obj.method)`（外掛要能在沒有 `call_later` 的舊版上執行，保留原寫法）。

### 10.6 批次刪除必須走 `trash_ops`

`send2trash` 每次呼叫固定成本 ~0.27s，一次送整份清單則約 0.016s/檔。
所有刪除路徑（單檔、多選、樹狀刪除）都必須匯進 `Imervue/system/trash_ops.py` 的背景批次，
**禁止 per-file 迴圈**。

### 10.7 網路安全守衛

所有 `urllib.request.urlopen` 必須走模組級 `_https_urlopen`（`urlparse` 檢查 scheme 只允許 https）。
守衛內部那一行是唯一允許的直接呼叫，且必須帶 `# nosec B310  # scheme validated above`。
HuggingFace 下載必須釘 `revision=`（bandit `B615`）。

### 10.8 抑制註解不可互換

| 工具 | 形式 | 備註 |
| --- | --- | --- |
| ruff / flake8 | `# noqa: <CODE>` | 必須列具體碼，禁止裸 `# noqa` |
| bandit | `# nosec B<NNN>` | ruff 的 `# noqa` 不會抑制 bandit |
| SonarCloud | `# NOSONAR` | 注意：在 YAML block scalar 內無效 |
| pylint | `# pylint: disable=<name>` | 優先重構而非抑制 |

系統性誤報一律在設定檔層級處理（`.bandit` + `pyproject.toml [tool.bandit]` 兩邊同步 +
`.codacy.yaml` 的 `engines.<slug>.exclude_paths`；Semgrep 的 slug 是 `opengrep`）。

### 10.9 設定寫入

一律透過 `user_settings/user_setting_dict.py`：profile 的讀取、快照、CRUD／切換與落盤在同一 RLock transaction 中；失敗不得提前切換記憶體狀態。去抖非同步存檔 + atomic `.tmp` → `os.replace()`。啟動時讀不到的設定檔由 `system/unreadable_guard.UnreadableFileGuard` 看守：第一次覆寫前先另存 `<檔名>.unreadable-<時間>`，存不了副本就不覆寫，啟動後再以 `gui/settings_notice.py` 告知使用者。
關閉前呼叫 `cancel_pending_save()` 再立即 flush。

### 10.10 選單走訪不可用 `QAction.menu()`

PySide6（6.11.0 / 6.11.1 實測）的 `QAction.menu()` 會把回傳的 `QMenu` wrapper 在 shiboken 擁有權樹裡
改掛到那個暫時的 `QAction` wrapper 下；action wrapper 一被回收，menu wrapper 就被作廢，連帶其他地方
快取的參照（`language_menu`、`_plugin_menu`、paint 的 `_<key>_menu`）都會丟出
「Internal C++ object already deleted」，雖然 C++ 選單還活著。走訪選單一律用 `gui/menu_tree.py`
（`findChildren(QMenu)` + `menuAction()` 對照），要找特定選單就給它 object name 再 `findChild`
（`extra_tools.<key>`、`language_menu`、`plugin_menu`）。

### 10.11 例外處理：只接看得到的型別

ruff 啟用 `BLE`（flake8-blind-except），`except Exception` 必須收窄，或在處理器裡用
`logger.exception`／`exc_info=True` 的 error 級紀錄留下 traceback。常用的收窄方式：

- **讀圖**：接 `image/read_errors.py:IMAGE_READ_ERRORS`（`OSError`、`ValueError`、
  `DecompressionBombError`）。後者不是 `OSError`，漏掉它，超大圖就會把整批流程打斷。
  `tests/test_image_reads_catch_every_read_error.py` 檢查每個包住解碼呼叫的 `try` 都接得住它。
- **Worker 邊界**：對話框在等 worker 的訊號，所以預期的失敗照常回報；最後一層 `except Exception`
  先 `logger.exception` 再回報，不能讓例外跑出執行緒，否則對話框會永遠卡住（範本見 `gui/_apply_save.py`、
  `plugin/plugin_downloader_workers.py`）。`tests/test_workers_always_report.py` 檢查每個 `QThread.run` 最上層的 `try`
  都以這種處理收尾（或在 `finally` 發訊號）。
- **第三方失敗型別沒有邊界時**（piexif 的編碼器、GL 驅動、外掛 import），才保留寬鬆捕捉，寫
  `# noqa: BLE001 - <理由>`，並附 traceback 紀錄。

### 10.12 改名／搬移檔案時帶走每路徑資料

設定（`image_ratings`、`image_tags`、`bookmarks`…）與圖庫 DB（notes、culling、image_tags）都以圖片的絕對路徑為鍵，
sidecar（`IMG.xmp`、`IMG.JPG.xmp`、`IMG.JPG.annotations.json`）則靠檔名對應。主程式自己改名或搬移檔案的路徑
（Batch Rename、Token Rename、檔案樹、`transfer_into` 的所有使用者、Image Organizer）搬完後一律呼叫
`system/file_transfer.carry_along`；在 worker 執行緒裡只能呼叫 `carry_sidecars`，再用訊號把 `{old: new}` 交回 GUI 執行緒呼叫
`follow_saved_data`（設定字典不能在 worker 裡改）。遺失檔重新連結用 `follow_saved_data(..., keep_existing=True)`。
新增以路徑為鍵的設定時，把鍵加進 `user_settings/path_metadata.py` 的 `_VALUE_KEYS`／`_LIST_KEYS`／`_GROUP_KEYS`；
新增以路徑為鍵的 DB 表時，加進 `library/image_index._PATH_TABLES`。測試一律透過 `conftest` 的 `_isolate_library_db`
使用暫存 DB。

### 10.13 Modify 的最新版本背景預覽

`gui/develop_preview.PreviewScheduler` 合併等待請求，每面板至多一個低解析與一個完整 worker。
worker 只讀共享來源與獨立 recipe，於具名 CPU 階段間檢查取消；版本檢查再擋掉無法立即停止的舊結果。
完整 QImage 在背景準備，queued QObject slot 才更新 canvas；signal sender 由 application 保留至 UI queued delete，
面板銷毀時不等待 thread pool。低解析顯示配完整幾何，保存／破壞性效果先解析完整品質；
尚未完成時的明確保存可同步等待，不能把近似預覽烘焙進原檔。

---

### 10.14 Paint 歷史的容量與增量像素

`UndoStack` 保留完整結構／屬性 metadata 與弱圖層身分，像素由 `PixelStore` 切為 256px 不可變區塊並共用。
筆刷／橡皮擦的 dispatcher 僅在提交回呼期間提供完整 damage；未知操作、來源更換與部分失敗比較所有陣列，
不以相同陣列身分推論像素未改變。Undo／Redo patch 存活的可寫陣列；刪除／重建與幾何操作可實體化完整狀態。
容量計算包含 baseline、Undo、Redo、唯一 tile payload、Python metadata 與弱索引；512 MiB 超額淘汰最舊步驟並重建索引。
單一狀態超額清除歷史，保留 live 文件。`committed_snapshot().materialize()` 產生獨立可編輯陣列，callback／Qt／composite 不入歷史。

### 10.15 縮圖牆共用可見範圍與 bounded jobs

`TileViewport` 依 row／column 間距計算候選索引，不遍歷 model；buffer 為周邊一列／欄，精確淘汰只保護有正面積交集的 cached tiles。
已載入大 SVG／full-size tile 的實際尺寸也入 conservative bound，正常 landing 在 O(1) 更新最大尺寸。
renderer 保留 frame geometry 供 texture admission／loader 共用，`finally` 清除，下一幀重新反映捲動／縮放／DPR。
`ThumbnailQueue` 不為未拜訪列建立 QRunnable；完成訊號釋出 slot，重新優先載入目前 viewport。
`paintGL` 裡不得觸發同步重繪（`QProgressBar.setValue` 會立刻重畫視窗）：Qt 的 GL painter 共用一個引擎，內層 painter 結束後外層再畫就是空指標當機。進度只計目前可見／buffer、仍執行與明確請求；舊世代 completion 不會啟動新世代工作或清除 filmstrip 標記。
full-resolution mode 為可能跨 cell 的圖片保留 bounded background discovery；普通尺寸在可見格之後只多排上下各一個畫面的列（不算進度），不會排到整個資料夾。只新增圖片的增量同步不取消執行中的解碼；被捲走而中止的縮圖解碼仍寫入磁碟快取。
filmstrip／retry 共用 slots 並合併 active 請求；source rewrite 保留一個新版本再解碼。Esc 保留有效 queue／warm cache／原捲動位置。

### 10.16 預取 RAM admission 與實際 worker 生命週期

`RamBudget` 的 process cap 為 physical RAM 20%（256 MiB–8 GiB），psutil 缺少／失敗共用 2 GiB fallback；live budgets 公平分配視窗份額。
只管理 speculative Deep Zoom 預取：actual pyramid NumPy buffers 加所有 in-flight／queued result tickets，與 VRAM 材質預算獨立。
RAW header 取 libraw sensor dimensions，不把 embedded preview 或檔案大小當成解碼大小；24／48 bytes-per-pixel 估一般／RAW scratch，非 identity recipe 160，unknown 512 MiB。
Header 與 admission 在 worker 執行，拒絕不等待；result ticket 換 actual bytes 後 queued 回 UI，store 原子轉為 cache bytes，淘汰最舊 cache，同時保留張數 ceiling。
cancel 只退休 identity／設 abort，不提前歸還仍執行的 ticket；所有成功／拒絕／失敗／abort 都發 completed，stale 同路徑 worker 不影響 replacement。
owner destruction 回收已完成但未送達的票券；仍執行的 worker 持有 budget，abort 返回時自行歸還。被提升為前景的 refused job 走一般 foreground load。
新視窗縮小 quota 後，舊 cache 在下一次 schedule 淘汰；既有 reservation 不改名、不失蹤，超額時停止新 admission。
這是估算與快取 admission，不是 allocator 或整個 process RSS 上限；foreground image／縮圖牆／編輯器與第三方 decoder scratch 不冒稱受此 speculative quota 控制。

### 10.17 背景 autosave 與一致文件版本

QObject 工作區 timer 取 UndoStack.available_snapshot 的 immutable committed content，O(1) 建立 SaveRequest，不在 worker 讀 live pixels；正在進行的 stroke 不混入舊版本。
缺少／超出歷史 cap 的 document 先在 UI 深複製為獨立 OwnedContent；此 fallback 可能有複製停頓，不能冒稱所有文件都是 O(1) enqueue。
AutosaveJobs 每 workspace 只有一個 writer、每 document_id 一個最新 pending；duplicate active version 清除 obsolete pending，Undo 回正在寫入的版本不會留下較新的錯誤待存版本。
worker materialize、NPZ 壓縮、metadata 寫入／quota 輪替都離開 UI，沿用 auto_save 的 atomic／每文件 quota。失敗保留舊有效檔並在 UI toast，空文件不冒稱成功。
request 與 writer 不持有 canvas，signals／Jobs 由 QApplication 持有到 queued 完成；UI 直接記錄 timestamps／owned paths，避免中間另一事件 close 造成 unowned 檔案。
替換 document／關閉 tab／discard all 標記取消；已執行 compression 不等待，在 writer 結束或 UI delivery 檢查後另派 discard job 清除 late snapshot。
explicit take_autosave_snapshot_now 仍同步回傳 path，非 QObject adapter 保留同步行為；一般 GUI timer 走 background queue。

### 10.18 跨視窗的背景工作與 durable item results

`system/job_state.py` 是 pure thread-safe state；export／scanner／AI upscale／shared plugin
EffectWorker／plugin downloader 在輸出或 chunk transaction 成功後才 record item。
`gui/background_jobs_registry.py` 以 100ms O(1) immutable summaries 輪詢，不依賴可能被 WorkerHost
斷開的 worker signals；register 時 setParent(None)，避免 QWidget 的 C++ destruction
摧毀活著的 QThread。Terminal packet 不等於 actual exit，wait(0) 成功才 release／retry。
原始與每次 retry 都是不同 job，factory 只取 failed_paths，不碰已完成輸出；未完成且取消
的項目不混作失敗。Plugin install 是整套原子項目，暫存檔不算完成；下載重試整套失敗安裝。
未開始項目只保留來源 key，不預先配置 JobItem；已完成資料使用 slotted immutable records。
finish 以總數 O(1) 結束，不逐項改寫未完成資料；需要時才 resolve failure／cancel 狀態。
500 筆 detail rows 只 materialize bounded results、優先失敗，無輸出的索引成功項目不展開；完整結果另存 atomic JSON；已完成歷史由 Clear finished 釋放。
Registry 與原始對話框互相獨立，Qt ownership／retirement 完成後才清除 actual worker。
最後主視窗的 os._exit 路徑明確 drain registry 與 retiring workers，再卸載外掛；不能只靠 aboutToQuit，次要視窗不做 global drain。


輸出入口共用 `image/output_policy.py`：跨視窗 process-wide 預約、取消在 commit 前檢查、唯一同格式暫存檔；來源 replace 須 caller 同意。CLI defaults preserve legacy encoder/skip semantics，optional metadata may re-encode；報告只連結 committed outputs。`export_metadata` 以 sRGB ICC 取代原來源 profile，none 不帶 metadata。Composite PDF/MP4 atomic、gallery originals byte-copy retain metadata；整個 gallery directory 並非單一交易。

外掛狀態由 pure `plugin/status.py` 統一保存：window load scope 與 global dependencies/downloads/CLIP files/backends/tool selected options 分開，Manage Plugins 500ms 刷新；loaded 不等於 optional ready。`installation.py` 互斥與 rollback 保護既有插件/models/assets；不同 process 不在互斥契約內。依賴 worker 實際 import 失敗不再報成功，pip child cancellation 在 reaper 執行。Plugin API 3 新增 status 與 provider-specific unregister，GPU Develop reload 保留其他 generation。

縮圖工作沿用解碼前的檔案資訊，讓快取讀寫與檔案監看認得同一個版本。程式啟動時在背景盤點快取，完成前顯示估計容量。前景更新會優先於盤點結果，清空快取時也會處理尚未盤點的項目。PNG 先在鎖外編碼，再取得鎖並原子替換檔案。處理損壞的縮圖時保留後來寫入的有效版本。系統拒絕刪除的檔案仍占用配額，可能導致容量超出設定值。`wait_ready()` 和 `close()` 供明確管理快取生命週期的呼叫端及測試使用。

圖庫 SQLite：writer RLock held through batch；獨立 query-only reader 以 read RLock 保護 eager result／multi-query snapshot。讀取不在 read lock 內取得 writer lock；close/init 為 writer→reader，避免生命週期 deadlock。write_batch owning thread 保有 read-own-writes；fingerprint keyset 1000/page 不 yield live cursor，也不 pin WAL；每頁 snapshot，不宣稱整個 generator frozen。現有 schema 2、WAL、raw conn() contract 保持，raw callers 仍須自行鎖定。

GPU 顯影以固定 640k/24MP/60MP actual Vulkan device 量測 host upload/readback 與 CPU remainder；混合色彩有少量 rounding 差，threshold／posterize 的 discontinuity 可放大至 255，因此 enabled quantizers 整個 recipe CPU reference。新 BatchExportDialog 預設 CPU，GPU explicit opt-in；Modify full preview／CPU export pixel exact，reduced preview 仍 approximate 不用作存檔。GPU no weights／optional wgpu；probe/open/runtime failures、integrated/software adapter exclusion 與 provider generation leases 保持。

### 10.19 審核後的輸出與生命週期契約

Paint `animation_export.py`、`paint_project_export.py` 與 MCP writer 使用 `replace_atomically`，失敗保留既有目的檔；漫畫的獨立圖片逐頁提交，CBZ／PDF 則完成整個檔案後才提交。搬移／複製的 exclusive publication 與覆寫匯出的 atomic replacement 是不同契約，sidecar 仍共用搬移規則。

主視窗在確認可關閉後明確呼叫 Puppet／Desktop Pet `shutdown()`，不依賴 child closeEvent。`rigora/puppet/workspace_reset.py` 釋放錄影／批次輸出、VTS、live drivers、idle／motion playback 與 preview；`pet_workspace.py`／`pet_window.py` 關閉 overlay、timers、speech 與 feature controllers。shutdown 可重複呼叫；input shutdown 先停用 audio callback；webcam shutdown 停用 pump 並設 stop event，保留 thread reference，由 worker finally 釋放 camera，阻塞 device read 不等待於 Qt 執行緒。`gui/auto_tag_dialog.py` 使用 WorkerHost retirement，close／Esc 不等待目前 classifier；取消於下一張圖片前生效。pip 另以實際子行程與 Timer 管理阻塞 stdout 的期限與清理。

### 10.20 原生核心與 NumPy 後備

搬到 C++ 的運算一律經 `Imervue/native/__init__.py` 的 wrapper：wrapper 在擴充模組缺席或 `IMERVUE_NATIVE=0` 時回傳 `None`，呼叫端接著跑原本的 Python／NumPy 實作，所以未建置的安裝、frozen build 與外掛環境行為不變。新增核心時：原 Python 實作留作參考與後備；`tests/test_native.py` 以隨機與邊界輸入逐位元比對兩條路徑，並測擴充模組的參數檢查；輸出陣列由 Python 端配置、經 buffer protocol 傳入；計算期間釋放 GIL。外掛只能以 `try`／`getattr` 取用（舊版主程式沒有 `Imervue.native` 或缺某個 wrapper）。核心不一定比 NumPy 快：逐次擴張原本是整張 bool 陣列的 NumPy 運算，改成距離轉換反而在小半徑時較慢，最後以位元平行的同一步驟才全面勝出，所以每個移植都要量測兩條路徑。develop 階段的約定是每 8-bit 通道最多差 1（NumPy 的 SIMD `exp`／`pow` 與 C 函式庫捨入不同，日後的階段未必能逐位元相同）；目前移植的階段都沒用到這些函式，實際輸出逐位元相同。快取模組的全域變數不可命名為 `_core`：`from Imervue.native import _core` 會先讀套件屬性，同名的哨兵物件會被當成模組回傳。

### 10.21 即時換語言（不重開程式）

介面字串在建構時以 `language_word_dict.get(key)` 取值後只留下字串，不留鍵，所以 `gui/live_language.switch_language()` 反向操作：以舊、新語言同鍵的字串建對照表（`multi_language/retranslation.py`），走訪所有頂層視窗替換看得到的文字。要讓新 UI 自動跟著換：文字直接用字典值（可加結尾冒號／省略號，或 `"名稱: 值"`）；動態文字在需要時才讀 `language_word_dict`。`language_word_dict` 是同一個物件、內容就地重填，所以快取 `self._lang = language_wrapper.language_word_dict` 沒問題，但**不可**快取某語言自己的字典（`english_word_dict` 等）當作作用中字典，也不可以舊字串當查找鍵（例如 `{lang[k]: ...}` 再拿 `currentText()` 查）。組合字串（多個翻譯片段拼接）在下次刷新前維持舊語言；開著的對話框裡 `QTextBrowser` 的長文也一樣。

使用者輸入的預設集名稱可能剛好是「刪除」或翻譯後的提示文字。清單用 `preserve_item_names()` 保留自訂名稱。下拉選單用 `UserNameComboBox`，可指定自訂名稱的起始列。照片工作流程根據 `currentData()` 取得名稱，提示列的值為空字串。

### 10.22 清單排序與檔案讀取

`ImageListModel` 在 GUI 執行緒管理列、選取和表頭。只有按解析度、檔案大小或修改時間排序時，才會讀取畫面外尚缺的資料。每個模型同時只派一個排序工作，工作只接收路徑和取消通知。改變升降方向會沿用同一批讀取。換欄位、改寫檔案或更換資料夾後，舊結果無法改動目前的列。

---

## 11. 持久化檔案一覽

| 檔案 | 位置 | 內容 |
| --- | --- | --- |
| `user_setting.json` | 應用資料目錄 | 多帳號（profile）容器：語言、主題、UI 縮放、視窗幾何、最近清單、書籤、標籤、色標籤、外部編輯器、桌面寵物設定… |
| recipe store JSON | 應用資料目錄 | 所有圖片的非破壞性 recipe 與 virtual copies |
| library SQLite | 應用資料目錄 | 跨資料夾索引：中繼資料、標籤、smart album、pHash、挑片旗標 |
| 縮圖磁碟快取 | 應用資料目錄 | `image/thumbnail_disk_cache.py` |
| `.imervue-session.json` | 使用者選定 | Session / Workspace 快照 |
| `.xmp` sidecar | 圖片旁 | 星等、標題、關鍵字、色標籤（跨編輯器互通） |
| `.imervue` | 使用者選定 | Paint 原生 NPZ 文件 bundle |
| `.puppet` | 使用者選定 | Puppet zip 容器 |
| pet_script JSON | 應用資料目錄 | 桌面寵物台詞與排程事件 |

---

## 12. 架構注意事項與已知陷阱

不同照片可能沿用相同的路徑、大小與修改時間。檔案系統回報的識別碼不同時，舊縮圖會使用另一個快取鍵。若識別碼無法取得或維持不變，僅靠這些檔案屬性仍可能漏判覆寫。另存顯影預設集時會重新取樣，比對使用者確認前後的照片。若檔案屬性相同，差異又在取樣範圍之外，仍可能無法辨識。

PSD 無法保留遮罩等編輯。存檔前由 `psd_loses_edits` 判斷，若有損失，提供原生另存或只匯出副本。匯出副本必須保留原生文件路徑與修改標記。

1. **Modify 分頁的中央不是 viewer。** 中央是 `CanvasHost`（`gui/main_window_docks.py`），`develop_panel` 在綁定
   圖片時把 `AnnotationCanvas` 放進去；`GPUImageView` 一直留在 Imervue 分頁，在 Modify 分頁是隱藏的、沒有 reparent，
   所以收不到鍵盤與 resize。鍵盤、resize、fit 行為都掛在 canvas 上。Imervue 與 Modify 分頁的側邊面板是巢狀
   `QMainWindow` 的 dock，不屬於外層主視窗：外層的 `saveState()` 不含它們，版面另存在 `browse_dock_state` /
   `modify_dock_state`。

2. **`plugins/` 是 gitignored。** 新增外掛檔案要 `git add -f`，否則會靜默漏掉。
   而且改完必須鏡像到 `D:\Codes\Imervue_Plugins` 的 `main` 分支才會到使用者手上；
   `CLAUDE.md` 的 parity 指令逐檔比對內容（忽略換行符），沒有輸出才算同步。

3. **完整測試套件會在全部測試通過後才以 `-1073741819`（0xC0000005）結束。**
   已在 stash 過的乾淨樹上驗證是既有現象，不是新引入的。

4. **`sonar-project.properties` 的 issue-ignore 規則實際上沒有作用**，要靠改程式或
   `# NOSONAR` 清掉。

5. **OpenGL 符號一律明確列名匯入**（`from OpenGL.GL import (glBindTexture, ...)`），全樹沒有 wildcard
   import，所以也沒有 `F403/F405` 豁免。測試會在模組上 monkeypatch 這些 GL 符號（例如
   `paint/canvas_gl.py` 的貼圖上傳），搬動用到它們的程式碼時 patch 目標要跟著改。僅 `gl_renderer.py`、
   `paint/canvas_gl.py`、`paint/canvas_overlays.py` 保留 `E702`（`glTexCoord`/`glVertex` 成對寫在同一行）。

6. **檔案長度上限 1000 行**是專案規則，目前所有模組都符合（`multi_language/*.py` 是資料字典，不適用）。
   接近上限的包括 `mcp_server/tool_defs_edit.py`(929)；要在接近 1000 行的檔案
   加程式，先把一組內聚的方法拆成模組（mixin 或模組函式），並先補特性測試。
   大型 Qt 類別的拆法：把內聚的方法群原封不動搬進 `<類別>…Mixin`，類別繼承它們，對外方法名不變；
   原模組若是別處的匯入來源，用 `__all__` 保住 re-export（自動移除未用 import 會把只為轉手存在的名稱刪掉）。
   測試若在原模組上 monkeypatch 某個名稱，要改到實際查找它的新模組。

7. **MCP 工具新增流程**：處理器寫在 `tools_read.py`，或寫出類的 `tools_edit.py`（覆蓋／幾何）、`tools_edit_effects.py`／`tools_edit_grading.py`（效果，並從 `tools_edit.py` re-export），定義加進對應的 `tool_defs_*.py`，並從 `tools.py` re-export（加進 import 與 `__all__`）；同時必須在 `tool_schemas.py` 加 schema，並在 `cli_tools.py` 的 `BRIDGED` 給它一個 CLI 名稱（`tests/test_cli_tools.py` 強制每個 MCP 工具都有 CLI 子指令）
   （有 parity test 強制），且工具必須保持無 Qt、無選用相依。

8. **Qt 對話框測試**：在 `qapp` fixture 下建立對話框時 parent 傳 `None`，
   不要傳暫時性的 `QWidget`，否則 teardown 會 access violation。

9. **不要用 `QAction.menu()` 走訪選單**（§10.10）。它讓外掛語言從語言選單消失、讓命令面板用過之後
   「重新載入外掛」拿到失效的 Plugins 選單。外掛的 `on_build_menu_bar` 拿到的是 Plugins `QMenu`
   不是 `QMenuBar`，要放進工具子選單（Image／Library／Tools 之下）請 `findChild(QMenu, "extra_tools.<key>")`。

10. **`QPdfWriter` 寫不進目標時不丟例外。** 只會讓 `QPainter.begin` 回傳 `False`，之後的繪製全是
    no-op，呼叫端照常回報「已儲存」。PDF 輸出一律用 `export/pdf_output.py:begin_pdf_painter`，
    它在失敗時丟 `OSError`。`QImage.save` / `QPixmap.save` 同理只回傳 `bool`，回傳值一定要檢查。

11. **每個模組都要有正式程式 import 它**：`tests/test_unwired_modules.py` 掃 `Imervue/`、`plugins/` 與根目錄
    `*.spec` 的 import，新增模組若沒人 import 就失敗（`Imervue_mac.spec` 用 `system/macos_bundle.py` 也算）。
    當初沒人 import 的 56 個模組，27 個已刪除、29 個已逐一接上 UI，`_KNOWN_UNWIRED` 現在是空的、只能維持空的。

12. **同一視窗裡同一個按鍵只能有一個啟用中的快捷鍵。** 兩個 `WindowShortcut` 範圍的 `QAction` / `QShortcut`
    綁同一鍵，Qt 視為歧義、兩個都不觸發，也不會報錯。Paint 分頁嵌在主視窗裡，所以它的按鍵和主視窗自己的
    `QShortcut`、選單列共用一張表：工具鍵只綁在 Tools 選單（工具列只顯示），主視窗的資料夾分頁鍵
    （`Ctrl+T/W/Tab/Shift+Tab`）離開 Imervue 分頁就停用。`tests/test_main_window_shortcut_conflicts.py`
    逐分頁檢查。
13. **很多 import 寫在函式裡，改名或移除時容易漏改。** 那一處只有在函式第一次執行時才會 `ImportError`，
    測試若沒走到就一路綠燈（移除 `image_loader._RAW_EXTS` 時，`deep_zoom_loading` 的漸進解碼判斷就這樣壞掉，
    檢視器每次重新套用 recipe 都丟例外）。`tests/test_internal_imports_resolve.py` 掃描 `Imervue/` 與
    `plugins/` 每一個 `from Imervue... import 名稱`（含函式內），確認名稱真的存在。
14. **Windows 上 send2trash 在沒有資源回收筒的磁碟會直接永久刪除。** 它不帶 `FOF_WANTNUKEWARNING` 又不確認，
    所以網路磁碟、USB 隨身碟、記憶卡上的檔案不會進回收筒。所有送回收筒的路徑都要經過
    `system/trash_ops`（`recycle_bin_holds` 只放行固定磁碟），不可在別處直接呼叫 `send2trash`；
    留在原處的檔案由 `gui/trash_failure_notice.offer_permanent_delete` 交給使用者決定。





15. **切換到 Paint 不得載入瀏覽圖片。** `_on_main_tab_changed` 只確保工作區已建立；
    主視窗 File 選單的 `Open Current Image in Paint` 與 Paint 主分頁列的左右翻圖，
    才呼叫 `_bind_paint_workspace_to_current_image`。先解碼成功，再開新文件；沒有目前圖片
    或解碼失敗時保留全部文件、髒狀態與復原紀錄。`E` 仍開啟獨立的註解編輯器。

16. **`QPointF(0, 0)` 是 falsy。** 滑鼠位置（`_drag_start_pos` 等）要用 `is not None` 判斷有沒有按下，
    不可用真值：在左上角按下的點會被當成「沒有按下」，GPU 檢視的框選與懸停預覽都曾因此失效。

17. **筆刷只替「蓋到」的透明像素換色。** `brush_dab` 的 NumPy 與 C++ 路徑把全透明像素的舊 RGB 換成筆刷色，
    以免軟邊混進被擦掉的顏色；條件必須同時是 alpha 權重大於 0，否則 dab 範圍內、選取區外或筆刷形狀外的
    透明像素也會被寫入筆刷色（看不見，但留在圖層資料裡）。兩條路徑要一起改，`tests/test_native.py` 比對兩者。

18. **QtMultimedia 的後端是 Qt plugin，打包時要另外帶。** `QMediaPlayer` 靠 `qt-plugins/multimedia/ffmpegmediaplugin.dll`
    （與 PySide6 目錄裡的 `avcodec`／`avformat` DLL）解碼；Nuitka 預設的 `sensible` plugin 組合不含 `multimedia`，
    1.0.112 的 EXE 因此只看得到縮圖（走 `imageio-ffmpeg`）、影片放不出來。沒有後端時 `isAvailable()` 是 False，
    而且**不會**發 `errorOccurred`，所以 `VideoPlayerOverlay.open` 必須自己檢查。`release.yml` 以
    `--include-qt-plugins=sensible,multimedia` 打包，並在打包後檢查這些檔案。

19. **qint64 訊號不能直接接到 `Signal(int)`。** `QMediaPlayer.positionChanged` 是 `qint64`，直接
    `connect(self.position_changed)` 會在建構時丟 `RuntimeError: Failed to connect signal`，連檢視器的播放器都建不起來；
    要經一個 slot 轉成 `int` 再 emit（`VideoPlayerOverlay._emit_position`）。

## FrontEngine puppet consumer

FrontEngine 另行安裝已授權的 Rigora checkout 或 wheel，透過 `rigora.puppet` 的文件讀取器、畫布及控制器，以及 `rigora.desktop_pet` 腳本引擎，在自有視窗呈現角色。它不建立 PetWindow，也不修改 Imervue 設定。Imeru 插畫、建置模組與預覽隨 Rigora 維護；Imervue 不再封裝這些素材。`.puppet` v1 MIME 與原有 schema URL 不變。完整契約見 `architecture.md` 第 6 節。
