<p align="center">
  <img src="https://raw.githubusercontent.com/Jeffrey-Tool-Projects/Imervue/main/Imervue.ico" alt="Imervue 로고" width="112" height="112">
</p>

<h1 align="center">Imervue</h1>

<p align="center">
  탐색, 정리, 현상, 그리기, 동영상 자르기까지 한곳에서. 사진이 가득한 폴더를 위한 데스크톱 앱입니다.
</p>

<p align="center">
  <a href="../README.md">English</a> ·
  <a href="README_zh-TW.md">繁體中文</a> ·
  <a href="README_zh-CN.md">简体中文</a> ·
  <a href="README_ja.md">日本語</a> ·
  <strong>한국어</strong> ·
  <a href="README_es.md">Español</a> ·
  <a href="README_fr.md">Français</a> ·
  <a href="README_de.md">Deutsch</a> ·
  <a href="README_pt-BR.md">Português (BR)</a> ·
  <a href="README_ru.md">Русский</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/Imervue/"><img src="https://img.shields.io/pypi/v/Imervue" alt="PyPI 버전"></a>
  <a href="https://imervue.readthedocs.io/en/latest/"><img src="https://readthedocs.org/projects/imervue/badge/?version=latest" alt="문서 빌드 상태"></a>
  <img src="https://img.shields.io/badge/python-%3E%3D3.11-blue" alt="Python 3.11 이상">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey" alt="Windows, macOS, Linux">
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT 라이선스"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_ko.mp4"><img src="../Description/Images/intro_ko.webp" alt="소개 영상: Imervue에서 이미지를 보고, 평가하고, 보정하고, 그리고, 영상을 자르는 모습" width="800"></a>
</p>

<p align="center">
  <a href="../Description/Video/intro_ko.mp4"><strong>소개 영상 보기</strong></a> (1분 남짓, 소리 없음)<br>
  다른 언어: <a href="../Description/Video/intro_en.mp4">English</a>, <a href="../Description/Video/intro_zh-tw.mp4">繁體中文</a>, <a href="../Description/Video/intro_zh-cn.mp4">简体中文</a>, <a href="../Description/Video/intro_ja.mp4">日本語</a>
</p>

Imervue는 그래픽 카드로 화면을 그려 사진이 많은 폴더도 빠르게 엽니다. 별점과 선별, 태그와 검색, 비파괴 현상, 그림 그리기, 동영상 자르기까지 나머지 작업도 모두 같은 창에서 할 수 있습니다. 내 컴퓨터에서 실행되고 계정이 필요 없으며, 직접 덮어쓰기를 고르기 전까지는 원본 파일을 건드리지 않습니다.

이 프로젝트는 활발히 개발 중이며 PyPI에는 Pre-Alpha로 표시되어 있습니다.

## GIF로 따라 하는 다섯 가지 예제

[풍경 사진 18장(ZIP, 10.4 MiB)](../Description/Examples/landscapes.zip)을 내려받아 압축을 풀고 폴더를 Imervue로 끌어다 놓으세요. 동영상 편집에는 [소개 영상(MP4)](../Description/Video/intro_ko.mp4)을 내려받아 사용하세요.

