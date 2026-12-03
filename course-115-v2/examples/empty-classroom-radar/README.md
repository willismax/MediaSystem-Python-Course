# 範例專題：空教室雷達 — 從 PRD 到 9:16 專題短影音（W14–15）

> **示範專題，內容是虛構的**：學校、教室、課表、受訪人數、測試結果、App 畫面都是編的；沒有真實校名、人物或 Logo。
> 這個資料夾是**期末 Demo 短影音的完整範例**：把它整個複製一份，改成你們自己的專題。

期末考的形式是各組報告自己的專題（網站、App、遊戲、資料分析、AI 應用都可以），老師現場問技術問題。這支 30 秒短影音放在報告開場：用 PRD 的一句話定位當 Core Message，用 Demo 流程當鏡頭順序，用成功指標當結果。

成品：[`output/OUT001_empty-classroom-radar-short_v1.mp4`](output/OUT001_empty-classroom-radar-short_v1.mp4)（同一檔也在 `docs/labs/w14-15/media/example-short.mp4`，海報圖 `example-short.jpg`）

| 規格 | 值 |
|---|---|
| 畫面 | 720 × 1280（9:16）、30 fps、900 格 |
| 編碼 | MP4：H.264 yuv420p ＋ AAC 48 kHz 立體聲，moov 在檔頭（`+faststart`） |
| 長度／大小 | 30.000 s ／ 約 2.8 MB |
| 聲音 | 只有背景音樂（FFmpeg 合成，-20 LUFS），**沒有旁白**；旁白文字以燒錄字幕呈現 |

## 1. 資料夾地圖

```text
empty-classroom-radar/
├─ PROJECT_PRD.md        ① 一頁 PRD（W14 起點；技術提問準備在第 10 節）
├─ VIDEO_BRIEF.md        ② 規格、時間預算、旁白、視覺方向、備援
├─ storyboard.csv        ③ 6 個鏡頭；asset_ids 用「;」分隔，對到 ASSET_LOG
├─ ASSET_LOG.csv         ④ 14 個素材：來源、授權、AI 分類、工具與日期、修改
├─ AI_USAGE.md           ⑤ AI 使用紀錄（三筆關鍵紀錄＋錯誤與限制）
├─ PROMPTS/              ⑥ 每個動態圖像鏡頭的提示（AI_VIDEO_PROMPT 格式）
├─ source/mock-ui/       不覆寫的原始檔：示意畫面的 HTML／CSS
├─ image/                IMG001–003：示意畫面 PNG（720×1280）
├─ audio/                BGM001：背景音樂
├─ subtitle/             SUB001：字幕 SRT（與燒錄字幕同一份文字）
├─ output/               OUT001 成品 MP4；qa/frames-sheet.jpg 抽格檢查表
├─ tools/                重新產生素材與驗收的腳本（見第 3 節）
└─ hyperframes/          ⑦ 動態圖像＋合成（HyperFrames 0.9.45）
   ├─ package.json        npm 指令
   ├─ tools/              build-fonts.py（裁字型）、sync-assets.py（複製素材）
   └─ radar-short/
      ├─ index.html       主合成：掛 6 個鏡頭＋字幕＋BGM，含安全區除錯框
      ├─ compositions/    MOT001–MOT006 每個鏡頭一個子合成；captions.html 燒錄字幕
      └─ assets/          字型 FONT001/002、圖片與音樂副本、gsap、radar-common.js
```

`image/`、`audio/` 是正本；HyperFrames 規定素材要放在專案的 `assets/` 底下，所以 `npm run assets` 會複製一份過去。換素材時改正本、改 ASSET_LOG、再同步。

## 2. 對應 W14–15 的步驟

| 週次 | 步驟 | 本例的檔案 | 重點 |
|---|---|---|---|
| W14 | PRD → Core Message | `PROJECT_PRD.md` §1、§9 | 一句話定位直接變成影片唯一要講的事 |
| W14 | 腳本＋時間預算 | `VIDEO_BRIEF.md` §4 | Hook 0–3／Context 3–8／Process 8–20／Result 20–26／Close 26–30；旁白先念過計時 |
| W14 | 分鏡 | `storyboard.csv` | Demo 流程 4 步 → S03、S04 兩個鏡頭 |
| W14 | 素材包＋溯源 | `source/ image/ audio/ subtitle/`、`ASSET_LOG.csv` | 每個檔名都以 ID 開頭、帶版本號；來源與授權一行說清楚 |
| W14 | 預檢 | `tools/preflight.py` | 分鏡 ↔ 素材表對不對得上、檔案在不在 |
| W15 | AI 協助動態圖像 | `PROMPTS/`、`hyperframes/radar-short/compositions/` | 一次一個鏡頭；AI 寫 HTML 動畫，人負責檢查 |
| W15 | 合成 9:16 短影音 | `hyperframes/radar-short/index.html` | 鏡頭＋燒錄字幕＋BGM 一次輸出；`-c copy -movflags +faststart` |
| W15 | 驗收 QA | `tools/qa_video.py`、本頁第 5 節 | ffprobe、lint、抽格看安全區、揭露 |

