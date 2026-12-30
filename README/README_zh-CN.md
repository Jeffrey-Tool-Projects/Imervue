<p align="center">
  <img src="https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/main/Imervue.ico" alt="Imervue 标志" width="112" height="112">
</p>

<h1 align="center">Imervue</h1>

<p align="center">
  浏览、整理、显影、绘画、剪辑：一个桌面程序，打理满满一文件夹的图片。
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README_zh-TW.md">繁體中文</a> ·
  <strong>简体中文</strong> ·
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
  <a href="https://imervue.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/imervue/badge/?version=latest" alt="文档状态"></a>
  <img src="https://img.shields.io/badge/python-%3E%3D3.11-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey" alt="Windows、macOS 和 Linux">
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT 许可证"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_zh-cn.mp4"><img src="../Description/Images/intro_zh-cn.webp" alt="介绍视频：在 Imervue 里看图、评分、修图、绘图和剪视频" width="800"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_zh-cn.mp4"><strong>观看介绍视频</strong></a>（一分钟多一点，没有声音）<br>
  其他语言：<a href="../Description/Video/intro_en.mp4">English</a>、<a href="../Description/Video/intro_zh-tw.mp4">繁體中文</a>、<a href="../Description/Video/intro_ja.mp4">日本語</a>、<a href="../Description/Video/intro_ko.mp4">한국어</a>
</p>

Imervue 用显卡绘制图片，大型照片文件夹也能很快打开；其余的工作都在同一个窗口里完成：评分与分拣、标签与搜索、非破坏性显影、绘画，还有视频剪辑。它在你自己的电脑上运行，不需要账号；除非你明确要求写入，否则不会改动原始文件。

项目仍在积极开发中，在 PyPI 上标记为 Pre-Alpha。

## 跟着 GIF 做五个练习

[下载 18 张风景图（ZIP，10.4 MiB）](../Description/Examples/landscapes.zip)，解压后把文件夹拖入 Imervue。剪辑练习还需下载[介绍视频（MP4）](../Description/Video/intro_zh-cn.mp4)。