| GIF 시연 | 따라 하기 |
|---|---|
| [별점 매기기](../Description/Images/ko/rate.gif) | `DSC_2101.jpg`를 선택하고 `5`를 눌러 별 다섯 개를 주세요. `DSC_2106.jpg`에도 별 다섯 개를 주세요. `P`를 누르면 선택한 사진에 보관 표시가 생깁니다. |
| [별 다섯 개짜리 사진 찾기](../Description/Images/ko/filter.gif) | `Ctrl+Shift+P`를 누르고 ‘평가별’을 입력하세요. ★★★★★ 를 선택하고 `Enter`를 누르면 방금 평가한 두 장만 남습니다. |
| [보정 전후 비교하기](../Description/Images/ko/develop.gif) | **수정** 탭에서 `DSC_2106.jpg`를 열고 대비를 높이세요. `\` 키를 누르고 있으면 원래 색조가 보이고 놓으면 보정 결과가 보입니다. |
| [호수 위에 꽃 그리기](../Description/Images/ko/paint.gif) | **페인트** 탭에서 `DSC_2101.jpg`를 여세요. 새 레이어에 짙은 색으로 나뭇가지를 그리고 분홍색 꽃을 찍어 주세요. 레이어를 숨기면 원래 호수 풍경이 보입니다. |
| [영상 자르기](../Description/Images/ko/cut.gif) | **동영상 편집** 탭에서 MP4를 열고 `00:43`에서 `I`를, `00:49`에서 `O`를 누르세요. `A`로 구간을 추가하고 `P`로 미리 보세요. GIF를 선택해 그림을 그리는 6초 구간을 내보내세요. |

## 창 구성

| 탭 | 할 수 있는 일 |
|---|---|
| **Imervue** | 폴더 탐색, 이미지와 동영상 보기, 별점, 선별, 태그, 검색, 일괄 작업 |
| **수정** | 슬라이더, 커브, LUT, 마스크로 사진 현상, 자르기, 리터치, 주석 |
| **페인트** | 브러시와 레이어로 그리기, 만화 제작, 프레임 애니메이션, PSD 열기와 저장 |
| **동영상 편집** | 동영상을 편집하고 멀리 떨어진 구간도 미리 본 뒤 MP4, WebM, GIF 또는 오디오로 내보내기 |
| **퍼펫** | 2D 캐릭터에 리그를 만들고 움직이기. **도구 > 작업 공간**에서 엽니다 |
| **데스크톱 펫** | 그 캐릭터를 데스크톱에 띄우기. **도구 > 작업 공간**에서 엽니다 |

## 설치

Python 3.11 이상과 OpenGL을 지원하는 그래픽 드라이버가 필요합니다. OpenGL을 쓸 수 없으면 `--software_opengl`을 붙여 시작하세요.

```bash
pip install Imervue
python -m Imervue
```

Windows에서는 바로 실행할 수 있는 프로그램을 써도 됩니다. [릴리스 페이지](https://github.com/Jeffrey-Tool-Projects/Imervue/releases)에서 `Imervue-windows-x64-<version>.zip`을 내려받아 압축을 풀고 `Imervue.exe`를 실행하세요.

소스에서 실행하려면:

```bash
git clone https://github.com/Jeffrey-Tool-Projects/Imervue.git
cd Imervue
pip install -r requirements.txt
python -m Imervue
```

일부 기능에는 기본으로 설치되지 않는 패키지가 필요합니다. 패키지가 없으면 Imervue가 알려 주며, 그 자리에서 설치하겠느냐고 물어보는 경우도 많습니다.

| 패키지 | 추가되는 기능 |
|---|---|
| `pillow-heif`, `pillow-jxl-plugin` | HEIC / HEIF 및 JPEG XL 파일 |
| `opencv-python<5` | HDR 병합, 파노라마, 포커스 스태킹, 복원 브러시, 얼굴 검출 |
| `onnxruntime`, `huggingface_hub` | 설명으로 검색, 자동 태그, AI 확대 |
| `reportlab` | 인쇄 레이아웃 |
| `sounddevice`, `mediapipe` | 퍼펫의 립싱크와 웹캠 추적 |
| [Rigora](https://github.com/Jeffrey-Tool-Projects/Rigora) | 퍼펫과 데스크톱 펫 작업 공간. 두 탭에 **Rigora 설치** 버튼이 있습니다 |

PyPI wheel과 Windows 실행 프로그램에는 현상과 페인트를 더 빠르게 하는 컴파일된 커널이 들어 있습니다. 소스에서 빌드하는 방법은 [사용 설명서](https://imervue.readthedocs.io/en/latest/ko/index.html)에 있습니다.

## 첫걸음

1. **폴더를 엽니다.** **파일 > 폴더 열기**를 고르거나 폴더를 창에 끌어다 놓습니다.
2. **썸네일을 클릭합니다.** 사진이 캔버스 전체에 표시됩니다. 휠로 확대·축소하고, 드래그해 화면을 옮기고, 방향키로 다음 사진으로 넘어가고, `Esc`로 썸네일 그리드로 돌아갑니다.
3. **키보드로 촬영분을 정리합니다.** `1`–`5`로 별점을 매기고, `P`로 고르고, `Shift+X`로 거부하고, `F1`–`F5`로 색상을 지정합니다. 그런 다음 **필터 더 보기**에서 원하는 것만 표시합니다. 표시 키나 `Delete`를 길게 눌러도 한 번만 실행됩니다.
4. **수정 탭에서 사진을 현상합니다.** 슬라이더는 파일을 바꾸지 않습니다. `E`를 누르면 이 탭의 그리기 도구가 바로 열립니다.
5. **저장합니다.** **사본 저장…** 버튼을 누르거나, 여러 장이라면 사진을 선택하고 우클릭 > **일괄 작업** > **일괄 내보내기**를 고릅니다.

찾는 명령이 보이지 않나요? `Ctrl+Shift+P`를 누르면 모든 메뉴 항목과 단축키가 나오는 명령 팔레트가 열립니다.

![평점으로 거르는 명령이 나열된 명령 팔레트](../Description/Images/ko/palette.webp)

## 자세히 보기

### 탐색과 정리

![별점, 색상 라벨, 선별 표시가 붙은 썸네일 그리드로 폴더를 연 화면](../Description/Images/ko/browse.webp)

- JPEG, PNG, TIFF, WebP, AVIF, GIF, SVG, PSD, JPEG 2000 등 다양한 형식과 주요 제조사의 카메라 RAW를 열고, 동영상을 소리와 함께 재생
- 썸네일 그리드, 정렬 가능한 리스트, 이미지 두 장 나란히 보기, 오른쪽에서 왼쪽으로 읽는 만화용 양면 보기, 보조 모니터 미러
- 마우스 오른쪽 버튼 또는 Shift + F10으로 사진 메뉴 열기
- 목록 순서로 경로를 복사합니다. 썸네일이 표시된 후에도 원본 열기를 다시 시도할 수 있습니다
- 사진 위치를 다시 지정하거나 목록에서 제외해도 평점과 메모가 유지됩니다
- 최근에 본 썸네일은 보관하고 화면 밖의 썸네일을 만들지 않고도 파일 정보를 표시합니다
- 필터나 이름을 바꿔도 선택 상태를 유지하고 파일을 교체하면 썸네일을 갱신합니다
- 다른 앱에서 미리 불러온 사진을 교체하면 새 사진에 저장된 편집 내용을 적용해 표시합니다
- 일부 날짜가 표시되지 않아도 선택을 유지한 채 해상도, 파일 크기 또는 수정 날짜로 정렬
- 스크롤하면서 별점과 색상 라벨을 확인하세요. 표시를 바꾸면 정렬된 목록에서 사진 위치가 바로 바뀝니다.
- 목록에서 삭제를 취소해도 선택 항목과 정렬 순서 유지
- Esc로 마지막에 본 사진으로 돌아가면 정렬이 끝나도 해당 행이 화면에 표시됨
- 대부분의 PNG 사진은 픽셀을 디코딩하지 않고 해상도순으로 정렬할 수 있습니다
- 별점, 즐겨찾기, 색상 라벨, 픽 / 거부 플래그, 계층 태그, 앨범, 북마크, 메모
- 파일 이름, 수정 날짜, 평점, 즐겨찾기로 필터링하는 동안 백그라운드에서 누락된 사진을 확인합니다
- 단축키로 별점을 지정하거나 사진을 선택 또는 거부한 후 다음 사진으로 자동 이동하는 옵션
- 컬링 시 삭제 대기 중인 사진은 건너뜁니다. 파일 트리에서 다른 사진을 삭제해도 현재 사진은 그대로 유지됩니다. 큰 폴더에서 사진을 한 장씩 삭제할 때마다 썸네일 색인 전체를 다시 만들 필요가 없습니다.
- 필터로 숨긴 사진도 파일 트리에서 삭제한 뒤 되돌릴 수 있습니다
- 삭제 대기 중인 항목이 있는 폴더는 파일 트리에 남습니다
- 스마트 앨범, 유사 이미지 검색, 설명으로 검색, 타임라인·달력·지도 보기
- 이름 변경, 변환, 내보내기, 위치 정보 추가, 메타데이터 제거를 일괄 처리합니다. Imervue에서 사진을 옮기거나 이름 변경을 감지하면 별점과 태그를 유지합니다
- 별점, 제목, 키워드, 색상 라벨을 XMP로 Lightroom, Bridge, darktable, digiKam과 주고받기
- JPEG를 삭제해도 RAW 원본과 공유하는 XMP 파일은 유지
- 삭제 대기 중 변경되었거나 확인할 수 없는 사진과 관련 파일은 그대로 유지. 목록에서 Delete 키를 누르면 파일과 썸네일의 버전도 비교합니다.

### 원본을 지키는 현상

![노출, 대비, 채도를 조정한 수정 탭](../Description/Images/ko/modify.webp)

- 노출, 화이트 밸런스, 톤 영역, 톤 커브, `.cube` LUT, 스플릿 토닝, 로컬 마스크, 레이어는 사진별 레시피로 보관되므로 언제든지 바꾸거나 초기화할 수 있습니다
- 선택한 사진에 프리셋을 한 번에 적용하거나 변경한 항목만 병합하세요. 썸네일과 필름 스트립에서도 결과를 확인할 수 있습니다
- 프리셋을 저장하거나 이름을 바꿀 수 있습니다. 같은 이름으로 저장하면 덮어쓸지 먼저 확인합니다
- 폴더에 추가되는 사진에 프리셋을 일괄 적용하세요. 하위 폴더도 포함할 수 있습니다
- 복원 브러시, 복제 도장, 렌즈 보정, 노이즈 감소, HDR 병합, 파노라마, 포커스 스태킹은 새 파일로 저장합니다
- **원본 덮어쓰기**는 먼저 확인을 받으며, **파일 > 덮어쓴 파일 복원…** 메뉴로 이전 버전을 되살릴 수 있습니다
- 원본이 다른 사진으로 바뀐 것을 감지하면 덮어쓰기를 중단합니다

### 그리기와 애니메이션

![도구 팔레트와 색상 패널이 보이는 페인트 탭](../Description/Images/ko/paint.webp)

- **페인트**에는 27가지 도구, 필압을 감지하는 브러시, 마스크, 클리핑과 블렌드 모드, 만화 컷과 톤과 속도선, 오니언 스킨이 있는 프레임 스트립, 타임랩스 녹화 일시 정지와 재개, 미리 보기, 내보낼 파일 크기 예측, 자동 저장이 있습니다
- **퍼펫**은 PNG나 PSD로, 또는 Live2D 공식 SDK를 이용해 Live2D Cubism 모델로 리그를 만들고, 모션을 녹화하고 OBS로 송출합니다. **데스크톱 펫**은 같은 리그를 데스크톱에서 실행합니다

### 동영상 편집

![타임라인에 구간 두 개가 있는 동영상 편집 탭](../Description/Images/ko/video.webp)

- 원본 파일을 그대로 두고 구간을 다듬거나 분할·복제하고 순서를 바꿉니다. 속도, 크기, 회전, 볼륨도 조절합니다. 변경되지 않은 원본 동영상을 다시 열면 컷 목록이 복원됩니다.
- `P`로 편집 결과를 미리 보고 원본이나 미리보기에서 `Ctrl+G`로 원하는 시간으로 이동하세요. `Delete`를 길게 눌러도 한 구간만 제거됩니다.
- 목록이 길면 번호로 편집 지점을 선택할 수 있습니다. 미리보기와 내보내기 모두 오디오가 끊긴 부분을 무음으로 유지합니다.
- 동영상 소리를 꺼도 M4A 볼륨은 조절할 수 있습니다. 진행률이 표시되기 전에도 내보내기를 취소할 수 있습니다.
- Windows에서 수백 개의 구간을 한꺼번에 미리 보고 내보낼 수 있습니다. 짧은 구간도 시간이 어긋나지 않으며 시작 지점의 정지 화면을 유지합니다.
- 동영상 편집에서 빈 트랙이나 프레임 부족을 감지하면 기존 파일을 유지합니다. 동영상과 타임랩스 모두 내보내는 동안 대상 파일이 바뀌면 덮어쓰지 않습니다.
- 현재 프레임을 동영상과 같은 폴더에 PNG로 저장하면서 편집을 계속할 수 있습니다. 파일 이름이 겹치면 번호를 붙입니다. 동영상 편집의 저장 메시지에 마우스 포인터를 올리면 전체 경로를 볼 수 있습니다.

## 알아 두면 좋은 키

| 키 | 동작 |
|---|---|
| `Left` / `Right` | 이전 / 다음 이미지 |
| `Esc` | 썸네일로 돌아가기 |
| `F` / `Shift+Tab` | 전체 화면 / 이미지만 남기고 모두 숨기기 |
| `W` / `Shift+W` / `Home` | 너비에 맞춤 / 높이에 맞춤 / 이미지 전체 맞춤 |
| `1`–`5` / `0` | 별점 / 즐겨찾기 |
| `P` / `Shift+X` / `U` | 픽 / 거부 / 플래그 지우기 |
| `F1`–`F5` | 색상 라벨 |
| `E` / `R` | 수정 탭에서 주석 달기 / 시계 방향 회전 |
| `Ctrl+F` / `Ctrl+G` | 이름으로 검색 / 번호로 이동 |
| `Ctrl+L` | 그리드와 리스트 전환 |
| `Delete` / `Ctrl+Z` | 삭제 / 실행 취소가 가능한 마지막 작업 되돌리기. `파일` > `휴지통`에서 복원합니다. 경로를 확인할 수 있습니다. 보관한 사진은 원래 위치로 돌아갑니다 |
| `Ctrl+Shift+P` | 명령 팔레트 |

모든 키는 **도움말 > 키보드 및 마우스 단축키**에 있으며, **파일 > 키보드 단축키**에서 바꿀 수 있습니다.

## 명령줄

```bash
python -m Imervue photo.jpg          # 이미지 열기. 여러 파일은 각각 탭으로 열림
python -m Imervue path/to/folder     # 폴더 열기
python -m Imervue --new-window       # 이미 열린 창을 쓰지 않고 두 번째 창 시작
python -m Imervue --software_opengl  # 그래픽 카드 없이 실행
```

`Imervue.cli`는 창을 열지 않고 이미지 도구를 실행하므로 스크립트와 서버에서 쓸 수 있습니다.

```bash
python -m Imervue.cli resize photos/ --max 1600 --out web/
python -m Imervue.cli watermark a.jpg --text "(c) Me" --corner bottom-right
python -m Imervue.cli crop a.jpg --x 0 --y 0 --width 800 --height 600
```

| 분류 | 하위 명령 |
|---|---|
| 변환과 크기 | `convert`, `resize`, `thumbnail`, `optimize`, `auto-orient`, `strip` |
| 합치기와 표시 | `watermark`, `collage`, `anaglyph`, `frame` |
| 보정 | `crop`, `rotate`, `levels`, `curve`, `auto-color-balance`, `channel-mixer`, `local-contrast`, `clahe`, `dehaze`, `split-toning`, `tone-equalizer`, `detail-equalizer`, `filmic-tonemap`, `graduated-density`, `lens-correction`, `defringe`, `film-negative` |
| 효과 | `dither`, `distort`, `painterly`, `solarize`, `glow`, `velvia`, `emboss`, `colormap`, `false-color`, `gradient-map`, `posterize`, `film-grain`, `pixel-sort`, `polar`, `kaleidoscope`, `frosted-glass` |
| 보고 | `info`, `stats`, `metadata`, `xmp`, `gps`, `dominant-colors`, `sharpness`, `statistics`, `histogram`, `ocr`, `ela` |
| 폴더와 장소 | `list-images`, `search`, `similar`, `collection-stats`, `reverse-geocode` |
| 동영상과 퍼펫 | `video-frame`, `puppet-from-png`, `puppet-inspect`, `puppet-validate`, `puppet-schema` |
| 연속 처리 | `preset`, `pipeline`, `list-ops` |

`python -m Imervue.cli <subcommand> --help`를 실행하면 옵션 목록이 나옵니다. 결과 파일은 원본 옆이나 `--out`으로 지정한 폴더에 저장되며, `--overwrite`를 붙이지 않는 한 이미 있는 파일은 그대로 둡니다.

## MCP 서버

Imervue에는 [Model Context Protocol](https://modelcontextprotocol.io) 서버가 들어 있어, AI 어시스턴트가 창 없이도 이미지 도구를 쓸 수 있습니다. 프로젝트 설정을 읽는 클라이언트라면 저장소의 `.mcp.json`이 서버를 설정해 줍니다. 그 밖의 클라이언트에서는 MCP 설정에 다음을 추가하세요.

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

| 분류 | 도구 |
|---|---|
| 읽기 | `list_images`, `read_image_metadata`, `read_xmp_tags`, `image_thumbnail`, `extract_gps`, `reverse_geocode`, `ocr_text`, `extract_video_frame` |
| 분석 | `image_statistics`, `quality_metrics`, `read_histogram`, `sharpness_score`, `dominant_colors`, `error_level_analysis` |
| 찾기 | `search_images`, `find_similar`, `collection_stats` |
| 변환과 합치기 | `convert_format`, `resize_image`, `crop_image`, `rotate_image`, `apply_watermark`, `apply_frame`, `build_collage` |
| 보정 | `levels_image`, `curve_image`, `auto_color_balance_image`, `channel_mixer_image`, `local_contrast_image`, `clahe_image`, `dehaze_image`, `split_toning_image`, `tone_equalizer_image`, `detail_equalizer_image`, `filmic_tonemap_image`, `graduated_density_image`, `lens_correction_image`, `defringe_image`, `film_negative_image` |
| 효과 | `solarize_image`, `glow_image`, `velvia_image`, `emboss_image`, `colormap_image`, `false_color_image`, `gradient_map_image`, `posterize_image`, `dither_image`, `pixel_sort_image`, `polar_image`, `kaleidoscope_image`, `frosted_glass_image`, `film_grain_image`, `distort_image` |
| 퍼펫 | `puppet_from_png`, `puppet_inspect`, `puppet_validate`, `puppet_schema` |

프롬프트도 네 가지 제공합니다: `caption_image`, `suggest_edits`, `analyze_composition`, `flag_issues`.

## 플러그인

**플러그인 > 플러그인 다운로드**에서 AI 배경 제거, 노이즈 제거, 개체 제거, GPU 일괄 내보내기, 클라우드 공유, 스페인어 인터페이스 같은 추가 기능을 설치할 수 있습니다. 플러그인은 [Imervue_Plugins](https://github.com/Jeffrey-Plugin-Repos/Imervue_Plugins)에서 받아 오며, 업데이트가 있는 플러그인은 목록에 표시됩니다.

직접 만들려면 `plugins/`에 패키지를 넣고, 그 `__init__.py`에서 `plugin_class`를 `ImervuePlugin`의 서브클래스로 지정한 다음 필요한 훅을 재정의하세요.

| 훅 | 호출 시점 |
|---|---|
| `on_plugin_loaded`, `on_plugin_unloaded` | 플러그인이 시작된 뒤, 그리고 다시 로드되거나 창이 닫히기 전 |
| `on_build_main_tabs`, `on_build_menu_bar`, `on_build_context_menu` | 탭, 플러그인 메뉴, 우클릭 메뉴를 만들 때 |
| `on_folder_opened`, `on_image_loaded`, `on_image_switched`, `on_image_deleted` | 뷰어가 폴더를 열거나 이미지를 넘길 때 |
| `on_key_press` | 키를 누를 때마다. `True`를 반환하면 그 입력을 여기서 처리한 것으로 봅니다 |
| `on_pet_created` | 데스크톱 펫 창이 만들어졌을 때 |
| `on_app_closing` | 마지막 창이 닫힐 때 |
| `register_languages`, `get_translations` | 새 언어를 추가하거나 기존 언어에 문자열을 추가할 때 |

예제를 곁들인 전체 레퍼런스는 [PLUGIN_DEV_GUIDE.md](../PLUGIN_DEV_GUIDE.md)에 있습니다.

## 언어, 설정, 로그

인터페이스는 영어, 번체 중국어, 간체 중국어, 일본어, 한국어를 지원하며 스페인어는 플러그인으로 제공됩니다. **보기 > 언어**에서 바꾸면 바로 적용됩니다. 테마는 **파일 > 환경 설정**에 일곱 가지가 있고 기본은 모던 다크입니다.

설정은 프로그램 옆의 `user_setting.json`에 저장되며, **파일 > 프로필**에서 여러 벌의 설정을 따로 둘 수 있습니다. 문제가 생기면 **도움말 > 지원 번들 생성…** 메뉴로 로그와 설정을 zip으로 저장하세요. 개인 경로와 자격 증명은 제거됩니다. 이 파일을 [이슈](https://github.com/Jeffrey-Tool-Projects/Imervue/issues)에 첨부해 주세요.

## 문서

| 문서 | 내용 |
|---|---|
| [사용 설명서](https://imervue.readthedocs.io/en/latest/ko/index.html) | 모든 기능, 메뉴 항목, 키, 옵션을 10개 언어로 설명 |
| [퍼펫 가이드](../puppet_guide.md) | 첫 리그부터 OBS 라이브 방송까지 따라 하기 |
| [플러그인 가이드](../PLUGIN_DEV_GUIDE.md) | 플러그인 작성과 배포 |
| [아키텍처](../architecture.md) | 기여자를 위한 코드 구성 설명 |
| [보안 정책](../SECURITY.md) | 취약점을 비공개로 보고하는 방법 |

## 라이선스

[MIT](../LICENSE). Copyright (c) 2026 JE-Chen. 함께 배포되는 서드파티 구성 요소는 [THIRD_PARTY_LICENSES.md](../THIRD_PARTY_LICENSES.md)에 정리되어 있습니다.