## 3. 怎麼重新產生

需要：Node.js ≥ 22、FFmpeg、Python 3（`pip install playwright pillow fonttools brotli`）、系統字型 Noto Sans CJK（Ubuntu：`sudo apt install fonts-noto-cjk`）。

```bash
cd course-115-v2/examples/empty-classroom-radar

# 素材（只有改了示意畫面、音樂或字幕才需要）
python3 tools/render_mockups.py      # source/mock-ui/*.html → image/IMG00x_*_v1.png
bash tools/make_bgm.sh               # → audio/BGM001_calm-loop_v1.m4a
python3 tools/captions.py            # → subtitle/SUB001_captions_v1.srt ＋ 燒錄字幕 captions.html
python3 tools/preflight.py           # 分鏡 ↔ 素材表預檢，要 0 ERROR

# 動態圖像與合成
cd hyperframes
npm install
export HYPERFRAMES_BROWSER_PATH=/path/to/chrome   # 可省略：npx hyperframes browser ensure 會自動下載
npm run assets                       # 把 image/、audio/ 同步進 radar-short/assets/
npm run fonts                        # 改過畫面上的中文字就要重跑，否則缺字
npm run lint                         # 要 0 error
npm run preview                      # 瀏覽器預覽，可拖時間軸
npm run render                       # → hyperframes/renders/radar-short.mp4（約 1 分鐘）
npm run render:debug                 # 疊上安全區除錯框的版本（變數 showSafeArea=true）

# 成品：搬 moov 到檔頭（不重新編碼）、做海報圖、驗收
cd ..
ffmpeg -i hyperframes/renders/radar-short.mp4 -c copy -movflags +faststart output/OUT001_empty-classroom-radar-short_v1.mp4
ffmpeg -ss 2 -i output/OUT001_empty-classroom-radar-short_v1.mp4 -frames:v 1 -q:v 3 output/poster.jpg
python3 tools/qa_video.py            # ffprobe 規格檢查＋抽 12 格疊安全區 → output/qa/frames-sheet.jpg
```

**旁白**：本例刻意不做旁白音軌（字幕承載旁白文字），也就是 Video Brief 裡的降級版本。你的專題請**自己錄音或用 TTS**：把錄好的檔案登記成 `VO001_narration_v1.m4a`，在 `index.html` 加一個 `<audio id="vo" ...>`，並把 BGM 的 `data-volume` 調到 0.4 左右；錄完要重新對字幕時間。若有組員的聲音或臉，先填 `templates/CONSENT_RECORD.md`。

**改內容**：文字直接改 `compositions/*.html`；時間在每個檔案下方的 `tl.fromTo(..., 秒數)`（鏡頭內的相對秒數），鏡頭的起點與長度在 `index.html` 的 `data-start`／`data-duration`。動畫不能用 `Math.random()`、`Date.now()`、計時器。

## 4. 素材一覽（摘自 ASSET_LOG.csv）

| ID | 檔案 | 分類 | 用在 |
|---|---|---|---|
| IMG001–003 | `image/IMG00x_*_v1.png` | AI-assisted（AI 寫 HTML，截圖產生） | S03、S04 |
| BGM001 | `audio/BGM001_calm-loop_v1.m4a` | AI-assisted（AI 寫 FFmpeg 指令合成） | 全片 |
| SUB001 | `subtitle/SUB001_captions_v1.srt` | AI-assisted | 全片 |
| FONT001–002 | Noto Sans CJK TC 子集 woff2 | Original（SIL OFL 1.1） | 全片 |
| MOT001–006 | `hyperframes/radar-short/compositions/MOT00x_*_v1.html` | AI-generated（經檢查修正） | S01–S06 各一 |
| OUT001 | `output/OUT001_empty-classroom-radar-short_v1.mp4` | AI-assisted（合成成品） | 成品 |

`MOT` 登記的是**每個鏡頭的動態圖像原始檔**（子合成 HTML）；HyperFrames 把六個鏡頭、字幕、BGM 一次渲染成 OUT001，所以沒有另外存每個鏡頭的 MP4。需要單獨的鏡頭影片時：`npx hyperframes render radar-short --start 8 --end 14 -o renders/MOT003.mp4`。

## 5. QA 結果（2026-12-03）

### 5.1 ffprobe（`tools/qa_video.py`）

```text
PASS   解析度 720×1280                 720×1280
PASS   影格率 30 fps                   30/1
PASS   影像編碼 H.264 yuv420p           h264 yuv420p
PASS   聲音編碼 AAC                     aac
PASS   長度 30 s ± 0.1                30.000 s
PASS   檔案 ≤ 6 MB                    2.82 MB
PASS   faststart（moov 在 mdat 前）     moov@36 mdat@27328
```

