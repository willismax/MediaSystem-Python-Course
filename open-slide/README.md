# 教學簡報（open-slide）

這個資料夾是課程簡報的原始碼，用 [open-slide](https://github.com/open-slide/open-slide) 製作：每份簡報是 `slides/<id>/index.tsx` 裡的一組 React 元件，畫布固定 1920 × 1080。

| 簡報 | 原始碼 | 線上播放 |
| --- | --- | --- |
| 從網路服務到 FastAPI | `slides/fastapi-intro/` | https://willismax.github.io/MediaSystem-Python-Course/slides/s/fastapi-intro |

範例程式在 [`../14.FastAPI`](../14.FastAPI)。

## 在自己電腦編輯

需要 Node.js 20 以上。

```bash
cd open-slide
npm install
npm run dev
```

開啟終端機顯示的網址（預設 http://localhost:5173）就是完整的編輯介面：縮圖列、點選元素直接改文字與樣式、留言標記、講者備註與簡報者模式。改動會直接寫回 `slides/<id>/index.tsx`。

想讓 Claude Code 依 open-slide 的規則幫忙改簡報，先執行一次 `npm run sync:skills` 產生 skills。

## 發佈到 GitHub Pages

```bash
npm run build:pages
```

會做兩件事：

1. 把簡報建置到 `../docs/slides/`，網址根路徑設為 `/MediaSystem-Python-Course/slides/`
2. 產生 `../docs/404.html`，讓 `/slides/s/fastapi-intro?p=4` 這種深層連結重新整理後也能開

接著把 `open-slide/` 和 `docs/` 的變更一起 commit、push 到 `main`，GitHub Pages 會自動更新。

線上版只有播放介面（縮圖、翻頁、全螢幕、簡報者模式），沒有編輯功能：編輯需要 dev server 把改動寫回檔案，靜態網站做不到。

### Cloudflare Pages

`docs/` 也部署在 Cloudflare Pages，但那邊網站在網域根目錄，路徑和 GitHub Pages 不同。`docs/_redirects` 會把 Cloudflare 上的 `/slides/*` 轉到 GitHub Pages 那一份。

## 新增一份簡報

在 `slides/` 底下建立新資料夾，例如 `slides/mqtt-intro/index.tsx`，dev server 會自動找到它。寫法可參考 `CLAUDE.md`，或直接請 Claude Code「做一份介紹 MQTT 的簡報」。
