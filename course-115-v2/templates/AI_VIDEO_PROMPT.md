# 給 AI agent 的動態圖像提示範本（HyperFrames）

> 適用：Claude Code、Codex、Cursor、Gemini CLI 等會執行指令的 AI agent。
> 先安裝 HyperFrames 的 agent skills（需要 Node.js 22 以上與 FFmpeg）：
>
> ```bash
> npx skills add heygen-com/hyperframes
> ```
>
> AI 負責把分鏡寫成 HTML 動畫；**內容對不對、素材能不能用、有沒有遮到安全區，由你負責檢查**。

## 提示範本

複製下面整段，把〈〉換成你的內容，一次只請 AI 做一到兩個鏡頭。

```text
使用 /hyperframes 製作一段動態圖像，之後要放進我的專題短影音。

【規格】
- 畫面 720×1280（9:16），30 fps，長度〈秒數〉秒
- 這是分鏡表的〈S03〉鏡頭，時間 〈8〉–〈20〉 秒，之後會用 MoviePy/FFmpeg 和其他鏡頭接起來
- 背景〈色碼〉，主色〈色碼〉，字型用我放在 assets/fonts/ 的 Noto Sans TC（用 @font-face 指向它；HyperFrames 不會自動幫你找中文字型），字要大，手機上看得清楚
- 重要文字、字幕都要在安全區內：上 160px、下 320px、左右 64px 以內不放重要內容

【內容】（直接從分鏡表複製）
- 畫面：〈visual 欄〉
- 畫面文字：〈text 欄〉
- 旁白（不用做聲音，只要對齊時間）：〈voice 欄〉
- 動作節奏：〈例：0–2 秒標題出現，2–6 秒三個步驟依序出現，最後停 2 秒讓觀眾讀〉

【限制】
- 只用我提供的素材：〈assets/IMG003_app_screen_v1.png〉，不要自己下載圖片或字型
- 動畫要可以被任意時間點 seek：使用一條 paused 的 GSAP timeline，不要用 Math.random、Date.now
- 做完先執行 npx hyperframes lint，有錯誤就修到 0 error
- 用 npx hyperframes snapshot 擷取 3 張畫面給我檢查，再 render 成 MP4

【交付】
- index.html 與 assets/
- 你用到的指令
- 一段說明：哪些內容是你（AI）產生的，方便我寫進 AI_USAGE.md
```

## 拿到結果後，你要檢查的事

| 檢查 | 怎麼做 |
|---|---|
| 內容正確 | 畫面上的數字、名稱、步驟和 PRD、分鏡表一致嗎？AI 會「補」不存在的內容 |
| 時間正確 | 長度和分鏡表一致嗎？`ffprobe` 看 duration |
| 安全區 | 截圖疊上安全區框，字幕和重點文字有沒有被平台介面遮住 |
| 素材 | AI 有沒有加入你沒提供的圖片、圖示、字型？來源查得到嗎？ |
| 可讀性 | 每段文字停留夠久嗎？手機大小看得清楚嗎？ |
| 揭露 | 把工具、日期、提示、修改過程寫進 `AI_USAGE.md` 與 `ASSET_LOG.csv` |

## 常用指令

```bash
npx hyperframes init my-shot        # 建立新專案
npx hyperframes preview my-shot     # 在瀏覽器預覽，可拖時間軸
npx hyperframes lint my-shot        # 檢查合成規則
npx hyperframes render my-shot -o S03_motion_v1.mp4 --fps 30
```
