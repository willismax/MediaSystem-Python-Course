# AI 使用紀錄

> 依 `../../templates/ai-usage.md` 填寫。示範專題：專題本身是虛構的，**但這份紀錄寫的是這支範例短影音真實的製作過程**。

## 基本資料

- 專題名稱：空教室雷達（Empty Classroom Radar）— 期末專題短影音範例
- 姓名／組別：示範組（課程教師示範，學生名字為虛構）
- 使用的 AI 工具與版本：Claude Code（模型 Claude Opus 5.5），搭配 HyperFrames 0.9.45 與其內附的 agent skill 文件
- 紀錄日期：2026-12-03

## 使用摘要

AI 協助過哪些工作？

- [ ] 題目發想（題目、Core Message、時間預算由教師指定）
- [x] 需求整理（PRD 的段落文字、技術提問答案草稿）
- [ ] 系統架構
- [x] 程式產生（示意畫面 HTML、HyperFrames 動畫、配樂與字幕腳本、預檢腳本）
- [x] 程式說明
- [x] 除錯
- [x] 測試案例（`tools/preflight.py` 的錯誤案例測試）
- [x] 文件撰寫
- [x] 圖像、聲音或影片生成（動態圖像為 AI 寫的程式渲染；配樂由 AI 寫的 FFmpeg 指令合成；**沒有使用文生圖、文生音樂模型**）
- [ ] 其他：

## 關鍵紀錄

### 紀錄一：從分鏡到 HyperFrames 專案

- 我原本要解決的問題：把 `storyboard.csv` 的 6 個鏡頭做成 720×1280、30 秒、含字幕與 BGM 的短影音，而且之後改字、換圖都能重跑。
- 提供給 AI 的必要背景：課程範本（PRD、Video Brief、分鏡表、ASSET_LOG）、W13 的 HyperFrames 專案（字型裁切、`numText` 計數器、一條 paused timeline 的寫法）、安全區（上 160／下 320／左右 64 px）、Core Message「30 秒內找到現在能用的空教室」、「不能出現真實校名、人物、Logo」。
- 實際提示（節錄）：
  ```text
  Build a complete worked-example student project … Fictional project「空教室雷達」… Core Message:「30 秒內找到現在能用的空教室」…
  hyperframes/: one composition (or sub-compositions per shot) that implements the storyboard: Hook (big question text),
  Context (pain point with a stat counter), Process (UI mock screenshots with step callouts, maybe a Ken Burns move),
  Result (count-up "28 秒"), Close (app name + call to action + small disclosure line) … Keep ALL key text inside the safe area …
  ```
  逐鏡頭的規格整理在 `PROMPTS/MOT001–MOT006_*.md`。
- AI 的主要建議：每個鏡頭做成一個子合成（`compositions/MOT00x_*.html`），這樣 ASSET_LOG 的 `MOT001–MOT006` 就能一對一對應到檔案；字幕用一支 `tools/captions.py` 同時產生 SRT 與燒錄字幕，避免兩份不一致；BGM 直接用 HyperFrames 的 `<audio>` 放進合成，不必再用 FFmpeg 混音。
- 我採用、修改或拒絕了什麼：採用子合成與單一字幕來源。HyperFrames 的 agent skill 建議「不要自己畫安全區框（交給 Studio）」，但課程要求要能自己檢查，所以**保留**一個預設關閉的除錯框（變數 `showSafeArea`）。
- 理由：學生最常犯的錯是改了字幕文字卻忘了改另一份；一個來源比較好維護。
- 驗證方式與結果：`npx hyperframes lint` 0 error；`tools/preflight.py` 確認分鏡 ↔ 素材表 0 ERROR；ffprobe 確認 720×1280／30 fps／H.264＋AAC／30.000 s。

### 紀錄二：示意畫面與配樂怎麼來

- 我原本要解決的問題：Process 段需要 App 畫面，但專題是虛構的，沒有真的 App；也需要一段沒有授權疑慮的背景音樂。
- 提供給 AI 的必要背景：Demo 流程 4 步、要有綠／紅狀態、「一眼看得出是示意畫面」、不能用真實校名或地圖圖資。
- AI 的主要建議：用 HTML／CSS 自己畫 3 個 360×640 的畫面（地圖、教室詳情、篩選清單），用 Playwright 以 2 倍解析度截成 720×1280 PNG，畫面下緣加「示意畫面 MOCKUP・虛構校園資料」；配樂用 FFmpeg `aevalsrc` 直接算出 C–Am–F–G 和弦的正弦波，加 lowpass、回音、淡入淡出，`loudnorm` 到 -20 LUFS。
- 我採用、修改或拒絕了什麼：採用。地圖改成自繪的 A–D 四棟平面圖（不用任何真實地圖圖資）。
- 理由：素材全部可以由 `source/` 與 `tools/` 重新產生，ASSET_LOG 的來源一行就說得清楚。
- 驗證方式與結果：逐張看過 3 張截圖，確認沒有真實校名、綠色教室數量和底部「附近有 4 間空教室」一致；BGM 實測 -20.3 LUFS、峰值 -11.5 dBFS、長度 30.000 s。

