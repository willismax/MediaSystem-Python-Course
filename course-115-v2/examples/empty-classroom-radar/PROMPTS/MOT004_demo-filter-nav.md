# 動態圖像提示：S04（MOT004）

> 依 `../../../templates/AI_VIDEO_PROMPT.md` 的格式填寫，2026-12-03。
> 誠實說明：本範例實際上是教師用**一則整體任務指示**請 AI agent（Claude Code）一次做完六個鏡頭；這份逐鏡提示是把 agent 實際採用的規格（位置、秒數、顏色）整理回範本格式，可直接拿來單獨重做這個鏡頭。學生做的時候請一次送一個鏡頭。
> 「內容」三行直接從 `storyboard.csv` 的 S04 複製。產出檔案：`hyperframes/radar-short/compositions/MOT004_demo-filter-nav_v1.html`（ASSET_LOG `MOT004`）。

```text
使用 /hyperframes 製作一段動態圖像，之後要放進我的專題短影音。

【規格】
- 畫面 720×1280（9:16），30 fps，長度 6 秒
- 這是分鏡表的 S04 鏡頭，時間 14–20 秒。做成子合成 compositions/MOT004_demo-filter-nav_v1.html，由 index.html 用 data-composition-src 掛在 data-start="14"，和其他鏡頭、字幕、BGM 一起輸出
- 背景透明（由 index.html 的 #F4F7FB 淺色底＋淡雷達圈負責），主色：綠 #16A34A＝空著、紅 #E5484D＝上課中、藍 #2563EB、黃 #FFC53D（標示框）、文字 #172033
- 字型 Noto Sans TC（繁體中文），只用 assets/fonts/FONT001（500）與 FONT002（900）；字要大，手機上看得清楚：標題 ≥ 44px，說明 ≥ 28px
- 重要文字、字幕都要在安全區內：上 160px、下 320px、左右 64px 以內不放重要內容
- 字幕由另一個 captions 子合成負責，字幕框佔 y 816–944，所以這個鏡頭的內容請放在 y 160–800 之間

【內容】（直接從分鏡表複製）
- 畫面：步驟 3：篩選清單，黃框圈篩選條件與「符合 3 間」；步驟 4：推近 A305 那一列，黃框圈「導航」、點擊波紋，綠色標籤「A305・步行 2 分鐘就到」彈出
- 畫面文字：③ 篩選：有插座的教室／④ 按導航，直接走過去／A305・步行 2 分鐘就到
- 旁白（不用做聲音，只要對齊時間）：用篩選，只留下有插座的教室。按導航，直接走過去。
- 動作節奏：0–3 秒步驟 3：清單畫面微微推近，0.5 秒黃框圈篩選條件、1.4 秒圈「符合條件 3 間」；3 秒切到步驟 4，1 秒內推近到 A305 那一列，3.5 秒黃框圈「導航」按鈕，3.8 秒點擊波紋，4.0 秒綠色標籤「A305・步行 2 分鐘就到」從下方彈出並停到結束
- 其他：同 S03 的卡片位置與步驟標題樣式

【限制】
- 只用我提供的素材：assets/img/IMG003_filter-list_v1.png，不要自己下載圖片、圖示或字型
- 動畫要可以被任意時間點 seek：使用一條 paused 的 GSAP timeline，不要用 Math.random、Date.now；數字跳動用 assets/radar-common.js 的 numText 外掛
- 做完先執行 npx hyperframes lint，有錯誤就修到 0 error
- 用 npx hyperframes snapshot 擷取 3 張畫面給我檢查，再 render 成 MP4

【交付】
- compositions/MOT004_demo-filter-nav_v1.html 與需要的 assets/
- 你用到的指令
- 一段說明：哪些內容是你（AI）產生的，方便我寫進 AI_USAGE.md
```
