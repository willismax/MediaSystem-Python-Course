# W14–15 從 PRD 到短影音：教學動畫（HyperFrames）

三支無聲教學動畫，上課時由老師口述搭配，並嵌入 `docs/labs/w14-15/` 的網頁實驗室。
用 [HyperFrames](https://github.com/heygen-com/hyperframes)（「寫 HTML，渲染成影片」）製作，版本 **0.9.45**；做法與 `../w13/` 相同，但這個資料夾自成一套（不引用 w13 的檔案）。

| 資料夾 | 主題 | 長度 | 成品 |
| --- | --- | --- | --- |
| `w1415-1-prd-to-storyboard/` | 從 PRD 到分鏡：一頁 PRD（一句話定位、使用者與痛點、Demo 流程 4 步、成功指標）→ 對應 Core Message／Hook・Context／Process／Result → 30 秒時間預算 → `storyboard.csv` 五列 → 兩條開工規則 | 46 s | `docs/labs/w14-15/media/w1415-1-prd-to-storyboard.mp4` |
| `w1415-2-asset-contract/` | 素材包是輸入契約：資料夾結構、ID 不變／檔名改版、`ASSET_LOG.csv` 欄位與三個問題、分鏡（需求）對素材表（供給）、preflight 的 PASS／WARNING／ERROR、Original／AI-assisted／AI-generated、同意範圍、「腳本 PASS ≠ 合法授權」 | 48 s | `docs/labs/w14-15/media/w1415-2-asset-contract.mp4` |
| `w1415-3-ai-motion-loop/` | 和 AI 一起做動態圖像：九步流程（Brief → 提示 → AI 寫 HTML → lint → preview → 你檢查 → render → ffprobe → AI_USAGE.md）、程式碼卡、拖時間軸、確定性（不用 Math.random／Date.now）、9:16 安全區 | 48 s | `docs/labs/w14-15/media/w1415-3-ai-motion-loop.mp4` |

規格：1280×720、30 fps、H.264 yuv420p、無音軌、moov 在檔頭（可邊下載邊播）。

欄位名稱以 `course-115-v2/templates/` 為準（`PROJECT_PRD.md` 第 9 節、`VIDEO_BRIEF.md`、`storyboard.csv`、`ASSET_LOG.csv`、`AI_VIDEO_PROMPT.md`）。三支共用同一個虛構範例「空教室雷達」：分鏡 S01–S05 的 `asset_ids` 是 VID001、IMG001、VID002、IMG002、IMG003；第 2 支刻意讓 ASSET_LOG 少了 IMG002、多了沒用到的 IMG004。

### 畫面上的數字

| 項目 | 數值 |
| --- | --- |
| 時間預算（第 1 支） | Hook 0–3（3 s）、Context 3–8（5 s）、Process 8–20（12 s）、Result 20–26（6 s）、Close 26–30（4 s），合計 30 s；條寬 38.4 px/s |
| S03 鏡頭（第 3 支） | `data-start="8"`、`data-duration="12"` → 8–20 s；12 s × 30 fps = 360 格 |
| 安全區（第 3 支，本課建議值） | 720×1280 畫面上 160 px、下 320 px、左右 64 px；示意圖縮放 0.36 倍（57.6／115.2／23.04 px） |
| 確定性示意（第 3 支） | 第 90 格 = 3 s × 30 fps；紅色兩框用不同種子（示意「兩次結果不同」），綠色兩框用同一個種子 42 |

## 需求

- Node.js ≥ 22、FFmpeg
- 渲染用的 Chrome：`npx hyperframes browser ensure` 會自動下載；若電腦已經有 Chrome／Chromium，可用環境變數指定，例如
  `export HYPERFRAMES_BROWSER_PATH=/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell`
- 只有「改了畫面上的中文字」才需要：Python 3 + `pip install fonttools brotli`，以及系統字型 Noto Sans CJK（Ubuntu：`sudo apt install fonts-noto-cjk`）

```bash
cd course-115-v2/animations/w14-15
npm install
npx hyperframes doctor        # 檢查 FFmpeg / Chrome
```

## 預覽

```bash
npm run preview:1             # = npx hyperframes preview w1415-1-prd-to-storyboard
npm run preview:2
npm run preview:3
# 只想看幾張靜態畫面：
npx hyperframes snapshot w1415-2-asset-contract --at 8,14,26,47 -o /tmp/snap
```

## 重新渲染

```bash
npm run lint                  # 三支都要 0 error（「nested_structure」「track_too_dense」是結構建議，可忽略）
npm run render                # 三支依序輸出到 docs/labs/w14-15/media/
# 或單支：
npx hyperframes render w1415-3-ai-motion-loop -o ../../../docs/labs/w14-15/media/w1415-3-ai-motion-loop.mp4 --fps 30 --crf 20
```

海報圖（`<同名>.jpg`）用 ffmpeg 從成品擷取一格：

```bash
M=../../../docs/labs/w14-15/media
ffmpeg -ss 38.5 -i $M/w1415-1-prd-to-storyboard.mp4 -frames:v 1 -q:v 3 -y $M/w1415-1-prd-to-storyboard.jpg
ffmpeg -ss 47   -i $M/w1415-2-asset-contract.mp4    -frames:v 1 -q:v 3 -y $M/w1415-2-asset-contract.jpg
ffmpeg -ss 11   -i $M/w1415-3-ai-motion-loop.mp4    -frames:v 1 -q:v 3 -y $M/w1415-3-ai-motion-loop.jpg
```

## 修改內容

- 每支動畫就是該資料夾的 `index.html`：上半是 HTML／CSS（文字都直接寫在裡面），下半的 `<script>` 用一條暫停的 GSAP timeline 排時間（`tl.fromTo(..., 秒數)`）。
- 每個段落是一個 `class="clip"` 的 `div`，`data-start`／`data-duration` 決定它出現的時間；整支長度是 `#root` 的 `data-duration`。
- 不可以用 `Math.random()`、`Date.now()`、計時器：渲染時是一格一格跳著 seek，畫面必須只由時間決定。數字跳動用 `assets/w1415-common.js` 的 `numText` 外掛；第 3 支的「拖時間軸」用同樣寫法的 `scrub` 外掛；需要「看起來隨機」就用 `W1415.seeded(種子)`。
- **改了中文字之後要重跑 `npm run fonts`**：`tools/build-fonts.py` 會掃三支的 HTML 與 `assets/*.js`，把用到的字從 Noto Sans CJK TC 裁成小字型檔（每支各一份）。Noto Sans CJK 沒有 `✗`，畫面上不要用；全形空白（U+3000）也不會被收進字型，請用 CSS 間距。
- 配色與字型跟課程網頁實驗室一致：底色 `#121212`、卡片 `#1b1b1a`、線 `#33322f`、文字 `#f2f0ea`／`#9c988f`、強調橘 `#ff7a1a`、正確綠 `#5fc48a`、錯誤紅 `#ff6b5e`；Noto Sans TC（標題 900、內文 500）＋ JetBrains Mono。
- GSAP 與字型都放在各專案的 `assets/`，渲染時不需要連外網。