### 紀錄三：檢查後發現的錯誤與修正

- 我原本要解決的問題：確認 AI 產生的動畫沒有錯位、文字讀得完、數字和 PRD 一致。
- 提供給 AI 的必要背景：`npx hyperframes check` 的報告、從成品抽出的 12 張畫面（疊上安全區框）。
- AI 的主要建議／發現：
  1. 開場 0.1 秒的畫面，雷達的掃描扇形跑到圓外 —— SVG 元素用 CSS `transform-origin` 旋轉會繞錯中心，改用 GSAP 的 `svgOrigin: "140 140"`；片尾 Logo 同樣修正。
  2. `check` 指出 S04 的綠色標籤與 S05 的虛構數據註記停留不到建議的閱讀時間 → 兩者都提早 0.4–0.5 秒出現。
  3. lint 指出 `z-index: -1` 的底線可能被背景蓋住 → 父元素加 `isolation: isolate`。
  4. S02 的紅色標籤用 CSS `translateX(-50%)` 置中、又讓 GSAP 縮放，違反「GSAP 動到的元素不能有 CSS transform」→ 改成外層置中。
- 我採用、修改或拒絕了什麼：全部採用。`check` 另外列出 23 個「超出 TikTok／YouTube Shorts 安全區」的警告，**沒有照改**（見下方「錯誤與限制」）。
- 理由：前四項是會看得到的錯；平台安全區比課程規定嚴，而本片用途是期末報告現場播放。
- 驗證方式與結果：重新 render 後再抽 12 格＋5 張開場／片尾特寫，扇形繞圓心旋轉、文字無缺字方塊、全部重點文字在虛線框內。

## 錯誤與限制

- AI 曾經產生什麼錯誤或不適用的建議？上面紀錄三的 1–4；另外第一版的逐鏡提示檔寫成「實際送出的提示」，但實際上是一則整體指示一次做完，已改成誠實說明。
- 你如何發現？抽格看圖（不是只看 lint）、讀 `hyperframes check` 報告、對照 PRD 的數字。
- 系統目前還有哪些限制？
  - **沒有旁白音軌**：字幕承載旁白文字；正式專題要自己錄音或用 TTS，並重新對時間。
  - 版面只符合課程安全區；若要上 TikTok，右側 120 px 左右還要再讓出來。
  - 示意畫面不是真的 App；數據（32 人訪問、8 人試用、6.5 分鐘、28 秒）是虛構的。

## 資料與授權

- 是否上傳個人資料或他人素材：否。只提供課程範本與自己寫的文字。
- 素材來源與授權：見 `ASSET_LOG.csv`；全部自製，字型為 SIL OFL 1.1。
- API 金鑰是否使用環境變數或祕密管理方式保存：本範例沒有使用任何 API 金鑰；HyperFrames 渲染在本機進行。
- AI 生成內容是否經過人工檢查：本範例的檢查（lint、check、ffprobe、抽格看圖、預檢腳本）是由 AI agent 執行並把結果寫進 README，**教師在發布前需親自完整看一次成品**。學生的專題必須由組員親自檢查並在這裡寫下你看到了什麼。

## 個人說明

1. **專題中最關鍵的一段程式或流程是什麼？** 影片端是 `radar-common.js` 的 `shot()`：把「要看截圖的哪一塊（x, y, 寬）」換算成縮放與位移，Ken Burns 推近、黃框跟著截圖一起動都靠它。
2. **如果拿掉 AI，你仍然知道如何重現哪幾個步驟？** 用 FFmpeg 把截圖做成 Ken Burns、用 `ffprobe` 驗收規格、手打 SRT、填 ASSET_LOG；動態圖像可以退回「靜態圖＋字幕＋BGM」的降級版本。
3. **下一版最需要改善什麼？** 錄真正的旁白、換成實機操作錄影，並為 TikTok／Shorts 的右側介面另做一版版面。
