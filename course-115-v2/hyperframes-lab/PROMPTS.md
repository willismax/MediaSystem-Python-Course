# HyperFrames × AI 代理：提示詞階梯

六個練習由淺入深，都在同一個 `starter/` 專案上做。每一階都附上**實際執行過的結果**（`runs/` 資料夾）：Claude 依照下面的提示詞修改檔案、跑 `check`、截 `snapshot`，產生的差異檔（`changes.diff`）和截圖（`contact-sheet.jpg`）都在裡面，可以拿來對照自己的結果。

> 使用前提：已在 `starter/` 執行過 `npm run dev`（Studio 開著），而且已安裝 HyperFrames 技能（`npx hyperframes@0.10.10 skills`，會裝進 `~/.claude/skills/` 與 `~/.agents/skills/`）。
> 每一階開始前先 `git add -A && git commit -m "before Lx"`，AI 改壞了可以 `git checkout .` 回來。

---

## 好提示的五個欄位

| 欄位 | 要寫什麼 | 例子 |
| --- | --- | --- |
| **技能** | 指定要讀的技能 | `用 /hyperframes 技能` |
| **範圍** | 只准改哪個檔、哪個元素 | `只改 index.html 裡 #points 場景` |
| **數字** | 把形容詞換成秒數、像素、ease | `間隔 0.3 秒、從下方 40px、power3.out` |
| **不准** | 明確禁止的事 | `不要動文字內容`、`不要 render` |
| **驗收** | 怎樣算做完、要回報什麼 | `check 0 error，snapshot --at 3.5,4.1 給我看` |

「讓它酷一點」「動畫順一點」這種提示，AI 只能猜。猜錯了你也很難說清楚錯在哪。

---

## L1｜先讀懂，不准改

```text
用 /hyperframes 技能。這一輪不要修改任何檔案。
請執行 npx hyperframes timeline，然後讀 index.html，
用表格告訴我：每個場景的起訖秒數、裡面有哪些元素、
每個元素的進場動畫（屬性、從多少到多少、幾秒、ease）。
最後指出你覺得最可能出問題的一個地方。
```

**教學重點**：讓學生看到「代理會先跑工具再回答」。`timeline` 的輸出長這樣：

```text
timeline 10s
graphics (3)
  |████████████                            | #hook hook 0-3s
  |            ██████████████████          | #points points 3-7.5s
  |                              ██████████| #cta cta 7.5-10s
```

學生要能自己對照 `index.html` 裡的 `data-start`／`data-duration` 和 `tl.fromTo(..., 時間)`，確認 AI 說的對不對。

---

## L2｜讀 check 報告，修警告

```text
用 /hyperframes 技能。執行 npm run check。
針對每一個 warning 用一句話說明原因。
然後只修這三類：first_frame_empty、outside_safe_zone、line_unread。
nested_structure_needs_subcomposition 先不要處理，說明為什麼可以暫時保留。
不要改任何文字內容。改完再跑一次 check，
並執行 npx hyperframes snapshot --at 0,1.5,5.5,9 讓我看圖。
```

**實際結果**（`runs/L2/`）：

- `first_frame_empty`：第 0 格是黑畫面，而社群平台拿第一格當縮圖。AI 把標題改成一開始就在畫面上，只做 1.06→1 的輕微縮放。
- `outside_safe_zone`：直式影片的安全區是上下 288–1248 px、左右 120–888 px，840 px 以下右緣只到 780 px（TikTok 右側按鈕列）。AI 把開場和重點區塊往上移、左右內縮。
- `line_unread`：最後一行字只停 1.9 秒，少於 2 秒的閱讀下限。AI 把它提早 0.3 秒出現。

對照 `runs/L0/contact-sheet.jpg`（修改前）和 `runs/L2/contact-sheet.jpg`（修改後）。

---

## L3｜把形容詞換成數字

```text
用 /hyperframes 技能。只改 index.html 裡 #points 場景的動畫：
三個重點改成每點間隔 0.3 秒、從下方 40px 淡入、ease 用 power3.out、每點 0.5 秒。
每點出現的同時，左側的橘色直條由上往下長出來，0.3 秒長滿。
不要改版面位置和文字。
完成後 check，並 snapshot --at 3.5,3.7,3.9,4.1,4.4,5.5。
```

**實際結果**（`runs/L3/`）：AI 發現橘條原本是 `border-left`，GSAP 不能對邊框做「長出來」的動畫，所以新增了 `<i id="pt-1-bar">` 這種獨立元素，用 `scaleY: 0 → 1` 做。這是值得在課堂上停下來講的地方：**能被動畫的必須是元素，不是 CSS 裝飾。**

對照組（壞提示）：「讓三個重點出現得更有節奏感」。拿去問 AI，每次答案都不同，也沒辦法驗收。

---

## L4｜在 Studio 選取，再叫 AI 改

步驟：

1. 在 Studio 預覽畫面點選副標「三秒找到能自習的教室」。
2. 把下面的提示貼給代理：

