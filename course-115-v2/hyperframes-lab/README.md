# HyperFrames 實作：Studio 介面、底層原理與 AI 提示

W14–15「從 PRD 到短影音」的延伸實作。學生在自己電腦上把 HyperFrames 跑起來，做三件事：

1. **操作 Studio**：認識預覽、時間軸、Inspector、Variables、Lint、Renders 這些面板，直接在介面上改字、選元素。
2. **看懂底層**：一支影片就是一個 HTML 檔。`data-start`／`data-duration` 決定元素何時顯示，暫停中的 GSAP 時間軸決定元素怎麼動，CLI 逐格 seek 再截圖、交給 FFmpeg 編碼。
3. **用 AI 代理操作**：用 Claude Code（或 Codex、Gemini CLI）搭配 HyperFrames 技能，靠提示詞修改影片，並學會審查 AI 的修改。

互動網頁：<https://willismax.github.io/MediaSystem-Python-Course/labs/hyperframes/>

## 資料夾

| 路徑 | 內容 |
| --- | --- |
| `starter/` | 課堂起始專案：「期末專案 10 秒預告」，直式 1080×1920。**故意留了 9 個 check 警告**（安全區 4、第一格與閱讀時間 2、單檔結構 3），給 L2 練習修。 |
| `reference/` | 做完 L2–L5 之後的參考答案（12 秒版）和 `batch.json`。把 `reference/index.html` 複製到 `starter/` 覆蓋即可執行。 |
| `PROMPTS.md` | 提示詞階梯 L1–L6、好提示的五個欄位、審查清單、聊天版流程。 |
| `runs/` | 每一階實際交給 Claude 執行的結果：`changes.diff`（改了什麼）與 `contact-sheet.jpg`（`snapshot` 截圖）。 |

## 環境需求

| 項目 | 版本 | 備註 |
| --- | --- | --- |
| Node.js | **22.19 以上** | `node -v` 確認。舊版 Node 會直接報錯。 |
| FFmpeg | 任何近期版本 | render 時編碼用。Windows 可用 `winget install ffmpeg`。 |
| Chrome | 自動下載 | 第一次 render／check 時 CLI 會下載 chrome-headless-shell；也可先跑 `npx hyperframes browser`。 |
| HyperFrames | 0.10.10（已鎖在 `package.json`） | Apache-2.0，HeyGen 開源。 |
| AI 代理（選用） | Claude Code、Codex、Gemini CLI 擇一 | 沒有也能用聊天版流程，見 `PROMPTS.md` 最後一節。 |

第一次執行前：

```bash
cd course-115-v2/hyperframes-lab/starter
npx hyperframes@0.10.10 doctor     # 檢查 Node、FFmpeg、Chrome
npm run dev                         # 開啟 Studio，網址 http://localhost:3002
```

要讓 AI 代理懂 HyperFrames，裝技能（會寫進 `~/.claude/skills/` 和 `~/.agents/skills/`）：

```bash
npx hyperframes@0.10.10 skills
```

隱私：CLI 預設會送匿名使用統計。可以執行一次 `npx hyperframes telemetry disable` 永久關閉，或設環境變數 `HYPERFRAMES_NO_TELEMETRY=1`（`DO_NOT_TRACK=1` 也有效）；技能第一次啟動時也會詢問能不能送一則使用紀錄，回答「不要」即可。

## 建議課堂流程（2 小時）

| 時間 | 活動 | 對應 |
| --- | --- | --- |
| 0:00–0:15 | 安裝檢查（`doctor`）、`npm run dev` 開 Studio | 網頁「啟動」 |
| 0:15–0:35 | Studio 導覽：拖播放頭、點元素、改字、Variables 換專案名、開安全區參考線 | 網頁「Studio 導覽」 |
| 0:35–0:55 | 底層：打開 `index.html` 對照時間軸；網頁上的「拆開來看」播放器關掉 clip 開關或 GSAP 開關，看會怎樣 | 網頁「底層解剖」 |
| 0:55–1:05 | CLI：`timeline`、`check`、`snapshot`、`render` | 網頁「指令地圖」 |
| 1:05–1:45 | AI 提示詞階梯 L1→L4（每階先 `git commit`），學生互相審查 diff | `PROMPTS.md` |
| 1:45–2:00 | 各組把 `index.html` 的變數改成自己的專題，`npm run render` 交一支 MP4 | L6 |

## 已知限制與教學上的取捨

- **範本刻意寫成單一檔案**：三個場景都放在 `index.html`，學生只要讀一個檔就看得到整個合成。代價是 `check` 會給 `nested_structure_needs_subcomposition` 警告，Studio 的 Lint 對話框也會把它標成紅色。拆成 `compositions/*.html` 子合成可以消掉警告，但根層宣告的變數不會自動傳進子合成，要改用每個掛載點的 `data-variable-values`，批次輸出也要跟著改寫。課堂上先用單檔理解原理，進階組再挑戰拆檔。
- **中文字型**：HyperFrames 內建字型沒有繁體中文，所以專案附了 Noto Sans TC 的 Big5 常用字子集（每個字重約 2 MB，剛好在 CLI 2 MB 內嵌上限以下）。罕用字會退回系統字型，render 前請在 `snapshot` 上確認。
- **在 Studio 拖動或用 CLI `timeline move` 搬場景**只會改 `data-start`，不會改 GSAP 的時間。`runs/L5-cli-move-only/` 有實際的錯誤畫面。
- **桌面 App（Framey）與 HeyGen 雲端功能**不是課程必需；Studio 裡的「Make editing easier」「Share」會導向這些服務，課堂上不必點。
