# 動態圖像提示：S03（MOT003）

> 依 `../../../templates/AI_VIDEO_PROMPT.md` 的格式填寫，2026-12-03。
> 誠實說明：本範例實際上是教師用**一則整體任務指示**請 AI agent（Claude Code）一次做完六個鏡頭；這份逐鏡提示是把 agent 實際採用的規格（位置、秒數、顏色）整理回範本格式，可直接拿來單獨重做這個鏡頭。學生做的時候請一次送一個鏡頭。
> 「內容」三行直接從 `storyboard.csv` 的 S03 複製。產出檔案：`hyperframes/radar-short/compositions/MOT003_demo-map-detail_v1.html`（ASSET_LOG `MOT003`）。

```text
使用 /hyperframes 製作一段動態圖像，之後要放進我的專題短影音。

【規格】
- 畫面 720×1280（9:16），30 fps，長度 6 秒
- 這是分鏡表的 S03 鏡頭，時間 8–14 秒。做成子合成 compositions/MOT003_demo-map-detail_v1.html，由 index.html 用 data-composition-src 掛在 data-start="8"，和其他鏡頭、字幕、BGM 一起輸出
- 背景透明（由 index.html 的 #F4F7FB 淺色底＋淡雷達圈負責），主色：綠 #16A34A＝空著、紅 #E5484D＝上課中、藍 #2563EB、黃 #FFC53D（標示框）、文字 #172033
- 字型 Noto Sans TC（繁體中文），只用 assets/fonts/FONT001（500）與 FONT002（900）；字要大，手機上看得清楚：標題 ≥ 44px，說明 ≥ 28px
- 重要文字、字幕都要在安全區內：上 160px、下 320px、左右 64px 以內不放重要內容
- 字幕由另一個 captions 子合成負責，字幕框佔 y 816–944，所以這個鏡頭的內容請放在 y 160–800 之間

【內容】（直接從分鏡表複製）
- 畫面：步驟 1：地圖截圖從全景推近，黃框圈出三個綠色教室；3 秒後交叉淡入步驟 2：教室詳情，黃框依序圈「空到 15:10」「插座：有」
- 畫面文字：① 打開雷達，綠色＝空著／② 點一間，看空到幾點
- 旁白（不用做聲音，只要對齊時間）：打開空教室雷達，綠色就是現在空著。點一下，看得到空到幾點、有沒有插座。
- 動作節奏：0–3 秒步驟 1：地圖截圖從全景（截圖區域 x0 y40 寬720）緩慢推近到（x30 y300 寬660），1.3 秒起黃框依序圈出 A305、B210、C402 三個綠色教室；2.85 秒交叉淡入步驟 2：教室詳情（區域 y250 → y300 推近），3.6 秒黃框圈「空到 15:10」、4.4 秒圈「插座：有」
- 其他：截圖放進 x64 y272、592×528、圓角 28px 的卡片，Cover＋Crop，不可拉伸；黃框要放在和截圖一起移動的容器裡，座標用截圖像素；上方步驟標題：藍色圓形編號＋44px 粗體

【限制】
- 只用我提供的素材：assets/img/IMG001_map-screen_v1.png、assets/img/IMG002_room-detail_v1.png，不要自己下載圖片、圖示或字型
- 動畫要可以被任意時間點 seek：使用一條 paused 的 GSAP timeline，不要用 Math.random、Date.now；數字跳動用 assets/radar-common.js 的 numText 外掛
- 做完先執行 npx hyperframes lint，有錯誤就修到 0 error
- 用 npx hyperframes snapshot 擷取 3 張畫面給我檢查，再 render 成 MP4

【交付】
- compositions/MOT003_demo-map-detail_v1.html 與需要的 assets/
- 你用到的指令
- 一段說明：哪些內容是你（AI）產生的，方便我寫進 AI_USAGE.md
```