```text
用 /hyperframes 技能。先執行 npx hyperframes preview --context --json，
看我在 Studio 選了哪個元素。
讓它改成逐字出現：每個字間隔 0.06 秒，從 0.7 秒開始。
這個元素用 data-var-text 綁了變數，改完之後變數和 Studio 的文字編輯都必須還能用。
完成後 check，並 snapshot --at 0.7,0.82,0.94,1.06,1.18,1.4。
```

`preview --context --json` 回傳的就是你在 Studio 選的東西（`runs/L4/preview-context.json`）：

```json
"selection": {
  "sourceFile": "index.html",
  "currentTime": 2.033,
  "target": { "id": "hook-tagline", "selector": "#hook-tagline" },
  "textContent": "三秒找到能自習的教室"
}
```

**實際結果**：常見的「逐字出現」做法是把每個字拆成 `<span>`，但那樣 `data-var-text` 換字就會壞。AI 改用 `clip-path: inset(0 100% 0 0)` 搭配 `steps(字數)` 由左往右一格一格揭露，字數由變數算出來。換成「下課前把便當救回來」也照樣逐字出現。

**教學重點**：人負責「指哪裡」（Studio 點選），AI 負責「怎麼改」（程式碼）。提示詞裡寫出限制條件（變數要能用），AI 才會選對做法。

---

## L5｜依分鏡新增一個場景

```text
用 /hyperframes 技能。依照分鏡表第 2 鏡，在 3 秒處新增一個 2 秒的「痛點」場景：
大字「每間教室都有人？」，下面三張教室卡 E201、E305、E407，
卡片依序彈出，接著每張蓋上紅字「有課」。
原本的 points 和 cta 場景往後順延 2 秒，總長改成 12 秒。
所有文字都要在安全區內。
動畫時間請改寫成「場景起點常數 + 偏移」，方便以後再搬動。
完成後 check，並 snapshot --at 3.2,3.7,4.5,5.6,9.7,11。
```

**實際結果**（`runs/L5/`）：AI 新增 `#pain` 場景，並把腳本改成：

```js
const PAIN = 3, POINTS = 5, CTA = 9.5;
tl.fromTo("#points-head", {...}, {...}, POINTS + 0.1);
```

**反面教材**（`runs/L5-cli-move-only/`）：如果只用 `npx hyperframes timeline move "#points" 5` 搬場景，CLI 只會改 `data-start`，GSAP 裡寫死的 `3.1`、`3.4` 不會跟著動。結果 3–5 秒變成空白，5 秒時重點清單已經「播完」直接出現，沒有進場動畫。

> `data-start` 決定元素**什麼時候顯示**；GSAP 時間決定**什麼時候動**。這是兩套時間，搬場景要兩邊一起改。

---

## L6｜一次輸出每一組的版本

```text
用 /hyperframes 技能。index.html 已經把專案名稱、一句話、三個重點、組別、主色宣告成變數。
請幫我寫一個 batch.json，放兩組資料：
空教室雷達（第 3 組，橘 #ff7a1a）和 剩食地圖（第 7 組，綠 #2fbf71，
一句話「下課前把便當救回來」，重點「店家即時上架／半價自動提醒／取餐 QR 碼」）。
先不要 render，給我指令就好。
```

指令：

```bash
npx hyperframes render --batch batch.json -q standard
```

**實際結果**（`runs/L6-batch-render.png`）：一次輸出兩支 12 秒 MP4，在本機約 38 秒完成。換字、換主色、逐字動畫的字數都跟著變數走。

---

## 審查 AI 的修改：七個問題

每次 AI 說「完成了」，問自己（或叫它回答）：

1. `npm run check` 是不是 0 error？剩下的 warning 每一條都有理由嗎？
2. 有沒有 `snapshot` 截圖？截的是**改到的那幾秒**嗎？
3. `git diff` 看得懂嗎？有沒有改到提示詞以外的地方？
4. 有沒有出現 `Math.random()`、`Date.now()`、`setTimeout`、`repeat: -1`？（render 會不穩定）
5. 有沒有新的網路資源（字型、圖片、CDN）？教室或雲端 render 抓不到會失敗。
6. 變數還能用嗎？到 Studio 的 Variables 面板換一個字試試。
7. 搬過場景嗎？`data-start` 和 GSAP 時間有沒有一起改？

---

## 沒有 Claude Code？用聊天版流程

用 claude.ai、Gemini 或其他聊天介面也可以，只是**檢查要自己跑**：

1. 把 `index.html` 整份貼進對話，加上上面任一階的提示詞，最後加一句：
   「請回傳完整的 index.html，不要只給片段。」
2. 把回覆存回 `index.html`。
3. 自己執行 `npm run check` 和 `npx hyperframes snapshot --at ...`，把錯誤訊息貼回對話。
4. 重複到 check 通過、截圖正確為止。

差別在於：代理（Claude Code、Codex、Gemini CLI）會自己跑 `check`／`snapshot` 再修，聊天版要你當它的手和眼睛。
