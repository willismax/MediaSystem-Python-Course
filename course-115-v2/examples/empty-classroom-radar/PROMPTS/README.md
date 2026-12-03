# PROMPTS：每個動態圖像鏡頭的提示（AI_VIDEO_PROMPT 格式）

| 檔案 | 分鏡 | 產出（ASSET_LOG） |
|---|---|---|
| `MOT001_hook.md` | S01 Hook 0–3 s | `MOT001` |
| `MOT002_context.md` | S02 Context 3–8 s | `MOT002` |
| `MOT003_demo-map-detail.md` | S03 Process 8–14 s | `MOT003` |
| `MOT004_demo-filter-nav.md` | S04 Process 14–20 s | `MOT004` |
| `MOT005_result.md` | S05 Result 20–26 s | `MOT005` |
| `MOT006_close.md` | S06 Close 26–30 s | `MOT006` |

另外兩則「整體」提示（建立專案骨架、檢查後修正）記在 `../AI_USAGE.md` 的紀錄一、紀錄三。

寫提示的原則：一次一個鏡頭；「內容」從 `storyboard.csv` 直接複製，不要另外改寫，這樣 AI 做出來的東西才對得回分鏡；位置、顏色、秒數都寫成數字。