```json
{"streams": [{"codec_name": "h264", "width": 720, "height": 1280, "pix_fmt": "yuv420p", "r_frame_rate": "30/1"},
             {"codec_name": "aac", "sample_rate": "48000", "channels": 2}],
 "format": {"duration": "30.000000", "size": "2823554"}}
```

聲音：整片 -20.2 LUFS、峰值 -11.5 dBFS（`ffmpeg -af ebur128=peak=true`）。

### 5.2 `npx hyperframes lint`

```text
◆  Linting radar-short/8 files
  ⚠ [compositions/captions.html] timeline_track_too_dense: Track 2 has 10 timed elements in this HTML file.
◇  0 error(s), 1 warning(s)
```

這個警告是建議把字幕拆小檔；HyperFrames 的寫法建議「所有字幕放在同一個 captions 宿主」，所以保留。

`npx hyperframes check` 另外列出 23 個 `outside_safe_zone` 警告：那是 **TikTok／YouTube Shorts 的平台安全區**（右側按鈕欄、上方搜尋列），比課程規定（上 160／下 320／左右 64）更嚴。本片用途是期末現場播放，只要求課程安全區；要上那些平台時，右側要再讓出約 120 px。`contrast` 檢查 24/24 通過。

### 5.3 預檢（`tools/preflight.py`）

```text
PASS    storyboard.csv 欄位與範本一致（10 欄）
PASS    ASSET_LOG.csv 欄位與範本一致（10 欄）
PASS    ASSET_LOG 共 14 個 id，沒有重複
PASS    分鏡用到的 11 個 id 都在 ASSET_LOG 裡
PASS    沒有登記了卻沒用到的素材（字型、成品除外）
PASS    ASSET_LOG 的 14 個檔案都存在
PASS    每個素材都有 source 與 license_or_consent
PASS    6 個鏡頭時間連續，總長 30 s

結果：8 PASS、0 WARNING、0 ERROR → 通過
```

故意弄壞的副本（重複 ID、分鏡寫了不存在的 IMG009、鏡頭時間重疊）會得到對應的 ERROR，結束代碼 1。

### 5.4 抽格檢查（12 格：0.1、1.5、4.5、7、9.5、12.5、15.5、18.5、21、24.5、27.5、29.9 s）

`output/qa/frames-sheet.jpg`（紅色區域＝安全區外）。逐格看過：

| 項目 | 結果 |
|---|---|
| 安全區 | 所有標題、步驟、截圖卡片、數字、字幕、片尾揭露都在虛線框內；下方 320 px 只有淡色雷達圈裝飾。另用 `render:debug`（除錯框開啟）抽 9.5 s 確認卡片左右邊緣剛好對齊 64 px 界線 |
| 溢出 | 沒有文字被裁切；最長的步驟標題（「打開雷達，綠色＝空著」）寬約 540 px，在 592 px 內 |
| 缺字（豆腐方塊） | 無。片中避開了 Noto Sans CJK 沒有的「✗」與全形空白 |
| 可讀性 | 標題 44–96 px、大數字 116–250 px、字幕 36 px 白字深底；揭露小字 22–26 px 停留 2 秒以上 |
| 內容一致 | 6.5 分鐘、28 秒、32 人、8 人、A305 空到 15:10 與 PRD、分鏡、字幕一致；長條比例 330:24 ≈ 390:28 |
| 第 0 格 | 已經是完整問句（當縮圖用） |

第一次輸出時抽格發現：**開場雷達的掃描扇形繞錯中心、跑到圓外**（SVG 要用 GSAP 的 `svgOrigin`），修正後重新輸出。過程記在 `AI_USAGE.md` 紀錄三。

### 5.5 還沒做／要你自己做的

- [ ] 在另一台裝置（手機）播放成品（Video Brief 驗收最後一項）
- [ ] 錄旁白並重新對時間（本例無旁白）
- [ ] 教師／組員從頭到尾親自看一次、聽一次（上述檢查由 AI agent 執行）

## 6. 複製成你的專題時

1. 先寫 `PROJECT_PRD.md`，**Demo 流程寫 3–5 步**，再寫 `VIDEO_BRIEF.md` 的時間預算與旁白，念過計時。
2. 換掉 `image/` 的示意畫面：用你們真的跑起來的畫面（截圖或錄影），檔名照 `<ID>_<描述>_v<版本>`。
3. 每加一個素材就在 `ASSET_LOG.csv` 加一列；跑 `python3 tools/preflight.py` 到 0 ERROR。
4. 照 `PROMPTS/` 的格式一次請 AI 做一個鏡頭；每次都 lint、snapshot、用眼睛看。
5. 片尾保留 AI 揭露；`AI_USAGE.md` 寫你們自己的三筆紀錄。