| GIF 演示 | 动手试试 |
|---|---|
| [给照片评分](../Description/Images/zh-cn/rate.gif) | 选中 `DSC_2101.jpg`，按 `5` 打五星。再给 `DSC_2106.jpg` 打五星。按 `P` 可以把选中的照片标为保留。 |
| [找出五星照片](../Description/Images/zh-cn/filter.gif) | 按 `Ctrl+Shift+P`，输入“按评分”，选择 ★★★★★ 后按 `Enter`。缩略图墙上就只剩刚才评为五星的两张照片。 |
| [对比修图效果](../Description/Images/zh-cn/develop.gif) | 在 **修改** 选项卡中打开 `DSC_2106.jpg`，提高对比度。按住 `\` 查看原来的色调，松开即可看到调整后的效果。 |
| [在湖景上画花枝](../Description/Images/zh-cn/paint.gif) | 在 **绘图** 选项卡中打开 `DSC_2101.jpg`。新建图层，画出深色树枝，再点上粉色花朵。隐藏这个图层就能看到原来的湖景。 |
| [截取视频片段](../Description/Images/zh-cn/cut.gif) | 在 **视频编辑** 中打开 MP4。移到 `00:43` 按 `I` 设起点，移到 `00:49` 按 `O` 设终点。按 `A` 添加片段，再按 `P` 预览。选择 GIF 格式，导出这六秒的绘画过程。 |

## 窗口里有什么

| 标签页 | 可以做什么 |
|---|---|
| **Imervue** | 浏览文件夹，查看图片和视频，评分、分拣、加标签、搜索，执行批量任务 |
| **修改**（Modify） | 用滑块、曲线、LUT 和蒙版为照片显影；裁剪、修图、添加注释 |
| **绘图**（Paint） | 用笔刷和图层绘画，画漫画，制作逐帧动画，打开和保存 PSD |
| **视频编辑**（Video Edit） | 剪辑和预览视频，支持选取相距较远的片段，可导出为 MP4、WebM、GIF 或音频 |
| **偶动画**（Puppet） | 为 2D 角色绑骨并制作动画；从 **工具 > 工作区** 打开 |
| **桌面宠物**（Desktop Pet） | 把这个角色放到桌面上；从 **工具 > 工作区** 打开 |

## 安装

需要 Python 3.11 或更高版本，以及支持 OpenGL 的显卡驱动。如果没有 OpenGL，请加上 `--software_opengl` 启动。

```bash
pip install Imervue
python -m Imervue
```

在 Windows 上也可以直接使用现成的程序：从[发布页面](https://github.com/Jeffrey-Tool-Projects/Imervue/releases)下载 `Imervue-windows-x64-<version>.zip`，解压后运行 `Imervue.exe`。

从源码运行：

```bash
git clone https://github.com/Jeffrey-Tool-Projects/Imervue.git
cd Imervue
pip install -r requirements.txt
python -m Imervue
```

有些功能需要默认不会安装的软件包。缺少时 Imervue 会告诉你，而且往往可以直接替你安装。

| 软件包 | 增加的功能 |
|---|---|
| `pillow-heif`、`pillow-jxl-plugin` | HEIC / HEIF 和 JPEG XL 文件 |
| `opencv-python<5` | HDR 合成、全景拼接、景深合成、修复画笔、人脸检测 |
| `onnxruntime`、`huggingface_hub` | 用文字描述搜索图片、自动标记、AI 放大 |
| `reportlab` | 打印排版 |
| `sounddevice`、`mediapipe` | 偶动画角色的口型同步和摄像头追踪 |
| [Rigora](https://github.com/Jeffrey-Tool-Projects/Rigora) | 偶动画和桌面宠物工作区；这两个标签页上有 **安装 Rigora** 按钮 |

PyPI 的 wheel 和 Windows 版程序已包含编译好的 C++ 内核，显影和 Paint 会更快。如何从源码构建这些内核，见[使用手册](https://imervue.readthedocs.io/en/latest/zh-cn/index.html)。

## 快速上手

1. **打开文件夹**：选择 **文件 > 打开文件夹**，或者直接把文件夹拖进窗口。
2. **点击缩略图**，照片就会占满整个画布。滚轮缩放，拖动平移，方向键切换照片，`Esc` 回到缩略图墙。
3. **用键盘分拣照片**：`1`–`5` 评星级，`P` 标为保留，`Shift+X` 标为剔除，`F1`–`F5` 设置颜色标签。之后用 **更多筛选** 只显示你想看的照片。长按标记键或 `Delete` 只会执行一次。
4. 在 **修改** 标签页里**显影照片**，滑块不会改动文件。按 `E` 会直接打开这个标签页的绘图工具。
5. **保存**：点击 **另存副本…**，或者选中多张照片，然后右键 > **批量操作** > **批量导出**。

找不到某个命令？按 `Ctrl+Shift+P` 打开命令面板，里面列出了所有菜单项和对应的按键。

![命令面板，列出按评分筛选的命令](../Description/Images/zh-cn/palette.webp)

## 功能概览

### 浏览与整理

![在缩略图墙中打开的文件夹，图片上带有评分、颜色标签和分拣标记](../Description/Images/zh-cn/browse.webp)

- 可以打开 JPEG、PNG、TIFF、WebP、AVIF、GIF、SVG、PSD、JPEG 2000 等格式，各大厂商的相机 RAW，以及有声视频
- 缩略图墙、可排序的列表、两张图片并排、适合漫画的从右到左双页阅读，以及第二屏幕镜像
- 右键单击或按 Shift + F10 打开照片菜单
- 按列表顺序复制路径。即使缩略图已显示，也能重试打开原图
- 重新定位照片或从视图中移除时，保留评分和备注
- 滚动列表查看文件信息时，跳过屏幕外的缩略图，并保留最近看过的缩略图
- 切换筛选条件或重命名后保留选中状态，替换文件后更新缩略图
- 如果其他程序替换了预加载的照片，切换时会打开新照片并应用它自己的编辑设置
- 按分辨率、文件大小或修改时间排序时保留选中项，即使有些日期无法显示也一样
- 滚动时就能查看评分和颜色标签，更改标记后照片会按排序移到新位置
- 在列表中撤销删除时保留选择和排序
- 按 Esc 返回最后查看的照片，排序完成后该行仍在视野内
- 按分辨率排序时，大多数 PNG 照片可跳过像素解码
- 星级、收藏、颜色标签、保留 / 剔除标记、分层标签、相册、书签和备注
- 按文件名、修改日期、评分或收藏筛选，同时在后台检查缺失照片
- 可选择用快捷键评分、保留或剔除照片后自动前进到下一张
- 挑片会跳过待删除的照片。从文件树删除其他照片时，当前照片保持不变。在大文件夹中逐张删除照片时，无需每按一次删除键就重建整个缩略图索引。
- 在文件树中删除被筛选条件隐藏的照片后，也可以撤销
- 文件夹中还有待删除项时，文件树会先保留该文件夹
- 智能相册、相似图片搜索、用文字描述搜索，以及时间轴、日历和地图视图
- 批量重命名、转换、导出、添加地理标记和清除元数据。在 Imervue 中移动照片或检测到照片改名时，会保留评分和标签
- 评分、标题、关键字和颜色标签可以通过 XMP 与 Lightroom、Bridge、darktable 和 digiKam 互通
- 删除 JPEG 时保留与 RAW 原片共用的 XMP
- 清理待删除项目时，保留已更改或无法核对的照片和附属文件。在列表中按下 Delete 时，还会核对文件与缩略图的版本。

### 显影不伤原图

![“修改”标签页，已调整曝光、对比度和饱和度](../Description/Images/zh-cn/modify.webp)

- 曝光、白平衡、高光与阴影等影调范围、色调曲线、`.cube` LUT、色调分离、局部蒙版和图层都作为照片的配方保存，随时可以修改或重置
- 批量应用预设并一次保存，也可以只合并有改动的设置。缩略图墙和胶片栏会同步更新
- 保存和重命名预设。保存同名预设前，Imervue 会询问是否覆盖
- 监视文件夹并批量为新照片应用预设。可以选择是否包含子文件夹
- 修复画笔、仿制图章、镜头校正、降噪、HDR 合成、全景拼接和景深合成会另存为新文件
- **覆盖原文件** 会先询问，之后还可以用 **文件 > 还原被覆写的文件…** 找回之前的版本
- 如果检测到原文件已换成另一张照片，Imervue 会停止覆盖

### 绘画与动画

![“绘图”标签页，带有工具栏和颜色面板](../Description/Images/zh-cn/paint.webp)

- **绘图** 提供 27 种工具、支持压感的笔刷、蒙版、剪贴蒙版与混合模式，漫画分格、网点与集中线，带洋葱皮的动画帧栏、可暂停和继续的延时视频录制、视频预览和导出文件大小预估，以及自动保存
- **偶动画** 可以用 PNG 或 PSD 制作绑骨角色，也可以借助 Live2D 官方 SDK 使用 Live2D Cubism 模型，还能录制动作并推流到 OBS；**桌面宠物** 让同样的角色在桌面上活动

### 视频编辑

![视频编辑标签页，时间轴上有两个片段](../Description/Images/zh-cn/video.webp)

- 修剪、分割、复制和重新排列片段，调整速度、尺寸、旋转和音量，保留源文件。重新打开未改动的原视频时，会恢复剪辑清单。
- 按 `P` 预览剪辑效果。在原片或预览中按 `Ctrl+G` 可跳转到指定时间。长按 `Delete` 只移除一个片段。
- 剪辑点较多时可按编号分组跳转。预览和导出时都会保留音轨中断时的静音。
- 视频静音时，仍可调节 M4A 音量。即使还没显示进度，也能取消导出。
- 在 Windows 上也能一次预览或导出数百个片段。短片段衔接时能保持时间准确，也会保留起点的静止画面。
- 视频剪辑如果检测到空轨道或帧数不足，会保留已有的目标文件。剪辑和延时影片导出期间，如果目标文件发生变化，系统也会停止写入。
- 将当前帧保存为与视频同目录的 PNG，保存时可继续剪辑。重复保存时自动编号。将鼠标悬停在剪辑页面的保存提示上，可查看完整路径。

## 常用按键

| 按键 | 作用 |
|---|---|
| `Left` / `Right` | 上一张 / 下一张图片 |
| `Esc` | 回到缩略图 |
| `F` / `Shift+Tab` | 全屏 / 隐藏图片以外的所有界面 |
| `W` / `Shift+W` / `Home` | 适应宽度 / 适应高度 / 显示整张图片 |
| `1`–`5` / `0` | 星级 / 收藏 |
| `P` / `Shift+X` / `U` | 保留 / 剔除 / 清除标记 |
| `F1`–`F5` | 颜色标签 |
| `E` / `R` | 在“修改”中添加注释 / 顺时针旋转 |
| `Ctrl+F` / `Ctrl+G` | 按名称搜索 / 跳转到指定编号 |
| `Ctrl+L` | 在缩略图格与列表之间切换 |
| `Delete` / `Ctrl+Z` | 删除 / 依次撤销编辑与删除。可从 `文件` > `回收站` 还原，确认前可核对路径。选择保留的照片会回到原位 |
| `Ctrl+Shift+P` | 命令面板 |

**帮助 > 键盘与鼠标快捷键** 列出所有按键，**文件 > 键盘快捷键** 可以修改它们。

## 命令行

```bash
python -m Imervue photo.jpg          # 打开一张图片；多个文件会各开一个标签页
python -m Imervue path/to/folder     # 打开一个文件夹
python -m Imervue --new-window       # 另开一个窗口，而不是使用已打开的窗口
python -m Imervue --software_opengl  # 在没有显卡的电脑上运行
```

`Imervue.cli` 可以在不打开窗口的情况下运行图片工具，适合脚本和服务器：

```bash
python -m Imervue.cli resize photos/ --max 1600 --out web/
python -m Imervue.cli watermark a.jpg --text "(c) Me" --corner bottom-right
python -m Imervue.cli crop a.jpg --x 0 --y 0 --width 800 --height 600
```

| 分组 | 子命令 |
|---|---|
| 转换与尺寸 | `convert`、`resize`、`thumbnail`、`optimize`、`auto-orient`、`strip` |
| 合成与标记 | `watermark`、`collage`、`anaglyph`、`frame` |
| 调整 | `crop`、`rotate`、`levels`、`curve`、`auto-color-balance`、`channel-mixer`、`local-contrast`、`clahe`、`dehaze`、`split-toning`、`tone-equalizer`、`detail-equalizer`、`filmic-tonemap`、`graduated-density`、`lens-correction`、`defringe`、`film-negative` |
| 效果 | `dither`、`distort`、`painterly`、`solarize`、`glow`、`velvia`、`emboss`、`colormap`、`false-color`、`gradient-map`、`posterize`、`film-grain`、`pixel-sort`、`polar`、`kaleidoscope`、`frosted-glass` |
| 报告 | `info`、`stats`、`metadata`、`xmp`、`gps`、`dominant-colors`、`sharpness`、`statistics`、`histogram`、`ocr`、`ela` |
| 文件夹与地点 | `list-images`、`search`、`similar`、`collection-stats`、`reverse-geocode` |
| 视频与偶动画 | `video-frame`、`puppet-from-png`、`puppet-inspect`、`puppet-validate`、`puppet-schema` |
| 串联处理 | `preset`、`pipeline`、`list-ops` |

`python -m Imervue.cli <subcommand> --help` 会列出可用选项。文件写在源文件旁边，或写入 `--out` 指定的位置；已经存在的文件会保留，除非加上 `--overwrite`。

## MCP 服务器

Imervue 内置 [Model Context Protocol](https://modelcontextprotocol.io) 服务器，AI 助手不用打开窗口就能使用它的图片工具。对于会读取项目设置的客户端，仓库中的 `.mcp.json` 已经配置好；其他客户端请把下面的内容加入自己的 MCP 配置：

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

| 分组 | 工具 |
|---|---|
| 读取 | `list_images`、`read_image_metadata`、`read_xmp_tags`、`image_thumbnail`、`extract_gps`、`reverse_geocode`、`ocr_text`、`extract_video_frame` |
| 分析 | `image_statistics`、`quality_metrics`、`read_histogram`、`sharpness_score`、`dominant_colors`、`error_level_analysis` |
| 查找 | `search_images`、`find_similar`、`collection_stats` |
| 转换与合成 | `convert_format`、`resize_image`、`crop_image`、`rotate_image`、`apply_watermark`、`apply_frame`、`build_collage` |
| 调整 | `levels_image`、`curve_image`、`auto_color_balance_image`、`channel_mixer_image`、`local_contrast_image`、`clahe_image`、`dehaze_image`、`split_toning_image`、`tone_equalizer_image`、`detail_equalizer_image`、`filmic_tonemap_image`、`graduated_density_image`、`lens_correction_image`、`defringe_image`、`film_negative_image` |
| 效果 | `solarize_image`、`glow_image`、`velvia_image`、`emboss_image`、`colormap_image`、`false_color_image`、`gradient_map_image`、`posterize_image`、`dither_image`、`pixel_sort_image`、`polar_image`、`kaleidoscope_image`、`frosted_glass_image`、`film_grain_image`、`distort_image` |
| 偶动画 | `puppet_from_png`、`puppet_inspect`、`puppet_validate`、`puppet_schema` |

另外还提供四个提示词：`caption_image`、`suggest_edits`、`analyze_composition` 和 `flag_issues`。

## 插件

**插件 > 下载插件** 可以安装各种扩展，例如 AI 去背景、降噪、移除物体、GPU 批量导出、云端分享和西班牙语界面。它们来自 [Imervue_Plugins](https://github.com/Jeffrey-Plugin-Repos/Imervue_Plugins)，有更新的插件会在列表中标出。

要编写自己的插件，请在 `plugins/` 中放一个包，在它的 `__init__.py` 中把 `plugin_class` 设为 `ImervuePlugin` 的子类，然后重写需要的钩子：

| 钩子 | 调用时机 |
|---|---|
| `on_plugin_loaded`、`on_plugin_unloaded` | 插件启动之后，以及插件重新加载或所在窗口关闭之前 |
| `on_build_main_tabs`、`on_build_menu_bar`、`on_build_context_menu` | 构建标签页、“插件”菜单和右键菜单时 |
| `on_folder_opened`、`on_image_loaded`、`on_image_switched`、`on_image_deleted` | 查看器打开文件夹、浏览图片的过程中 |
| `on_key_press` | 每次按键时；返回 `True` 表示已处理该按键 |
| `on_pet_created` | 桌面宠物的窗口创建之后 |
| `on_app_closing` | 最后一个窗口关闭时 |
| `register_languages`、`get_translations` | 添加新语言，或为已有语言补充文字时 |

完整参考和示例见 [PLUGIN_DEV_GUIDE.md](../PLUGIN_DEV_GUIDE.md)。

## 语言、设置与日志

界面提供英语、繁体中文、简体中文、日语和韩语，西班牙语以插件形式提供；在 **视图 > 语言** 中切换后立即生效。**文件 > 偏好设置** 中有七种主题，默认是现代深色（Modern Dark）。

设置保存在程序旁边的 `user_setting.json` 中，**文件 > 个人配置文件** 可以同时保存多套设置。遇到问题时，**帮助 > 生成支持反馈压缩包…** 会把日志和设置保存成 zip 文件，并去掉其中的个人路径和凭据；请把它附在你提交的 [issue](https://github.com/Jeffrey-Tool-Projects/Imervue/issues) 中。

## 文档

| 文档 | 内容 |
|---|---|
| [使用手册](https://imervue.readthedocs.io/en/latest/zh-cn/index.html) | 所有功能、菜单项、按键和选项，提供十种语言 |
| [Puppet 指南](../puppet_guide.zh-CN.md) | 从第一个绑骨角色到 OBS 直播的完整流程 |
| [插件指南](../PLUGIN_DEV_GUIDE.md) | 编写和发布插件 |
| [架构](../architecture.md) | 代码的组织方式，供贡献者参考 |
| [安全政策](../SECURITY.md) | 如何私下报告漏洞 |

## 许可

[MIT](../LICENSE)。Copyright (c) 2026 JE-Chen。随附的第三方组件列在 [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md) 中。
